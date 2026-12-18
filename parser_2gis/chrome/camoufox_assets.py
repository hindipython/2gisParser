"""Find/unpack the compressed Camoufox (Camoucat) archive shipped next to the app.
The archive is platform-specific (`camoucat*-<platform>.tar.zst`) and is unpacked once into the user cache."""
from __future__ import annotations

import contextlib
import importlib.util
import os
import pathlib
import platform
import shutil
import stat
import sys
import tarfile
from typing import Any

from ..logger import logger

CAMOUFOX_RELEASE_TAG = 'v159.0-beta.48'
CAMOUFOX_ASSETS = {
    'linux-x64': 'camoucat-159.0-beta.48-lin.x86_64.zip',
    'linux-arm64': 'camoucat-159.0-beta.48-lin.arm64.zip',
    'win-x64': 'camoucat-159.0-beta.48-win.x86_64.zip',
    'mac-arm64': 'camoucat-159.0-beta.48-mac.arm64.zip',
    'mac-x64': 'camoucat-159.0-beta.48-mac.x86_64.zip',
}
_ARCHIVE_GLOB = '*camou*-{key}.tar.zst'
_BIN_NAMES = ('camoucat-bin', 'camoucat-bin.exe', 'camoufox-bin', 'camoufox-bin.exe',
              'camoucat.exe', 'camoufox.exe')
_BIN_GLOBS = (*_BIN_NAMES, '*.app/Contents/MacOS/camoucat', '*.app/Contents/MacOS/camoufox')
_PROGRESS_STEP = 256 * 1024 ** 2  # log every 256 MB extracted


def platform_key() -> str:
    machine = platform.machine().lower()
    if machine in ('x86_64', 'amd64', 'x64'):
        arch = 'x64'
    elif machine in ('arm64', 'aarch64'):
        arch = 'arm64'
    else:
        arch = machine
    if sys.platform.startswith('win'):
        return f'win-{arch}'
    if sys.platform == 'darwin':
        return f'mac-{arch}'
    return f'linux-{arch}'


def app_dir() -> pathlib.Path:
    """Directory next to the launcher (PyInstaller exe or parser-2gis.py)."""
    if getattr(sys, 'frozen', False):
        return pathlib.Path(sys.executable).resolve().parent
    return pathlib.Path(sys.argv[0]).resolve().parent


def cache_root() -> pathlib.Path:
    if sys.platform.startswith('win'):
        base = pathlib.Path(os.environ.get('LOCALAPPDATA') or pathlib.Path.home() / 'AppData' / 'Local')
    elif sys.platform == 'darwin':
        base = pathlib.Path.home() / 'Library' / 'Caches'
    else:
        base = pathlib.Path(os.environ.get('XDG_CACHE_HOME') or pathlib.Path.home() / '.cache')
    return base / 'parser-2gis' / 'camoufox'


def find_archive() -> pathlib.Path | None:
    """Compressed Camoufox archive for this OS/arch: env override, next to app, or CWD."""
    env = os.environ.get('P2GIS_CAMOUFOX_ARCHIVE')
    candidates: list[pathlib.Path] = []
    if env:
        candidates.append(pathlib.Path(env).expanduser())
    pattern = _ARCHIVE_GLOB.format(key=platform_key())
    seen: set[pathlib.Path] = set()
    dirs = (app_dir(), app_dir() / 'dist_assets', pathlib.Path.cwd(), pathlib.Path.cwd() / 'dist_assets')
    for directory in dirs:
        resolved = directory.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        candidates.extend(sorted(resolved.glob(pattern)))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _search_binary(base: pathlib.Path) -> pathlib.Path | None:
    for pattern in _BIN_GLOBS:
        for path in sorted(base.glob(pattern)):
            if path.is_file():
                return path
    return None


def find_binary() -> pathlib.Path | None:
    """Already unpacked Camoufox binary in our cache (file or macOS .app bundle)."""
    root = cache_root()
    if not root.is_dir():
        return None
    for child in sorted(root.iterdir()):
        if child.is_dir():
            found = _search_binary(child)
            if found is not None:
                return found
    return None


def package_installed() -> bool:
    return any(importlib.util.find_spec(name) is not None for name in ('camoufox', 'camoucat'))


class _TarStream:
    """Open tar.zst with stdlib (Python 3.14+) or zstandard fallback (3.12/3.13)."""
    def __init__(self, archive: pathlib.Path) -> None:
        self._archive = archive
        self._handles: list[Any] = []
        self._tar: tarfile.TarFile | None = None

    def __enter__(self) -> tarfile.TarFile:
        try:
            self._tar = tarfile.open(self._archive, 'r:zst')
            return self._tar
        except (tarfile.TarError, ValueError, ImportError):
            try:
                import zstandard
            except ImportError as e:
                raise RuntimeError(
                    'Для распаковки .tar.zst нужен Python 3.14+ или пакет zstandard') from e
            raw = open(self._archive, 'rb')
            reader = zstandard.ZstdDecompressor().stream_reader(raw)
            self._handles = [raw, reader]
            self._tar = tarfile.open(fileobj=reader, mode='r|')
            return self._tar

    def __exit__(self, *_: Any) -> None:
        if self._tar is not None:
            with contextlib.suppress(Exception):
                self._tar.close()
        for handle in reversed(self._handles):
            with contextlib.suppress(Exception):
                handle.close()


def _extract(archive: pathlib.Path, target: pathlib.Path) -> None:
    with _TarStream(archive) as tar:
        members = tar.getmembers() if hasattr(tar, 'getmembers') and tar.mode != 'r|' else None
        total = sum(m.size for m in members if members is not None) if members else 0
        done = 0
        last_log = 0
        iterator = members if members is not None else iter(tar)
        for member in iterator:
            tar.extract(member, target, filter='data')
            done += member.size
            if done - last_log >= _PROGRESS_STEP:
                last_log = done
                percent = f' ({done * 100 // total}%)' if total else ''
                logger.info('Распаковка Camoufox: %s МБ%s', done // 1024 ** 2, percent)


def _make_executable(binary: pathlib.Path) -> None:
    if os.name != 'nt':
        with contextlib.suppress(OSError):
            binary.chmod(binary.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def unpack(archive: pathlib.Path) -> pathlib.Path:
    """Extract archive atomically into the per-archive cache dir and return the binary path."""
    target = cache_root() / archive.name.removesuffix('.tar.zst')
    marker = target / '.complete'
    if marker.is_file():
        binary = _search_binary(target)
        if binary is not None:
            _make_executable(binary)
            return binary
    tmp = target.with_name(f'{target.name}.tmp-{os.getpid()}')
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    logger.info('Распаковка Camoufox %s в %s...', archive.name, target)
    try:
        _extract(archive, tmp)
        binary = _search_binary(tmp)
        if binary is not None:
            _make_executable(binary)
            rel = binary.relative_to(tmp)
            if target.exists():
                shutil.rmtree(target)
            tmp.rename(target)
            (target / '.complete').write_text('ok', encoding='ascii')
            logger.info('Camoufox распакован: %s', target)
            return target / rel
        raise RuntimeError(f'В архиве {archive.name} не найден бинарник Camoufox')
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def find_camoufox_binary() -> pathlib.Path | None:
    """Cached binary, or unpack bundled archive on first run; None if no Camoufox package/archive."""
    if not package_installed():
        return None
    binary = find_binary()
    if binary is not None:
        return binary
    archive = find_archive()
    if archive is None:
        return None
    return unpack(archive)
