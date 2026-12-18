"""XLSX writer: builds the CSV table first, then converts it to XLSX on exit.
Header row is bold; all cells are written as text."""
from __future__ import annotations

import csv

from xlsxwriter.workbook import Workbook
from xlsxwriter.worksheet import Worksheet

from ...logger import logger
from .csv_writer import CSVWriter


class XLSXWriter(CSVWriter):
    """Writer (post-process converter) to XLSX table."""
    _neutralize_formulas = False
    _max_rows = 1_048_576  # Excel sheet limit: rows beyond it continue on a new sheet

    def __exit__(self, *exc_info) -> None:
        super().__exit__(*exc_info)

        # strings_to_formulas off: scraped text like '=HYPERLINK(...)' must never run in Excel
        with self._rewrite() as tmp_xlsx_name, Workbook(tmp_xlsx_name, {'strings_to_formulas': False}) as workbook, \
                self._open_file(self._file_path, 'r') as f_csv:
            bold = workbook.add_format({'bold': True})

            def put(worksheet: Worksheet, r: int, row: list[str], cell_format: object = None) -> None:
                for c, value in enumerate(row):
                    # URL over Excel limits (2079 chars, 65530 per sheet) is skipped by `write`: keep it as text
                    if worksheet.write(r, c, value, cell_format) < 0:
                        worksheet.write_string(r, c, value, cell_format)

            def new_sheet() -> Worksheet:
                worksheet = workbook.add_worksheet()
                put(worksheet, 0, header, bold)
                return worksheet

            rows = csv.reader(f_csv)
            header = next(rows, [])
            worksheet = new_sheet()
            for i, row in enumerate(rows):
                if (r := i % (self._max_rows - 1) + 1) == 1 and i:
                    logger.warning('Больше %d строк на листе Excel: продолжение на новом листе.', self._max_rows)
                    worksheet = new_sheet()
                put(worksheet, r, row)
