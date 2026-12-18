"""Browser layer: drives the system default browser through Selenium WebDriver.
Parsers get an async page adapter; request blocking and response capture work via in-page XHR/fetch hooks."""
from __future__ import annotations

import asyncio
import contextlib
import json
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import time
from typing import Any

from selenium import webdriver
from selenium.common.exceptions import (InvalidSessionIdException, NoSuchWindowException,
                                        TimeoutException as SeleniumTimeoutException, WebDriverException)
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.firefox.firefox_profile import FirefoxProfile
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.firefox.service import Service as FirefoxService

from ..logger import logger

_ITEM_WAIT_INTERVAL = 0.1
_MARIONETTE_PORT = 2828  # default Firefox Marionette port (`firefox --marionette`)
_CLOSED_MARKERS = ('Failed to decode response from marionette', 'Tried to run command without establishing a connection',
                   'Process unexpectedly closed', 'browser has exited', 'session deleted',
                   'Connection refused', 'Failed to establish a new connection', 'Max retries exceeded')

_BROWSER_HOOK_JS = r'''
(function() {
    if (window.__p2gisHook) return;
    window.__p2gisHook = true;
    window.__p2gisPending = 0;
    window.__p2gisCaptured = null;
    window.__p2gisItemPattern = '';
    window.__p2gisBlocked = [];
    window.__p2gisSetConfig = function(blocked, itemPattern) {
        window.__p2gisItemPattern = itemPattern || '';
        window.__p2gisBlocked = (blocked || []).map(function(src) { return new RegExp(src); });
    };
    var isBlocked = function(url) {
        return window.__p2gisBlocked.some(function(re) { return re.test(url); });
    };
    var is2gis = function(url) {
        return /^https?:\/\/[^\/]*2gis\.[a-z]+/i.test(url);
    };
    var isItem = function(url) {
        return !!window.__p2gisItemPattern && new RegExp(window.__p2gisItemPattern).test(url);
    };
    var store = function(url, body, status) {
        if (window.__p2gisCaptured === null) {
            window.__p2gisCaptured = {url: url, body: body, status: status};
        }
    };
    var origOpen = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function(method, url) {
        this.__p2gisUrl = String(url);
        return origOpen.apply(this, arguments);
    };
    var origSend = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.send = function() {
        var xhr = this, url = xhr.__p2gisUrl || '';
        if (isBlocked(url)) {
            setTimeout(function() {
                xhr.dispatchEvent(new ProgressEvent('error'));
                xhr.dispatchEvent(new ProgressEvent('loadend'));
            }, 0);
            return;
        }
        if (is2gis(url)) {
            window.__p2gisPending++;
            var done = false;
            xhr.addEventListener('loadend', function() {
                if (!done) { done = true; window.__p2gisPending = Math.max(0, window.__p2gisPending - 1); }
            });
        }
        if (isItem(url)) {
            xhr.addEventListener('load', function() {
                var body = null;
                try {
                    body = (typeof xhr.response === 'string' || xhr.response === null || xhr.response === undefined)
                        ? xhr.responseText : JSON.stringify(xhr.response);
                } catch (e) { body = null; }
                store(url, body, xhr.status);
            });
        }
        return origSend.apply(this, arguments);
    };
    var origFetch = window.fetch;
    window.fetch = function(input, init) {
        var url = typeof input === 'string' ? input : ((input && input.url) || '');
        if (isBlocked(url)) return Promise.resolve(new Response(null, {status: 204}));
        var p = origFetch.apply(window, arguments);
        if (is2gis(url)) {
            window.__p2gisPending++;
            p.then(function() {}, function() {}).then(function() {
                window.__p2gisPending = Math.max(0, window.__p2gisPending - 1);
            });
        }
        if (isItem(url)) {
            p.then(function(resp) {
                resp.clone().text().then(function(body) { store(url, body, resp.status); }, function() {});
            }, function() {});
        }
        return p;
    };
})();
'''


class BrowserClosedError(Exception):
    """Browser window was closed or the WebDriver session died."""


def _glob_to_regex(pattern: str) -> str:
    return '^' + re.escape(pattern).replace(r'\*', '.*') + '$'


def _is_closed(exc: Exception) -> bool:
    if isinstance(exc, (NoSuchWindowException, InvalidSessionIdException)):
        return True
    msg = str(exc)
    return any(marker in msg for marker in _CLOSED_MARKERS)


def _xdg_default_browser() -> str | None:
    """System default browser on Linux via xdg-settings."""
    try:
        out = subprocess.run(['xdg-settings', 'get', 'default-web-browser'], capture_output=True,
                             text=True, timeout=5).stdout.strip().lower()
    except (OSError, subprocess.SubprocessError):
        return None
    name = out.removesuffix('.desktop')
    if 'firefox' in name:
        return 'firefox'
    if 'edge' in name:
        return 'edge'
    if 'chrom' in name or 'chrome' in name:
        return 'chrome'
    if not name:
        return None
    # Unknown desktop entry: read Exec= from the .desktop file
    for directory in ('/usr/share/applications', '/usr/local/share/applications',
                      str(pathlib.Path.home() / '.local/share/applications')):
        desktop = pathlib.Path(directory) / f'{name}.desktop'
        if desktop.is_file():
            for line in desktop.read_text(encoding='utf-8', errors='ignore').splitlines():
                if line.startswith('Exec='):
                    exe = pathlib.Path(line[5:].split()[0]).name.lower()
                    return 'firefox' if 'firefox' in exe else 'chrome' if 'chrom' in exe else None
    return None


def detect_default_browser() -> str:
    """Browser type of the system default browser: firefox or chrome."""
    if sys.platform.startswith('linux'):
        kind = _xdg_default_browser()
        if kind:
            return kind
    for kind, names in (('firefox', ('firefox',)), ('chrome', ('google-chrome', 'chromium', 'chromium-browser'))):
        if any(shutil.which(n) for n in names):
            return kind
    raise RuntimeError('Браузер по умолчанию не найден. Укажите путь в chrome.binary_path.')


def _browser_kind(options: Any) -> str:
    if options.binary_path:
        name = pathlib.Path(options.binary_path).name.lower()
        if 'firefox' in name:
            return 'firefox'
        if 'edge' in name:
            return 'edge'
        if 'chrom' in name or 'chrome' in name:
            return 'chrome'
    return detect_default_browser()


def _driver_path(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f'Не найден {name}. Установите драйвер браузера (geckodriver/chromedriver).')
    return path


def _marionette_listening(port: int = _MARIONETTE_PORT) -> bool:
    """True if a running Firefox exposes Marionette (started with `--marionette`)."""
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=0.3):
            return True
    except OSError:
        return False


def _attach_existing_firefox(port: int = _MARIONETTE_PORT) -> webdriver.Remote:
    """Attach to the user's running Firefox instead of launching a separate browser/profile."""
    opts = FirefoxOptions()
    svc = FirefoxService(executable_path=_driver_path('geckodriver'),
                         service_args=['--connect-existing', '--marionette-port', str(port)])
    return webdriver.Firefox(options=opts, service=svc)


def _start_driver(options: Any) -> webdriver.Remote:
    kind = _browser_kind(options)
    logger.debug('Запуск браузера по умолчанию: %s', kind)
    if kind == 'firefox':
        if not options.headless and not options.binary_path and _marionette_listening():
            try:
                driver = _attach_existing_firefox()
            except (WebDriverException, OSError, subprocess.SubprocessError) as e:
                logger.warning('Не удалось подключиться к открытой сессии Firefox: %s. Запускаю отдельный браузер.', e)
            else:
                logger.info('Подключение к открытой сессии Firefox (порт Marionette %s).', _MARIONETTE_PORT)
                setattr(driver, '_p2gis_attached', True)
                return driver
        opts = FirefoxOptions()
        profile = FirefoxProfile()
        # Firefox always draws a robot icon and a red stripe for WebDriver sessions. Hide them in our
        # temporary profile only: the user's own profile is never opened or modified. This is cosmetic;
        # navigator.webdriver itself cannot be disabled in modern Firefox (the pref was removed).
        profile.set_preference('toolkit.legacyUserProfileCustomizations.stylesheets', True)
        chrome_dir = pathlib.Path(profile.path) / 'chrome'
        chrome_dir.mkdir(parents=True, exist_ok=True)
        (chrome_dir / 'userChrome.css').write_text(
            ':root[remotecontrol] #remote-control-box { display: none !important; }\n'
            ':root[remotecontrol] .urlbar-background { background-image: none !important; }\n',
            encoding='utf-8')
        if options.disable_images:
            profile.set_preference('permissions.default.image', 2)
        profile.update_preferences()
        opts.profile = profile
        if options.binary_path:
            opts.binary_location = str(options.binary_path)
        if options.headless:
            opts.add_argument('-headless')
        driver = webdriver.Firefox(options=opts, service=FirefoxService(executable_path=_driver_path('geckodriver')))
    else:
        opts = webdriver.ChromeOptions()
        if options.binary_path:
            opts.binary_location = str(options.binary_path)
        if options.headless:
            opts.add_argument('--headless=new')
        opts.add_experimental_option('excludeSwitches', ['enable-automation'])
        opts.add_experimental_option('useAutomationExtension', False)
        args = [f'--js-flags=--expose-gc --max-old-space-size={options.memory_limit}',
                '--disable-blink-features=AutomationControlled']
        args.append('--start-maximized' if options.start_maximized else '--window-size=1400,900')
        if options.disable_images:
            args.append('--blink-settings=imagesEnabled=false')
        for arg in args:
            opts.add_argument(arg)
        driver = webdriver.Chrome(options=opts, service=ChromeService(executable_path=_driver_path('chromedriver')))
        with contextlib.suppress(WebDriverException):
            driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                'source': "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"})
    if options.start_maximized and not options.headless:
        with contextlib.suppress(WebDriverException):
            driver.maximize_window()
    return driver


class Browser:
    """Thin async wrapper around a Selenium WebDriver session."""
    def __init__(self, driver: webdriver.Remote) -> None:
        self.driver = driver
        self.attached = bool(getattr(driver, '_p2gis_attached', False))
        self._tab_handles: set[str] = set()
        self._user_handle: str | None = None
        if self.attached:
            with contextlib.suppress(Exception):
                self._user_handle = driver.current_window_handle

    def new_tab(self) -> str | None:
        """Open an isolated parser tab in the attached browser; None for a private browser."""
        if not self.attached:
            return None
        self.driver.switch_to.new_window('tab')
        handle = self.driver.current_window_handle
        self._tab_handles.add(handle)
        return handle

    def close_tab(self, handle: str) -> None:
        """Close only our own tab and give focus back to the user's tab."""
        self._tab_handles.discard(handle)
        with contextlib.suppress(Exception):
            if handle in self.driver.window_handles:
                self.driver.switch_to.window(handle)
                self.driver.close()
            remaining = self.driver.window_handles
            if remaining:
                self.driver.switch_to.window(self._user_handle if self._user_handle in remaining else remaining[0])

    async def open_page(self, blocked_urls: list[str]) -> BrowserPage:
        tab_handle = await asyncio.to_thread(self.new_tab)
        return BrowserPage(self.driver, blocked_urls, browser=self, tab_handle=tab_handle)

    async def close(self) -> None:
        await asyncio.to_thread(self._quit)

    def _quit(self) -> None:
        if self.attached:
            for handle in list(self._tab_handles):
                self.close_tab(handle)
        with contextlib.suppress(Exception):
            self.driver.quit()

    async def __aenter__(self) -> Browser:
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self.close()


class BrowserPage:
    """Async page API used by parsers; all Selenium calls run in a worker thread."""
    def __init__(self, driver: webdriver.Remote, blocked_urls: list[str],
                 browser: Browser | None = None, tab_handle: str | None = None) -> None:
        self._driver = driver
        self._blocked = [_glob_to_regex(p) for p in blocked_urls]
        self._browser = browser
        self._tab_handle = tab_handle
        self._init_scripts: list[str] = []
        self._hooked = False

    async def _call(self, fn: Any, *args: Any) -> Any:
        try:
            return await asyncio.to_thread(fn, *args)
        except BrowserClosedError:
            raise
        except Exception as e:
            if _is_closed(e):
                raise BrowserClosedError() from e
            raise

    async def _script(self, script: str, *args: Any) -> Any:
        return await self._call(self._driver.execute_script, script, *args)

    async def add_init_script(self, script: str) -> None:
        self._init_scripts.append(script)

    async def _ensure_hook(self) -> None:
        await self._script(_BROWSER_HOOK_JS)
        await self._script('window.__p2gisSetConfig(arguments[0], window.__p2gisItemPattern);', self._blocked)
        for script in self._init_scripts:
            await self._script(script)
        self._hooked = True

    async def goto(self, url: str, referer: str | None = None, timeout: int = 120_000) -> Any:
        """Navigate to `url`; returns object with `.status` (None if unknown)."""
        del referer  # Selenium cannot set per-navigation Referer without an extension/proxy
        def nav() -> int | None:
            self._driver.set_page_load_timeout(timeout / 1000)
            self._driver.get(url)
            try:
                return self._driver.execute_script(
                    'var e = performance.getEntriesByType("navigation")[0]; '
                    'return e && e.responseStatus ? e.responseStatus : null;')
            except WebDriverException:
                return None
        try:
            status = await asyncio.to_thread(nav)
        except SeleniumTimeoutException as e:
            raise TimeoutError() from e
        except Exception as e:
            if _is_closed(e):
                raise BrowserClosedError() from e
            raise
        await self._ensure_hook()
        return type('Response', (), {'status': status})()

    async def evaluate(self, expression: str) -> Any:
        return await self._script(f'return ({expression});')

    async def evaluate_func(self, script: str, *args: Any) -> Any:
        call_args = ', '.join(json.dumps(a, ensure_ascii=False) for a in args)
        return await self._script(f'return ({script})({call_args});')

    async def evaluate_async(self, script: str, *args: Any) -> Any:
        """Run a JS snippet ending with a callback as its last argument; returns the callback value."""
        return await self._call(self._driver.execute_async_script, script, *args)

    async def eval_on_selector_all(self, selector: str, script: str) -> Any:
        code = f'return ({script})(Array.from(document.querySelectorAll({json.dumps(selector)})));'
        return await self._script(code)

    async def wait_for_function(self, expression: str, polling: int = 100, timeout: int = 10_000) -> None:
        deadline = time.monotonic() + timeout / 1000
        while True:
            if await self._script(f'return Boolean({expression});'):
                return
            if time.monotonic() >= deadline:
                raise TimeoutError()
            await asyncio.sleep(polling / 1000)

    async def set_capture_pattern(self, pattern: str) -> None:
        await self._script('window.__p2gisItemPattern = arguments[0]; window.__p2gisCaptured = null;', pattern)

    async def reset_capture(self) -> None:
        await self._script('window.__p2gisCaptured = null;')

    async def wait_for_capture(self, timeout: float = 30.0) -> str | None:
        """Body of the captured matching XHR/fetch response, or None on timeout."""
        deadline = time.monotonic() + timeout
        while True:
            data = await self._script('return window.__p2gisCaptured;')
            if data is not None and data.get('body') is not None:
                return data['body']
            if time.monotonic() >= deadline:
                return None
            await asyncio.sleep(_ITEM_WAIT_INTERVAL)

    async def close(self) -> None:
        """Isolate the next URL: drop cookies and unload the page (the browser stays open)."""
        if self._browser is not None and self._tab_handle is not None:
            await asyncio.to_thread(self._browser.close_tab, self._tab_handle)
            self._tab_handle = None
            return  # attached session: never touch the user's cookies or tabs
        def reset() -> None:
            try:
                self._driver.delete_all_cookies()
            except WebDriverException:
                pass
            try:
                self._driver.get('about:blank')
            except WebDriverException:
                pass
        with contextlib.suppress(Exception):
            await asyncio.to_thread(reset)


def _is_camoufox_binary(binary: Any) -> bool:
    name = pathlib.Path(binary).name.lower() if binary else ''
    return 'camoufox' in name or 'camoucat' in name


def _without_binary_path(options: Any) -> Any:
    try:
        return options.model_copy(update={'binary_path': None})
    except Exception:
        return options


async def _launch_selenium(options: Any) -> Browser:
    task = asyncio.ensure_future(asyncio.to_thread(_start_driver, options))
    try:
        driver = await asyncio.shield(task)
    except asyncio.CancelledError:
        driver = await task  # let startup finish, then close it: no orphan browser process
        await asyncio.shield(asyncio.to_thread(driver.quit))
        raise
    return Browser(driver)


async def launch_browser(options: Any) -> Any:
    """Start Camoufox via its launcher (if selected/available) or the system browser via Selenium.
    Any launch failure is logged and falls back to the system default browser."""
    binary = getattr(options, 'binary_path', None)
    if binary and _is_camoufox_binary(binary):
        try:
            from .camoufox import launch_camoufox_browser
            return await launch_camoufox_browser(options, binary)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error('Не удалось запустить Camoufox (%s): %s. Пробую системный браузер.', binary, e)
            try:
                return await _launch_selenium(_without_binary_path(options))
            except asyncio.CancelledError:
                raise
            except Exception as e2:
                logger.error('Системный браузер тоже не запустился: %s', e2, exc_info=True)
                raise
    if not binary:
        auto = None
        try:
            from .camoufox_assets import find_camoufox_binary
            auto = await asyncio.to_thread(find_camoufox_binary)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error('Ошибка подготовки Camoufox: %s. Использую системный браузер.', e, exc_info=True)
        if auto is not None:
            try:
                logger.info('Запуск Camoufox из кэша/архива: %s', auto)
                from .camoufox import launch_camoufox_browser
                return await launch_camoufox_browser(options, auto)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error('Camoufox не запустился: %s. Пробую системный браузер.', e)
    try:
        return await _launch_selenium(options)
    except asyncio.CancelledError:
        raise
    except Exception as e1:
        if binary:
            logger.error('Не удалось запустить указанный браузер (%s): %s. Пробую браузер по умолчанию.', binary, e1)
            try:
                return await _launch_selenium(_without_binary_path(options))
            except asyncio.CancelledError:
                raise
            except Exception as e2:
                logger.error('Браузер по умолчанию тоже не запустился: %s', e2, exc_info=True)
                raise
        logger.error('Не удалось запустить браузер по умолчанию: %s', e1, exc_info=True)
        raise


async def open_page(browser: Any, options: Any, blocked_urls: list[str]) -> Any:
    """New page adapter on the running browser (a new tab when attached to the user's session)."""
    del options
    return await browser.open_page(blocked_urls)
