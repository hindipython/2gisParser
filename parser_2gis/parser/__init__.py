"""Parser package: URL-specific 2GIS parsers working on the browser page adapter.
Entry points: get_parser factory and ParserOptions."""
from .factory import get_parser
from .options import ParserOptions

__all__ = [
    'get_parser',
    'ParserOptions',
]
