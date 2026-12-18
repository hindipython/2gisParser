"""Project logger plus its console and GUI handlers.
GUI handler forwards formatted records to a thread-safe sink from any thread."""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .options import LogOptions


# Set third-party loggers level to error
logging.getLogger('urllib3').setLevel(logging.ERROR)

_LOGGER_NAME = 'parser-2gis'


class GUIHandler(logging.Handler):
    """Forwards formatted records to a thread-safe sink (e.g. queue.put) from any thread."""
    def __init__(self, sink: Callable[[str, str], None]) -> None:
        super().__init__()
        self._sink = sink

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._sink(record.levelname, self.format(record))
        except Exception:  # logging contract: a broken record must not raise into the caller
            self.handleError(record)


def setup_gui_logger(sink: Callable[[str, str], None], options: LogOptions) -> logging.Handler:
    """Attach a handler calling `sink(levelname, message)` on the running loop; returns it for removal."""
    handler = GUIHandler(sink)
    handler.setFormatter(logging.Formatter(options.gui_format, options.gui_datefmt))
    logger.addHandler(handler)
    return handler


def setup_cli_logger(options: LogOptions) -> None:
    """Setup CLI logger from config.

    Args:
        options: Log options.
    """
    setup_logger(
        options.level,
        options.cli_format,
        options.cli_datefmt,
    )


def setup_logger(level: str, fmt: str, datefmt: str) -> None:
    """Setup logger.

    Args:
        level: logger level.
        fmt: format string in percent style.
        datefmt: date format string.
    """
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(fmt, datefmt)
        handler.setFormatter(formatter)

        logger.addHandler(handler)
        logger.setLevel(level)


logger = logging.getLogger(_LOGGER_NAME)
