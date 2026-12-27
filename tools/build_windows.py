"""Build the portable x64 application, matching Qt sources and release checksums."""
from __future__ import annotations

import hashlib
from importlib.metadata import distribution, version
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

from windows_icon import write_icon

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
DIST = ROOT / "dist"
VERSION = "1.0.0"
APP = "HOI3ProvinceEditor"
PACKAGE = f"HOI3-Province-Overlay-Editor-v{VERSION}-windows-x64"
QT = "6.11.1"
QT_SOURCES = {
    "qtbase": "d9594a31228aa23ad6b531719a29b45f0f3989fe6c136d45767ea179f233c1ac",
    "qttranslations": "37c02c81206594c7bb4edca85ac93e8e55a9836b70c960fde6cb0f8623ec5677",
    "pyside-setup": "6ffd9835bb0dd2c56f061d62f1616bb1707cfc0202b80e3165d6be087f3965e2",
}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def qt_source(module: str) -> Path:
    archive = BUILD / f"{module}-everywhere-src-{QT}.tar.xz"
    url = (f"https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-{QT}-src/"
           if module == "pyside-setup" else
           f"https://download.qt.io/archive/qt/{QT.rsplit('.', 1)[0]}/{QT}/submodules/")
    if not archive.exists():
        with urlopen(url + archive.name, timeout=120) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != QT_SOURCES[module]:
            raise RuntimeError(f"Unexpected download for {module}")
        archive.write_bytes(data)
    if digest(archive) != QT_SOURCES[module]:
        raise RuntimeError(f"Invalid source archive {archive}")
    return archive


def notices(folder: Path, qtbase: Path):
    folder.mkdir()
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", folder / "Python.txt")
    pyi = distribution("pyinstaller")
    license_file = next(f for f in pyi.files if f.name == "COPYING.txt" and "licenses" in f.parts)
    shutil.copyfile(pyi.locate_file(license_file), folder / "PyInstaller.txt")
    with tarfile.open(qtbase, "r|xz") as sources, (folder / "Qt-Third-Party.txt").open("wb") as out:
        for entry in sources:
            if not entry.isfile():
                continue
            name = entry.name.partition("/")[2]
            if name in ("LICENSES/LGPL-3.0-only.txt", "LICENSES/GPL-3.0-only.txt", "LICENSES/Apache-2.0.txt"):
                (folder / Path(name).name).write_bytes(sources.extractfile(entry).read())
            elif name.startswith("src/3rdparty/") and any(
                word in Path(name).name.upper() for word in ("LICENSE", "COPYING", "NOTICE", "ATTRIBUTION.JSON")
            ):
                out.write(f"\n\n---- {name} ----\n\n".encode())
                out.write(sources.extractfile(entry).read())
    (folder / "Third-Party.txt").write_text(f"""HOI3 Province Overlay Editor {VERSION} for Windows

This edition uses unmodified Qt, PySide6 and Shiboken {QT} from The Qt Company
and contributors under LGPL version 3. See LGPL-3.0-only.txt and GPL-3.0-only.txt.
The matching source archives are included in Qt-{QT}-sources.zip next to this download.
https://github.com/ryoukif/hoi3-province-overlay-editor/releases/tag/v{VERSION}

You can replace the libraries in _internal/PySide6 and _internal/shiboken6 with
compatible modified builds. Modification for your own use and reverse engineering
for debugging such modifications are permitted. See Qt-Third-Party.txt for notices
from the Qt Base source tree, including optional components.

Python {platform.python_version()} and its dependencies are covered in Python.txt.
OpenSSL 3, copyright The OpenSSL Project Authors, is licensed under Apache-2.0.
NumPy {version('numpy')} and OpenBLAS notices are in _internal/numpy-{version('numpy')}.dist-info/licenses.
The PyInstaller {version('pyinstaller')} bootloader terms and exception are in PyInstaller.txt.
Microsoft runtime libraries are copyright Microsoft Corporation.
""", encoding="utf-8")


def freeze(stage: Path) -> Path:
    icon = stage / "editor.ico"
    write_icon(icon)
    resource = stage / "version.txt"
    numbers = tuple(map(int, VERSION.split("."))) + (0,)
    resource.write_text(f"""VSVersionInfo(
 ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=63, flags=0,
                  OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
 kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('FileDescription', 'HOI3 Province Overlay Editor'),
    StringStruct('FileVersion', '{VERSION}'),
    StringStruct('OriginalFilename', '{APP}.exe'),
    StringStruct('ProductName', 'HOI3 Province Overlay Editor'),
    StringStruct('ProductVersion', '{VERSION}')
 ])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])""", encoding="utf-8")
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noupx", "--windowed", "--onedir",
        "--name", APP, "--icon", str(icon), "--version-file", str(resource),
        "--add-data", f"{icon}:hoi3_province_editor",
        "--exclude-module", "PyQt6", "--exclude-module", "PySide6.QtTest",
        "--specpath", str(stage), "--workpath", str(stage / "work"),
        "--distpath", str(stage / "dist"), "run_editor.py",
    ], cwd=ROOT, check=True, env={**os.environ, "PYINSTALLER_CONFIG_DIR": str(BUILD / "pyi-cache")})
    return stage / "dist" / APP


def include(path: str) -> bool:
    # Ship the Windows raster backend. Map pixels come from BMP via QtGui.
    if path.startswith("_internal/PySide6/plugins/"):
        return path.endswith(("/qwindows.dll", "/qmodernwindowsstyle.dll", "/qico.dll"))
    if path.startswith("_internal/PySide6/translations/"):
        return path.endswith("/qtbase_de.qm")
    return Path(path).name not in {
        "opengl32sw.dll", "Qt6Svg.dll", "libcrypto-3-x64.dll", "libssl-3-x64.dll",
    }


def main():
    if sys.platform != "win32" or platform.machine() != "AMD64" or sys.maxsize < 2**32:
        raise SystemExit("Use 64-bit CPython on Windows x64")
    if version("PySide6-Essentials") != QT or version("shiboken6") != QT:
        raise SystemExit("Install tools/requirements-windows.txt in a clean virtual environment")
    BUILD.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    sources = {module: qt_source(module) for module in QT_SOURCES}
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        stage = Path(tmp)
        folder = freeze(stage)
        notices(folder / "licenses", sources["qtbase"])
        shutil.copyfile(ROOT / "README.md", folder / "README.txt")
        binary = stage / f"{PACKAGE}.zip"
        with ZipFile(binary, "w", ZIP_DEFLATED) as out:
            for file in sorted(folder.rglob("*")):
                relative = file.relative_to(folder).as_posix()
                if file.is_file() and include(relative):
                    out.write(file, f"{PACKAGE}/{relative}")
        with ZipFile(binary) as archive:
            for required in (f"{APP}.exe", "_internal/PySide6/plugins/platforms/qwindows.dll",
                             "_internal/PySide6/translations/qtbase_de.qm", "licenses/LGPL-3.0-only.txt",
                             "licenses/GPL-3.0-only.txt", f"_internal/numpy-{version('numpy')}.dist-info/licenses/LICENSE.txt"):
                archive.getinfo(f"{PACKAGE}/{required}")
            if archive.testzip() is not None:
                raise RuntimeError("Archive verification failed")
        libraries = stage / f"Qt-{QT}-sources.zip"
        with ZipFile(libraries, "w") as out:
            for source in sources.values():
                out.write(source, source.name)
        sums = stage / "SHA256SUMS.txt"
        sums.write_text("".join(f"{digest(p)}  {p.name}\n" for p in (binary, libraries)),
                        encoding="ascii", newline="\n")
        for file in (binary, libraries, sums):
            file.replace(DIST / file.name)
            print(DIST / file.name)


if __name__ == "__main__":
    main()
