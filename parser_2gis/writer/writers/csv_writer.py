"""CSV writer: flattens Catalog Item API documents into a fixed-order table.
Post-processes the file on exit: drops empty complex columns and duplicate rows."""
from __future__ import annotations

import csv
import re
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from ...common import report_from_validation_error
from ...logger import logger
from ..models import CatalogItem
from .file_writer import FileWriter

# Cell starting with = + - @ TAB CR is run as a formula by Excel (CSV injection); plain numbers, times stay as is
_FORMULA_RE = re.compile(r'(?![+-][\d.:]+$)[=+\-@\t\r]')


class CSVWriter(FileWriter):
    """Writer to CSV table."""
    _type_names = {
        'parking': 'Парковка',
        'street': 'Улица',
        'road': 'Дорога',
        'crossroad': 'Перекрёсток',
        'station': 'Остановка',
    }

    # Complex mapping means its content could contain several entities bound by user settings.
    # For example: phone -> phone_1, phone_2, ..., phone_n
    _complex_mapping = {
        'phone': 'Телефон', 'email': 'E-mail', 'website': 'Веб-сайт', 'instagram': 'Instagram',
        'twitter': 'Twitter', 'facebook': 'Facebook', 'vkontakte': 'ВКонтакте', 'whatsapp': 'WhatsApp',
        'viber': 'Viber', 'telegram': 'Telegram', 'youtube': 'YouTube', 'skype': 'Skype'
    }

    # XLSX writes typed cells (no formulas), so it needs no quote prefix
    _neutralize_formulas = True

    @property
    def _data_mapping(self) -> dict[str, Any]:
        def expand(*keys: str) -> dict[str, str]:
            """Complex column to numbered ones: phone -> phone_1, ..., phone_n."""
            return {f'{k}_{n}': f'{self._complex_mapping[k]} {n}'
                    for k in keys for n in range(1, self._options.csv.columns_per_entity + 1)}

        # Most used first: name, phones, address, socials; reference data last
        data_mapping = {
            'name': 'Наименование', **expand('phone'), 'address': 'Адрес', 'city': 'Город',
            'rubrics': 'Рубрики', 'schedule': 'Часы работы',
            'general_rating': 'Рейтинг', 'general_review_count': 'Количество отзывов',
            **expand('website', 'email', 'whatsapp', 'telegram', 'viber', 'vkontakte',
                     'instagram', 'youtube', 'facebook', 'twitter', 'skype'),
            'description': 'Описание', 'address_comment': 'Комментарий к адресу',
            'postcode': 'Почтовый индекс', 'living_area': 'Микрорайон', 'district': 'Район',
            'district_area': 'Округ', 'region': 'Регион', 'country': 'Страна', 'timezone': 'Часовой пояс',
            'url': '2GIS URL', 'point_lat': 'Широта', 'point_lon': 'Долгота', 'type': 'Тип',
        }

        if not self._options.csv.add_rubrics:
            data_mapping.pop('rubrics', None)

        return data_mapping

    def _writerow(self, row: dict[str, Any]) -> None:
        """Write a `row` into CSV."""
        if self._options.verbose:
            logger.info('Парсинг [%d] > %s', self._wrote_count + 1, row['name'])

        if self._neutralize_formulas:
            row = {k: f"'{v}" if isinstance(v, str) and _FORMULA_RE.match(v) else v for k, v in row.items()}
        try:
            self._writer.writerow(row)
        except Exception as e:
            logger.error('Ошибка во время записи: %s', e)

    def __enter__(self) -> CSVWriter:
        super().__enter__()
        self._writer = csv.DictWriter(self._file, self._data_mapping.keys())
        self._writer.writerow(self._data_mapping)  # Write header
        self._wrote_count = 0
        return self

    def __exit__(self, *exc_info) -> None:
        super().__exit__(*exc_info)
        if self._options.csv.remove_empty_columns:
            logger.info('Удаление пустых колонок CSV.')
            self._remove_empty_columns()
        if self._options.csv.remove_duplicates:
            logger.info('Удаление повторяющихся записей CSV.')
            self._remove_duplicates()

    def _remove_empty_columns(self) -> None:
        """Post-process: Remove empty complex columns, drop ` 1` suffix of a single remaining one."""
        complex_re = re.compile('|'.join(fr'^{x}_\d+$' for x in self._complex_mapping))
        filled: set[str] = set()
        with self._open_file(self._file_path, 'r') as f_csv:
            csv_reader = csv.DictReader(f_csv, self._data_mapping.keys())  # type: ignore
            next(csv_reader, None)  # Skip header
            for row in csv_reader:
                filled.update(k for k, v in row.items() if v)

        new_data_mapping = {k: v for k, v in self._data_mapping.items() if k in filled or not complex_re.match(k)}
        for column in self._complex_mapping:
            if f'{column}_1' in new_data_mapping and f'{column}_2' not in new_data_mapping:
                new_data_mapping[f'{column}_1'] = re.sub(r'\s+\d+$', '', new_data_mapping[f'{column}_1'])

        with self._rewrite() as tmp_csv_name, self._open_file(tmp_csv_name, 'w') as f_tmp_csv, \
                self._open_file(self._file_path, 'r') as f_csv:
            csv_writer = csv.DictWriter(f_tmp_csv, new_data_mapping.keys(), extrasaction='ignore')  # type: ignore
            csv_reader = csv.DictReader(f_csv, self._data_mapping.keys())  # type: ignore
            csv_writer.writerow(new_data_mapping)  # Write new header
            next(csv_reader, None)  # Skip header
            csv_writer.writerows(csv_reader)

    def _remove_duplicates(self) -> None:
        """Post-process: Remove duplicate rows (parsed as CSV, so multiline cells stay intact)."""
        with self._rewrite() as tmp_csv_name, self._open_file(tmp_csv_name, 'w') as f_tmp_csv, \
                self._open_file(self._file_path, 'r') as f_csv:
            csv.writer(f_tmp_csv).writerows(dict.fromkeys(tuple(row) for row in csv.reader(f_csv)))

    def write(self, catalog_doc: Any) -> None:
        """Write Catalog Item API JSON document down to CSV table.

        Args:
            catalog_doc: Catalog Item API JSON document.
        """
        if not self._check_catalog_doc(catalog_doc):
            return

        row = self._extract_raw(catalog_doc)
        if row:
            self._writerow(row)
            self._wrote_count += 1

    def _extract_raw(self, catalog_doc: Any) -> dict[str, Any]:
        """Extract data from Catalog Item API JSON document.

        Args:
            catalog_doc: Catalog Item API JSON document.

        Returns:
            Dictionary for CSV row.
        """
        data: dict[str, Any] = {k: None for k in self._data_mapping.keys()}

        item = catalog_doc['result']['items'][0]

        try:
            catalog_item = CatalogItem(**item)
        except ValidationError as e:
            errors = [f'[*] Поле: {path}, значение: {d["invalid_value"]}, ошибка: {d["error_message"]}'
                      for path, d in report_from_validation_error(e, item).items()]
            logger.error('Ошибка парсинга:\n%s\nДокумент каталога: %s', '\n'.join(errors), catalog_doc)
            return {}

        # Name, description
        if catalog_item.name_ex:
            data['name'] = catalog_item.name_ex.primary
            data['description'] = catalog_item.name_ex.extension
        elif catalog_item.name:
            data['name'] = catalog_item.name
        elif catalog_item.type in self._type_names:
            data['name'] = self._type_names[catalog_item.type]

        data['type'] = catalog_item.type
        data['address'] = catalog_item.address_name
        data['address_comment'] = catalog_item.address_comment
        data['timezone'] = catalog_item.timezone
        data['url'] = catalog_item.url

        if catalog_item.reviews:
            data['general_rating'] = catalog_item.reviews.general_rating
            data['general_review_count'] = catalog_item.reviews.general_review_count

        if catalog_item.point:
            data['point_lat'] = catalog_item.point.lat  # Latitude (широта)
            data['point_lon'] = catalog_item.point.lon  # Longitude (долгота)

        if catalog_item.address:
            data['postcode'] = catalog_item.address.postcode

        # Administrative location details
        for div in catalog_item.adm_div:
            if div.type in ('country', 'region', 'district_area', 'city', 'district', 'living_area'):
                data[div.type] = div.name

        # Contacts of all groups numbered together, so a second group does not overwrite the first
        contacts = [c for group in catalog_item.contact_groups for c in group.contacts]

        def append_contact(contact_type: str, priority_fields: list[str],
                           formatter: Callable[[str], str] = str) -> None:
            """Fill `{contact_type}_N` columns with the first priority field non-empty after formatting."""
            values = [(v, c.comment) for c in contacts if c.type == contact_type
                      and (v := next(filter(None, (formatter(getattr(c, f) or '') for f in priority_fields)), None))]
            for i, (value, comment) in enumerate(values, 1):
                if (data_name := f'{contact_type}_{i}') in data:
                    data[data_name] = value
                    if self._options.csv.add_comments and comment:
                        data[data_name] += f' ({comment})'

        for t in ['website', 'vkontakte', 'whatsapp', 'viber', 'telegram', 'instagram', 'facebook', 'twitter', 'youtube']:
            append_contact(t, ['url'], (lambda x: x.split('?')[0]) if t == 'whatsapp' else str)
        for t in ['email', 'skype']:
            append_contact(t, ['value'])

        # Phone (`value` sometimes has strange crap inside, so we better parse `text`.
        # If no `text` field in contact - use `value` attribute)
        append_contact('phone', ['text', 'value'],
                       formatter=lambda x: re.sub(r'^\+7', '8', re.sub(r'[^0-9+]', '', x)))

        if catalog_item.schedule:
            data['schedule'] = catalog_item.schedule.to_str(self._options.csv.join_char,
                                                            self._options.csv.add_comments)

        if self._options.csv.add_rubrics:
            data['rubrics'] = self._options.csv.join_char.join(x.name for x in catalog_item.rubrics)

        return data
