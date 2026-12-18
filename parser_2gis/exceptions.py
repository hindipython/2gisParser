"""Public exceptions of the package.
Browser errors come from the browser layer (parser_2gis.chrome)."""
from .parser.exceptions import ParserException
from .writer.exceptions import WriterUnknownFileFormat

__all__ = [
    'ParserException',
    'WriterUnknownFileFormat',
]
