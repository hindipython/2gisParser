"""Build standalone app with PyInstaller: app + Tkinter GUI (+ Camoufox launcher if installed).
If dist_assets/camoucat-*-<platform>.tar.zst exists (from fetch_camoufox_archive.py), it is copied next to the app
and unpacked on first run — the browser itself is not bundled uncompressed.

Usage: python scripts/build_standalone.py
Result: dist/Parser2GIS/ (Windows, Linux; ship it zipped) or dist/Parser2GIS.app (macOS).
"""
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from parser_2gis.chrome.camoufox_assets import platform_key  # noqa: E402

NAME = 'Parser2GIS'

# --onedir: faster startup and PyInstaller's supported mode for macOS .app bundles
cmd = [sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm', '--onedir', '--windowed', '-n', NAME,
       '--add-data', f'{ROOT / "parser_2gis/data"}{os.pathsep}parser_2gis/data',  # absolute: --specpath moves the base dir
       '--specpath', 'build',
       '--hidden-import', 'parser_2gis.chrome.camoufox',
       '--hidden-import', 'parser_2gis.chrome.camoufox_assets',
       '--hidden-import', 'parser_2gis.gui.app',
       '--hidden-import', 'parser_2gis.gui.settings',
       '--hidden-import', 'parser_2gis.gui.urls_generator',
       '--hidden-import', 'tkinter']
for module in ('camoucat', 'camoucore', 'camoufox', 'playwright', 'zstandard', 'cursory', 'fpgen', 'indexed_zstd',
               'myuri', 'language_tags', 'ua_parser', 'maxminddb'):
    if importlib.util.find_spec(module) is not None:
        cmd += ['--collect-all', module]
icon = {'win32': 'icon.ico', 'darwin': 'icon.icns'}.get(sys.platform)
if icon:
    cmd += ['--icon', str(ROOT / 'parser_2gis/data/images' / icon)]
subprocess.check_call([*cmd, 'parser-2gis.py'], cwd=ROOT)

if sys.platform == 'darwin':
    app_dir = ROOT / 'dist' / f'{NAME}.app' / 'Contents' / 'MacOS'
else:
    app_dir = ROOT / 'dist' / NAME
assets = ROOT / 'dist_assets'
archives = sorted(assets.glob(f'*camou*-{platform_key()}.tar.zst')) if assets.is_dir() else []
for archive in archives:
    shutil.copy2(archive, app_dir / archive.name)
    print(f'Copied Camoufox archive: {archive.name}', flush=True)
if not archives:
    print('Camoufox archive not found in dist_assets; app will use the system browser via Selenium.', flush=True)
