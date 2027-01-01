# -*- coding: utf-8 -*-
"""
MCEE-Util release builder

一般的な構成:
  build/ = PyInstallerの一時生成物、消してOK
  dist/  = 完成した配布物

出力例:
  dist/MCEE-Util-v1.1.0-win-x64/MCEE-Util.exe
  dist/MCEE-Util-v1.1.0-win-x64.zip

ZIP内は MCEE-Util.exe が直下に来るようにします。
"""

from __future__ import annotations

import argparse
import ast
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

APP_EXE_NAME = "MCEE-Util"
ENTRY_FILE = "main.py"
APP_MODULES = (
    "mcee_util/__init__.py",
    "mcee_util/app.py",
    "mcee_util/services.py",
    "mcee_util/ui_base.py",
    "mcee_util/ui_home.py",
    "mcee_util/ui_packs.py",
    "mcee_util/ui_world.py",
    "mcee_util/ui_settings.py",
)
VERSION_FILE = "mcee_util/services.py"
ICON_FILE = "app.ico"
UPDATER_SOURCE = Path("dist") / "updater.exe"
UPDATER_EXE_NAME = "updater.exe"
MCEE_PLAY_SOURCE = Path("mcee_play.exe")
MCEE_PLAY_EXE_NAME = "mcee_play.exe"
LOCALES_DIR_NAME = "locales"
DND_MODULE_NAME = "tkinterdnd2"
REQUIRED_BUILD_MODULES = ["PyInstaller", DND_MODULE_NAME]

EXCLUDE_MODULES = [
    "matplotlib",
    "pandas",
    "numpy",
    "scipy",
    "PyQt5",
    "PyQt6",
    "PySide6",
]


TOTAL_STEPS = 6


def print_step(step: int, title: str, detail: str = "") -> None:
    percent = int((step - 1) / TOTAL_STEPS * 100)
    bar_width = 28
    filled = int(bar_width * percent / 100)
    bar = "#" * filled + "-" * (bar_width - filled)
    print(f"\n[{bar}] {percent:3d}%  STEP {step}/{TOTAL_STEPS}: {title}")
    if detail:
        print(f"  {detail}")


def print_complete(detail: str = "") -> None:
    print(f"\n[{'#' * 28}] 100%  COMPLETE")
    if detail:
        print(detail)


def ask_replace(paths: list[Path]) -> bool:
    existing = [path for path in paths if path.exists()]
    if not existing:
        return True
    print("\n同じバージョンの配布物が既にあります:")
    for path in existing:
        print(f"  - {path}")
    if not sys.stdin.isatty():
        raise RuntimeError("同じバージョンが存在します。対話入力できないため停止しました。--overwrite を付けると置き換えます。")
    while True:
        answer = input("既存の配布物を置き換えますか？ [y/N]: ").strip().lower()
        if answer in {"y", "yes"}:
            return True
        if answer in {"", "n", "no"}:
            return False
        print("y または n を入力してください。")


def project_root() -> Path:
    return Path(__file__).resolve().parent


def normalize_version(version: str) -> str:
    version = str(version).strip()
    if version.lower().startswith("v"):
        version = version[1:]
    if not re.fullmatch(r"\d+(?:\.\d+){1,3}(?:[-+][0-9A-Za-z.-]+)?", version):
        raise RuntimeError(f"APP_VERSION の形式が想定外です: {version!r}")
    return version


def read_app_version(source_file: Path) -> str:
    text = source_file.read_text(encoding="utf-8")

    try:
        tree = ast.parse(text, filename=str(source_file))
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "APP_VERSION":
                        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                            return normalize_version(node.value.value)
    except SyntaxError:
        pass

    match = re.search(r'^\s*APP_VERSION\s*=\s*["\']([^"\']+)["\']', text, re.MULTILINE)
    if match:
        return normalize_version(match.group(1))

    raise RuntimeError(f"{source_file} から APP_VERSION を見つけられませんでした。例: APP_VERSION = \"1.0.0\"")


def detect_arch() -> str:
    machine = platform.machine().lower()
    if machine in {"amd64", "x86_64"}:
        return "x64"
    if machine in {"arm64", "aarch64"}:
        return "arm64"
    if machine in {"x86", "i386", "i686"}:
        return "x86"
    return machine or "unknown"


def release_name(version: str, arch: str) -> str:
    return f"{APP_EXE_NAME}-v{version}-win-{arch}"


def ensure_required_files(root: Path) -> None:
    required_files = [
        root / ENTRY_FILE,
        root / ICON_FILE,
        root / UPDATER_SOURCE,
        *(root / module for module in APP_MODULES),
    ]
    missing = [str(path.relative_to(root)) for path in required_files if not path.is_file()]
    locales_dir = root / LOCALES_DIR_NAME
    if not locales_dir.is_dir():
        missing.append(LOCALES_DIR_NAME + "/")
    if missing:
        raise FileNotFoundError("必要なファイル/フォルダが見つかりません: " + ", ".join(missing))
    if (root / UPDATER_SOURCE).stat().st_size <= 0:
        raise RuntimeError(f"updater.exe が空です: {root / UPDATER_SOURCE}")


def ensure_build_dependencies() -> None:
    """ビルドに必要なモジュールを事前確認します。"""
    missing = []
    for module_name in REQUIRED_BUILD_MODULES:
        try:
            __import__(module_name)
        except Exception:
            missing.append(module_name)
    if missing:
        raise RuntimeError(
            "ビルドに必要なPythonモジュールがありません: " + ", ".join(missing) + "\n"
            "先に実行してください: pip install pyinstaller tkinterdnd2"
        )


def make_writable(path: Path) -> None:
    try:
        os.chmod(path, 0o700)
    except Exception:
        pass


def safe_rmtree(path: Path, retries: int = 6, delay: float = 0.7) -> bool:
    if not path.exists():
        return True

    last_error: Exception | None = None

    def onexc(func, p, exc_info):
        nonlocal last_error
        make_writable(Path(p))
        try:
            func(p)
        except Exception as e:
            last_error = e
            raise

    for i in range(1, retries + 1):
        try:
            shutil.rmtree(path, onexc=onexc)
            return True
        except TypeError:
            try:
                shutil.rmtree(path, onerror=lambda func, p, exc_info: (make_writable(Path(p)), func(p)))
                return True
            except Exception as e:
                last_error = e
        except Exception as e:
            last_error = e

        print(f"削除リトライ中 ({i}/{retries}): {path}")
        time.sleep(delay)

    print(f"WARNING: 削除できませんでした: {path}")
    if last_error:
        print(f"原因候補: {last_error}")
    return False


def move_to_trash(root: Path, path: Path) -> bool:
    if not path.exists():
        return True
    trash_dir = root / ".build_trash"
    trash_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = trash_dir / f"{path.name}_{stamp}"
    try:
        path.rename(target)
        print(f"古いファイル/フォルダを退避しました: {target}")
        return True
    except Exception as e:
        print(f"WARNING: 退避にも失敗しました: {path}")
        print(f"原因候補: {e}")
        return False


def remove_or_quarantine(root: Path, path: Path) -> None:
    if not path.exists():
        return
    if path.is_dir():
        if safe_rmtree(path):
            return
        if move_to_trash(root, path):
            return
        raise RuntimeError(
            f"{path} を削除/退避できませんでした。\n"
            "対象のexeを起動中なら終了し、フォルダを開いているExplorerも閉じてから再実行してください。"
        )
    try:
        make_writable(path)
        path.unlink()
    except Exception:
        if not move_to_trash(root, path):
            raise


def quote_cmd_part(value: object) -> str:
    text = str(value)
    return f'"{text}"' if " " in text else text


def build_with_pyinstaller(root: Path, clean: bool) -> Path:
    # PyInstallerの一時出力は build/pyinstaller-* に隔離する。
    # dist/ は完成品だけにする。
    build_root = root / "build"
    work_dir = build_root / "pyinstaller-work"
    temp_dist_dir = build_root / "pyinstaller-dist"
    temp_app_dir = temp_dist_dir / APP_EXE_NAME
    spec_dir = build_root / "pyinstaller-spec"

    main_py = (root / ENTRY_FILE).resolve()
    icon_path = (root / ICON_FILE).resolve()

    if clean:
        remove_or_quarantine(root, work_dir)
        remove_or_quarantine(root, temp_dist_dir)
        remove_or_quarantine(root, spec_dir)

    work_dir.mkdir(parents=True, exist_ok=True)
    temp_dist_dir.mkdir(parents=True, exist_ok=True)
    spec_dir.mkdir(parents=True, exist_ok=True)

    # 重要:
    # --specpath を build/pyinstaller-spec にしているため、相対パスの app.ico は
    # specファイル基準で build/pyinstaller-spec/app.ico と解釈されることがあります。
    # そのため --icon / --add-data / main.py は絶対パスで渡します。
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name",
        APP_EXE_NAME,
        "--distpath",
        str(temp_dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        "--icon",
        str(icon_path),
        "--add-data",
        f"{icon_path};.",
        # DnDに必要なPythonコード、Tcl/Tk拡張、DLLをすべて収集します。
        "--collect-all",
        DND_MODULE_NAME,
    ]

    for module in EXCLUDE_MODULES:
        cmd.extend(["--exclude-module", module])

    cmd.append(str(main_py))

    print_step(2, "PyInstallerでアプリをビルド", "処理には数分かかる場合があります。")
    print("  Command: " + " ".join(quote_cmd_part(c) for c in cmd))
    subprocess.run(cmd, cwd=root, check=True)

    if not temp_app_dir.is_dir():
        raise RuntimeError(f"PyInstallerの出力フォルダが見つかりません: {temp_app_dir}")

    return temp_app_dir


def copy_to_dist(root: Path, temp_app_dir: Path, version: str, arch: str, overwrite: bool) -> Path:
    dist_dir = root / "dist"
    final_dir = dist_dir / release_name(version, arch)

    print_step(3, "配布フォルダを作成", str(final_dir))

    dist_dir.mkdir(exist_ok=True)
    if final_dir.exists():
        if overwrite:
            remove_or_quarantine(root, final_dir)
        else:
            raise RuntimeError(f"既に存在します: {final_dir}\n上書きする場合は --overwrite を付けてください。")

    shutil.copytree(temp_app_dir, final_dir)
    updater_source = root / UPDATER_SOURCE
    updater_target = final_dir / UPDATER_EXE_NAME
    shutil.copy2(updater_source, updater_target)
    print(f"  updater.exe: {updater_source} -> {updater_target}")

    mcee_play_source = root / MCEE_PLAY_SOURCE
    if not mcee_play_source.is_file():
        raise RuntimeError(f"{MCEE_PLAY_EXE_NAME} が見つかりません: {mcee_play_source}")
    mcee_play_target = final_dir / MCEE_PLAY_EXE_NAME
    shutil.copy2(mcee_play_source, mcee_play_target)
    print(f"  {MCEE_PLAY_EXE_NAME}: {mcee_play_source} -> {mcee_play_target}")

    locales_source = root / LOCALES_DIR_NAME
    locales_target = final_dir / LOCALES_DIR_NAME
    shutil.copytree(locales_source, locales_target)
    print(f"  locales: {locales_source} -> {locales_target}")
    return final_dir


def zip_final_dir(root: Path, final_dir: Path, overwrite: bool) -> Path:
    # 注意: Path.with_suffix(".zip") は MCEE-Util-v1.1.0-win-x64 の
    # 「.0-win-x64」を拡張子扱いして MCEE-Util-v1.1.zip にしてしまう。
    # そのため、フォルダ名にそのまま .zip を足す。
    zip_path = final_dir.parent / f"{final_dir.name}.zip"

    print_step(4, "ZIPアーカイブを作成", str(zip_path))

    if zip_path.exists():
        if overwrite:
            remove_or_quarantine(root, zip_path)
        else:
            raise RuntimeError(f"既に存在します: {zip_path}\n上書きする場合は --overwrite を付けてください。")

    # ZIPの中身は final_dir の中身だけ。余計なトップフォルダは入れない。
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(final_dir.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(final_dir).as_posix())

    return zip_path


def validate_outputs(final_dir: Path, zip_path: Path) -> None:
    print_step(5, "配布物を検証", "EXE、updater.exe、ZIPの整合性を確認します。")

    exe_path = final_dir / f"{APP_EXE_NAME}.exe"
    if not exe_path.exists():
        raise RuntimeError(f"出力フォルダ直下に {APP_EXE_NAME}.exe が見つかりません: {exe_path}")
    updater_path = final_dir / UPDATER_EXE_NAME
    if not updater_path.is_file() or updater_path.stat().st_size <= 0:
        raise RuntimeError(f"出力フォルダ直下に有効な {UPDATER_EXE_NAME} がありません: {updater_path}")
    mcee_play_path = final_dir / MCEE_PLAY_EXE_NAME
    if not mcee_play_path.is_file() or mcee_play_path.stat().st_size <= 0:
        raise RuntimeError(f"出力フォルダ直下に有効な {MCEE_PLAY_EXE_NAME} がありません: {mcee_play_path}")
    locales_path = final_dir / LOCALES_DIR_NAME
    if not locales_path.is_dir():
        raise RuntimeError(f"出力フォルダに {LOCALES_DIR_NAME}/ がありません: {locales_path}")

    dnd_candidates = [
        final_dir / DND_MODULE_NAME,
        final_dir / "_internal" / DND_MODULE_NAME,
    ]
    if not any(path.exists() for path in dnd_candidates):
        raise RuntimeError(
            f"配布フォルダに {DND_MODULE_NAME} のデータが見つかりません。"
            " --collect-all tkinterdnd2 を確認してください。"
        )

    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_file = zf.testzip()
        if bad_file:
            raise RuntimeError(f"ZIPが破損している可能性があります: {bad_file}")
        names = zf.namelist()

    exe_name = f"{APP_EXE_NAME}.exe"
    if exe_name not in names:
        raise RuntimeError(f"ZIP直下に {exe_name} が見つかりません。")
    if UPDATER_EXE_NAME not in names:
        raise RuntimeError(f"ZIP直下に {UPDATER_EXE_NAME} が見つかりません。")
    if MCEE_PLAY_EXE_NAME not in names:
        raise RuntimeError(f"ZIP直下に {MCEE_PLAY_EXE_NAME} が見つかりません。")
    locales_prefix = LOCALES_DIR_NAME + "/"
    if not any(name.startswith(locales_prefix) for name in names):
        raise RuntimeError(f"ZIP内に {LOCALES_DIR_NAME}/ が見つかりません。")
    dnd_prefixes = (DND_MODULE_NAME + "/", "_internal/" + DND_MODULE_NAME + "/")
    if not any(name.startswith(dnd_prefixes) for name in names):
        raise RuntimeError(f"ZIP内に {DND_MODULE_NAME} のデータが見つかりません。")

    nested_prefix = final_dir.name + "/"
    if any(name.startswith(nested_prefix) for name in names):
        raise RuntimeError(f"ZIP内に余分な {final_dir.name}/ ネストが含まれています。")

    print("OK: dist に配布用フォルダとZIPを作成しました。")


def main() -> int:
    parser = argparse.ArgumentParser(description="MCEE-Util をビルドして dist に配布物を作成します。")
    parser.add_argument("--version", help="アプリの APP_VERSION の代わりに使うバージョン。例: 1.2.3")
    parser.add_argument("--arch", default=detect_arch(), help="名前に入れるアーキテクチャ。既定: 自動判定")
    parser.add_argument("--no-clean", action="store_true", help="PyInstallerの一時出力を事前削除しない")
    parser.add_argument("--overwrite", action="store_true", help="同じバージョンの配布物がある場合に上書きする")
    args = parser.parse_args()

    root = project_root()
    ensure_required_files(root)
    ensure_build_dependencies()

    version = normalize_version(args.version) if args.version else read_app_version(root / VERSION_FILE)
    arch = args.arch.lower().replace("win-", "")
    name = release_name(version, arch)

    print(f"Project: {root}")
    print(f"Version: v{version}")
    print(f"Target: win-{arch}")
    print(f"Release: {name}")

    print_step(1, "事前確認", "必要ファイルと既存の同一バージョンを確認します。")
    dist_dir = root / "dist"
    planned_dir = dist_dir / name
    planned_zip = dist_dir / f"{name}.zip"
    replace = args.overwrite
    if not replace and (planned_dir.exists() or planned_zip.exists()):
        replace = ask_replace([planned_dir, planned_zip])
        if not replace:
            print("\nキャンセルしました。既存の配布物は変更していません。")
            return 0

    temp_app_dir = build_with_pyinstaller(root, clean=not args.no_clean)
    final_dir = copy_to_dist(root, temp_app_dir, version, arch, overwrite=replace)
    zip_path = zip_final_dir(root, final_dir, overwrite=replace)
    validate_outputs(final_dir, zip_path)

    print_step(6, "仕上げ", "出力先を確認しています。")
    print_complete(f"\n配布フォルダ: {final_dir}\nZIP: {zip_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
