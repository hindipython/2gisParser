"""Browser layer: launches the system default browser via Selenium and prepares pages.
ChromeOptions keep the old option names so existing configs load."""
from .browser import launch_browser, open_page
from .options import ChromeOptions

__all__ = [
    'ChromeOptions',
    'launch_browser',
    'open_page',
]
