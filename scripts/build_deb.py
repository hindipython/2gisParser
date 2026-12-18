#!/usr/bin/env python3
"""Build a Debian/Ubuntu .deb from the built Linux release folder (release/Parser2GIS-linux-x64).
Requires dpkg-deb. Usage: python scripts/build_deb.py [--dist-dir PATH]."""
from __future__ import annotations

import argparse
import pathlib
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from parser_2gis.version import version  # noqa: E402


def _arch() -> str:
    machine = platform.machine().lower()
    return {'x86_64': 'amd64', 'amd64': 'amd64', 'aarch64': 'arm64', 'arm64': 'arm64'}.get(machine, machine)


def _write(path: pathlib.Path, text: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    path.chmod(mode)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist-dir', type=pathlib.Path, default=ROOT / 'release' / 'Parser2GIS-linux-x64')
    parser.add_argument('--output-dir', type=pathlib.Path, default=ROOT / 'release')
    args = parser.parse_args()
    dist_dir = args.dist_dir.resolve()
    if not (dist_dir / 'Parser2GIS').is_file():
        parser.error(f'Parser2GIS build not found in {dist_dir} (build it with scripts/build_standalone.py first)')
    if shutil.which('dpkg-deb') is None:
        parser.error('dpkg-deb not found (Debian/Ubuntu package tools are required)')

    arch = _arch()
    package = f'parser2gis_{version}_{arch}.deb'
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / package

    with tempfile.TemporaryDirectory(prefix='parser2gis-deb-') as tmp:
        root = pathlib.Path(tmp)
        opt = root / 'opt' / 'parser2gis'
        shutil.copytree(dist_dir, opt)
        _write(root / 'usr' / 'bin' / 'parser2gis',
               '#!/bin/sh\nexec /opt/parser2gis/Parser2GIS "$@"\n', 0o755)
        _write(root / 'usr' / 'share' / 'applications' / 'parser2gis.desktop', '''[Desktop Entry]
Type=Application
Name=Parser2GIS
Comment=Parser of 2GIS
Exec=/usr/bin/parser2gis
Icon=parser2gis
Terminal=false
Categories=Utility;Network;
''')
        icon = ROOT / 'parser_2gis' / 'data' / 'images' / 'icon.png'
        if icon.is_file():
            dest = root / 'usr' / 'share' / 'icons' / 'hicolor' / '256x256' / 'apps' / 'parser2gis.png'
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(icon, dest)
        installed_kb = sum(p.stat().st_size for p in opt.rglob('*') if p.is_file()) // 1024
        _write(root / 'DEBIAN' / 'control', f'''Package: parser2gis
Version: {version}
Section: utils
Priority: optional
Architecture: {arch}
Installed-Size: {installed_kb}
Depends: libc6 (>= 2.31)
Maintainer: Parser2GIS <noreply@localhost>
Description: Parser of 2GIS
 Parses search result pages and firm cards of 2gis.ru into CSV, XLSX or JSON.
 Works with the system browser via Selenium or with the bundled compressed
 Camoufox archive, which is unpacked on first use.
''')
        subprocess.check_call(['dpkg-deb', '--root-owner-group', '-Zzstd', '--build', str(root), str(output)])
    print(f'DEB ready: {output} ({output.stat().st_size // 1024 ** 2} MB)')


if __name__ == '__main__':
    main()
