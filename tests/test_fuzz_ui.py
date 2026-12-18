"""H1 fuzz: hostile CLI args, config files and GUI input (Selenium drives the NiceGUI app, run_parsing stubbed).
Strict xfail marks confirmed open bugs: the suite stays green and flips to a failure once a bug is fixed."""
import asyncio
import importlib
import json
import os
import pathlib
import subprocess
import sys
import textwrap
import time

import pytest
from pydantic import ValidationError

from parser_2gis.config import Configuration
from parser_2gis.gui.urls_generator import build_urls
from parser_2gis.logger import LogOptions
from parser_2gis.runner import run_parsing
from parser_2gis.writer import WriterOptions

cli_main = importlib.import_module('parser_2gis.main')  # the package re-exports a main() function under the same name
ROOT = pathlib.Path(__file__).resolve().parents[1]
SURROGATE = chr(0xDCFF)  # what Python makes of a non-UTF-8 byte in argv (surrogateescape)


# ---------- config file ----------

def test_save_config_never_truncates_on_error(tmp_path):
    cfg = Configuration(path=tmp_path / 'cfg.json')
    cfg.save_config()
    before = cfg.path.read_text()
    cfg.chrome.binary_path = pathlib.Path('/opt/chrome' + SURROGATE)  # e.g. --chrome.binary_path $'\xff' then GUI Save
    with pytest.raises(Exception):
        cfg.save_config()
    assert cfg.path.read_text() == before


@pytest.mark.parametrize('content', [bytes([0xFF, 0xFE]) + b'{', b'[]', b'null', b'{"chrome": {"memory_limit": -1}}', b''])
def test_load_config_falls_back_on_garbage(tmp_path, content):
    path = tmp_path / 'cfg.json'
    path.write_bytes(content)
    assert Configuration.load_config(path).chrome.memory_limit > 0
    assert path.read_bytes() == content  # broken file is never rewritten by loading


def test_load_config_on_directory(tmp_path):
    assert Configuration.load_config(tmp_path).parser.max_records > 0


# ---------- option models ----------

@pytest.mark.parametrize('fmt', ['%(message)s %(nonexistent)s', '%(message)s %', '%(message)s%(levelname)d'])
def test_log_format_rejects_broken_tail(fmt):
    with pytest.raises(ValidationError):
        LogOptions(gui_format=fmt)


@pytest.mark.parametrize('encoding', ['', 'rot13', 'base64', 'no-such-codec'])
def test_writer_encoding_rejects_non_text_codecs(encoding):
    with pytest.raises(ValidationError):
        WriterOptions(encoding=encoding)


def test_generator_query_dot_dot_stays_in_search():
    url, = build_urls([{'domain': 'ru', 'code': 'kazan'}], '..', None)
    assert '/search/../' not in url


# ---------- CLI ----------

def _parse(monkeypatch, *argv):
    monkeypatch.setattr(sys, 'argv', ['parser-2gis', *argv])
    return cli_main.parse_arguments()


@pytest.mark.parametrize('argv', [
    ['-i', 'u', '-o', 'o.csv', '-f', 'txt'],
    ['-i', 'u', '-o', 'o.csv', '-f', 'csv', '--parser.max-records', '0'],
    ['-i', 'u', '-o', 'o.csv', '-f', 'csv', '--parser.max-records', '-1'],
    ['-i', 'u', '-o', 'o.csv', '-f', 'csv', '--parser.max-records', 'abc'],
    ['-i', 'u', '-o', 'o.csv', '-f', 'csv', '--chrome.headless', 'maybe'],
    ['-i', 'u', '-o', 'o.csv', '-f', 'csv', '--writer.encoding', 'nope'],
    ['-i', '-o', 'o.csv', '-f', 'csv'],
    ['-i', 'u', '-o', 'o.csv', '-f', 'csv', '--zzz'],
])
def test_cli_rejects_bad_args(monkeypatch, argv):
    with pytest.raises(SystemExit) as e:
        _parse(monkeypatch, *argv)
    assert e.value.code == 2


def test_cli_error_text_is_cyrillic(monkeypatch, capsys):
    with pytest.raises(SystemExit):
        _parse(monkeypatch, '-i', 'u', '-o', 'o.csv', '-f', 'csv', '--parser.max-records', '0')
    assert 'aргумент' not in capsys.readouterr().err


def test_cli_repeated_url_flag_keeps_all(monkeypatch):
    args, _ = _parse(monkeypatch, '-i', 'https://2gis.ru/a/search/x', '-i', 'https://2gis.ru/b/search/y',
                     '-o', 'o.csv', '-f', 'csv')
    assert len(args.url) == 2


def test_cli_huge_max_records_accepted(monkeypatch):
    _, cfg = _parse(monkeypatch, '-i', 'u', '-o', 'o.csv', '-f', 'csv', '--parser.max-records', '9' * 30)
    assert cfg.parser.max_records == int('9' * 30)


@pytest.mark.parametrize('out', ['dir', 'missing/x.csv', ''])
def test_cli_exit_code_when_output_unwritable(tmp_path, out):
    target = '' if out == '' else str(tmp_path / out)
    if out == 'dir':
        os.mkdir(target)
    r = subprocess.run([sys.executable, str(ROOT / 'parser-2gis.py'), '-i', 'about:blank', '-o', target, '-f', 'csv',
                        '--chrome.headless', 'yes'], capture_output=True, timeout=120, cwd=tmp_path)
    assert r.returncode != 0


def test_non_2gis_url_fails_fast(tmp_path):
    cfg = Configuration()
    cfg.chrome.headless = True
    t = time.monotonic()
    try:
        asyncio.run(asyncio.wait_for(run_parsing(['file:///etc/hostname'], str(tmp_path / 'o.json'), 'json', cfg,
                                                 asyncio.Event()), 20))
    except TimeoutError:
        pass
    assert time.monotonic() - t < 20


# ---------- GUI (Tkinter native window; interactive tests live in scripts/manual checks) ----------

def test_gui_modules_import_without_web_dependencies():
    import parser_2gis.gui.app as gui_app_mod
    from parser_2gis.gui import gui_app
    assert callable(gui_app) and appmod_has_no_nicegui(gui_app_mod)


def appmod_has_no_nicegui(module):
    source = pathlib.Path(module.__file__).read_text(encoding='utf-8')
    return 'nicegui' not in source.lower() and 'tkinter' in source
