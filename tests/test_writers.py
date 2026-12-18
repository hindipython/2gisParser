"""Offline tests for the writer layer: CSV/XLSX/JSON output from fake API documents.
Checks column order, empty-column and duplicate removal without network or browser."""
import csv
import json

import pytest

from parser_2gis.writer import WriterOptions, get_writer
from parser_2gis.writer.exceptions import WriterUnknownFileFormat


def make_doc(item_id='1_a', name='Солнышко', phones=('+7 (383) 111-22-33', '+7 383 444-55-66')):
    """Catalog Item API document as the parser hands it to `writer.write`."""
    item = {
        'id': item_id, 'locale': 'ru_RU', 'type': 'branch', 'address_name': 'Димитрова проспект, 7',
        'name_ex': {'primary': name, 'extension': 'кафе'},
        'adm_div': [{'type': 'city', 'name': 'Новосибирск'}, {'type': 'country', 'name': 'Россия'}],
        'contact_groups': [
            {'contacts': [{'type': 'phone', 'value': '+73831112233', 'text': phones[0], 'comment': 'бар'},
                          {'type': 'email', 'value': 'a@b.ru'},
                          {'type': 'whatsapp', 'value': '1', 'url': 'https://wa.me/7383?text=hi'}]},
            # Second group, phone without `text`: must land in phone_2 via `value`
            {'contacts': [{'type': 'phone', 'value': phones[1]}]},
        ],
        'rubrics': [{'id': '1', 'kind': 'primary', 'name': 'Кафе', 'short_id': 1}],
        'schedule': {'Mon': {'working_hours': [{'from': '09:00', 'to': '18:00'}]}},
        'point': {'lat': 55.0, 'lon': 82.9}, 'timezone_offset': 420,
    }
    return {'meta': {'code': 200}, 'result': {'items': [item]}}


def write_docs(path, fmt, docs, **csv_opts):
    options = WriterOptions(encoding='utf-8', verbose=False)
    for k, v in csv_opts.items():
        setattr(options.csv, k, v)
    with get_writer(str(path), fmt, options) as writer:
        for doc in docs:
            writer.write(doc)


def read_csv(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.reader(f))


def test_csv_raw_header_and_row(tmp_path):
    path = tmp_path / 'out.csv'
    write_docs(path, 'csv', [make_doc(), make_doc()], remove_empty_columns=False, remove_duplicates=False)
    header, *rows = read_csv(path)
    assert len(header) == 56 and len(set(header)) == 56
    assert header[:6] == ['Наименование', 'Телефон 1', 'Телефон 2', 'Телефон 3', 'Адрес', 'Город']
    assert header[-4:] == ['2GIS URL', 'Широта', 'Долгота', 'Тип']
    assert len(rows) == 2
    row = dict(zip(header, rows[0]))
    assert row['Телефон 1'] == '83831112233 (бар)'
    assert row['Телефон 2'] == '83834445566'
    assert row['WhatsApp 1'] == 'https://wa.me/7383'
    assert row['Часы работы'] == 'Пн: 09:00-18:00'
    assert row['Часовой пояс'] == '+07:00'
    assert row['2GIS URL'] == 'https://2gis.com/firm/1'


def test_csv_postprocess(tmp_path):
    path = tmp_path / 'out.csv'
    write_docs(path, 'csv', [make_doc(), make_doc(), make_doc('2_b', 'Луна')])
    header, *rows = read_csv(path)
    assert header[:4] == ['Наименование', 'Телефон 1', 'Телефон 2', 'Адрес']
    assert 'Телефон 3' not in header and 'Веб-сайт 1' not in header
    assert 'E-mail' in header and 'WhatsApp' in header  # single column loses its number
    assert [r[0] for r in rows] == ['Солнышко', 'Луна']  # duplicate row removed


def test_csv_no_rubrics_and_bad_docs(tmp_path):
    path = tmp_path / 'out.csv'
    bad = [{'meta': {'code': 500, 'error': {'message': 'boom'}}}, {'meta': {'code': 200}, 'result': {'items': []}}, None]
    write_docs(path, 'csv', [*bad, make_doc()], add_rubrics=False)
    header, *rows = read_csv(path)
    assert 'Рубрики' not in header and len(rows) == 1


def test_xlsx(tmp_path):
    openpyxl = pytest.importorskip('openpyxl')
    path = tmp_path / 'out.xlsx'
    write_docs(path, 'xlsx', [make_doc(), make_doc()])
    ws = openpyxl.load_workbook(path).active
    values = list(ws.values)
    assert list(values[0][:3]) == ['Наименование', 'Телефон 1', 'Телефон 2']
    assert ws.cell(1, 1).font.bold and len(values) == 2


def test_json(tmp_path):
    path = tmp_path / 'out.json'
    write_docs(path, 'json', [make_doc(), make_doc('2_b')])
    assert [x['id'] for x in json.loads(path.read_text(encoding='utf-8'))] == ['1_a', '2_b']
    write_docs(path, 'json', [])
    assert json.loads(path.read_text(encoding='utf-8')) == []


def test_unknown_format(tmp_path):
    with pytest.raises(WriterUnknownFileFormat):
        get_writer(str(tmp_path / 'x'), 'xml', WriterOptions())
