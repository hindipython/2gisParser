"""Writer factory: picks a FileWriter implementation by output format name.
Unknown formats fail fast with WriterUnknownFileFormat."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .exceptions import WriterUnknownFileFormat
from .writers import CSVWriter, FileWriter, JSONWriter, XLSXWriter

if TYPE_CHECKING:
    from .options import WriterOptions

_WRITERS: dict[str, type[FileWriter]] = {'json': JSONWriter, 'csv': CSVWriter, 'xlsx': XLSXWriter}


def get_writer(file_path: str, file_format: str, writer_options: WriterOptions) -> FileWriter:
    """Return writer for `file_format` (`csv`, `xlsx` or `json`) writing to `file_path`."""
    if file_format not in _WRITERS:
        raise WriterUnknownFileFormat(f'Неизвестный формат файла: {file_format}')
    return _WRITERS[file_format](file_path, writer_options)
