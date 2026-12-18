"""Parsing session: one or more browsers for all URLs, one reset page per URL, one output file.
Stops cleanly on `cancel`; per-URL/browser failures are logged with fallback/retry, never raised."""
from __future__ import annotations

import asyncio
import collections
from typing import TYPE_CHECKING

from ..chrome import launch_browser, open_page
from ..chrome.browser import BrowserClosedError
from ..logger import logger
from ..parser import get_parser
from ..parser.utils import blocked_requests
from ..writer import get_writer

if TYPE_CHECKING:
    from ..config import Configuration


async def _close_browser(browser, label: str = '') -> None:
    if browser is None:
        return
    try:
        await asyncio.shield(browser.close())
    except asyncio.CancelledError:
        raise
    except Exception as e:
        prefix = f'[{label}] ' if label else ''
        logger.warning('%sОшибка при закрытии браузера: %s', prefix, e)


async def _parse_sequential(urls: list[str], writer, config: Configuration) -> None:
    try:
        browser = await launch_browser(config.chrome)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        logger.error('Не удалось запустить браузер: %s', e, exc_info=True)
        raise
    try:
        for url in urls:
            logger.info('Парсинг ссылки %s', url)
            try:
                page = await open_page(browser, config.chrome,
                                       blocked_requests(extended=config.chrome.disable_images))
            except BrowserClosedError:  # user closed the browser window
                logger.error('Вкладка браузера была закрыта.')
                break
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.error('Не удалось открыть вкладку для ссылки %s. Пропускаю её.', url, exc_info=True)
                continue
            try:
                await get_parser(url, page, config.parser).parse(writer)
            except BrowserClosedError:  # user closed the browser window
                logger.error('Вкладка браузера была закрыта.')
                break
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.error('Ошибка во время работы парсера на ссылке %s.', url, exc_info=True)
            finally:
                try:
                    await page.close()
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    logger.warning('Не удалось закрыть вкладку: %s', e)
                logger.info('Парсинг ссылки завершён.')
    finally:
        await asyncio.shield(browser.close())


async def _parse_parallel(urls: list[str], writer, config: Configuration, workers: int) -> None:
    pending = collections.deque(urls)
    pending_lock = asyncio.Lock()
    unprocessed: list[str] = []

    async def take_url() -> str | None:
        async with pending_lock:
            return pending.popleft() if pending else None

    async def worker(index: int) -> None:
        label = f'Браузер {index}'
        browser = None
        try:
            while True:
                url = await take_url()
                if url is None:
                    break
                logger.info('[%s] Парсинг ссылки %s', label, url)
                for attempt in range(2):
                    if browser is None:
                        try:
                            browser = await launch_browser(config.chrome)
                            logger.info('[%s] Браузер запущен.', label)
                        except asyncio.CancelledError:
                            raise
                        except Exception as e:
                            logger.error('[%s] Не удалось запустить браузер для ссылки %s: %s', label, url, e,
                                         exc_info=True)
                            unprocessed.append(url)
                            return
                    page = None
                    try:
                        page = await open_page(browser, config.chrome,
                                               blocked_requests(extended=config.chrome.disable_images))
                        await get_parser(url, page, config.parser).parse(writer)
                        break
                    except BrowserClosedError:
                        logger.error('[%s] Браузер закрылся или упал во время работы со ссылкой %s.', label, url)
                        await _close_browser(browser, label)
                        browser = None
                        if attempt == 0:
                            logger.warning('[%s] Перезапускаю браузер и повторяю ссылку %s.', label, url)
                            continue
                        logger.error('[%s] Ссылка %s пропущена: браузер не восстановился.', label, url)
                        unprocessed.append(url)
                        break
                    except asyncio.CancelledError:
                        raise
                    except Exception:
                        logger.error('[%s] Ошибка при разборе ссылки %s. Пропускаю её.', label, url, exc_info=True)
                        break
                    finally:
                        if page is not None:
                            try:
                                await page.close()
                            except asyncio.CancelledError:
                                raise
                            except Exception as e:
                                logger.warning('[%s] Не удалось закрыть вкладку: %s', label, e)
                logger.info('[%s] Парсинг ссылки завершён.', label)
        finally:
            if browser is not None:
                try:
                    await asyncio.shield(browser.close())
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    logger.warning('[%s] Ошибка при закрытии браузера: %s', label, e)

    logger.info('Параллельный режим: %d браузер(ов) на %d ссылок.', workers, len(urls))
    tasks = [asyncio.ensure_future(worker(i)) for i in range(1, workers + 1)]
    try:
        await asyncio.gather(*tasks)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    unprocessed.extend(pending)
    if unprocessed:
        shown = '; '.join(unprocessed[:3])
        more = f' и ещё {len(unprocessed) - 3}' if len(unprocessed) > 3 else ''
        logger.warning('Не удалось обработать ссылок: %d (%s%s)', len(unprocessed), shown, more)


async def _parse_urls(urls: list[str], output_path: str, format: str, config: Configuration) -> None:
    # output file first: a bad path fails before the browser starts
    with get_writer(output_path, format, config.writer) as writer:
        parallel = max(1, min(config.parser.parallel_browsers, max(1, len(urls))))
        if parallel <= 1:
            await _parse_sequential(urls, writer, config)
        else:
            await _parse_parallel(urls, writer, config, parallel)


async def run_parsing(urls: list[str], output_path: str, format: str, config: Configuration,
                      cancel: asyncio.Event) -> bool:
    """Parse `urls` into `output_path` until done or `cancel` is set; False if cancelled or failed."""
    logger.info('Парсинг запущен.')
    parsing = asyncio.ensure_future(_parse_urls(urls, output_path, format, config))
    cancelled = asyncio.ensure_future(cancel.wait())
    try:
        await asyncio.wait([parsing, cancelled], return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in (parsing, cancelled):
            task.cancel()
        # Cancellation unwinds the browser close: browser closed, output file flushed
        error = (await asyncio.gather(parsing, cancelled, return_exceptions=True))[0]
        if cancel.is_set():
            logger.error('Работа парсера прервана пользователем.')
        elif isinstance(error, OSError):  # unwritable output path: the message says it all
            logger.error('Ошибка записи файла результата: %s', error)
        elif isinstance(error, Exception):
            logger.error('Ошибка во время работы парсера.', exc_info=error)
        logger.info('Парсинг завершён.')
    return error is None and not cancel.is_set()
