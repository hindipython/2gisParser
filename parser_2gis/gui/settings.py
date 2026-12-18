"""Tkinter settings dialog: edits every Configuration section with pydantic validation per field.
Writes the user config only when all fields are valid."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from pydantic import BaseModel, ValidationError

from ..config import Configuration
from . import theme

TITLES = {
    'chrome': 'Браузер', 'parser': 'Парсер', 'writer': 'Результат', 'writer.csv': 'Результат → CSV / XLSX',
    'log': 'Лог',
}
SECTIONS = ('chrome', 'parser', 'writer', 'log')  # top-level Configuration sections, in display order
HIDDEN = {'chrome.silent_browser'}  # no-op fields kept only so old configs load
LABELS = {
    'chrome.binary_path': 'Путь до браузера (пусто — авто)', 'chrome.start_maximized': 'Запускать развёрнутым',
    'chrome.headless': 'Скрытый режим', 'chrome.disable_images': 'Отключить изображения',
    'chrome.memory_limit': 'Лимит RAM, МБ',
    'parser.skip_404_response': 'Пропускать «Точных совпадений нет»', 'parser.delay_between_clicks': 'Задержка кликов, мс',
    'parser.max_records': 'Лимит записей с одной ссылки', 'parser.use_gc': 'Сборщик мусора',
    'parser.gc_pages_interval': 'Сборщик мусора каждые N страниц', 'parser.parallel_browsers': 'Браузеров одновременно',
    'writer.encoding': 'Кодировка файла',
    'writer.verbose': 'Показывать названия в логе', 'writer.csv.add_rubrics': 'Колонка «Рубрики»',
    'writer.csv.add_comments': 'Комментарии к ячейкам Телефон, E-Mail…',
    'writer.csv.columns_per_entity': 'Колонок на сложное значение (Телефон_1…N)',
    'writer.csv.remove_empty_columns': 'Удалять пустые колонки', 'writer.csv.remove_duplicates': 'Удалять дубликаты',
    'writer.csv.join_char': 'Разделитель значений', 'log.level': 'Уровень', 'log.gui_format': 'Формат (окно)',
    'log.cli_format': 'Формат (консоль)', 'log.gui_datefmt': 'Формат даты (окно)', 'log.cli_datefmt': 'Формат даты (консоль)',
}
DESCRIPTIONS = {
    'chrome.binary_path': 'Путь к браузеру или файлу Camoufox. Пустое поле — выбрать браузер автоматически.',
    'chrome.start_maximized': 'Открывать окно браузера развёрнутым на весь экран.',
    'chrome.headless': 'Скрыть окно браузера — парсер будет работать в фоне.',
    'chrome.disable_images': 'Не загружать картинки. Быстрее, но меньше похоже на обычный браузер.',
    'chrome.memory_limit': 'Сколько памяти (в МБ) разрешено браузеру.',
    'parser.skip_404_response': 'Если 2GIS пишет «Ничего не найдено», переходить к следующей ссылке.',
    'parser.delay_between_clicks': 'Пауза между открытием карточек организаций, в миллисекундах. 0 — без паузы.',
    'parser.max_records': 'Сколько организаций собрать с одной ссылки.',
    'parser.use_gc': 'Периодически очищать память браузера при большом количестве страниц.',
    'parser.gc_pages_interval': 'Как часто очищать память — каждые N страниц.',
    'parser.parallel_browsers': 'Сколько браузеров запускать одновременно для разных ссылок. 1 — по очереди; больше — быстрее, но каждый браузер расходует свою память.',
    'writer.encoding': 'Кодировка файла: обычно utf8, для старого Excel — 1251.',
    'writer.verbose': 'Писать в лог названия организаций во время парсинга.',
    'writer.csv.add_rubrics': 'Добавить в таблицу колонку с рубриками организации.',
    'writer.csv.add_comments': 'Добавлять комментарии к ячейкам с телефоном и почтой (для Excel).',
    'writer.csv.columns_per_entity': 'Сколько колонок отводить под несколько телефонов, сайтов и т.п.',
    'writer.csv.remove_empty_columns': 'Удалять из результата колонки, в которых нет данных.',
    'writer.csv.remove_duplicates': 'Удалять повторяющиеся организации.',
    'writer.csv.join_char': 'Символ между значениями в одной ячейке, например ; или ,.',
    'log.level': 'Подробность лога: DEBUG, INFO, WARNING или ERROR.',
    'log.gui_format': 'Шаблон строки лога в окне программы (для опытных пользователей).',
    'log.cli_format': 'Шаблон строки лога в консоли (для опытных пользователей).',
    'log.gui_datefmt': 'Формат даты в логе окна программы (для опытных пользователей).',
    'log.cli_datefmt': 'Формат даты в логе консоли (для опытных пользователей).',
}


class _Field:
    """One validated input bound to a draft model attribute."""
    def __init__(self, parent: ttk.Frame, model: BaseModel, name: str, label: str, description: str) -> None:
        self.model = model
        self.name = name
        self.value = getattr(model, name)
        self.error = tk.StringVar(value='')
        row = ttk.Frame(parent, style='Card.TFrame')
        row.pack(fill='x', pady=5)
        text = ttk.Frame(row, style='Card.TFrame')
        text.pack(side='left', fill='x', expand=True, padx=(0, 12))
        ttk.Label(text, text=label, style='CardBold.TLabel').pack(anchor='w')
        if description:
            ttk.Label(text, text=description, style='CardMuted.TLabel', wraplength=520, justify='left').pack(anchor='w')
        tk.Label(text, textvariable=self.error, background=theme.CARD, foreground=theme.DANGER,
                 font=('TkDefaultFont', 9), wraplength=520, justify='left').pack(anchor='w')
        if isinstance(self.value, bool):
            self.var = tk.BooleanVar(value=self.value)
            ttk.Checkbutton(row, variable=self.var, style='Card.TCheckbutton').pack(side='right', anchor='n')
        else:
            self.var = tk.StringVar(value='' if self.value is None else str(self.value))
            entry = ttk.Entry(row, textvariable=self.var, width=28, style='Card.TEntry')
            entry.pack(side='right', anchor='n')

    def _assign(self, new: Any) -> str | None:
        try:
            setattr(self.model, self.name, new)
        except ValidationError as e:
            return e.errors()[0]['msg']
        except (TypeError, ValueError) as e:
            return str(e)
        return None

    def validate(self) -> bool:
        if isinstance(self.value, bool):
            err = self._assign(bool(self.var.get()))
        elif isinstance(self.value, int):
            raw = self.var.get().strip()
            try:
                new = int(raw)
            except ValueError:
                err = 'Введите целое число'
            else:
                err = self._assign(new)
        else:
            raw = self.var.get()
            new = None if raw == '' and not isinstance(self.value, str) else raw
            err = self._assign(new)
        self.error.set(err or '')
        return err is None


def open_settings(parent: tk.Misc, config: Configuration) -> None:
    """Show settings; on save copy the validated draft sections into `config` and persist it."""
    draft = config.model_copy(deep=True)
    dialog = tk.Toplevel(parent)
    theme.apply_theme(dialog)
    dialog.title('Настройки')
    dialog.transient(parent)
    dialog.geometry('900x760')
    dialog.minsize(720, 540)
    ttk.Label(dialog, text='Настройки', style='Section.TLabel').pack(anchor='w', padx=16, pady=(14, 0))
    ttk.Label(dialog, text='Под каждым параметром написано, за что он отвечает.', style='Muted.TLabel').pack(
        anchor='w', padx=16)
    ttk.Label(dialog, text=str(config.path or 'не сохраняются'), style='Version.TLabel').pack(anchor='w', padx=16, pady=(0, 8))

    buttons = ttk.Frame(dialog)
    buttons.pack(side='bottom', fill='x', padx=16, pady=(6, 14))
    ttk.Button(buttons, text='Отмена', style='Secondary.TButton', command=dialog.destroy).pack(side='right', padx=(8, 0))
    ttk.Button(buttons, text='Сохранить', style='Accent.TButton', command=lambda: save()).pack(side='right')

    holder = ttk.Frame(dialog)
    holder.pack(fill='both', expand=True, padx=16)
    canvas = tk.Canvas(holder, highlightthickness=0, bg=theme.BG)
    scrollbar = ttk.Scrollbar(holder, orient='vertical', command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side='right', fill='y')
    canvas.pack(side='left', fill='both', expand=True)
    content = ttk.Frame(canvas)
    window = canvas.create_window((0, 0), window=content, anchor='nw')
    content.bind('<Configure>', lambda _: canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>', lambda e: canvas.itemconfigure(window, width=e.width))
    sequences = ('<MouseWheel>', '<Button-4>', '<Button-5>')

    def _wheel(event: Any) -> None:
        up = getattr(event, 'num', 0) == 4 or getattr(event, 'delta', 0) > 0
        canvas.yview_scroll(-2 if up else 2, 'units')

    for sequence in sequences:
        dialog.bind_all(sequence, _wheel)

    fields: list[_Field] = []

    def build(model: BaseModel, key: str) -> None:
        card = theme.card_frame(content, fill='x', pady=(0, 10))
        ttk.Label(card, text=TITLES.get(key, key), style='CardSection.TLabel').pack(anchor='w', pady=(0, 2))
        for name, value in model:
            field_key = f'{key}.{name}'
            if isinstance(value, BaseModel):
                build(value, field_key)
            elif field_key not in HIDDEN:
                fields.append(_Field(card, model, name, LABELS.get(field_key, name), DESCRIPTIONS.get(field_key, '')))

    for section in SECTIONS:
        build(getattr(draft, section), section)

    def save() -> None:
        if not all(field.validate() for field in fields):
            messagebox.showerror('Настройки', 'Исправьте поля, отмеченные красным', parent=dialog)
            return
        for name in SECTIONS:
            setattr(config, name, getattr(draft, name))
        try:
            config.save_config()
        except OSError as e:
            messagebox.showerror('Настройки', f'Не удалось сохранить {config.path}: {e}', parent=dialog)
            return
        dialog.destroy()
        messagebox.showinfo('Настройки', 'Настройки сохранены', parent=parent)

    def _destroy(event: Any) -> None:
        if event.widget is dialog:
            for sequence in sequences:
                dialog.unbind_all(sequence)

    dialog.bind('<Destroy>', _destroy)
    dialog.bind('<Escape>', lambda _: dialog.destroy())
    dialog.grab_set()
    dialog.wait_window()
