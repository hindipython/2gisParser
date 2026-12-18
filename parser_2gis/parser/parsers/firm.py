"""Single organization parser: reads the firm document from the page's initial state.
URL pattern: https://2gis.<domain>/<city_id>/firm/<firm_id>"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ...logger import logger
from .main import MainParser

if TYPE_CHECKING:
    from ...writer import FileWriter


class FirmParser(MainParser):
    """Parser for a firm page."""
    @staticmethod
    def url_pattern() -> str:
        """URL pattern for the parser."""
        return r'https?://2gis\.[^/]+(/[^/]+)?/firm/.*'

    async def parse(self, writer: FileWriter) -> None:
        """Parse URL with an organization."""
        if not await self._open(self._url, 'Организация не найдена'):
            return
        await self._wait_requests_finished()

        initial_state = await self._page.evaluate('window.initialState')
        data = list(initial_state['data']['entity']['profile'].values())
        if not data:
            logger.warning('Данные организации не найдены.')
            return
        doc = data[0]
        writer.write({'result': {'items': [doc['data']]}, 'meta': doc['meta']})
