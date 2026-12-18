"""Offline parser checks against a fake 2GIS site served by a local HTTP server (no network).
Covers link discovery, clicks, item capture, pagination, page walking, max_records, 404, firm, in-building, run_parsing."""
import asyncio
import contextlib
import http.server
import inspect
import json
import os
import re
import threading
import time
from tempfile import TemporaryDirectory

import pytest

import parser_2gis.parser.parsers.main as main_parser
from parser_2gis.chrome import ChromeOptions, launch_browser, open_page
from parser_2gis.config import Configuration
from parser_2gis.parser import ParserOptions, get_parser
from parser_2gis.parser.parsers import FirmParser, InBuildingParser
from parser_2gis.parser.utils import blocked_requests
from parser_2gis.runner import run_parsing

_PING = "const x = new XMLHttpRequest(); x.open('GET', '__BASE__/api/ping'); x.send();"
_ITEM = "const y = new XMLHttpRequest(); y.open('GET', '__BASE__/3.0/items/byid?id=' + id); y.send();"
_SEARCH = f'''<div id=list></div><div id=pages></div><script>
const render = n => {{
    list.innerHTML = [1, 2, 3].map(i => '<a href="/msk/firm/' + (n * 10 + i) + '?stat=' + btoa('x' + n + i) + '">f</a>').join('');
    pages.innerHTML = n < 3 ? '<a href="/msk/search/x/page/' + (n + 1) + '">next</a>' : '';
    {_PING}
}};
document.addEventListener('click', e => {{
    e.preventDefault();
    const href = e.target.getAttribute('href'), page = href.match(/page\\/(\\d+)/);
    if (page) return render(+page[1]);
    const id = href.match(/firm\\/(\\d+)/)[1];
    {_ITEM}
}});
render(1);
</script>'''
_INSIDE = f'''<div id=list></div><script>
const add = i => list.insertAdjacentHTML('beforeend', '<a href="/msk/firm/' + i + '">f</a>');
[1, 2, 3].forEach(add);
document.addEventListener('click', e => {{
    e.preventDefault();
    const id = +e.target.getAttribute('href').split('/').pop(), n = list.children.length;
    if (id === n && n < 5) [n + 1, n + 2].forEach(add);  // lazy load on reaching the end
    {_ITEM}
}});
{_PING}
</script>'''
_FIRM = f'''<script>
window.initialState = {{data: {{entity: {{profile: {{"7": {{data: {{id: 7}}, meta: {{code: 200}}}}}}}}}}}};
{_PING}
</script>'''


def default_html(url: str) -> str:
    return _FIRM if '/firm/' in url else _INSIDE if '/inside/' in url else _SEARCH


def _default_item(item_id: int):
    return 200, json.dumps({'result': {'items': [{'id': item_id}]}})


def _resolve(value):
    if inspect.isawaitable(value):
        return asyncio.run(value)
    return value


class FakeSite:
    """Local HTTP server imitating 2GIS pages and catalog API; callbacks may be sync or async."""
    def __init__(self, html=default_html, item=None):
        self._html = html
        self._item = item or _default_item
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def do_GET(self):
                path = self.path
                url = outer.base + path
                if m := re.search(r'byid\?id=(\d+)', path):
                    answer = _resolve(outer._item(int(m[1])))
                    if answer is None:
                        time.sleep(60)  # never answer within the test timeout
                        return
                    status, body = answer
                    data = body.encode()
                    self.send_response(status)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if path.endswith('/redir'):
                    self.send_response(302)
                    self.send_header('Location', 'http://127.0.0.1:65500/')
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                body = outer._html(url).replace('__BASE__', outer.base).encode()
                self.send_response(404 if 'none' in url else 200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.httpd.daemon_threads = True
        self.base = f'http://127.0.0.1:{self.httpd.server_address[1]}'
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


@contextlib.contextmanager
def patched_item_url(base: str):
    original = main_parser._ITEM_URL
    main_parser._ITEM_URL = re.compile(rf'^{re.escape(base)}/[^?#]*/items/byid')
    try:
        yield
    finally:
        main_parser._ITEM_URL = original


@contextlib.contextmanager
def local_parser_patterns():
    """Let firm/in-building parsers accept the local fake site host."""
    classes = (FirmParser, InBuildingParser)
    original = {cls: cls.__dict__['url_pattern'] for cls in classes}
    try:
        FirmParser.url_pattern = staticmethod(lambda: r'https?://[^/]+(/[^/]+)?/firm/.*')
        InBuildingParser.url_pattern = staticmethod(lambda: r'https?://[^/]+/[^/]+/inside/.*')
        yield
    finally:
        for cls, descriptor in original.items():
            setattr(cls, 'url_pattern', descriptor)


async def _parse(url: str, binary_path=None, **parser_options) -> list[int]:
    docs = []
    options = ChromeOptions(headless=True, binary_path=binary_path)
    async with await launch_browser(options) as browser:
        page = await open_page(browser, options, blocked_requests())
        writer = type('Writer', (), {'write': lambda _, doc: docs.append(doc)})()
        await get_parser(url, page, ParserOptions(**parser_options)).parse(writer)
    return [x['result']['items'][0]['id'] for x in docs]


@pytest.mark.parametrize('path, options, ids', [
    ('/msk/search/x', {'max_records': 5}, [11, 12, 13, 21, 22]),
    ('/msk/search/x/page/3', {}, [31, 32, 33]),
    ('/msk/search/none', {}, []),
    ('/msk/inside/1', {'delay_between_clicks': 10}, [1, 2, 3, 4, 5]),
    ('/msk/firm/7', {}, [7]),
])
def test_parsers(path, options, ids):
    with FakeSite() as site, patched_item_url(site.base), local_parser_patterns():
        assert asyncio.run(_parse(site.base + path, **options)) == ids


def test_parsers_with_camoufox():
    """Camoufox mode (Playwright launcher) when package and cached camoufox binary are installed."""
    bins = sorted((__import__('pathlib').Path.home() / '.cache/camoufox/browsers/official').glob('*/*camou*-bin'))
    if not bins:
        pytest.skip('cached Camoufox binary not found')
    if not any(__import__('importlib').util.find_spec(name) for name in ('camoufox', 'camoucat')):
        pytest.skip('camoufox/camoucat package not installed')
    with FakeSite() as site, patched_item_url(site.base), local_parser_patterns():
        assert asyncio.run(_parse(site.base + '/msk/search/x', binary_path=bins[-1], max_records=5)) == [11, 12, 13, 21, 22]


@pytest.mark.parametrize('cancelled', [True, False])
def test_run_parsing_never_raises(cancelled):
    """Cancel returns cleanly; an unreachable URL is logged, the output file is still written."""
    with TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, 'out.json')
        cancel = asyncio.Event()
        if cancelled:
            cancel.set()
        config = Configuration(chrome=ChromeOptions(headless=True))
        asyncio.run(run_parsing(['http://127.0.0.1:9/'], path, 'json', config, cancel))
        assert cancelled or json.load(open(path, encoding='utf-8-sig')) == []


def test_hrefs_survives_none_and_reload():
    """Selenium may return None while the document swaps; _hrefs must yield [] for poll() to retry."""
    from selenium.common.exceptions import WebDriverException

    from parser_2gis.parser.parsers.main import MainParser

    class Page:
        def __init__(self, result):
            self.result = result

        async def eval_on_selector_all(self, selector, script):
            if isinstance(self.result, Exception):
                raise self.result
            return self.result

    parser = lambda page: MainParser('https://2gis.test/x', page, ParserOptions())  # noqa: E731
    assert asyncio.run(parser(Page(None))._hrefs()) == []
    assert asyncio.run(parser(Page(WebDriverException('reload')))._hrefs()) == []
    assert asyncio.run(parser(Page(['a', 'b']))._hrefs()) == ['a', 'b']


def test_run_parsing_stops_on_closed_browser(monkeypatch, caplog):
    """Closed browser window: one log line without traceback, remaining URLs skipped, output still written."""
    parsed = []

    class ClosingParser:
        def __init__(self, url, page, options):
            self.url, self.page = url, page

        async def parse(self, writer):
            parsed.append(self.url)
            await asyncio.to_thread(self.page._driver.quit)  # what the user closing the window does
            await self.page.wait_for_function('false')

    monkeypatch.setattr('parser_2gis.runner.parsing.get_parser', ClosingParser)
    with TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, 'out.json')
        config = Configuration(chrome=ChromeOptions(headless=True))
        asyncio.run(run_parsing(['https://a.test/1', 'https://a.test/2'], path, 'json', config, asyncio.Event()))
        assert parsed == ['https://a.test/1'] and json.load(open(path, encoding='utf-8-sig')) == []
    closed = [r for r in caplog.records if r.getMessage() == 'Вкладка браузера была закрыта.']
    assert closed and not closed[0].exc_info
