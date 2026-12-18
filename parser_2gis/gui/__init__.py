"""GUI package: Tkinter desktop app over the shared `run_parsing` runner.
Exposes `gui_app` used by main when CLI args are incomplete."""
from .app import gui_app

__all__ = ['gui_app']
