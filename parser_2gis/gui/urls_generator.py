"""URL generator dialog: builds 2GIS search URLs for a query or rubric across selected cities.
Cities come from data/cities.json, the searchable rubric tree from data/rubrics.json."""
from __future__ import annotations

import json
import tkinter as tk
import urllib.parse
from tkinter import messagebox, ttk
from typing import Any

from ..paths import data_path
from . import theme

COUNTRIES = dict(
    ae='ОАЭ', iq='Ирак', az='Азербайджан', bh='Бахрейн', by='Беларусь', cl='Чили', cy='Кипр', cz='Чехия',
    eg='Египет', it='Италия', kg='Киргизия', kw='Кувейт', kz='Казахстан', om='Оман', qa='Катар', ru='Россия',
    sa='Саудовская Аравия', uz='Узбекистан')
NO_RUBRIC = '-1'


def url_query_encode(query: str) -> str:
    """URL-encode a query keeping Russian letters and spaces readable, as 2GIS does."""
    encoded = ''.join(c if c.lower() in 'абвгдеёжзийклмнопрстуфхцчшщъыьэюя ' else urllib.parse.quote(c, safe='') for c in query)
    return encoded.replace('.', '%2E')  # quote keeps '.': a '..' query must not read as a parent path segment


def rubric_nodes(rubrics: dict[str, Any], is_russian: bool, code: str = '0') -> list[dict]:
    """Nested tree nodes under `code` for Russia or other countries; only leaves are selectable."""
    flag = 'isRussian' if is_russian else 'isNonRussian'
    nodes = []
    for child in rubrics[code]['children']:
        node = rubrics.get(child)
        if node and node.get(flag, True):
            children = rubric_nodes(rubrics, is_russian, child)
            nodes.append({'id': child, 'label': node['label'], 'children': children, 'selectable': not children})
    return nodes


def build_urls(cities: list[dict], query: str, rubric_code: str | None) -> list[str]:
    """2GIS search URL per city, sorted by name, optionally narrowed to a rubric."""
    rubric = f'/rubricId/{rubric_code}' if rubric_code else ''
    return [f'https://2gis.{c["domain"]}/{c["code"]}/search/{url_query_encode(query)}{rubric}/filters/sort=name' for c in cities]


def generate_urls(parent: tk.Misc) -> list[str]:
    """Show generator dialog; return URLs or [] on cancel."""
    try:
        cities = json.loads((data_path() / 'cities.json').read_text(encoding='utf-8'))
        rubrics = json.loads((data_path() / 'rubrics.json').read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        messagebox.showerror('Сгенерировать ссылки', f'Не удалось загрузить справочники: {e}', parent=parent)
        return []

    dialog = tk.Toplevel(parent)
    _, family = theme.apply_theme(dialog)
    dialog.title('Сгенерировать ссылки')
    dialog.transient(parent)
    dialog.geometry('1080x720')
    dialog.minsize(860, 560)
    result: list[str] = []
    rubric: dict[str, str | None] = {'code': None}
    node_map: dict[str, dict] = {}

    outer = ttk.Frame(dialog, padding=14)
    outer.pack(fill='both', expand=True)

    top = theme.card_frame(outer, fill='x', pady=(0, 10))
    top_row = ttk.Frame(top, style='Card.TFrame')
    top_row.pack(fill='x')
    ttk.Label(top_row, text='Запрос', style='CardBold.TLabel').pack(side='left')
    query_var = tk.StringVar(value='')
    query_entry = ttk.Entry(top_row, textvariable=query_var, width=34, style='Card.TEntry')
    query_entry.pack(side='left', padx=(8, 18))
    ttk.Label(top_row, text='Страна', style='CardBold.TLabel').pack(side='left')
    country_names = sorted(COUNTRIES.values())
    country_var = tk.StringVar(value=COUNTRIES['ru'])
    country_box = ttk.Combobox(top_row, textvariable=country_var, values=country_names, state='readonly', width=24)
    country_box.pack(side='left', padx=(8, 0))
    ttk.Label(top, text='Начните вводить запрос — рубрики ниже сразу отфильтруются. Можно выбрать рубрику из дерева или оставить запрос как есть.',
              style='CardMuted.TLabel').pack(anchor='w', pady=(6, 0))

    body = ttk.Frame(outer)
    body.pack(fill='both', expand=True)
    left = theme.card_frame(body, fill='both', side='left', expand=True, padx=(0, 6))
    right = theme.card_frame(body, fill='both', side='left', expand=True, padx=(6, 0))

    left_head = ttk.Frame(left, style='Card.TFrame')
    left_head.pack(fill='x')
    ttk.Label(left_head, text='Рубрика', style='CardSection.TLabel').pack(side='left')
    ttk.Label(left_head, text='выбрано:', style='CardMuted.TLabel').pack(side='left', padx=(8, 0))
    rubric_label_var = tk.StringVar(value='Без рубрики')
    ttk.Label(left_head, textvariable=rubric_label_var, style='CardBold.TLabel').pack(side='left', padx=(4, 0))
    ttk.Button(left_head, text='Сбросить', style='Secondary.TButton', command=lambda: clear_rubric()).pack(side='right')
    filter_var = tk.StringVar(value='')
    row = ttk.Frame(left, style='Card.TFrame')
    row.pack(fill='x', pady=(8, 4))
    ttk.Label(row, text='Поиск рубрики', style='CardMuted.TLabel').pack(side='left')
    ttk.Entry(row, textvariable=filter_var, style='Card.TEntry').pack(side='left', fill='x', expand=True, padx=(8, 0))
    tree_frame = tk.Frame(left, bg=theme.CARD)
    tree_frame.pack(fill='both', expand=True, pady=(4, 0))
    tree = ttk.Treeview(tree_frame, show='tree', selectmode='browse')
    tree_scroll = ttk.Scrollbar(tree_frame, orient='vertical', command=tree.yview)
    tree.configure(yscrollcommand=tree_scroll.set)
    tree_scroll.pack(side='right', fill='y')
    tree.pack(side='left', fill='both', expand=True)

    right_head = ttk.Frame(right, style='Card.TFrame')
    right_head.pack(fill='x')
    ttk.Label(right_head, text='Города', style='CardSection.TLabel').pack(side='left')
    selected_var = tk.StringVar(value='выбрано: 0')
    ttk.Label(right_head, textvariable=selected_var, style='CardMuted.TLabel').pack(side='left', padx=(8, 0))
    ttk.Button(right_head, text='Убрать все', style='Secondary.TButton', command=lambda: clear_cities()).pack(side='right')
    ttk.Button(right_head, text='Выделить все', style='Secondary.TButton', command=lambda: select_all_cities()).pack(side='right', padx=(0, 6))
    city_filter_var = tk.StringVar(value='')
    city_row = ttk.Frame(right, style='Card.TFrame')
    city_row.pack(fill='x', pady=(8, 4))
    ttk.Label(city_row, text='Поиск города', style='CardMuted.TLabel').pack(side='left')
    city_filter_entry = ttk.Entry(city_row, textvariable=city_filter_var, style='Card.TEntry')
    city_filter_entry.pack(side='left', fill='x', expand=True, padx=(8, 0))
    city_frame = tk.Frame(right, bg=theme.CARD)
    city_frame.pack(fill='both', expand=True, pady=(4, 0))
    city_list = tk.Listbox(city_frame, selectmode='extended', exportselection=False, bg=theme.CARD, fg=theme.TEXT,
                           selectbackground='#dcfce7', selectforeground=theme.TEXT, relief='flat',
                           highlightthickness=1, highlightbackground=theme.BORDER, activestyle='none',
                           font=(family, 10), borderwidth=0)
    city_scroll = ttk.Scrollbar(city_frame, orient='vertical', command=city_list.yview)
    city_list.configure(yscrollcommand=city_scroll.set)
    city_scroll.pack(side='right', fill='y')
    city_list.pack(side='left', fill='both', expand=True)
    visible_cities: list[dict] = []

    def update_selected() -> None:
        selected_var.set(f'выбрано: {len(city_list.curselection())}')

    def select_all_cities() -> None:
        city_list.selection_set(0, 'end')
        update_selected()

    def clear_cities() -> None:
        city_list.selection_clear(0, 'end')
        update_selected()

    def clear_rubric() -> None:
        rubric['code'] = None
        rubric_label_var.set('Без рубрики')
        for item in tree.selection():
            tree.selection_remove(item)

    def pick_rubric(_: Any = None) -> None:
        selection = tree.selection()
        if not selection:
            return
        node = node_map.get(selection[0])
        if node is None or not node['selectable']:
            return
        rubric['code'] = selection[0]
        rubric_label_var.set(node['label'])
        query_var.set(node['label'])

    def filtered_nodes(nodes: list[dict], needle: str) -> list[dict]:
        if not needle:
            return nodes
        out = []
        for node in nodes:
            children = filtered_nodes(node['children'], needle)
            if needle in node['label'].casefold() or children:
                out.append({**node, 'children': children})
        return out

    def render_tree(*_: Any) -> None:
        tree.delete(*tree.get_children())
        node_map.clear()
        needle = filter_var.get().strip().casefold() or query_var.get().strip().casefold()
        country = next((k for k, v in COUNTRIES.items() if v == country_var.get()), 'ru')
        nodes = filtered_nodes(rubric_nodes(rubrics, country == 'ru'), needle)

        def add(items: list[dict], parent_id: str) -> None:
            for node in items:
                node_map[node['id']] = node
                iid = tree.insert(parent_id, 'end', iid=node['id'], text=node['label'], open=bool(needle))
                add(node['children'], iid)

        add(nodes, '')

    def render_cities(*_: Any) -> None:
        nonlocal visible_cities
        country = next((k for k, v in COUNTRIES.items() if v == country_var.get()), 'ru')
        needle = city_filter_var.get().strip().casefold()
        visible_cities = [c for c in cities if c['country_code'] == country and needle in c['name'].casefold()]
        city_list.delete(0, 'end')
        for city in visible_cities:
            city_list.insert('end', city['name'])
        update_selected()

    def on_country(_: Any = None) -> None:
        clear_rubric()
        render_tree()
        render_cities()

    def submit() -> None:
        nonlocal result
        if not query_var.get().strip().strip('.'):  # browsers collapse '%2E%2E' like '..'
            messagebox.showwarning('Сгенерировать ссылки', 'Необходимо ввести запрос!', parent=dialog)
            return
        selected = [visible_cities[i] for i in city_list.curselection() if i < len(visible_cities)]
        if not selected:
            messagebox.showwarning('Сгенерировать ссылки', 'Необходимо выбрать хотя бы один город!', parent=dialog)
            return
        result = build_urls(selected, query_var.get().strip(), rubric['code'])
        dialog.destroy()

    country_box.bind('<<ComboboxSelected>>', on_country)
    query_var.trace_add('write', render_tree)
    filter_var.trace_add('write', render_tree)
    city_filter_var.trace_add('write', render_cities)
    tree.bind('<<TreeviewSelect>>', pick_rubric)
    city_list.bind('<<ListboxSelect>>', lambda _: update_selected())

    bottom = ttk.Frame(outer)
    bottom.pack(fill='x', pady=(10, 0))
    ttk.Button(bottom, text='Добавить ссылки', style='Accent.TButton', command=submit).pack(side='right')
    ttk.Button(bottom, text='Отмена', style='Secondary.TButton', command=dialog.destroy).pack(side='right', padx=(0, 8))
    dialog.bind('<Escape>', lambda _: dialog.destroy())
    on_country()
    query_entry.focus_set()
    dialog.grab_set()
    parent.wait_window(dialog)
    return result
