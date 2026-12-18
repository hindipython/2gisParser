#!/usr/bin/env python3
"""Download rubrics from https://data.2gis.com into data/rubrics.json.
Drops counters the GUI does not use."""
import json

from _fetch import fetch_json

import parser_2gis.paths

rubrics = fetch_json(r'https://hermes\.2gis\.ru/api/data/availableParameters')['rubrics']
for v in rubrics.values():
    del v['totalCount']
    del v['groupId']

assert any(x['label'] == 'Без рубрики' for x in rubrics.values()), 'special None rubric missing'

with open(parser_2gis.paths.data_path() / 'rubrics.json', 'w', encoding='utf-8') as f:
    json.dump(rubrics, f, ensure_ascii=False, indent=4)
