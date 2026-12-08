"""Build the downloadable TacoSort app for this computer's system, with PyInstaller.

    python -m pip install . pyinstaller
    python packaging/build.py

Writes to dist/:
  Windows  TacoSort-<version>-windows.exe   one file, double-click to open
           TacoSort-<version>-windows-installer.zip   the same file plus "Install TacoSort" (packaging/windows/)
  macOS    TacoSort-<version>-macos.zip     TacoSort.app inside
  Linux    TacoSort-<version>-linux         one file (chmod +x, then run it)

With TACOSORT_YAHOO_CLIENT_ID in the environment (GitHub's release build gets it from a repository
secret) the app carries TacoSort's Yahoo sign-in; without it that sign-in is off. See docs/yahoo-oauth.md.

Every build is checked by running the result with --smoke-test, which imports every part of TacoSort,
the keychain and Tkinter inside the built app.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
ASSETS = ROOT / "tacosort" / "assets"
WEB = ROOT / "tacosort" / "web"


def version() -> str:
    sys.path.insert(0, str(ROOT))
    from tacosort import __version__

    return __version__


def system() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    return "macos" if sys.platform == "darwin" else "linux"


def pyinstaller_args(kind: str) -> list[str]:
    icon = ASSETS / "tacosort.ico"
    args = [
        str(ROOT / "packaging" / "entry.py"),
        "--name", "TacoSort",
        "--windowed",                                    # no console window; launch.py copes with that
        "--noconfirm", "--clean",
        "--distpath", str(DIST), "--workpath", str(BUILD), "--specpath", str(BUILD),
        "--add-data", f"{ASSETS}{os.pathsep}tacosort/assets",
        "--add-data", f"{WEB}{os.pathsep}tacosort/web",   # the phone page
        "--collect-submodules", "tacosort",              # parts imported by name at run time
        "--collect-submodules", "keyring.backends",
        "--copy-metadata", "keyring",                    # keyring finds its backends through package metadata
        "--exclude-module", "pytest",
    ]
    if kind == "macos":
        # (no --icon: a Mac icon must be .icns, and PyInstaller only converts a PNG when Pillow is there)
        args += ["--onedir", "--osx-bundle-identifier", "com.tacosort.app"]
    else:
        args += ["--onefile"]
        if kind == "windows":
            args += ["--icon", str(icon)]
    return args


INSTALLER_FILES = ("Install TacoSort.cmd", "install.ps1", "Uninstall TacoSort.cmd", "uninstall.ps1",
                   "READ ME FIRST.txt")


def windows_installer_zip(exe: Path, ver: str, out_dir: Path = DIST) -> Path:
    """A zip holding one folder: TacoSort.exe and the scripts that install it for one person (no
    administrator): a copy in %LOCALAPPDATA%\\Programs\\TacoSort plus Start menu and Desktop shortcuts."""
    final = out_dir / f"TacoSort-{ver}-windows-installer.zip"
    final.unlink(missing_ok=True)
    folder = f"TacoSort-{ver}"
    with zipfile.ZipFile(final, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.write(exe, f"{folder}/TacoSort.exe")
        for name in INSTALLER_FILES:
            # Batch and PowerShell files need Windows line ends wherever the build's copy came from
            text = (ROOT / "packaging" / "windows" / name).read_bytes().replace(b"\r\n", b"\n")
            z.writestr(f"{folder}/{name}", text.replace(b"\n", b"\r\n"))
    return final


KEY_NAMES = {"YAHOO_CLIENT_ID": "TACOSORT_YAHOO_CLIENT_ID", "YAHOO_REDIRECT": "TACOSORT_YAHOO_REDIRECT"}


def app_keys(environ: dict[str, str] | None = None) -> dict[str, str]:
    """The keys for an official build, from the environment ({} when the client ID is not set)."""
    environ = os.environ if environ is None else environ
    keys = {name: (environ.get(var) or "").strip() for name, var in KEY_NAMES.items()}
    return {k: v for k, v in keys.items() if v} if keys["YAHOO_CLIENT_ID"] else {}


def write_app_keys(keys: dict[str, str], package_dirs: list[Path]) -> list[Path]:
    """Write tacosort/_appkeys.py (git ignores it) into each copy of the package PyInstaller may read.
    Returns the files written, for the build to delete again."""
    if not keys:
        return []
    text = '"""Written by packaging/build.py for an official build. Never commit this file."""\n' + "".join(
        f"{name} = {value!r}\n" for name, value in sorted(keys.items()))
    written = []
    for folder in dict.fromkeys(p.resolve() for p in package_dirs):
        target = folder / "_appkeys.py"
        target.write_text(text, encoding="utf-8")
        written.append(target)
    return written


def smoke(app: Path, yahoo: bool = False) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "smoke.txt"
        # without the build's own variables: the answer must come from what is inside the app
        env = {k: v for k, v in os.environ.items() if k not in KEY_NAMES.values()}
        result = subprocess.run([str(app), "--smoke-test", str(out)], check=False, capture_output=True, text=True,
                                timeout=300, env=env)
        text = out.read_text(encoding="utf-8") if out.exists() else ""
        if result.returncode != 0 or not text.rstrip().endswith("ok"):
            raise SystemExit(f"The built app failed its self-check (exit {result.returncode}).\n{text}\n"
                             f"{result.stdout}\n{result.stderr}")
        if ("yahoo sign-in on" in text) != yahoo:
            raise SystemExit(f"The built app has the Yahoo sign-in {'off' if yahoo else 'on'}, "
                             f"but this build was meant to have it {'on' if yahoo else 'off'}.")
        print(text.splitlines()[0], "|", text.splitlines()[-3], "|", text.splitlines()[-2])


def main() -> int:
    import PyInstaller.__main__

    kind = system()
    ver = version()
    shutil.rmtree(BUILD, ignore_errors=True)
    import tacosort

    keys = app_keys()
    yahoo = bool(keys)
    written = write_app_keys(keys, [ROOT / "tacosort", Path(tacosort.__file__).parent])
    try:
        PyInstaller.__main__.run(pyinstaller_args(kind))
    finally:
        for path in written:
            path.unlink(missing_ok=True)
    if kind == "windows":
        built = DIST / "TacoSort.exe"
        smoke(built, yahoo)
        final = DIST / f"TacoSort-{ver}-windows.exe"
        final.unlink(missing_ok=True)
        built.rename(final)
        bundle = windows_installer_zip(final, ver)
        print(f"Built {bundle} ({bundle.stat().st_size // (1024 * 1024)} MB)")
    elif kind == "macos":
        bundle = DIST / "TacoSort.app"
        smoke(bundle / "Contents" / "MacOS" / "TacoSort", yahoo)
        final = DIST / f"TacoSort-{ver}-macos.zip"
        final.unlink(missing_ok=True)
        # ditto keeps the app's permissions and links, which a plain zip would lose
        if shutil.which("ditto"):
            subprocess.run(["ditto", "-c", "-k", "--keepParent", str(bundle), str(final)], check=True)
        else:
            with zipfile.ZipFile(final, "w", zipfile.ZIP_DEFLATED) as z:
                for path in bundle.rglob("*"):
                    z.write(path, path.relative_to(DIST))
    else:
        built = DIST / "TacoSort"
        smoke(built, yahoo)
        final = DIST / f"TacoSort-{ver}-linux"
        final.unlink(missing_ok=True)
        built.rename(final)
    print(f"Built {final} ({final.stat().st_size // (1024 * 1024)} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
