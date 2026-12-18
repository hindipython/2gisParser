#!/usr/bin/env python3
"""Fetch the official Camoucat build for the current platform, trim fonts of other OSes and compress it to .tar.zst.
Output defaults to dist_assets/camoucat-<tag>-<platform>.tar.zst (placed next to the standalone app by build_standalone.py)."""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from parser_2gis.chrome.camoufox_assets import (  # noqa: E402
    CAMOUFOX_ASSETS, CAMOUFOX_RELEASE_TAG, cache_root, platform_key,
)

_EXECUTABLES = ('camoucat-bin', 'camoucat', 'camoufox-bin', 'camoufox')


def _os_key(key: str) -> str:
    return {'linux': 'lin', 'win': 'win', 'mac': 'mac'}[key.split('-')[0]]


def _download(url: str, dest: pathlib.Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + '.part')
    req = urllib.request.Request(url, headers={'User-Agent': 'parser-2gis-build'})
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, 'wb') as out:
        total = int(resp.headers.get('Content-Length') or 0)
        done = last = 0
        while chunk := resp.read(1 << 20):
            out.write(chunk)
            done += len(chunk)
            if done - last >= 64 * 1024 ** 2:
                last = done
                pct = f' ({done * 100 // total}%)' if total else ''
                print(f'Downloading {dest.name}: {done // 1024 ** 2} MB{pct}', flush=True)
    tmp.replace(dest)


_OS_LETTER = {'lin': 'L', 'mac': 'M', 'win': 'W'}


def _load_font_groups() -> dict[str, str]:
    path = pathlib.Path(__file__).with_name('camoufox_font_groups.json')
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def _extract_zip(zip_path: pathlib.Path, dest: pathlib.Path, os_key: str) -> None:
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        groups_member = next((n for n in names if n == 'fonts/groups.json' or n.endswith('/fonts/groups.json')), None)
        read_by: set[str] = set()
        all_groups: set[str] = set()
        if groups_member:
            groups = json.loads(zf.read(groups_member))
            read_by = set(groups.get('readBy', {}).get(os_key, []))
            all_groups = set(groups.get('groups', []))
        # Old/flat bundles (Windows in 159) ship fonts/<file> without group dirs; trim via the known map.
        flat_groups = _load_font_groups() if not read_by else {}
        os_letter = _OS_LETTER.get(os_key, '')
        for info in zf.infolist():
            posix = pathlib.PurePosixPath(info.filename)
            parts = [p for p in posix.parts if p not in ('', '.')]
            if '..' in parts or posix.is_absolute():
                raise RuntimeError(f'Unsafe zip entry: {info.filename}')
            skip = False
            if 'fonts' in parts:
                idx = parts.index('fonts')
                if idx + 1 < len(parts):
                    nxt = parts[idx + 1]
                    if all_groups:
                        # Structured bundle: fonts/<group>/...
                        if nxt in all_groups and nxt not in read_by:
                            skip = True
                    elif flat_groups and nxt not in all_groups:
                        # Flat bundle: fonts/<file>
                        group = flat_groups.get(nxt)
                        if group is not None and os_letter not in group:
                            skip = True
            if skip:
                continue
            zf.extract(info, dest)
            if os.name != 'nt':
                # zipfile.extract drops Unix mode; restore it, especially exec bits of .app helpers.
                mode = (info.external_attr >> 16) & 0o777
                if mode:
                    target = dest.joinpath(*parts)
                    try:
                        target.chmod(mode)
                    except OSError:
                        pass
    if os.name != 'nt':
        for exe in _EXECUTABLES:
            for path in dest.rglob(exe):
                if path.is_file():
                    path.chmod(path.stat().st_mode | 0o111)


def _compress(src_dir: pathlib.Path, output: pathlib.Path) -> None:
    import zstandard

    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix(output.suffix + '.part')
    with open(tmp, 'wb') as raw:
        ctx = zstandard.ZstdCompressor(level=19, threads=2)
        with ctx.stream_writer(raw, closefd=False) as writer:
            with tarfile.open(fileobj=writer, mode='w|') as tar:
                for path in sorted(src_dir.rglob('*')):
                    rel = path.relative_to(src_dir).as_posix()
                    tar.add(path, arcname=rel, recursive=False)
    tmp.replace(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform', default=platform_key(), help='platform key, e.g. linux-x64, win-x64, mac-arm64')
    parser.add_argument('--source-zip', type=pathlib.Path, help='use an already downloaded official zip')
    parser.add_argument('--output', type=pathlib.Path, help='output .tar.zst path')
    args = parser.parse_args()

    key = args.platform
    asset = CAMOUFOX_ASSETS.get(key)
    if not asset:
        parser.error(f'Unsupported platform: {key}. Known: {", ".join(CAMOUFOX_ASSETS)}')
    output = args.output or ROOT / 'dist_assets' / f'camoucat-{CAMOUFOX_RELEASE_TAG.lstrip("v")}-{key}.tar.zst'
    if args.source_zip:
        zip_path = args.source_zip
    else:
        zip_path = cache_root().parent / 'downloads' / asset
        if not zip_path.is_file():
            url = f'https://github.com/daijro/camoucat/releases/download/{CAMOUFOX_RELEASE_TAG}/{asset}'
            print(f'Downloading {url}', flush=True)
            _download(url, zip_path)

    with tempfile.TemporaryDirectory(prefix='camoufox-build-') as tmp:
        dest = pathlib.Path(tmp)
        _extract_zip(zip_path, dest, _os_key(key))
        print(f'Extracted trimmed build: {sum(f.stat().st_size for f in dest.rglob("*") if f.is_file()) // 1024 ** 2} MB', flush=True)
        _compress(dest, output)
    print(f'Archive ready: {output} ({output.stat().st_size // 1024 ** 2} MB)', flush=True)


if __name__ == '__main__':
    main()
