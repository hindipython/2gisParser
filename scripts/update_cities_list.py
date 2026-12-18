#!/usr/bin/env python3
"""Download cities list from https://data.2gis.com into data/cities.json.
Countries: ae, az, bh, by, cl, cy, cz, eg, it, kg, kw, kz, om, qa, ru, sa, uz."""
import json

from _fetch import fetch_json

import parser_2gis.paths

# '/region/list' has more entries than hermes availableParameters (flat list vs tree)
doc = fetch_json(r'https://catalog\.api\.2gis.[^/]+/.*/region/list')
cities = sorted(({
    'name': item['name'].strip('_'),  # name could contain trailing underscore
    'code': item['code'],
    'domain': item['domain'],
    'country_code': item['country_code'],
} for item in doc['result']['items']), key=lambda x: x['domain'])

with open(parser_2gis.paths.data_path() / 'cities.json', 'w', encoding='utf-8') as f:
    json.dump(cities, f, ensure_ascii=False, indent=4)
