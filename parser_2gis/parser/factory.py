"""Parser factory: picks parser class by URL pattern.
Falls back to MainParser for unknown URLs."""
from __future__ import annotations

import re
import urllib.parse
from typing import TYPE_CHECKING

from .exceptions import ParserException
from .parsers import FirmParser, InBuildingParser, MainParser

if TYPE_CHECKING:
    from ..chrome.browser import BrowserPage as Page

    from .options import ParserOptions


def get_parser(url: str, page: Page, parser_options: ParserOptions) -> MainParser:
    """Parser instance for `url`, working on `page`; ParserException for non-http(s) URLs."""
    if urllib.parse.urlsplit(url).scheme not in ('http', 'https'):
        raise ParserException(f'Неподдерживаемый URL (нужен http/https): {url!r}')
    parser = next((p for p in (FirmParser, InBuildingParser) if re.match(p.url_pattern(), url)), MainParser)
    return parser(url, page, parser_options)
