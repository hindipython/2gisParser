"""Shared flat theme for the Tkinter GUI: light background, white cards, green accent, dark log."""
from __future__ import annotations

import tkinter as tk
from contextlib import suppress
from tkinter import font as tkfont
from tkinter import ttk

BG = '#f4f5f7'
CARD = '#ffffff'
BORDER = '#e3e5e8'
TEXT = '#111827'
MUTED = '#6b7280'
ACCENT = '#15803d'
ACCENT_ACTIVE = '#166534'
DANGER = '#dc2626'
LOG_BG = '#111827'
LOG_FG = '#d1d5db'


def apply_theme(root: tk.Misc) -> tuple[ttk.Style, str]:
    with suppress(tk.TclError):
        root.configure(bg=BG)
    families = set(tkfont.families(root))
    family = next((name for name in ('Inter', 'SF Pro Text', 'Segoe UI', 'Helvetica Neue', 'DejaVu Sans', 'Noto Sans')
                   if name in families), tkfont.nametofont('TkDefaultFont').actual('family'))
    style = ttk.Style(root)
    with suppress(tk.TclError):
        style.theme_use('clam')
    style.configure('TFrame', background=BG)
    style.configure('Card.TFrame', background=CARD)
    style.configure('TLabel', background=BG, foreground=TEXT, font=(family, 10))
    style.configure('Card.TLabel', background=CARD, foreground=TEXT, font=(family, 10))
    style.configure('Muted.TLabel', background=BG, foreground=MUTED, font=(family, 9))
    style.configure('CardMuted.TLabel', background=CARD, foreground=MUTED, font=(family, 9))
    style.configure('Title.TLabel', background=BG, foreground=TEXT, font=(family, 18, 'bold'))
    style.configure('Version.TLabel', background=BG, foreground=MUTED, font=(family, 10))
    style.configure('Section.TLabel', background=BG, foreground=TEXT, font=(family, 12, 'bold'))
    style.configure('CardSection.TLabel', background=CARD, foreground=TEXT, font=(family, 11, 'bold'))
    style.configure('CardBold.TLabel', background=CARD, foreground=TEXT, font=(family, 10, 'bold'))
    style.configure('TEntry', fieldbackground=CARD, foreground=TEXT, insertcolor=TEXT, padding=5, bordercolor=BORDER,
                    lightcolor=BORDER, darkcolor=BORDER)
    style.configure('Card.TEntry', fieldbackground=CARD, foreground=TEXT, insertcolor=TEXT, padding=5,
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
    style.configure('TCombobox', fieldbackground=CARD, background=CARD, foreground=TEXT, arrowcolor=TEXT, padding=4)
    style.map('TCombobox', fieldbackground=[('readonly', CARD)], selectbackground=[('readonly', CARD)],
              selectforeground=[('readonly', TEXT)])
    style.configure('TButton', font=(family, 10), padding=(10, 6))
    style.configure('Accent.TButton', background=ACCENT, foreground='#ffffff', bordercolor=ACCENT, borderwidth=0,
                    focuscolor=ACCENT, padding=(16, 8), font=(family, 10, 'bold'))
    style.map('Accent.TButton', background=[('disabled', '#a7c9b4'), ('active', ACCENT_ACTIVE)],
              foreground=[('disabled', '#f0fdf4')])
    style.configure('Danger.TButton', background='#fee2e2', foreground='#b91c1c', bordercolor='#fee2e2',
                    borderwidth=0, focuscolor='#fee2e2', padding=(16, 8), font=(family, 10, 'bold'))
    style.map('Danger.TButton', background=[('disabled', '#f3f4f6'), ('active', '#fecaca')],
              foreground=[('disabled', '#9ca3af')])
    style.configure('Secondary.TButton', background=CARD, foreground=TEXT, bordercolor=BORDER, borderwidth=1,
                    padding=(10, 5), font=(family, 10))
    style.map('Secondary.TButton', background=[('active', '#eef2f6'), ('disabled', '#f3f4f6')],
              foreground=[('disabled', '#9ca3af')])
    style.configure('Flat.TButton', background=BG, foreground=MUTED, bordercolor=BG, borderwidth=0,
                    padding=(8, 5), font=(family, 10))
    style.map('Flat.TButton', background=[('active', '#e8ebef')], foreground=[('active', TEXT)])
    style.configure('Card.TCheckbutton', background=CARD, foreground=TEXT, font=(family, 10))
    style.configure('TCheckbutton', background=BG, foreground=TEXT, font=(family, 10))
    style.configure('Treeview', background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=27,
                    font=(family, 10), bordercolor=BORDER)
    style.map('Treeview', background=[('selected', '#dcfce7')], foreground=[('selected', TEXT)])
    return style, family


def _inner(holder: tk.Frame) -> ttk.Frame:
    inner = ttk.Frame(holder, style='Card.TFrame', padding=12)
    inner.pack(fill='both', expand=True)
    return inner


def card(parent: tk.Misc, **pack_kwargs: object) -> ttk.Frame:
    holder = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
    holder.pack(**pack_kwargs)
    return _inner(holder)


def card_frame(parent: tk.Misc, fill: str | None = None, **pack_kwargs: object) -> ttk.Frame:
    holder = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
    if fill:
        holder.pack(fill=fill, **pack_kwargs)
    else:
        holder.pack(**pack_kwargs)
    return _inner(holder)
