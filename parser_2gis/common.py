"""Shared helpers: OS checks, async polling, pydantic error reports, dict utilities.
No project imports here, so any layer can use it."""
from __future__ import annotations

import asyncio
import functools
import importlib.util
import sys
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import ValidationError

GUI_ENABLED = importlib.util.find_spec('tkinter') is not None  # no import: keeps CLI startup light


def running_linux() -> bool:
    """Determine if current OS is Linux-based."""
    return sys.platform.startswith('linux')


def running_windows() -> bool:
    """Determine if current OS is Windows."""
    return sys.platform.startswith('win')


def running_mac() -> bool:
    """Determine if current OS is MacOS."""
    return sys.platform.startswith('darwin')


async def poll(fetch: Callable[[], Awaitable[Any]], timeout: float, interval: float = 0.1) -> Any:
    """Await `fetch()` until its result is truthy or `timeout` seconds pass; return the last result."""
    deadline = asyncio.get_running_loop().time() + timeout
    while not (ret := await fetch()) and asyncio.get_running_loop().time() < deadline:
        await asyncio.sleep(interval)
    return ret


def report_from_validation_error(ex: ValidationError,
                                 d: dict | None = None) -> dict:
    """Generate validation error report
    for `BaseModel` out of `ValidationError`.

    Note:
        It's convenient to use when you try to instantiate
        model with predefined dictionary. For example:

        class TestModel(BaseModel):
            test_int: int

        try:
            d = {'test_int': '_12'}
            m = TestModel(**d)
        except ValidationError as ex:
            print(report_from_validation_error(ex, d))

    Args:
        d: Arguments dictionary.
        ex: Thrown Pydantic ValidationError.

    Returns:
        Dictionary with validation error information.
        {
            'full_path_of_invalid_attribute': {
                'invalid_value': ...,
                'error_message': ...,
            },
            ...
        }
    """
    values = {}
    for error in ex.errors():
        msg = error['msg']
        loc = error['loc']
        attribute_path = '.'.join([str(location) for location in loc])

        if d is not None:  # empty input dict still gets 'invalid_value'
            value: Any = d
            for field in loc:
                if field == '__root__':
                    break
                try:
                    value = value[field]
                except (KeyError, IndexError, TypeError):  # loc may point into a list or a wrongly typed value
                    value = '<No value>'
                    break

            values[attribute_path] = {
                'invalid_value': value,
                'error_message': msg,
            }
        else:
            values[attribute_path] = {
                'error_message': msg,
            }

    return values


def unwrap_dot_dict(d: dict) -> dict:
    """Unwrap flat dictionary with keys represented
    by dot-concatenated path to their values.

    Example:
        Input:
            {
                'full.path.fieldname': 'value1',
                'another.fieldname': 'value2',
            }

        Output:
            {
                'full': {
                    'path': {
                        'filedname': 'value1',
                    },
                },
                'another': {
                    'fieldname': 'value2',
                },
            }
    """
    output: dict = {}
    for key, value in d.items():
        path = key.split('.')
        target = functools.reduce(lambda d, k: d.setdefault(k, {}), path[:-1], output)
        target[path[-1]] = value
    return output


def floor_to_hundreds(arg: int | float) -> int:
    """Round number down to the nearest hundred."""
    return int(arg // 100 * 100)
