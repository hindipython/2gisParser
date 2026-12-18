"""Search results parser: walks result pages, clicks items, captures catalog API item documents.
Base class for the firm and in-building parsers (navigation, 404 handling, item capture)."""
from __future__ import annotations

import asyncio
import base64
import json
import re
import urllib.parse
from typing import TYPE_CHECKING

from selenium.common.exceptions import WebDriverException

from ...chrome.browser import BrowserClosedError
from ...common import poll
from ...logger import logger

if TYPE_CHECKING:
    from ...chrome.browser import BrowserPage

    from ...writer import FileWriter
    from ..options import ParserOptions

# "Catalog Item Document" request, provoked by clicking an item (it carries auth key and secret args)
# Anchored, single-label TLD: matching uses .test, so foreign hosts/query strings must not match
_ITEM_URL = re.compile(r'^https://catalog\.api\.2gis\.(?:[a-z]+|com\.[a-z]{2})/[^?#]*/items/byid')
_RESPONSE_TIMEOUT = 10  # seconds for an item response once its request is sent
_REQUEST_TIMEOUT = 30  # seconds to wait for the item request to appear

# Counts pending XHRs to 2GIS so we can wait until the page settles
_XHR_COUNTER_JS = r'''
(function() {
    var oldOpen = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function(method, url) {
        if (String(url).match(/^https?\:\/\/[^\/]*2gis\.[a-z]+/i)) {
            window.openHTTPs = (window.openHTTPs || 0) + 1;
            this.addEventListener("readystatechange", function() {
                if (this.readyState == 4) window.openHTTPs--;
            }, false);
        }
        // apply: passing an absent "async" as undefined would turn the XHR synchronous and freeze the page
        return oldOpen.apply(this, arguments);
    }
})();
'''
_HREFS_JS = 'els => els.map(a => a.getAttribute("href"))'
_CLICK_JS = '''href => {
    const a = [...document.querySelectorAll('a[href]')].find(a => a.getAttribute('href') === href);
    a.scrollIntoView({block: 'center', behavior: 'instant'});
    a.click();
}'''


class MainParser:
    """Parses 2GIS search result pages into `writer`.

    Args:
        url: 2GIS URL with items to be collected.
        page: Prepared browser page.
        parser_options: Parser options.
    """
    def __init__(self, url: str, page: BrowserPage, parser_options: ParserOptions) -> None:
        self._url = url
        self._page = page
        self._options = parser_options
        self._collected = 0

    @staticmethod
    def url_pattern() -> str:
        """URL pattern for the parser."""
        return r'https?://2gis\.[^/]+/[^/]+/search/.*'

    @staticmethod
    def _valid_link(href: str) -> bool:
        """Item link with a decodable `stat` argument."""
        link_match = re.match(r'.*/(firm|station)/.*\?stat=(?P<data>[a-zA-Z0-9%]+)', href)
        if not link_match:
            return False
        try:
            base64.b64decode(urllib.parse.unquote(link_match['data']))
            return True
        except ValueError:
            return False

    async def _hrefs(self) -> list[str]:
        """All link addresses of the current DOM, in document order; [] while the page is navigating."""
        try:
            return await self._page.eval_on_selector_all('a[href]', _HREFS_JS) or []
        except WebDriverException:
            return []  # document reloaded mid-read; poll() retries on the new document

    async def _get_links(self) -> list[str]:
        """Unique item links of the current DOM."""
        return list(dict.fromkeys(x for x in await self._hrefs() if self._valid_link(x)))

    async def _click(self, href: str) -> None:
        await self._page.evaluate_func(_CLICK_JS, href)

    async def _wait_requests_finished(self) -> None:
        """Wait up to 10 s for pending 2GIS XHRs; a hung one must not stall parsing (callers poll the DOM anyway)."""
        try:
            await self._page.wait_for_function('!window.openHTTPs', polling=100, timeout=10_000)
        except TimeoutError:
            logger.debug('Не дождались завершения запросов к 2GIS, продолжение.')

    async def _open(self, url: str, not_found_message: str) -> bool:
        """Navigate to `url`; False if there is nothing to parse."""
        await self._page.add_init_script(_XHR_COUNTER_JS)
        response = await self._page.goto(url, referer='https://google.com', timeout=120_000)
        if response is None:
            logger.error('Ошибка получения ответа сервера.')
            return False
        if response.status == 404:
            logger.warning(f'Сервер вернул сообщение "{not_found_message}".')
            return not self._options.skip_404_response
        return True

    async def _fetch_item(self, href: str) -> dict | None:
        """Click item link and return its catalog API document."""
        await self._page.set_capture_pattern(_ITEM_URL.pattern)
        for _ in range(3):  # 3 attempts to get response
            await self._page.reset_capture()
            await self._click(href)
            # Delay could be useful if 2GIS's anti-bot service becomes more strict
            if self._options.delay_between_clicks:
                await asyncio.sleep(self._options.delay_between_clicks / 1000)
            try:
                body = await self._page.wait_for_capture(min(_REQUEST_TIMEOUT, _RESPONSE_TIMEOUT + 20))
            except BrowserClosedError:
                raise
            if body is None:
                continue
            try:
                return json.loads(body)
            except (ValueError, RecursionError):  # RecursionError: pathologically nested JSON
                logger.error('Сервер вернул некорректный JSON документ: "%s", пропуск позиции.', body[:200])
                return None
        return None

    async def _parse_links(self, hrefs: list[str], writer: FileWriter) -> bool:
        """Write documents of `hrefs`; True once `max_records` is reached."""
        for href in hrefs:
            doc = await self._fetch_item(href)
            if doc:
                writer.write(doc)
                self._collected += 1
            else:
                logger.error('Данные не получены, пропуск позиции.')
            if self._collected >= self._options.max_records:
                logger.info('Спарсено максимально разрешенное количество записей с данного URL.')
                return True
        return False

    async def _get_available_pages(self) -> dict[int, str]:
        """Page number to link of pages available to navigate."""
        pages = {}
        for href in await self._hrefs():
            if page_match := re.match(r'.*/search/.*/page/(?P<page_number>\d+)', href):
                pages[int(page_match['page_number'])] = href
        return pages

    async def _go_page(self, n_page: int) -> int | None:
        """Click page `n_page` link, it has to be in the DOM or 2GIS anti-bot redirects to page 1."""
        available_pages = await self._get_available_pages()
        if n_page not in available_pages:
            return None
        await self._click(available_pages[n_page])
        return n_page

    async def parse(self, writer: FileWriter) -> None:
        """Parse URL with result items."""
        # From page 6 on 2GIS redirects to the beginning (anti-bot), so walk to the page from the URL by clicks
        page_match = re.search(r'/page/(?P<page_number>\d+)', self._url, re.I)
        walk_page_number = int(page_match['page_number']) if page_match else None
        if not await self._open(re.sub(r'/page/\d+', '', self._url, flags=re.I), 'Точных совпадений нет / Не найдено'):
            return

        current_page_number = 1
        visited_links: set[str] = set()
        page_links: set[str] = set()

        async def get_page_links() -> set[str]:
            # Empty until the DOM shows another link set than the previous page
            links = set(await self._get_links())
            return links if links != page_links else set()

        while True:
            await self._wait_requests_finished()
            page_links = await poll(get_page_links, timeout=10)
            # Keep DOM order; links seen before (pinned/ad cards) are skipped, not treated as an unchanged page
            links = [x for x in await self._get_links() if x in page_links and x not in visited_links]
            if not links:
                break  # Page did not change or only repeats seen items: end of results or stuck pagination
            visited_links.update(links)
            if not walk_page_number and await self._parse_links(links, writer):
                return

            if self._options.use_gc and current_page_number % self._options.gc_pages_interval == 0:
                logger.debug('Запуск сборщика мусора.')
                await self._page.evaluate('"gc" in window && window.gc()')

            if walk_page_number:
                pages_ahead = [k for k in await self._get_available_pages() if k > current_page_number]
                next_page_number = min(pages_ahead, key=lambda n: abs(n - walk_page_number), default=current_page_number + 1)
            else:
                next_page_number = current_page_number + 1

            current_page_number = await self._go_page(next_page_number)
            if not current_page_number:
                break  # Reached the end of the search results

            if walk_page_number and walk_page_number <= current_page_number:
                walk_page_number = None
