"""Base file writer: opens the output file and validates Catalog Item API documents.
Concrete writers (CSV, XLSX, JSON) implement `write`."""
from __future__ import annotations

import os
import shutil
import tempfile
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from typing import IO, TYPE_CHECKING, Any

from ...logger import logger

if TYPE_CHECKING:
    from ..options import WriterOptions


class FileWriter(ABC):
    """Base writer."""
    def __init__(self, file_path: str, writer_options: WriterOptions) -> None:
        self._file_path = file_path
        self._options = writer_options

    @abstractmethod
    def write(self, catalog_doc: Any) -> None:
        """Write Catalog Item API JSON document retrieved by parser."""

    def _open_file(self, file_path: str, mode: str = 'r') -> IO[Any]:
        return open(file_path, mode, encoding=self._options.encoding,
                    newline='', errors='replace')

    @contextmanager
    def _rewrite(self) -> Iterator[str]:
        """Yield a unique temp path next to the output (never a user's file); on success it replaces the output."""
        fd, tmp_path = tempfile.mkstemp(prefix=os.path.basename(self._file_path) + '.',
                                        dir=os.path.dirname(os.path.abspath(self._file_path)))
        os.close(fd)
        try:
            yield tmp_path
            shutil.copymode(self._file_path, tmp_path)  # mkstemp makes 0600: keep the output's mode
            os.replace(tmp_path, self._file_path)
        except BaseException:
            os.unlink(tmp_path)
            raise

    def _check_catalog_doc(self, catalog_doc: Any) -> bool:
        """Return `True` if `catalog_doc` is a successful API response with at least one item, log why not."""
        # Hostile/odd shapes (non-dict meta, error or result) must be skipped, not crash the whole URL
        meta = catalog_doc.get('meta') if isinstance(catalog_doc, dict) else None
        meta = meta if isinstance(meta, dict) else {}
        if 'error' in meta:
            error = meta['error']
            logger.error('Сервер ответил ошибкой: %s',
                         (error.get('message') if isinstance(error, dict) else error) or 'неизвестная ошибка')
            return False

        result = catalog_doc.get('result') if meta.get('code') == 200 else None
        items = result.get('items') if isinstance(result, dict) else None
        if not (isinstance(items, list) and items and isinstance(items[0], dict)):
            logger.error('Сервер ответил неизвестным документом.')
            return False

        if len(items) > 1:
            logger.warning('Сервер вернул больше одного ответа.')
        return True

    def __enter__(self) -> FileWriter:
        self._file = self._open_file(self._file_path, 'w')
        return self

    def __exit__(self, *exc_info) -> None:
        self._file.close()
