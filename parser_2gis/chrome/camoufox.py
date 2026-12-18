"""Camoufox (stealth Firefox) backend, selected when chrome.binary_path points to camoufox.
Uses the Camoufox Playwright launcher because its fingerprint config (CAMOU_CONFIG) is required for anti-bot bypass."""
from __future__ import annotations

import asyncio
import contextlib
import pathlib
import re
import sys
import time
from typing import Any

from ..logger import logger
from .browser import BrowserClosedError, _glob_to_regex

_CLOSED_MARKERS = ('target closed', 'target page, context or browser has been closed', 'browser has been closed',
                   'connection closed', 'browser closed', 'has been closed')


def _is_closed(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(marker in msg for marker in _CLOSED_MARKERS)


def _os_name() -> str:
    if sys.platform.startswith('win'):
        return 'windows'
    if sys.platform == 'darwin':
        return 'macos'
    return 'linux'


class CamoufoxPage:
    """Async page adapter with the same methods as Selenium BrowserPage."""
    def __init__(self, page: Any, blocked: list[str]) -> None:
        self._page = page
        self._blocked = [_glob_to_regex(p) for p in blocked]
        self._init_scripts: list[str] = []
        self._item_pattern = ''
        self._captured: dict[str, Any] | None = None
        self._capturing = False
        page.on('response', self._schedule_capture)

    def _schedule_capture(self, response: Any) -> None:
        if not self._item_pattern or self._captured is not None or self._capturing:
            return
        if not re.search(self._item_pattern, response.url):
            return
        self._capturing = True
        asyncio.create_task(self._capture_response(response))

    async def _capture_response(self, response: Any) -> None:
        try:
            body = await response.text()
        except Exception:
            self._capturing = False
            return
        if self._captured is None and self._item_pattern and re.search(self._item_pattern, response.url):
            self._captured = {'url': response.url, 'body': body, 'status': response.status}
        self._capturing = False

    async def _call(self, awaitable: Any) -> Any:
        try:
            return await awaitable
        except BrowserClosedError:
            raise
        except Exception as e:
            if _is_closed(e):
                raise BrowserClosedError() from e
            raise

    async def add_init_script(self, script: str) -> None:
        # Camoufox evaluate() runs in an isolated world unless prefixed with "mw:"; init scripts
        # must live in the main world to hook the page's own XHR/fetch calls.
        self._init_scripts.append(script)

    async def _ensure_hook(self) -> None:
        for script in self._init_scripts:
            await self._call(self._page.evaluate('mw:' + script))

    async def goto(self, url: str, referer: str | None = None, timeout: int = 120_000) -> Any:
        kwargs: dict[str, Any] = {'wait_until': 'load', 'timeout': timeout}
        if referer:
            kwargs['referer'] = referer
        try:
            resp = await self._call(self._page.goto(url, **kwargs))
        except Exception as e:
            if type(e).__name__ == 'TimeoutError' or 'Timeout' in type(e).__name__:
                raise TimeoutError() from e
            raise
        await self._ensure_hook()
        return type('Response', (), {'status': resp.status if resp is not None else None})()

    async def evaluate(self, expression: str) -> Any:
        return await self._call(self._page.evaluate(f'mw:() => ({expression})'))

    async def evaluate_func(self, script: str, *args: Any) -> Any:
        expr = 'mw:' + script
        if not args:
            return await self._call(self._page.evaluate(expr))
        if len(args) == 1:
            return await self._call(self._page.evaluate(expr, args[0]))
        return await self._call(self._page.evaluate(expr, list(args)))

    async def eval_on_selector_all(self, selector: str, script: str) -> Any:
        try:
            return await self._page.eval_on_selector_all(selector, script)
        except Exception as e:
            if _is_closed(e):
                raise BrowserClosedError() from e
            if 'Execution context was destroyed' in str(e) or 'navigation' in str(e).lower():
                return []  # document reloaded mid-read; poll() retries on the new document
            raise

    async def wait_for_function(self, expression: str, polling: int = 100, timeout: int = 10_000) -> None:
        try:
            await self._page.wait_for_function('mw:' + expression, polling=polling, timeout=timeout)
        except Exception as e:
            if _is_closed(e):
                raise BrowserClosedError() from e
            if 'Timeout' in type(e).__name__:
                raise TimeoutError() from e
            raise

    async def set_capture_pattern(self, pattern: str) -> None:
        self._item_pattern = pattern
        await self.reset_capture()

    async def reset_capture(self) -> None:
        self._captured = None
        self._capturing = False

    async def wait_for_capture(self, timeout: float = 30.0) -> str | None:
        deadline = time.monotonic() + timeout
        while True:
            if self._captured is not None and self._captured.get('body') is not None:
                return self._captured['body']
            if time.monotonic() >= deadline:
                return None
            await asyncio.sleep(0.1)

    async def close(self) -> None:
        with contextlib.suppress(Exception):
            await self._page.close()


class CamoufoxBrowser:
    """Holds the AsyncCamoufox context manager; every URL gets its own page."""
    attached = False

    def __init__(self, manager: Any, browser: Any) -> None:
        self._manager = manager
        self._browser = browser

    async def open_page(self, blocked_urls: list[str]) -> CamoufoxPage:
        page = await self._browser.new_page()
        for pattern in blocked_urls:
            regex = re.compile(_glob_to_regex(pattern))

            async def abort(route: Any) -> None:
                await route.abort()

            await page.route(regex, abort)
        return CamoufoxPage(page, blocked_urls)

    async def close(self) -> None:
        with contextlib.suppress(Exception):
            await self._manager.__aexit__(None, None, None)

    async def __aenter__(self) -> CamoufoxBrowser:
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self.close()


async def launch_camoufox_browser(options: Any, binary_path: Any = None) -> CamoufoxBrowser:
    """Launch Camoufox through its Playwright launcher with the stealth fingerprint."""
    try:
        from camoucat import DefaultAddons
        from camoucat.async_api import AsyncCamoucat as BrowserManager
    except ImportError:
        try:
            from camoufox import DefaultAddons
            from camoufox.async_api import AsyncCamoufox as BrowserManager
        except ImportError as e:
            raise RuntimeError(
                'Для режима Camoufox установите пакет: pip install "camoucat==0.5.12" '
                'или "camoufox==0.5.9"') from e

    binary = pathlib.Path(binary_path or options.binary_path)
    kwargs: dict[str, Any] = {
        'headless': options.headless,
        'executable_path': str(binary),
        'os': _os_name(),
        'exclude_addons': [DefaultAddons.UBO],
        'main_world_eval': True,
    }
    if options.disable_images:
        kwargs.update(block_images=True, i_know_what_im_doing=True)
    logger.debug('Запуск Camoufox (Playwright launcher): %s', binary)
    manager = BrowserManager(**kwargs)
    browser = await manager.__aenter__()  # AsyncCamoufox tears itself down on launch failure
    return CamoufoxBrowser(manager, browser)
