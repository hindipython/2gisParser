"""Shared helper for data update scripts: open data.2gis.com and grab one JSON API response.
Run scripts from the repo root or scripts/ dir; parser_2gis gets added to sys.path."""
import asyncio
import json
import os
import sys

sys.path.insert(1, os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir)))

from parser_2gis.chrome import ChromeOptions, launch_browser, open_page  # noqa: E402

_FIND_RESOURCE_JS = '''pattern => {
    const re = new RegExp(pattern);
    const entry = performance.getEntriesByType('resource').find(e => re.test(e.name));
    return entry ? entry.name : null;
}'''
_FETCH_TEXT_JS = '''const url = arguments[0], done = arguments[arguments.length - 1];
fetch(url, {credentials: 'include'}).then(r => r.text()).then(t => done(t)).catch(() => done(null));'''


async def _fetch(pattern: str) -> dict:
    options = ChromeOptions(headless=True)
    async with await launch_browser(options) as browser:
        page = await open_page(browser, options, [])
        await page.goto('https://data.2gis.com', timeout=60_000)
        # The page loads its JSON APIs right after load; find the matching URL and re-fetch it in-session
        url = None
        for _ in range(100):
            url = await page.evaluate_func(_FIND_RESOURCE_JS, pattern)
            if url:
                break
            await asyncio.sleep(0.2)
        if not url:
            sys.exit('No response, bail!')
        body = await page.evaluate_async(_FETCH_TEXT_JS, url)
    if not body:
        sys.exit('No response, bail!')
    return json.loads(body)


def fetch_json(pattern: str) -> dict:
    """JSON body of the first data.2gis.com response matching `pattern`."""
    return asyncio.run(_fetch(pattern))
