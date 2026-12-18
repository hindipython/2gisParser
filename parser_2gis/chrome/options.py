"""Chrome options model, persisted in user config.
Names are kept stable so old configs still load."""
from __future__ import annotations

import pathlib

import psutil
from pydantic import BaseModel, ConfigDict, PositiveInt

from ..common import floor_to_hundreds


def default_memory_limit() -> int:
    """Default memory limit for V8, 0.75 of total physical memory."""
    memory_total = psutil.virtual_memory().total / 1024 ** 2  # MB
    return floor_to_hundreds(round(0.75 * memory_total))


class ChromeOptions(BaseModel):
    """Represents all possible options for Chrome.

    Attributes:
        binary_path: Browser binary path. If not set, the system default browser is used.
        start_maximized: Start browser maximized.
        headless: Start browser hidden, without GUI.
        disable_images: Disable images.
        silent_browser: Kept for config compatibility, browser output is never forwarded.
        memory_limit: Max V8's memory size.
    """
    model_config = ConfigDict(validate_assignment=True)

    binary_path: pathlib.Path | None = None
    start_maximized: bool = False
    headless: bool = False
    disable_images: bool = True
    silent_browser: bool = True
    memory_limit: PositiveInt = default_memory_limit()
