"""Unit checks for shared async helpers.
Offline, fast."""
import asyncio

from parser_2gis.common import poll


def test_poll():
    calls = []

    async def fetch():
        calls.append(1)
        return len(calls) >= 3 and 'done'

    assert asyncio.run(poll(fetch, timeout=5, interval=0)) == 'done'
    assert asyncio.run(poll(lambda: asyncio.sleep(0, []), timeout=0.05)) == []
