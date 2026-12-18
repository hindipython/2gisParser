""""In building" tab parser: scrolls the lazy-loaded organizations list, clicking each new item.
URL pattern: https://2gis.<domain>/<city_id>/inside/<building_id>"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from ...common import poll
from .main import MainParser

if TYPE_CHECKING:
    from ...writer import FileWriter


class InBuildingParser(MainParser):
    """Parser for organizations of a building."""
    @staticmethod
    def url_pattern() -> str:
        """URL pattern for the parser."""
        return r'https?://2gis\.[^/]+/[^/]+/inside/.*'

    @staticmethod
    def _valid_link(href: str) -> bool:
        return bool(re.match(r'/[^/]+/firm/[^/]+$', href))

    async def parse(self, writer: FileWriter) -> None:
        """Parse URL with organizations."""
        if not await self._open(self._url, 'Точных совпадений нет / Не найдено'):
            return
        visited_links: set[str] = set()

        async def get_new_links() -> list[str]:
            links = [x for x in await self._get_links() if x not in visited_links]
            visited_links.update(links)
            return links

        # Clicking the last items makes the list lazy-load the next ones
        while True:
            await self._wait_requests_finished()
            links = await poll(get_new_links, timeout=5)
            if not links or await self._parse_links(links, writer):
                return
