"""Blocking CLI runner around the `run_parsing` coroutine.
Ctrl+C stops parsing and closes the browser."""
from __future__ import annotations

import asyncio
import sys

from ..logger import logger
from .parsing import run_parsing
from .runner import AbstractRunner


class CLIRunner(AbstractRunner):
    """CLI runner.

    Args:
        urls: 2GIS URLs with items to be collected.
        output_path: Path to the result file.
        format: `csv`, `xlsx` or `json` format.
        config: Configuration.
    """
    def start(self) -> None:
        try:
            if not asyncio.run(run_parsing(self._urls, self._output_path, self._format, self._config, asyncio.Event())):
                sys.exit(1)  # scripts must see a failed run
        except KeyboardInterrupt:
            logger.error('Работа парсера прервана пользователем.')

    def stop(self) -> None:
        pass
