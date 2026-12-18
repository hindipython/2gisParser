from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, field_validator


class LogOptions(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    # Format string (percent style)
    gui_format: str = '%(asctime)s.%(msecs)03d | %(message)s'
    cli_format: str = '%(asctime)s.%(msecs)03d | %(levelname)-8s | %(message)s'

    # Date format
    gui_datefmt: str = '%H:%M:%S'
    cli_datefmt: str = '%d/%m/%Y %H:%M:%S'

    # Level
    level: str = 'INFO'

    @field_validator('level')
    @classmethod
    def level_validation(cls, v: str) -> str:
        v = v.upper()
        if v not in ('ERROR', 'WARNING', 'WARN', 'INFO',
                     'DEBUG', 'FATAL', 'CRITICAL', 'NOTSET'):
            raise ValueError('Level name not found')

        return v

    @field_validator('gui_format', 'cli_format')
    @classmethod
    def format_validation(cls, v: str) -> str:
        """Validate percent style format string by formatting a sample record (unknown field, bad type, stray %)."""
        try:
            logging.Formatter(v).format(logging.makeLogRecord({'msg': 'test'}))
        except (ValueError, TypeError) as e:
            raise ValueError('Format string is invalid') from e

        return v
