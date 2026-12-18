"""Bug hunt: parser and runner against a hostile fake 2GIS (local HTTP server, no network).
Hostile catalog API answers, hanging pages, dying browser, cancel, mixed URLs; xfail(strict) pins known bugs."""
import asyncio
import csv
import json
import os
import re
import time
import zipfile

import psutil
import pytest
from selenium.common.exceptions import WebDriverException
from test_parsers_offline import (_PING, _SEARCH, FakeSite,  # reuse the fake 2GIS search page (ids 11-13, 21-23, 31-33)
                                  local_parser_patterns, patched_item_url)

import parser_2gis.runner.parsing as parsing
from parser_2gis.chrome import ChromeOptions
from parser_2gis.config import Configuration
from parser_2gis.logger import logger
from parser_2gis.parser.parsers.main import _ITEM_URL
from parser_2gis.runner import run_parsing
from parser_2gis.writer import WriterOptions, get_writer

SEARCH = 'https://2gis.test/msk/search/x'
IDS = [11, 12, 13, 21, 22, 23, 31, 32, 33]
GOOD_IDS = [x for x in IDS if x != 12]  # 12 is the item the hostile server breaks


def _bug(reason):
    return pytest.mark.xfail(strict=True, reason=f'BUG: {reason}')


def _doc(item, code=200):
    return {'meta': {'code': code}, 'result': {'items': [item]}}


def _good(i):
    return 200, json.dumps(_doc({'id': str(i), 'locale': 'ru_RU', 'type': 'branch', 'name': f'n{i}'}))


async def _ok(i):
    return _good(i)


def _hostile(answer):
    """Item answer: 'answer' for id 12, a good document otherwise."""
    async def item(i):
        return answer if i == 12 else _good(i)
    return item


@pytest.fixture
def run(monkeypatch, tmp_path):
    """run_parsing on the fake site; returns (output path, seconds, finished by itself i.e. not cancelled)."""
    def _run(urls, fmt='json', item=_ok, html=lambda _: _SEARCH, cancel_after=60.0, on_page=None, **parser_options):
        site = FakeSite(html=html, item=item)
        mapped = [u.replace('https://2gis.test', site.base) if u.startswith('https://2gis.test') else u for u in urls]
        config = Configuration(chrome=ChromeOptions(headless=True))
        for k, v in parser_options.items():
            setattr(config.parser, k, v)

        async def main():
            cancel = asyncio.Event()
            asyncio.get_running_loop().call_later(cancel_after, cancel.set)
            start = time.monotonic()
            await run_parsing(mapped, str(path), fmt, config, cancel)
            return time.monotonic() - start, not cancel.is_set()

        path = tmp_path / f'out.{fmt}'
        try:
            if on_page:
                original = parsing.open_page

                async def open_page(browser, options, blocked):
                    page = await original(browser, options, blocked)
                    await on_page(page)
                    return page

                monkeypatch.setattr(parsing, 'open_page', open_page)
            with patched_item_url(site.base), local_parser_patterns():
                return (str(path), *asyncio.run(main()))
        finally:
            site.close()
    return _run


def _ids(path):
    return [int(x['id']) for x in json.load(open(path, encoding='utf-8-sig'))]


# --- Writers fed hostile catalog documents (one bad item must not abort the URL) ---

@pytest.mark.parametrize('fmt', ['json', 'csv'])
@pytest.mark.parametrize('doc', [
    [1], 'abc', None, {}, _doc(None), _doc('x'), {'meta': {'code': 200}, 'result': {'items': []}},
    _doc({'id': '1', 'locale': 'ru', 'type': 'firm', 'adm_div': 'x', 'point': 5, 'schedule': {'Mon': 7}}),
    _doc({'id': '1', 'locale': 'ru', 'type': 'firm', 'org': 'x', 'rubrics': [{'id': 1}], 'contact_groups': [5]}),
    {'meta': 'error'}, {'meta': {'error': 'boom'}}, {'meta': {'code': 200}, 'result': 'x'},
], ids=repr)
def test_writer_survives_hostile_doc(tmp_path, fmt, doc):
    with get_writer(str(tmp_path / f'o.{fmt}'), fmt, WriterOptions()) as writer:
        writer.write(doc)


def test_json_writer_name_ex_not_dict(tmp_path):
    with get_writer(str(tmp_path / 'o.json'), 'json', WriterOptions()) as writer:
        writer.write(_doc({'id': '1', 'name_ex': 's'}))


def test_csv_writer_empty_item(tmp_path):
    with get_writer(str(tmp_path / 'o.csv'), 'csv', WriterOptions()) as writer:
        writer.write(_doc({}))


def test_xlsx_no_formula_injection(tmp_path):
    path = str(tmp_path / 'o.xlsx')
    with get_writer(path, 'xlsx', WriterOptions()) as writer:
        writer.write(_doc({'id': '1', 'locale': 'ru', 'type': 'firm', 'name': '=HYPERLINK("http://evil.test","x")'}))
    assert '<f>' not in zipfile.ZipFile(path).read('xl/worksheets/sheet1.xml').decode()


@pytest.mark.parametrize('url', ['https://catalog.api.2gis.evil.com/3.0/items/byid',
                                 'https://evil.com/?u=https://catalog.api.2gis.ru/3.0/items/byid'])
def test_item_url_rejects_foreign_host(url):
    assert not _ITEM_URL.search(url)  # matching uses .search


# --- Parser + runner against a hostile catalog API ---

@pytest.mark.parametrize('answer', [
    (500, '<html>Internal error</html>'), (404, ''), (429, 'Too Many Requests'), (200, ''), (200, 'null'),
    (200, '[1]'), (200, '"str"'), (200, '{"meta": {"code": 500}}'), (200, json.dumps(_doc(None))),
    (200, json.dumps(_doc({'id': '12', 'locale': 'ru', 'type': 'firm', 'name': 'x' * 5_000_000}))),
    (200, '[' * 100_000 + ']' * 100_000),
    (200, json.dumps({'meta': {'error': 'x'}})),
], ids=lambda a: f'{a[0]}-{a[1][:20]}')
def test_bad_item_answer_skipped(run, answer):
    path, _, finished = run([SEARCH], item=_hostile(answer))
    assert finished
    assert set(_ids(path)) >= set(GOOD_IDS)


def test_invalid_json_not_dumped_to_log(run, caplog):
    run([SEARCH], item=_hostile((502, '<html>' + 'x' * 1_000_000)))
    assert max(len(r.getMessage()) for r in caplog.records) < 10_000


@pytest.mark.parametrize('max_records, ids', [(1, [11]), (3, [11, 13, 21]), (4, [11, 13, 21, 22]), (100, GOOD_IDS)])
def test_max_records_counts_only_written(run, max_records, ids):
    path, _, finished = run([SEARCH], item=_hostile((500, 'x')), max_records=max_records)
    assert finished and _ids(path) == ids


def _with_links(*hrefs):
    """Search page that renders extra links on every page."""
    return _SEARCH.replace(".join('');", ".join('') + '" + ''.join(f'<a href="{h}">x</a>' for h in hrefs) + "';")


def test_hostile_links_ignored(run):
    """Bad base64 stat, no stat, javascript: links are never clicked."""
    html = _with_links('/msk/firm/99?stat=***', '/msk/firm/98?stat=abc', '/msk/firm/97', 'javascript:alert(1)')
    path, _, finished = run([SEARCH], html=lambda _: html)
    assert finished and _ids(path) == IDS


def test_link_repeated_on_every_page(run):
    path, _, finished = run([SEARCH], html=lambda _: _with_links('/msk/firm/99?stat=eDk5'))
    assert finished and sorted(_ids(path)) == sorted(IDS + [99])


# --- Hangs: the run must end by itself (cancel_after only keeps the suite bounded) ---

def test_page_without_xhr_does_not_stall(run):
    path, _, finished = run([SEARCH], html=lambda _: _SEARCH.replace(_PING, ''), cancel_after=20)
    assert finished and _ids(path) == IDS


def test_xhr_with_url_object(run):
    html = _SEARCH.replace("'__BASE__/api/ping'", "new URL('__BASE__/api/ping')")
    path, _, finished = run([SEARCH], html=lambda _: html, cancel_after=20)
    assert finished and _ids(path) == IDS


def test_unanswered_item_request_times_out(run):
    seen = []

    async def item(i):
        seen.append(i)
        return None if i == 12 and seen.count(12) == 1 else _good(i)  # only the first try of 12 is never answered

    path, _, finished = run([SEARCH], item=item, cancel_after=45)
    assert finished and _ids(path) == IDS


def test_stuck_pagination_stops(run):
    html = _SEARCH.replace('n < 3 ?', 'true ?').replace('(n * 10 + i)', '(10 + i)').replace("btoa('x' + n + i)", "btoa('x1' + i)")
    path, _, finished = run([SEARCH], html=lambda _: html, cancel_after=30)
    assert finished and _ids(path) == [11, 12, 13]


def test_renderer_crash_skips_to_next_url(run):
    crashed = []

    async def on_page(page):
        original = page.evaluate_func

        async def evaluate_func(script, *args):
            if args and isinstance(args[0], str) and '/firm/12' in args[0] and not crashed:
                crashed.append(1)
                raise WebDriverException('renderer process crashed')
            return await original(script, *args)

        page.evaluate_func = evaluate_func

    path, _, finished = run([SEARCH + '/crash', SEARCH], on_page=on_page, cancel_after=40)
    assert finished and crashed and set(_ids(path)) >= set(IDS)


# --- Browser dies, cancel, mixed URLs: the output file must stay valid and the run must return ---

def test_browser_dies_mid_parse(run, caplog):
    """Browser killed while item 12 is fetched: run returns, items before it kept, file valid, no traceback."""
    async def item(i):
        if i == 12:  # only our own children: the browser this test launched
            for p in psutil.Process().children(recursive=True):
                if 'firefox' in p.name().lower():
                    p.kill()
            return None
        return _good(i)

    path, _, finished = run([SEARCH, SEARCH], item=item, cancel_after=30)
    assert finished and _ids(path) == [11]
    assert not [r for r in caplog.records if r.exc_info and r.name == logger.name]  # asyncio GC noise of other tests aside


@pytest.mark.parametrize('fmt', ['json', 'csv', 'xlsx'])
@pytest.mark.parametrize('cancel_after', [0.0, 0.5, 1.2])
def test_cancel_at_random_moment(run, tmp_path, fmt, cancel_after):
    async def slow(i):
        await asyncio.sleep(0.05)
        return _good(i)

    path, seconds, _ = run([SEARCH] * 3, fmt, item=slow, cancel_after=cancel_after)
    assert seconds < cancel_after + 5
    assert os.listdir(tmp_path) in ([], [os.path.basename(path)])  # no leftover temp files
    if os.path.exists(path):
        if fmt == 'json':
            json.load(open(path, encoding='utf-8-sig'))
        elif fmt == 'csv':
            list(csv.reader(open(path, encoding='utf-8-sig')))
        else:
            assert zipfile.ZipFile(path).testzip() is None


def test_bad_urls_do_not_kill_good_ones(run):
    """Unreachable host, redirect to it, firm page without state, non-URL: each logged, the good URL still parsed."""
    urls = ['http://127.0.0.1:9/', 'https://2gis.test/msk/search/redir', 'https://2gis.test/msk/firm/1', 'not a url', SEARCH]
    path, _, finished = run(urls)
    assert finished and _ids(path) == IDS
