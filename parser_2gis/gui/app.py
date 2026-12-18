"""Tkinter desktop app: URLs, output file, format, start/stop, settings, URL generator and live log.
Starts a native window (no web server/browser); parsing runs in a background asyncio thread."""
from __future__ import annotations

import asyncio
import contextlib
import queue
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Any

from ..config import Configuration
from ..logger import logger, setup_cli_logger, setup_gui_logger
from ..paths import image_path
from ..runner import run_parsing
from ..version import version
from . import theme
from .settings import open_settings
from .urls_generator import generate_urls

FORMATS = ('csv', 'xlsx', 'json')
GITHUB = 'https://github.com/hindipython/2gisParser'
MAX_LOG_LINES = 5000


class ParserApp:
    def __init__(self, root: tk.Tk, urls: list[str] | None, output_path: str | None,
                 format: str | None, config: Configuration) -> None:
        self.root = root
        self.config = config
        self._running = False
        self._stop_requested = False
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._cancel: asyncio.Event | None = None
        self._queue: queue.Queue[tuple[Any, ...]] = queue.Queue()
        self._fmt = format or 'csv'
        theme.apply_theme(root)
        root.title('Парсер 2GIS')
        root.geometry('980x800')
        root.minsize(780, 580)
        with contextlib.suppress(Exception):
            icon = tk.PhotoImage(file=str(image_path('icon', 'png')))
            self._icon = icon.subsample(max(1, icon.width() // 48))
            root.iconphoto(True, icon)
        setup_cli_logger(config.log)
        self._build_widgets(urls or [], output_path or str(Path.home() / f'parser-2gis.{self._fmt}'), self._fmt)
        self._handler = setup_gui_logger(lambda level, msg: self._queue.put(('log', level, msg)), config.log)
        root.protocol('WM_DELETE_WINDOW', self._on_close)
        self._poll()

    def _build_widgets(self, urls: list[str], output_path: str, fmt: str) -> None:
        outer = ttk.Frame(self.root, padding=16)
        outer.pack(fill='both', expand=True)

        header = ttk.Frame(outer)
        header.pack(fill='x', pady=(0, 12))
        with contextlib.suppress(Exception):
            ttk.Label(header, image=self._icon).pack(side='left', padx=(0, 10))
        title_box = ttk.Frame(header)
        title_box.pack(side='left')
        ttk.Label(title_box, text='Парсер 2GIS', style='Title.TLabel').pack(anchor='w')
        ttk.Label(title_box, text=f'версия {version}', style='Version.TLabel').pack(anchor='w')
        ttk.Button(header, text='GitHub', style='Flat.TButton', command=lambda: webbrowser.open(GITHUB)).pack(side='right')
        ttk.Button(header, text='Настройки', style='Flat.TButton', command=self._open_settings).pack(side='right', padx=(0, 4))

        url_card = theme.card_frame(outer, fill='x', pady=(0, 10))
        url_head = ttk.Frame(url_card, style='Card.TFrame')
        url_head.pack(fill='x')
        ttk.Label(url_head, text='Ссылки 2GIS', style='CardSection.TLabel').pack(side='left')
        self.count_var = tk.StringVar(value=f'· {len([u for u in urls if u.strip()])}')
        ttk.Label(url_head, textvariable=self.count_var, style='CardMuted.TLabel').pack(side='left', padx=(8, 0))
        self.gen_btn = ttk.Button(url_head, text='Сгенерировать ссылки', style='Secondary.TButton',
                                  command=self._add_generated)
        self.gen_btn.pack(side='right')
        ttk.Label(url_card, text='По одной ссылке на строку. Можно вставить много ссылок сразу.',
                  style='CardMuted.TLabel').pack(anchor='w', pady=(2, 4))
        text_frame = tk.Frame(url_card, bg=theme.CARD)
        text_frame.pack(fill='x', pady=(0, 8))
        self.url_text = tk.Text(text_frame, height=6, wrap='none', font=('TkFixedFont', 10), undo=True,
                                bg=theme.CARD, fg=theme.TEXT, relief='flat', highlightthickness=1,
                                highlightbackground=theme.BORDER, highlightcolor=theme.ACCENT,
                                insertbackground=theme.TEXT, padx=8, pady=6)
        url_scroll = ttk.Scrollbar(text_frame, orient='vertical', command=self.url_text.yview)
        self.url_text.configure(yscrollcommand=url_scroll.set)
        url_scroll.pack(side='right', fill='y')
        self.url_text.pack(side='left', fill='x', expand=True)
        self.url_text.insert('1.0', '\n'.join(urls))
        self.url_text.edit_modified(False)
        self.url_text.bind('<<Modified>>', self._on_urls_modified)

        row = ttk.Frame(url_card, style='Card.TFrame')
        row.pack(fill='x')
        ttk.Label(row, text='Формат', style='Card.TLabel').pack(side='left')
        self.fmt_var = tk.StringVar(value=fmt)
        self.fmt_box = ttk.Combobox(row, textvariable=self.fmt_var, values=list(FORMATS), state='readonly', width=8)
        self.fmt_box.pack(side='left', padx=(8, 16))
        self.fmt_box.bind('<<ComboboxSelected>>', self._on_format)
        ttk.Label(row, text='Файл результата', style='Card.TLabel').pack(side='left')
        self.path_var = tk.StringVar(value=output_path)
        self.path_entry = ttk.Entry(row, textvariable=self.path_var, style='Card.TEntry')
        self.path_entry.pack(side='left', fill='x', expand=True, padx=(8, 8))
        self.browse_btn = ttk.Button(row, text='Обзор…', style='Secondary.TButton', command=self._browse)
        self.browse_btn.pack(side='left')

        controls = ttk.Frame(outer)
        controls.pack(fill='x', pady=(0, 10))
        self.start_btn = ttk.Button(controls, text='▶  Запуск', style='Accent.TButton', command=self.start_parsing)
        self.start_btn.pack(side='left')
        self.stop_btn = ttk.Button(controls, text='■  Стоп', style='Danger.TButton', command=self.stop_parsing,
                                   state='disabled')
        self.stop_btn.pack(side='left', padx=(8, 10))
        self.progress = ttk.Progressbar(controls, mode='indeterminate', length=150)
        self.clear_btn = ttk.Button(controls, text='Очистить лог', style='Secondary.TButton', command=self.clear_log)
        self.clear_btn.pack(side='right')

        log_holder = tk.Frame(outer, bg=theme.LOG_BG, highlightbackground=theme.BORDER, highlightthickness=1)
        log_holder.pack(fill='both', expand=True)
        self.log_text = tk.Text(log_holder, state='disabled', wrap='word', font=('TkFixedFont', 9),
                                background=theme.LOG_BG, foreground=theme.LOG_FG, insertbackground=theme.LOG_FG,
                                borderwidth=0, padx=12, pady=10)
        log_scroll = ttk.Scrollbar(log_holder, orient='vertical', command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        log_scroll.pack(side='right', fill='y')
        self.log_text.pack(side='left', fill='both', expand=True)
        self.log_text.tag_configure('warning', foreground='#fbbf24')
        self.log_text.tag_configure('error', foreground='#f87171')
        self.log_text.tag_configure('critical', foreground='#f87171', font=('TkFixedFont', 9, 'bold'))

        self.status_var = tk.StringVar(value='')
        self.status_label = ttk.Label(outer, textvariable=self.status_var, style='Muted.TLabel')
        self.status_label.pack(fill='x', pady=(8, 0))

    def _open_settings(self) -> None:
        open_settings(self.root, self.config)

    def _set_status(self, text: str, error: bool = False) -> None:
        self.status_var.set(text)
        self.status_label.configure(foreground=theme.DANGER if error else theme.ACCENT)

    def _urls(self) -> list[str]:
        return [u.strip() for u in self.url_text.get('1.0', 'end-1c').splitlines() if u.strip()]

    def _on_urls_modified(self, _: Any = None) -> None:
        if self.url_text.edit_modified():
            self.count_var.set(f'· {len(self._urls())}')
            self.url_text.edit_modified(False)

    def _on_format(self, _: Any = None) -> None:
        with contextlib.suppress(ValueError):  # no file name to re-suffix: '/', '.', ''
            self.path_var.set(str(Path(self.path_var.get()).with_suffix(f'.{self.fmt_var.get()}')))

    def _browse(self) -> None:
        fmt = self.fmt_var.get()
        chosen = filedialog.asksaveasfilename(parent=self.root, initialfile=Path(self.path_var.get()).name,
                                              defaultextension=f'.{fmt}', filetypes=[(fmt.upper(), f'*.{fmt}'), ('Все файлы', '*.*')])
        if chosen:
            self.path_var.set(chosen)

    def _set_urls(self, urls: list[str]) -> None:
        self.url_text.delete('1.0', 'end')
        self.url_text.insert('1.0', '\n'.join(urls))
        self.url_text.edit_modified(False)
        self.count_var.set(f'· {len(urls)}')

    def _add_generated(self) -> None:
        new_urls = generate_urls(self.root)
        if new_urls:
            self._set_urls([*self._urls(), *new_urls])

    def _validate_and_get(self) -> tuple[tuple[list[str], str, str] | None, str | None]:
        urls = self._urls()
        if not urls:
            return None, 'Отсутствует URL!'
        bad = [u for u in urls if not u.lower().startswith(('http://', 'https://'))]
        if bad:
            return None, f'Ссылки должны начинаться с http(s)://: {bad[0][:100]}'
        raw_path = self.path_var.get().strip()
        if not raw_path:
            return None, 'Отсутствует путь результирующего файла!'
        try:
            out = Path(raw_path).expanduser()
        except RuntimeError as e:  # '~nosuchuser/...'
            return None, f'Неверный путь результирующего файла: {e}'
        fmt = self.fmt_var.get()
        if out.suffix.lower() != f'.{fmt}':
            return None, f'Расширение результирующего файла должно быть *.{fmt}!'
        if not out.parent.is_dir():
            return None, f'Папка {out.parent} не существует!'
        return (urls, str(out), fmt), None

    def start_parsing(self) -> None:
        if self._running:
            self._set_status('Парсинг уже запущен.', error=True)
            return
        args, error = self._validate_and_get()
        if error or args is None:
            self._set_status(error or 'Ошибка ввода.', error=True)
            return
        urls, out, fmt = args
        self._running = True
        self._stop_requested = False
        self._loop = None
        self._cancel = None
        self._set_running(True)
        self._set_status('Парсинг запущен...')

        def work() -> None:
            async def runner() -> None:
                loop = asyncio.get_running_loop()
                cancel = asyncio.Event()
                self._loop, self._cancel = loop, cancel
                if self._stop_requested:
                    cancel.set()
                try:
                    await run_parsing(urls, out, fmt, self.config, cancel)
                finally:
                    self._loop, self._cancel = None, None

            try:
                asyncio.run(runner())
            except Exception:
                logger.error('Ошибка во время работы парсера.', exc_info=True)
            finally:
                self._queue.put(('done',))

        self._thread = threading.Thread(target=work, daemon=True)
        self._thread.start()

    def stop_parsing(self) -> None:
        if not self._running:
            return
        logger.warning('Парсинг остановлен пользователем.')
        self._stop_requested = True
        loop, cancel = self._loop, self._cancel
        if loop is not None and cancel is not None:
            with contextlib.suppress(RuntimeError):
                loop.call_soon_threadsafe(cancel.set)
        self.stop_btn.configure(state='disabled')
        self._set_status('Остановка...')

    def _set_running(self, running: bool) -> None:
        self.start_btn.configure(state='disabled' if running else 'normal')
        self.stop_btn.configure(state='disabled' if not running else 'normal')
        self.url_text.configure(state='disabled' if running else 'normal')
        self.fmt_box.configure(state='disabled' if running else 'readonly')
        self.path_entry.configure(state='disabled' if running else 'normal')
        self.browse_btn.configure(state='disabled' if running else 'normal')
        self.gen_btn.configure(state='disabled' if running else 'normal')
        if running:
            self.progress.pack(side='left', padx=(2, 0), before=self.clear_btn)
            self.progress.start(15)
        else:
            self.progress.stop()
            self.progress.pack_forget()

    def _append_log(self, level: str, message: str) -> None:
        tag = {'ERROR': 'error', 'CRITICAL': 'critical', 'WARNING': 'warning'}.get(level, '')
        self.log_text.configure(state='normal')
        if tag:
            self.log_text.insert('end', message + '\n', tag)
        else:
            self.log_text.insert('end', message + '\n')
        lines = int(self.log_text.index('end-1c').split('.')[0])
        if lines > MAX_LOG_LINES:
            self.log_text.delete('1.0', f'{lines - MAX_LOG_LINES + 1}.0')
        self.log_text.see('end')
        self.log_text.configure(state='disabled')

    def clear_log(self) -> None:
        self.log_text.configure(state='normal')
        self.log_text.delete('1.0', 'end')
        self.log_text.configure(state='disabled')

    def _poll(self) -> None:
        try:
            while True:
                kind, *payload = self._queue.get_nowait()
                if kind == 'log':
                    level, msg = payload
                    self._append_log(level, msg)
                elif kind == 'done':
                    self._running = False
                    self._stop_requested = False
                    self._set_running(False)
                    self._set_status('Парсинг завершён.')
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _on_close(self) -> None:
        if self._running:
            self._stop_requested = True
            loop, cancel = self._loop, self._cancel
            if loop is not None and cancel is not None:
                with contextlib.suppress(RuntimeError):
                    loop.call_soon_threadsafe(cancel.set)
            if self._thread is not None:
                self._thread.join(timeout=6)
        with contextlib.suppress(Exception):
            logger.removeHandler(self._handler)
        self.root.destroy()


def gui_app(urls: list[str] | None, output_path: str | None, format: str | None, config: Configuration) -> None:
    """Run Tkinter GUI until the window is closed."""
    root = tk.Tk()
    ParserApp(root, urls, output_path, format, config)
    root.mainloop()
