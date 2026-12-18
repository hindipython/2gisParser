"""Hostile-input tests for writers and config: broken API docs, CSV/XLSX formula injection, unicode, encodings.
Each test pins a bug found by fuzzing (fixed) or an edge case that must keep holding."""
import csv
import json
import os
import re

import pytest
from test_writers import make_doc, read_csv, write_docs

from parser_2gis.config import Configuration
from parser_2gis.writer import WriterOptions, get_writer

INJECTIONS = ['=HYPERLINK("http://evil","x")', '+1+cmd', '-2+3', '@SUM(1)', '\t=1', '\r=1', "=cmd|' /C calc'!A0", '=1+1']
EMOJI, RLO, SURROGATE = chr(0x1F600), chr(0x202E), chr(0xD800)


def doc_with(**fields):
    doc = make_doc()
    doc['result']['items'][0].update(fields)
    return doc


def rows_of(path, encoding='utf-8'):
    with open(path, encoding=encoding, newline='') as f:
        header, *rows = csv.reader(f)
    return [dict(zip(header, r)) for r in rows]


@pytest.mark.parametrize('fmt', ['csv', 'json'])
@pytest.mark.parametrize('bad', [
    {'meta': 'x'}, {'meta': {'code': 200, 'error': 'boom'}}, {'meta': {'error': None}},
    {'meta': {'code': 200}, 'result': [1]}, {'meta': {'code': 200}, 'result': {'items': 'abc'}},
    {'meta': None}, [], 'str', 1,
])
def test_malformed_doc_skipped_not_crash(tmp_path, fmt, bad):
    # Was AttributeError in _check_catalog_doc: aborted the rest of the URL
    path = tmp_path / f'out.{fmt}'
    write_docs(path, fmt, [bad, make_doc()])
    count = len(json.loads(path.read_text(encoding='utf-8'))) if fmt == 'json' else len(read_csv(path)) - 1
    assert count == 1


@pytest.mark.parametrize('fields', [{'id': None}, {'point': {'lat': 'x', 'lon': 1}},
                                    {'schedule': {'Mon': {'working_hours': None}}}])
def test_invalid_item_dropped_others_kept(tmp_path, fields):
    path = tmp_path / 'out.csv'
    write_docs(path, 'csv', [doc_with(**fields), make_doc('2_b', 'Луна')])
    assert [r['Наименование'] for r in rows_of(path)] == ['Луна']


def test_csv_formula_injection_neutralized(tmp_path):
    path = tmp_path / 'out.csv'
    docs = [make_doc(f'{i}_a', s) for i, s in enumerate(INJECTIONS)]
    docs.append(doc_with(point={'lat': -33.45, 'lon': -70.66}, timezone_offset=-180))  # Santiago: numbers stay
    write_docs(path, 'csv', docs, remove_duplicates=False)
    rows = rows_of(path)
    assert [r['Наименование'] for r in rows[:-1]] == ["'" + s for s in INJECTIONS]
    for row in rows:
        assert not any(v and (v[0] in '=@\t\r' or (v[0] in '+-' and not re.fullmatch(r'[+-][\d.:]+', v)))
                       for v in row.values())
    assert (rows[-1]['Широта'], rows[-1]['Долгота'], rows[-1]['Часовой пояс']) == ('-33.45', '-70.66', '-03:00')


def test_xlsx_no_formulas_text_kept(tmp_path):
    openpyxl = pytest.importorskip('openpyxl')
    path = tmp_path / 'out.xlsx'
    write_docs(path, 'xlsx', [make_doc(f'{i}_a', s) for i, s in enumerate(INJECTIONS[:4])])
    cells = list(openpyxl.load_workbook(path).active['A'])[1:]
    assert all(c.data_type == 's' for c in cells)  # was 'f': formula executed on open
    assert [c.value for c in cells] == INJECTIONS[:4]  # XLSX cells typed: no quote prefix


@pytest.mark.filterwarnings('ignore:Ignoring URL')
def test_xlsx_overlong_url_keeps_row(tmp_path):
    openpyxl = pytest.importorskip('openpyxl')
    path = tmp_path / 'out.xlsx'
    long_url = 'https://x.ru/' + 'a' * 3000
    write_docs(path, 'xlsx', [doc_with(contact_groups=[{'contacts': [{'type': 'website', 'value': 'x', 'url': long_url}]}])])
    ws = openpyxl.load_workbook(path).active
    header, row = [c.value for c in ws[1]], [c.value for c in ws[2]]
    # Was: xlsxwriter ignored URL > 2079 chars and write_row stopped, blanking the rest of the row
    assert row[header.index('Веб-сайт')] == long_url and row[header.index('Тип')] == 'branch'


def test_xlsx_cell_truncated_to_excel_limit(tmp_path):
    openpyxl = pytest.importorskip('openpyxl')
    path = tmp_path / 'out.xlsx'
    write_docs(path, 'xlsx', [make_doc(name='A' * 40000)])
    assert len(openpyxl.load_workbook(path).active['A2'].value) == 32767


@pytest.mark.parametrize('name', ['a\x00b', 'l1\nl2\r\n"q",;', 'heb ע' + RLO + ' evil', EMOJI * 3, 'x' * 100_000])
@pytest.mark.parametrize('fmt', ['csv', 'json'])
def test_unicode_roundtrip(tmp_path, fmt, name):
    path = tmp_path / f'out.{fmt}'
    write_docs(path, fmt, [make_doc(name=name)])
    got = (json.loads(path.read_text(encoding='utf-8'))[0]['name_ex']['primary'] if fmt == 'json'
           else rows_of(path)[0]['Наименование'])
    assert got == name


def test_lone_surrogate_replaced_not_crash(tmp_path):
    path = tmp_path / 'out.json'
    write_docs(path, 'json', [make_doc(name=SURROGATE + 'x'), make_doc('2_b')])
    assert len(json.loads(path.read_text(encoding='utf-8'))) == 2


@pytest.mark.parametrize('fmt', ['csv', 'json', 'xlsx'])
def test_cp1251_emoji_does_not_lose_file(tmp_path, fmt):
    path = tmp_path / f'out.{fmt}'
    options = WriterOptions(encoding='cp1251', verbose=False)
    with get_writer(str(path), fmt, options) as writer:
        writer.write(make_doc(name='Кафе ' + EMOJI))
        writer.write(make_doc('2_b', 'Луна'))
    if fmt == 'csv':
        assert [r['Наименование'] for r in rows_of(path, 'cp1251')] == ['Кафе ?', 'Луна']
    elif fmt == 'json':
        assert len(json.loads(path.read_text(encoding='cp1251'))) == 2


@pytest.mark.parametrize('encoding', ['rot13', 'base64', 'hex', 'zlib', 'idna', 'undefined', 'nope'])
def test_non_text_encoding_rejected(encoding):
    # Was accepted by codecs.lookup, then open() crashed the writer at parse start
    with pytest.raises(ValueError):
        WriterOptions(encoding=encoding)


@pytest.mark.parametrize('encoding', ['utf-8-sig', 'cp1251', 'utf-16', 'koi8-r'])
def test_text_encodings_accepted(encoding):
    assert WriterOptions(encoding=encoding).encoding == encoding


def test_postprocess_odd_data(tmp_path):
    path = tmp_path / 'out.csv'
    write_docs(path, 'csv', [])
    assert len(read_csv(path)) == 1  # header only
    write_docs(path, 'csv', [make_doc(name='Наименование'), make_doc(), make_doc()], join_char='\n', columns_per_entity=1)
    assert [r['Наименование'] for r in rows_of(path)] == ['Наименование', 'Солнышко']


@pytest.mark.parametrize('sub', ['missing/out.csv', 'dir'])
def test_bad_output_path_raises_oserror(tmp_path, sub):
    (tmp_path / 'dir').mkdir()
    with pytest.raises(OSError):
        write_docs(tmp_path / sub, 'csv', [make_doc()])


def test_phone_without_digits_skipped(tmp_path):
    path = tmp_path / 'out.csv'
    write_docs(path, 'csv', [doc_with(contact_groups=[{'contacts': [
        {'type': 'phone', 'value': 'x', 'text': 'no digits', 'comment': 'c'}]}])], remove_empty_columns=False)
    assert rows_of(path)[0]['Телефон 1'] == ''


def test_null_list_field_keeps_firm(tmp_path):
    path = tmp_path / 'out.csv'
    write_docs(path, 'csv', [doc_with(rubrics=None)])
    assert len(rows_of(path)) == 1


# --- config ---

def load(tmp_path, content):
    path = tmp_path / 'parser-2gis.config'
    path.write_bytes(content if isinstance(content, bytes) else content.encode('utf-8'))
    return Configuration.load_config(path, auto_create=False), path


@pytest.mark.parametrize('content', ['', 'null', '[]', '{', '{"writer": null}', '{"version": 5}', b'\x00\xff\xfe',
                                     '{"writer": {"csv": {"columns_per_entity": 99}}}', '{"a":' * 5000 + '1' + '}' * 5000,
                                     '{"writer": {"csv": {"join_char": "Кафе"}}}'.encode('cp1251')])
def test_corrupt_config_falls_back_keeps_path(tmp_path, content):
    # Was: non-UTF-8 crashed startup; fallback dropped path so GUI "save" silently did nothing
    config, path = load(tmp_path, content)
    assert config.writer.encoding == 'utf-8-sig' and config.path == path


def test_config_with_bom_loads(tmp_path):
    config, _ = load(tmp_path, b'\xef\xbb\xbf{"writer": {"encoding": "cp1251"}}')  # Notepad-saved
    assert config.writer.encoding == 'cp1251'


def test_config_unknown_keys_ignored_and_path_not_injected(tmp_path):
    config, path = load(tmp_path, '{"zzz": 1, "path": "/etc/passwd", "writer": {"csv": {"evil": 1}, "verbose": false}}')
    assert config.path == path and config.writer.verbose is False


def test_config_unreadable_or_dir_does_not_crash(tmp_path):
    (tmp_path / 'dir.config').mkdir()
    assert Configuration.load_config(tmp_path / 'dir.config').writer.encoding == 'utf-8-sig'
    if os.geteuid() != 0:
        unreadable = tmp_path / 'nr.config'
        unreadable.write_text('{}')
        unreadable.chmod(0)
        assert Configuration.load_config(unreadable).writer.encoding == 'utf-8-sig'


def test_config_save_roundtrip_odd_values(tmp_path):
    config = Configuration(path=tmp_path / 'c.config')
    config.writer.csv.join_char = '\x00\n"'
    config.save_config()
    assert Configuration.load_config(tmp_path / 'c.config').writer.csv.join_char == '\x00\n"'


def test_merge_with_nested_assignment():
    target, source = Configuration(), Configuration()
    source.writer.csv.columns_per_entity = 5  # set by assignment: parent fields_set stays empty
    target.writer.encoding = 'cp1251'
    target.merge_with(source)
    assert target.writer.csv.columns_per_entity == 5 and target.writer.encoding == 'cp1251'


@pytest.mark.parametrize('model, field, value', [
    ('csv', 'columns_per_entity', 0), ('csv', 'columns_per_entity', 6), ('csv', 'join_char', None),
    ('writer', 'encoding', 'rot13'), ('writer', 'verbose', 'maybe'),
])
def test_validate_assignment_rejects(model, field, value):
    config = Configuration()
    target = config.writer.csv if model == 'csv' else config.writer
    with pytest.raises(ValueError):
        setattr(target, field, value)


@pytest.mark.parametrize('fmt', ['csv', 'xlsx'])
def test_postprocess_temp_files_never_clobber_user_files(tmp_path, fmt):
    # Was: fixed names X.removed-columns.csv / X.deduplicated.csv / X.converted.xlsx overwritten, then moved away
    neighbours = {tmp_path / n: b'mine' for n in ('out.removed-columns.csv', 'out.deduplicated.csv', 'out.converted.xlsx')}
    for p, data in neighbours.items():
        p.write_bytes(data)
    write_docs(tmp_path / f'out.{fmt}', fmt, [make_doc()])
    assert all(p.read_bytes() == data for p, data in neighbours.items())
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(['out.' + fmt, *(p.name for p in neighbours)])


def test_xlsx_rows_over_sheet_limit_continue_on_new_sheet(tmp_path, monkeypatch):
    openpyxl = pytest.importorskip('openpyxl')
    from parser_2gis.writer.writers import XLSXWriter
    monkeypatch.setattr(XLSXWriter, '_max_rows', 3)  # header + 2 rows per sheet
    path = tmp_path / 'out.xlsx'
    write_docs(path, 'xlsx', [make_doc(f'{i}_a', f'n{i}') for i in range(5)])
    sheets = openpyxl.load_workbook(path).worksheets
    assert [[c.value for c in ws['A']] for ws in sheets] == [['Наименование', 'n0', 'n1'], ['Наименование', 'n2', 'n3'],
                                                             ['Наименование', 'n4']]
