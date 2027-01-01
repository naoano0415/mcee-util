# -*- coding: utf-8 -*-
"""
MCEE Util 2.0
=============

Minecraft Education Edition (MCEE) 向けの
「ランチャー + スキン / リソースパック / ビヘイビアパック / ワールド管理」を
GUIで簡単に行うための軽量ユーティリティです。

特徴:
- ホーム画面からUWP版 / x64版をすぐに起動できます
- customtkinter (必須) + tkinter / ttk を使ったモダンなGUIです
    インストール: pip install customtkinter  (任意: Pillow)
- 機能ごとに分割したPythonモジュールで構成されています

対応パック保存先 (Minecraft Education Edition専用):
    %LOCALAPPDATA%\\Packages\\Microsoft.MinecraftEducationEdition_8wekyb3d8bbwe
        \\LocalState\\games\\com.mojang\\skin_packs
        \\LocalState\\games\\com.mojang\\resource_packs
        \\LocalState\\games\\com.mojang\\behavior_packs
    x64版の管理対象 CustomSkin:
        %LOCALAPPDATA%\\MCEE-Util\\x64\\current\\data\\skin_packs\\persona

このファイルは初心者の方でも読みやすいように、コメントを多めに入れています。
"""

import os
import sys
import ctypes
import json
import uuid
import shutil
import zipfile
import tempfile
import traceback
import subprocess
import urllib.parse
import urllib.request
import urllib.error
import webbrowser
import threading
import time
import hashlib
import base64
import re
import stat
from datetime import datetime, timezone, timedelta
import xml.etree.ElementTree as ET
from pathlib import Path
from ctypes import wintypes

try:
    import tkinter as tk
    import tkinter.font as tkfont
    from tkinter import ttk, filedialog, messagebox
    HAS_TKINTER = True
except Exception:
    tk = None
    tkfont = None
    ttk = None
    filedialog = None
    messagebox = None
    HAS_TKINTER = False

# 軽めの角丸表現には customtkinter があれば利用します。
# 未インストールでも通常のttk UIで起動できるよう、フォールバックします。
try:
    import customtkinter as ctk
    HAS_CUSTOMTKINTER = True
except Exception:
    ctk = None
    HAS_CUSTOMTKINTER = False

# 高品質なアイコン正規化に Pillow があれば利用します。
# 未インストールでも起動できるよう、tkinter標準へフォールバックします。
try:
    from PIL import Image, ImageTk
    HAS_PILLOW = True
except Exception:
    Image = None
    ImageTk = None
    HAS_PILLOW = False


APP_NAME = "MCEE Util"
APP_VERSION = "2.0.0"

# GitHub Releases 更新確認用。自動置き換えは行わず、Releasesページへ誘導します。
UPDATE_REPO = "naoano0415/mcee-util"
UPDATE_RELEASES_PAGE = "https://github.com/naoano0415/mcee-util/releases"
UPDATE_API_LATEST = f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest"
UPDATE_API_RELEASES = f"https://api.github.com/repos/{UPDATE_REPO}/releases"

# updater.exe 連携設定。
# PyInstaller でビルドした updater.exe を MCEE-Util.exe と同じフォルダへ配置して使います。
UPDATER_EXE_NAME = "updater.exe"
UPDATER_SCRIPT_NAME = "updater.py"
UPDATE_ASSET_TEMPLATE = "MCEE-Util-{version}-win-x64.zip"

# Windows Japanese environmentで明朝体にフォールバックしないよう、UIフォントを固定します。
UI_FONT = "Yu Gothic UI"
UI_ICON_FONT = "Segoe MDL2 Assets"

# Minecraft Education Edition のパッケージフォルダ名
MCEE_PACKAGE_NAME = "Microsoft.MinecraftEducationEdition_8wekyb3d8bbwe"

# カスタムスキンパックの固定名・作者名
CUSTOM_SKIN_PACK_NAME = "CustomSkin"
CUSTOM_SKIN_PACK_AUTHOR = "Skin Manager"

# 設定ファイル(config.json)の保存場所
# このスクリプト自身と同じフォルダに保存します。
# (PyInstallerなどでexe化した場合を考慮し、実行ファイルの場所を basis にします)
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).parent
else:
    APP_DIR = Path(os.path.abspath(__file__)).parent.parent

CONFIG_PATH = APP_DIR / "config.json"

# 設定画面で最後に開いたカテゴリ（テーマ/言語変更で画面を再構築しても同じ場所に戻すため）
_SETTINGS_UI_STATE = {"page": "general"}

THEME_LIGHT = "light"
THEME_DARK = "dark"
THEME_SYSTEM = "system"

DEFAULT_CONFIG = {
    "theme": THEME_SYSTEM,
    "language": "system",
    "confirm_dialogs": True,
    "download_dir": "downloads",
    "check_updates_on_startup": False,
    "include_prerelease_updates": False,
    "suppress_file_association_prompt": False,
    # 使用するMinecraft Education Editionの版（UWP版のみサポート）
    "mcee_edition": "uwp",
    # UWP版 Minecraft Education の AUMID / Mod カタログURL
    "mod_aumid": "Microsoft.MinecraftEducationEdition_8wekyb3d8bbwe!Microsoft.MinecraftEducationEdition",
    "mod_manifest_url": "",
    # 公式Microsoft Store取得時の対象バージョン（互換のため保持）
    "mcee_target_version": "26.32",
    "x64_expected_sha256": "",
}


# 設定(config.json)の読み書き

def load_config():
    """
    config.json を読み込みます。
    ファイルが無い、壊れている等の場合はデフォルト設定を返します。
    """
    try:
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                # デフォルト値とマージして、足りないキーを補完する
                merged = dict(DEFAULT_CONFIG)
                merged.update(data)
                for key in (
                    "auto_import_after_download",
                    "allow_insecure_download_ssl_fallback",
                    "use_download_proxy",
                    "mcpedl_api_key",
                ):
                    merged.pop(key, None)
                return merged
    except Exception:
        # 壊れている場合は無視してデフォルトに戻す
        pass
    return dict(DEFAULT_CONFIG)


def save_config(config):
    """
    config.json に設定を保存します。
    失敗しても致命的ではないため、例外は握りつぶして False を返します。
    """
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# Language files / localization
LANGUAGE_SYSTEM = "system"
LANGUAGE_JAPANESE = "ja"
LANGUAGE_ENGLISH = "en"
SUPPORTED_LANGUAGES = (LANGUAGE_SYSTEM, LANGUAGE_JAPANESE, LANGUAGE_ENGLISH)

class TranslationManager:
    """Loads external UTF-8 JSON language files and translates source strings."""
    def __init__(self, app_dir: Path):
        self.app_dir = Path(app_dir)
        self.language = LANGUAGE_JAPANESE
        self.fallback = {}
        self.strings = {}

    def _language_paths(self, code):
        names = [f"{code}.json"]
        roots = [self.app_dir / "locales", self.app_dir]
        try:
            if getattr(sys, "_MEIPASS", None):
                roots.insert(0, Path(sys._MEIPASS) / "locales")
        except Exception:
            pass
        return [root / name for root in roots for name in names]

    def _load(self, code):
        for path in self._language_paths(code):
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
                values = data.get("strings", data)
                if isinstance(values, dict):
                    return {str(k): str(v) for k, v in values.items()}
            except Exception:
                continue
        return {}

    @staticmethod
    def detect_system_language():
        import locale
        candidates = []
        try:
            candidates.append(locale.getlocale()[0] or "")
        except Exception:
            pass
        try:
            candidates.append(locale.getdefaultlocale()[0] or "")
        except Exception:
            pass
        return LANGUAGE_JAPANESE if any(str(x).lower().startswith("ja") for x in candidates) else LANGUAGE_ENGLISH

    def set_language(self, requested):
        if requested not in SUPPORTED_LANGUAGES:
            requested = LANGUAGE_SYSTEM
        resolved = self.detect_system_language() if requested == LANGUAGE_SYSTEM else requested
        self.language = resolved
        self.fallback = self._load(LANGUAGE_JAPANESE)
        self.strings = self._load(resolved)

    def _translate_template(self, original):
        """文章全体のテンプレートを照合し、動的な値を保ったまま翻訳します。"""
        for source, target in self.strings.items():
            if "{" not in source:
                continue
            names = re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", source)
            pattern = re.escape(source)
            for name in names:
                pattern = pattern.replace(re.escape("{" + name + "}"), rf"(?P<{name}>.*?)", 1)
            match = re.fullmatch(pattern, original, flags=re.DOTALL)
            if match:
                try:
                    return target.format(**match.groupdict())
                except Exception:
                    return target
        return original

    def tr(self, text, **values):
        original = str(text if text is not None else "")
        translated = self.strings.get(original)
        if translated is None:
            translated = self._translate_template(original)
        if translated == original:
            translated = self.fallback.get(original, original)
        try:
            return translated.format(**values) if values else translated
        except Exception:
            return translated

I18N = TranslationManager(APP_DIR)
def tr(text, **values):
    return I18N.tr(text, **values)

# GitHub Releases 更新確認

def parse_version_tuple(version_text: str):
    """v1.2.3 / 1.2.3 を比較用タプルへ変換します。"""
    value = str(version_text or "").strip().lower()
    if value.startswith("v"):
        value = value[1:]
    parts = re.findall(r"\d+", value)
    nums = [int(p) for p in parts[:4]]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)


def is_newer_version(current_version: str, latest_tag: str):
    """latest_tag が current_version より新しければ True。"""
    return parse_version_tuple(latest_tag) > parse_version_tuple(current_version)


def get_latest_github_release(include_prerelease=False):
    """GitHub Releases から最新リリース情報を取得します。"""
    url = UPDATE_API_RELEASES if include_prerelease else UPDATE_API_LATEST
    req = urllib.request.Request(url, headers={
        "User-Agent": "MCEE Util Update Checker",
        "Accept": "application/vnd.github+json",
    })
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            raw = response.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"GitHubへの接続に失敗しました。HTTP {e.code}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"GitHubへの接続に失敗しました。{e.reason}")
    except Exception as e:
        raise RuntimeError(f"更新情報の取得に失敗しました。{e}")

    if include_prerelease:
        if isinstance(data, list):
            for release in data:
                if release and not release.get("draft"):
                    return release
        raise RuntimeError("利用可能なGitHub Releaseが見つかりませんでした。")

    if not isinstance(data, dict) or not data.get("tag_name"):
        raise RuntimeError("GitHub Release情報の形式が正しくありません。")
    return data


def find_updater_command():
    """同じフォルダにある updater.exe / updater.py を探し、起動コマンドの先頭を返します。"""
    updater_exe = APP_DIR / UPDATER_EXE_NAME
    if updater_exe.exists():
        return [str(updater_exe)]

    # 開発中に .py 実行している場合のフォールバックです。
    # 配布版では updater.exe を同梱する想定です。
    updater_script = APP_DIR / UPDATER_SCRIPT_NAME
    if updater_script.exists():
        return [sys.executable, str(updater_script)]

    return None


def get_current_app_exe_name():
    """updater に終了・再起動してもらうアプリ実行ファイル名を返します。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).name
    return "MCEE-Util.exe"


def launch_updater(latest_tag: str, restart=True):
    """GitHub Releases の指定バージョンを updater.exe 経由で適用します。"""
    cmd_head = find_updater_command()
    if not cmd_head:
        raise RuntimeError(
            f"{UPDATER_EXE_NAME} が見つかりません。\n"
            f"{UPDATER_EXE_NAME} を MCEE-Util.exe と同じフォルダに配置してください。"
        )

    tag = str(latest_tag or "").strip()
    if not tag:
        raise RuntimeError("更新対象のバージョン情報が取得できませんでした。")

    args = [
        *cmd_head,
        "--repo", UPDATE_REPO,
        "--version", tag,
        "--asset-template", UPDATE_ASSET_TEMPLATE,
        "--target-dir", str(APP_DIR),
        "--app-exe", get_current_app_exe_name(),
        "--wait-pid", str(os.getpid()),
        "--gui",
    ]
    if restart:
        args.append("--restart")

    subprocess.Popen(args, cwd=str(APP_DIR), close_fds=True)
    return True


def release_has_expected_asset(release: dict, latest_tag: str):
    """Release に updater が取得する想定名の ZIP があるかを参考確認します。"""
    try:
        expected = UPDATE_ASSET_TEMPLATE.format(version=latest_tag if str(latest_tag).startswith("v") else "v" + str(latest_tag))
        assets = release.get("assets", []) if isinstance(release, dict) else []
        if not assets:
            return False, expected
        for asset in assets:
            if isinstance(asset, dict) and asset.get("name") == expected:
                return True, expected
        return False, expected
    except Exception:
        return False, ""


# Windows レジストリからシステムのライト/ダーク設定を取得

def detect_windows_theme():
    """
    Windows のレジストリを読んで、システムがライトテーマかダークテーマかを判定します。
    読み取りに失敗した場合（Windows以外のOSなど）はライトテーマにフォールバックします。

    参照するレジストリ:
        HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize
        値: AppsUseLightTheme (1 = ライト, 0 = ダーク)
    """
    try:
        import winreg  # Windows専用モジュール（Windows以外では import に失敗する）
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            if value == 0:
                return THEME_DARK
            else:
                return THEME_LIGHT
    except Exception:
        # レジストリが読めない場合や winreg が無い場合はライトにフォールバック
        return THEME_LIGHT


def resolve_theme(theme_setting):
    """
    設定で選ばれているテーマ("light"/"dark"/"system")から、
    実際に適用する具体的なテーマ("light"/"dark")を決定します。
    """
    if theme_setting == THEME_SYSTEM:
        return detect_windows_theme()
    elif theme_setting == THEME_DARK:
        return THEME_DARK
    else:
        return THEME_LIGHT


# Minecraft Education Edition のパス関連

# 使用する版（UWP版 / x64版）。起動時と設定変更時に apply_edition_from_config() で更新します。
EDITION_AUTO = "auto"
EDITION_UWP = "uwp"
EDITION_X64 = "x64"
# x64版機能の一括有効/無効フラグ（False で全停止・全非表示。コードは削除せず保持）
X64_FEATURES_ENABLED = False
_ACTIVE_EDITION = EDITION_UWP


def get_uwp_com_mojang_dir():
    """
    UWP版 Minecraft Education Edition の com.mojang フォルダのパスを返します。
    %LOCALAPPDATA% が取得できない場合は例外を投げます。
    """
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        # LOCALAPPDATA が無い環境（Windows以外など）
        raise RuntimeError(
            "環境変数 LOCALAPPDATA が見つかりません。\n"
            "このアプリは Windows 環境専用です。"
        )
    return Path(local_app_data) / "Packages" / MCEE_PACKAGE_NAME / \
        "LocalState" / "games" / "com.mojang"


def get_x64_com_mojang_dir():
    """x64版の com.mojang フォルダ（%APPDATA%\\Minecraft Education Edition\\games\\com.mojang）。"""
    app_data = os.environ.get("APPDATA")
    if not app_data:
        raise RuntimeError(
            "環境変数 APPDATA が見つかりません。\n"
            "このアプリは Windows 環境専用です。"
        )
    return Path(app_data) / "Minecraft Education Edition" / "games" / "com.mojang"


def get_com_mojang_dir():
    """UWP版 Minecraft Education Edition の com.mojang フォルダを返します。"""
    return get_uwp_com_mojang_dir()


def get_skin_packs_dir():
    return get_com_mojang_dir() / "skin_packs"


def get_resource_packs_dir():
    return get_com_mojang_dir() / "resource_packs"

def get_global_resource_packs_path():
    """Minecraft Education のグローバルリソース設定ファイルを返します。"""
    return get_com_mojang_dir() / "minecraftpe" / "global_resource_packs.json"

def load_global_resource_packs():
    """
    global_resource_packs.json を読み込みます。
    未作成の場合は空配列として扱い、壊れている場合は上書きせず例外にします。
    """
    path = get_global_resource_packs_path()
    if not path.exists():
        return []
    data = read_json_with_fallback(path)
    if not isinstance(data, list):
        raise ValueError("global_resource_packs.json の形式が正しくありません（配列ではありません）。")
    # 辞書以外の要素も勝手に消さないため、そのまま保持します。
    return data

def save_global_resource_packs(entries):
    """既存ファイルをバックアップし、同一フォルダへ安全に置き換えて保存します。"""
    if not isinstance(entries, list):
        raise ValueError("保存するグローバルリソース設定が配列ではありません。")
    path = get_global_resource_packs_path()
    ensure_dir(path.parent)
    backup_path = path.with_suffix(path.suffix + ".bak")
    temp_path = path.with_suffix(path.suffix + ".tmp")
    if path.exists():
        shutil.copy2(path, backup_path)
    try:
        with open(temp_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        os.replace(temp_path, path)
    finally:
        try:
            if temp_path.exists():
                temp_path.unlink()
        except Exception:
            pass
    return path


def get_behavior_packs_dir():
    return get_com_mojang_dir() / "behavior_packs"


def get_minecraft_worlds_dir():
    return get_com_mojang_dir() / "minecraftWorlds"


def get_custom_skin_pack_dir():
    """Return the managed pack root (persona for x64, CustomSkin under com.mojang for UWP)."""
    if _ACTIVE_EDITION == EDITION_X64:
        return get_x64_install_dir() / "data" / "skin_packs" / "persona"
    return get_skin_packs_dir() / CUSTOM_SKIN_PACK_NAME


def _skin_pack_backup_root(edition=None):
    """Return an app-owned backup location outside Minecraft's scanned pack folders."""
    edition = edition or _ACTIVE_EDITION
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise RuntimeError("環境変数 LOCALAPPDATA が見つかりません。")
    root = Path(local_app_data) / "MCEE-Util"
    if edition == EDITION_X64:
        root = root / "x64" / "backups"
    else:
        root = root / "backups" / "uwp"
    return root / "skin_packs" / CUSTOM_SKIN_PACK_NAME


def backup_custom_skin_pack(pack_dir=None):
    """Preserve the complete current managed pack in a unique timestamped backup."""
    pack_dir = Path(pack_dir or get_custom_skin_pack_dir())
    if not pack_dir.is_dir():
        return None
    backup_root = _skin_pack_backup_root()
    ensure_dir(backup_root)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_dir = backup_root / stamp
    suffix = 1
    while backup_dir.exists():
        backup_dir = backup_root / f"{stamp}_{suffix}"
        suffix += 1
    shutil.copytree(pack_dir, backup_dir)
    return backup_dir


def _migrate_x64_custom_skin_pack():
    """Copy legacy managed packs directly into persona, preserving a backup before merging."""
    if _ACTIVE_EDITION != EDITION_X64:
        return
    destination = get_custom_skin_pack_dir()
    if (destination / "manifest.json").exists() and (destination / "skins.json").exists():
        return

    legacy_sources = (
        destination / CUSTOM_SKIN_PACK_NAME,
        get_x64_com_mojang_dir() / "skin_packs" / CUSTOM_SKIN_PACK_NAME,
    )
    for source in legacy_sources:
        if not source.is_dir() or source == destination:
            continue
        backup_custom_skin_pack(source)
        if destination.is_dir() and any(destination.iterdir()):
            backup_custom_skin_pack(destination)
        ensure_dir(destination)
        if source.parent == destination:
            for item in source.iterdir():
                target = destination / item.name
                if item.is_dir():
                    shutil.copytree(item, target, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, target)
        else:
            shutil.copytree(source, destination, dirs_exist_ok=True)
        if (destination / "manifest.json").exists() and (destination / "skins.json").exists():
            if source.parent == destination:
                shutil.rmtree(source)
            return


def ensure_dir(path: Path):
    """
    指定フォルダが存在しなければ作成します（親フォルダも含めて作成）。
    """
    path.mkdir(parents=True, exist_ok=True)


def ensure_all_dirs():
    """
    起動時に必要な全フォルダを作成しておきます。
    """
    ensure_dir(get_skin_packs_dir())
    ensure_dir(get_resource_packs_dir())
    ensure_dir(get_behavior_packs_dir())
    ensure_dir(get_minecraft_worlds_dir())


# 汎用ユーティリティ

def new_uuid():
    """新しいUUID文字列を生成します。"""
    return str(uuid.uuid4())


def sanitize_folder_name(name: str):
    """
    フォルダ名として使えない文字を安全な文字に置換します。
    Windowsで使えない文字: \\ / : * ? " < > |
    """
    if not name:
        return "unnamed_pack"
    invalid_chars = '\\/:*?"<>|'
    result = "".join("_" if c in invalid_chars else c for c in name)
    # 前後の空白・ドットを除去（Windowsではフォルダ名末尾のドット/空白がトラブルの元）
    result = result.strip(" .")
    if not result:
        result = "unnamed_pack"
    return result


def unique_dir_path(base_dir: Path, folder_name: str):
    """
    base_dir の中に folder_name というフォルダを作りたいとき、
    既に同名フォルダが存在する場合は _1, _2 ... と連番を付けて
    衝突しないパスを返します。
    """
    candidate = base_dir / folder_name
    if not candidate.exists():
        return candidate
    counter = 1
    while True:
        candidate = base_dir / f"{folder_name}_{counter}"
        if not candidate.exists():
            return candidate
        counter += 1


def open_folder_in_explorer(path: Path):
    """
    エクスプローラーでフォルダを開きます（Windows専用）。
    """
    try:
        os.startfile(str(path))  # Windows専用API
    except AttributeError:
        # os.startfile が無いOS（Windows以外）の場合
        raise RuntimeError("この機能はWindows専用です。")


# CustomSkin パック関連 (manifest.json / skins.json の生成・読み書き)

def create_default_skin_manifest():
    """
    CustomSkin パック用の manifest.json のデフォルト内容を作ります。
    format_version は互換性の高い 1 系のヘッダ構造(module type "skin_pack")を使います。
    """
    return {
        "format_version": 1,
        "header": {
            "name": CUSTOM_SKIN_PACK_NAME,
            "description": f"{CUSTOM_SKIN_PACK_AUTHOR} により管理されるカスタムスキンパック",
            "uuid": new_uuid(),
            "version": [1, 0, 0],
        },
        "modules": [
            {
                "type": "skin_pack",
                "uuid": new_uuid(),
                "version": [1, 0, 0],
            }
        ],
    }


def create_default_skins_json():
    """
    skins.json のデフォルト内容（スキンが1つも無い状態）を作ります。
    """
    return {
        "serialize_name": CUSTOM_SKIN_PACK_NAME,
        "localization_name": CUSTOM_SKIN_PACK_NAME,
        "skins": [],
    }


def migrate_legacy_skin_textures(pack_dir: Path):
    """旧構成の skins フォルダ内のPNGをパックルートへ安全に移行します。"""
    pack_dir = Path(pack_dir)
    legacy_dir = pack_dir / "skins"
    if not legacy_dir.is_dir():
        return 0

    skins_json_path = pack_dir / "skins.json"
    data = None
    try:
        loaded = json.loads(skins_json_path.read_text(encoding="utf-8-sig"))
        if isinstance(loaded, dict):
            data = loaded
    except Exception:
        pass

    moved_count = 0
    changes = {}
    png_files = sorted(
        path for path in legacy_dir.rglob("*")
        if path.is_file() and path.suffix.lower() == ".png"
    )
    if png_files:
        backup_custom_skin_pack(pack_dir)
    for source in png_files:
        relative = source.relative_to(legacy_dir).as_posix()
        destination_name = source.name
        destination = pack_dir / destination_name

        if destination.exists():
            try:
                same = (
                    destination.stat().st_size == source.stat().st_size
                    and hashlib.sha256(destination.read_bytes()).digest()
                    == hashlib.sha256(source.read_bytes()).digest()
                )
            except Exception:
                same = False
            if same:
                source.unlink()
            else:
                counter = 1
                while destination.exists():
                    destination_name = f"{source.stem}_{counter}{source.suffix}"
                    destination = pack_dir / destination_name
                    counter += 1
                shutil.move(str(source), str(destination))
        else:
            shutil.move(str(source), str(destination))

        moved_count += 1
        changes[f"skins/{relative}"] = destination_name
        changes[relative] = destination_name
        changes[source.name] = destination_name

    if data is not None:
        changed = False
        for skin in data.get("skins", []):
            if not isinstance(skin, dict):
                continue
            texture = str(skin.get("texture", "")).replace("\\", "/")
            new_texture = changes.get(texture)
            if new_texture and skin.get("texture") != new_texture:
                skin["texture"] = new_texture
                changed = True
        if changed:
            skins_json_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    directories = sorted(
        (path for path in legacy_dir.rglob("*") if path.is_dir()),
        key=lambda path: len(path.parts),
        reverse=True,
    )
    for directory in directories:
        try:
            directory.rmdir()
        except OSError:
            pass
    try:
        legacy_dir.rmdir()
    except OSError:
        pass
    return moved_count


def ensure_custom_skin_pack():
    """CustomSkinパックを用意し、旧配置のPNGをルートへ自動移行します。"""
    _migrate_x64_custom_skin_pack()
    pack_dir = get_custom_skin_pack_dir()
    pack_preexisted = pack_dir.is_dir()
    if pack_preexisted and (
        not (pack_dir / "manifest.json").exists()
        or not (pack_dir / "skins.json").exists()
    ):
        backup_custom_skin_pack(pack_dir)
    ensure_dir(pack_dir)

    manifest_path = pack_dir / "manifest.json"
    if not manifest_path.exists():
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(create_default_skin_manifest(), f, ensure_ascii=False, indent=2)

    skins_json_path = pack_dir / "skins.json"
    if not skins_json_path.exists():
        with open(skins_json_path, "w", encoding="utf-8") as f:
            json.dump(create_default_skins_json(), f, ensure_ascii=False, indent=2)

    migrate_legacy_skin_textures(pack_dir)
    return pack_dir

def load_skins_json():
    """
    CustomSkin/skins.json を読み込んで dict を返します。
    存在しない/壊れている場合は自動的に作り直します。
    """
    pack_dir = ensure_custom_skin_pack()
    skins_json_path = pack_dir / "skins.json"
    try:
        with open(skins_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if "skins" not in data:
                data["skins"] = []
            return data
    except Exception:
        backup_custom_skin_pack(pack_dir)
        data = create_default_skins_json()
        save_skins_json(data)
        return data


def save_skins_json(data):
    """skins.json を保存します。"""
    pack_dir = get_custom_skin_pack_dir()
    skins_json_path = pack_dir / "skins.json"
    with open(skins_json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def add_skin_to_pack(png_path: Path, display_name=None, geometry="geometry.humanoid.custom", cape_path=None):
    """
    指定されたPNGファイルを CustomSkin パックに追加します。
    display_name: Minecraft内の表示名。未指定ならファイル名ベース。
    geometry: Steve標準腕=geometry.humanoid.custom / Alex細腕=geometry.humanoid.customSlim
    """
    pack_dir = ensure_custom_skin_pack()
    if cape_path:
        cape_path = Path(cape_path)
        if not cape_path.is_file() or cape_path.suffix.lower() != ".png":
            raise ValueError("マント画像はPNG形式のファイルを選択してください。")
    backup_custom_skin_pack(pack_dir)

    skin_base_name = display_name if display_name else png_path.stem
    safe_name = sanitize_folder_name(str(skin_base_name))

    dest_filename = f"{safe_name}.png"
    dest_path = pack_dir / dest_filename
    counter = 1
    while dest_path.exists():
        dest_filename = f"{safe_name}_{counter}.png"
        dest_path = pack_dir / dest_filename
        counter += 1

    shutil.copyfile(str(png_path), str(dest_path))

    data = load_skins_json()
    new_entry = {
        "localization_name": safe_name,
        "geometry": geometry or "geometry.humanoid.custom",
        "texture": dest_filename,
        "type": "free",
    }
    if cape_path:
        new_entry["cape"] = _copy_skin_cape(pack_dir, cape_path)
    data["skins"].append(new_entry)
    save_skins_json(data)

    return new_entry


def add_skins_to_pack(png_paths, geometry="geometry.humanoid.custom"):
    """複数のPNGスキンを1回のバックアップ後にまとめてパックへ追加します。"""
    png_paths = [Path(path) for path in png_paths]
    if not png_paths:
        return []
    for path in png_paths:
        if not path.is_file() or path.suffix.lower() != ".png":
            raise ValueError(f"PNG形式のスキンファイルを確認してください。\n{path}")

    pack_dir = ensure_custom_skin_pack()
    backup_custom_skin_pack(pack_dir)
    data = load_skins_json()
    used_names = {Path(str(skin.get("texture", ""))).name.casefold() for skin in data.get("skins", [])}
    added_entries = []
    copied_paths = []
    try:
        for png_path in png_paths:
            safe_name = sanitize_folder_name(png_path.stem)
            dest_filename = f"{safe_name}.png"
            counter = 1
            while dest_filename.casefold() in used_names or (pack_dir / dest_filename).exists():
                dest_filename = f"{safe_name}_{counter}.png"
                counter += 1
            used_names.add(dest_filename.casefold())

            destination = pack_dir / dest_filename
            shutil.copyfile(png_path, destination)
            copied_paths.append(destination)
            entry = {
                "localization_name": safe_name,
                "geometry": geometry,
                "texture": dest_filename,
                "type": "free",
            }
            data["skins"].append(entry)
            added_entries.append(entry)
        save_skins_json(data)
    except Exception:
        for copied_path in copied_paths:
            try:
                copied_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise
    return added_entries


def set_cape_for_skins(texture_filenames, cape_path=None):
    """選択した複数スキンへ同じマントを設定、または解除します。"""
    pack_dir = ensure_custom_skin_pack()
    data = load_skins_json()
    selected = {Path(name).name for name in texture_filenames if name}
    matching = [
        skin for skin in data.get("skins", [])
        if Path(str(skin.get("texture", ""))).name in selected
    ]
    if not matching:
        return 0

    cape_name = None
    if cape_path:
        cape_path = Path(cape_path)
        if not cape_path.is_file() or cape_path.suffix.lower() != ".png":
            raise ValueError("マント画像はPNG形式のファイルを選択してください。")
        backup_custom_skin_pack(pack_dir)
        cape_name = _copy_skin_cape(pack_dir, cape_path)
    else:
        backup_custom_skin_pack(pack_dir)

    previous_capes = {
        Path(str(skin.get("cape", ""))).name
        for skin in matching
        if skin.get("cape")
    }
    for skin in matching:
        if cape_name:
            skin["cape"] = cape_name
        else:
            skin.pop("cape", None)
    save_skins_json(data)

    referenced_capes = {
        Path(str(skin.get("cape", ""))).name
        for skin in data.get("skins", [])
        if skin.get("cape")
    }
    for previous_cape in previous_capes - referenced_capes:
        cape_file = pack_dir / previous_cape
        if cape_file.is_file():
            cape_file.unlink()
    return len(matching)


def remove_skin_from_pack(texture_filename: str):
    """指定したスキンをパックから削除します。"""
    return remove_skins_from_pack([texture_filename]) > 0


def remove_skins_from_pack(texture_filenames):
    """
    指定した複数スキンを一括削除し、関連ファイルを1回のバックアップ後に片付けます。
    """
    pack_dir = ensure_custom_skin_pack()
    data = load_skins_json()
    selected = {Path(name).name for name in texture_filenames if name}
    removed = [
        skin for skin in data.get("skins", [])
        if Path(str(skin.get("texture", ""))).name in selected
    ]
    if not removed:
        return 0
    new_skins = [skin for skin in data.get("skins", []) if skin not in removed]
    removed_count = len(data.get("skins", [])) - len(new_skins)
    backup_custom_skin_pack(pack_dir)
    data["skins"] = new_skins
    save_skins_json(data)

    referenced_files = {
        Path(str(skin.get(key, ""))).name
        for skin in new_skins
        for key in ("texture", "cape")
        if skin.get(key)
    }
    for skin in removed:
        for key in ("texture", "cape"):
            filename = Path(str(skin.get(key, ""))).name
            if not filename or filename in referenced_files:
                continue
            file_path = pack_dir / filename
            if file_path.is_file():
                file_path.unlink()

    return removed_count


def export_skin_pack_as_mcpack(dest_path: Path):
    """
    CustomSkin パックの中身を .mcpack (ZIP形式) としてエクスポートします。
    ZIP内には CustomSkin フォルダ自体を含めず、manifest.json 等がルートに来るようにします。
    """
    pack_dir = ensure_custom_skin_pack()

    with zipfile.ZipFile(dest_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(pack_dir):
            for filename in files:
                file_path = Path(root) / filename
                # pack_dir からの相対パスを ZIP 内のパスにする
                # (これにより CustomSkin フォルダ自体は含まれない)
                arcname = file_path.relative_to(pack_dir)
                zf.write(str(file_path), str(arcname))


def edit_skin_metadata(texture_filename: str, display_name: str, geometry: str, cape_texture=None):
    """skins.json内の指定スキンの表示名・腕幅モデル・任意のマントを更新します。"""
    pack_dir = ensure_custom_skin_pack()
    data = load_skins_json()
    updated = False
    for skin in data.get("skins", []):
        if skin.get("texture") == texture_filename:
            backup_custom_skin_pack(pack_dir)
            skin["localization_name"] = sanitize_folder_name(display_name) if display_name else skin.get("localization_name", "Skin")
            skin["geometry"] = geometry or "geometry.humanoid.custom"
            if cape_texture is not None:
                skin.pop("cape", None)
                if cape_texture:
                    cape_path = Path(cape_texture)
                    if cape_path.suffix.lower() != ".png":
                        raise ValueError("マント画像はPNG形式を選択してください。")
                    if cape_path.resolve() != (pack_dir / cape_path.name).resolve():
                        cape_name = _copy_skin_cape(pack_dir, cape_path)
                    else:
                        cape_name = cape_path.name
                    skin["cape"] = cape_name
            updated = True
            break
    if updated:
        save_skins_json(data)
    return updated


def _copy_skin_cape(pack_dir: Path, cape_path: Path):
    """Copy a cape PNG into the managed skin pack, choosing a non-conflicting name."""
    cape_path = Path(cape_path)
    if not cape_path.is_file() or cape_path.suffix.lower() != ".png":
        raise ValueError("マント画像はPNG形式のファイルを選択してください。")
    safe_name = sanitize_folder_name(cape_path.stem)
    destination = pack_dir / f"{safe_name}_cape.png"
    counter = 1
    while destination.exists():
        try:
            if destination.read_bytes() == cape_path.read_bytes():
                return destination.name
        except OSError:
            pass
        destination = pack_dir / f"{safe_name}_cape_{counter}.png"
        counter += 1
    shutil.copyfile(cape_path, destination)
    return destination.name


def export_pack_folder_as_mcpack(pack_dir: Path, dest_path: Path):
    """選択したリソース/ビヘイビアパックフォルダを .mcpack として書き出します。"""
    pack_dir = Path(pack_dir)
    if not (pack_dir / "manifest.json").exists():
        raise ValueError("manifest.json がないためエクスポートできません。")
    with zipfile.ZipFile(dest_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in pack_dir.rglob("*"):
            if path.is_file():
                zf.write(path, path.relative_to(pack_dir))
    return dest_path


def update_pack_display_name(pack_dir: Path, new_name: str):
    """manifest.json の header.name を変更します。フォルダ名は安全のため変更しません。"""
    manifest_path = Path(pack_dir) / "manifest.json"
    if not manifest_path.exists():
        raise ValueError("manifest.json が見つかりません。")
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    manifest.setdefault("header", {})["name"] = new_name
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    return True


def create_backup_zip(dest_path: Path):
    """skin_packs/resource_packs/behavior_packs をまとめてZIPバックアップします。"""
    ensure_all_dirs()
    targets = [
        ("skin_packs", get_skin_packs_dir()),
        ("resource_packs", get_resource_packs_dir()),
        ("behavior_packs", get_behavior_packs_dir()),
        ("minecraftWorlds", get_minecraft_worlds_dir()),
    ]
    with zipfile.ZipFile(dest_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root_name, src_dir in targets:
            if not src_dir.exists():
                continue
            for path in src_dir.rglob("*"):
                if path.is_file():
                    zf.write(path, Path(root_name) / path.relative_to(src_dir))
    return dest_path


def restore_backup_zip(backup_path: Path):
    """create_backup_zipで作成したZIPから各パックフォルダを復元します。既存内容は置き換えます。"""
    ensure_all_dirs()
    com_mojang = get_com_mojang_dir()
    with tempfile.TemporaryDirectory(prefix="mcee_restore_") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        with zipfile.ZipFile(backup_path, "r") as zf:
            safe_extract_zip(zf, tmp_dir)
        for name in ("skin_packs", "resource_packs", "behavior_packs", "minecraftWorlds"):
            src = tmp_dir / name
            if src.exists():
                dest = com_mojang / name
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(src, dest)
    return True


# リソースパック / ビヘイビアパック 共通の manifest 読み取り処理

def resolve_pack_localized_name(pack_dir: Path, manifest: dict):
    """Resolve a manifest header name such as pack.name from the pack's texts files."""
    header = manifest.get("header", {})
    name = str(header.get("name") or pack_dir.name)
    if not name.startswith("pack."):
        return name

    texts_dir = Path(pack_dir) / "texts"
    languages = []
    languages_path = texts_dir / "languages.json"
    if languages_path.is_file():
        try:
            values = json.loads(languages_path.read_text(encoding="utf-8-sig"))
            if isinstance(values, list):
                languages.extend(str(value) for value in values)
        except (OSError, ValueError):
            pass
    if not languages:
        languages = sorted(path.stem for path in texts_dir.glob("*.lang"))

    preferred = "ja_JP" if I18N.language == LANGUAGE_JAPANESE else "en_US"
    candidates = [preferred]
    candidates.extend(language for language in languages if language not in candidates)
    for language in candidates:
        lang_path = texts_dir / f"{language}.lang"
        try:
            lines = lang_path.read_text(encoding="utf-8-sig").splitlines()
        except OSError:
            continue
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key.strip() == name and value.strip():
                return value.strip()
    return name


def read_manifest_info(pack_dir: Path):
    """
    指定フォルダ内の manifest.json を読み込み、パックの情報を辞書で返します。
    情報が取得できない項目は "不明" や空文字で埋めます。

    戻り値の例:
        {
            "name": "MyPack",
            "uuid": "xxxx-xxxx-...",
            "version": "1.0.0",
            "module_type": "resources",
            "has_icon": True,
            "folder": Path(...),
        }
    """
    manifest_path = pack_dir / "manifest.json"
    info = {
        "name": pack_dir.name,
        "uuid": "不明",
        "version": "不明",
        "module_type": "不明",
        "has_icon": (pack_dir / "pack_icon.png").exists(),
        "folder": pack_dir,
    }

    if not manifest_path.exists():
        return info

    try:
        manifest = read_json_with_fallback(manifest_path)
    except Exception:
        # manifest.json が壊れている場合はデフォルト情報のみ返す
        return info

    header = manifest.get("header", {})
    if "name" in header:
        info["name"] = resolve_pack_localized_name(pack_dir, manifest)
    if "uuid" in header:
        info["uuid"] = str(header["uuid"])
    if "version" in header:
        version = header["version"]
        if isinstance(version, list):
            info["version"] = ".".join(str(v) for v in version)
        else:
            info["version"] = str(version)

    module_type = determine_module_type(manifest)
    if module_type:
        info["module_type"] = str(module_type)

    return info


def list_packs_in_dir(base_dir: Path):
    """
    指定フォルダ配下にある各パック（サブフォルダ）の情報一覧を返します。
    manifest.json が無いサブフォルダは無視します。
    """
    results = []
    if not base_dir.exists():
        return results

    for entry in sorted(base_dir.iterdir()):
        if entry.is_dir() and (entry / "manifest.json").exists():
            results.append(read_manifest_info(entry))

    return results


# .mcpack / .mcaddon の読み込み・インストール処理

def strip_json_comments_and_trailing_commas(text: str):
    """
    Minecraft/Bedrock の manifest.json で見かける JSONC 風の記述を標準JSONへ寄せます。

    対応:
    - 行コメント // ...
    - ブロックコメント /* ... */
    - 末尾カンマ

    注意:
    - 文字列内の //、/* */、URL、エスケープ文字はコメント扱いしません。
    """
    result = []
    i = 0
    n = len(text)
    in_string = False
    quote = ""
    escape = False

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if in_string:
            result.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == quote:
                in_string = False
            i += 1
            continue

        if ch in ('"', "'"):
            # JSONとしてはダブルクォートだけが正規ですが、コメント除去時は安全のため
            # シングルクォート内も文字列として扱います。
            in_string = True
            quote = ch
            result.append(ch)
            i += 1
            continue

        if ch == "/" and nxt == "/":
            # 行コメントを改行まで読み飛ばす。改行は残して行番号を保ちます。
            i += 2
            while i < n and text[i] not in "\r\n":
                i += 1
            continue

        if ch == "/" and nxt == "*":
            # ブロックコメントを読み飛ばす。改行は残します。
            i += 2
            while i < n - 1:
                if text[i] == "*" and text[i + 1] == "/":
                    i += 2
                    break
                if text[i] in "\r\n":
                    result.append(text[i])
                i += 1
            continue

        result.append(ch)
        i += 1

    cleaned = "".join(result)

    # オブジェクト/配列の閉じ直前にある末尾カンマを削除する。
    # 文字列内を避けるため、もう一度状態を見ながら処理します。
    result = []
    i = 0
    n = len(cleaned)
    in_string = False
    quote = ""
    escape = False
    while i < n:
        ch = cleaned[i]
        if in_string:
            result.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == quote:
                in_string = False
            i += 1
            continue

        if ch in ('"', "'"):
            in_string = True
            quote = ch
            result.append(ch)
            i += 1
            continue

        if ch == ",":
            j = i + 1
            while j < n and cleaned[j] in " \t\r\n":
                j += 1
            if j < n and cleaned[j] in "}]":
                i += 1
                continue

        result.append(ch)
        i += 1

    return "".join(result)


def read_json_with_fallback(path: Path):
    """UTF-8 BOM / コメント付き manifest.json(JSONC風) をなるべく読み込みます。"""
    last_error = None
    for enc in ("utf-8-sig", "utf-8", "cp932"):
        try:
            text = Path(path).read_text(encoding=enc)
        except Exception as e:
            last_error = e
            continue

        # まず正規JSONとして読む。通常の manifest はこの経路でそのまま通す。
        try:
            return json.loads(text)
        except Exception as e:
            last_error = e

        # Minecraft 側で許容されることがある // や /* */ コメント、末尾カンマを除去して再試行。
        try:
            cleaned = strip_json_comments_and_trailing_commas(text)
            return json.loads(cleaned)
        except Exception as e:
            last_error = e

    raise last_error or ValueError("JSONを読み込めませんでした。")


def is_ignored_pack_path(path: Path):
    """macOS生成物や一時フォルダ配下の manifest を除外します。"""
    ignored_names = {"__MACOSX", ".git", ".svn", ".hg", "node_modules", "cache"}
    return any(part in ignored_names or part.startswith(".") for part in path.parts)


def find_manifest_files_recursive(extract_dir: Path):
    """manifest.json / Manifest.json を再帰的に探します。"""
    files = []
    for path in sorted(extract_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name.lower() != "manifest.json":
            continue
        try:
            rel_parent = path.parent.relative_to(extract_dir)
        except Exception:
            rel_parent = path.parent
        if is_ignored_pack_path(rel_parent):
            continue
        files.append(path)
    return files


def find_manifests_in_extracted(extract_dir: Path):
    """
    展開済みフォルダの中から manifest.json を広めに探します。

    対応範囲:
    - ZIP直下に manifest.json がある単体パック
    - 1階層下に manifest.json がある一般的な .mcaddon
    - packs/BP/manifest.json のような深い階層
    - Manifest.json など大文字小文字違い
    - UTF-8 BOM付き manifest

    戻り値: [(manifest.json があるフォルダのPath, manifestの中身dict), ...]
    """
    found = []
    seen_dirs = set()

    for manifest_path in find_manifest_files_recursive(extract_dir):
        pack_dir = manifest_path.parent
        try:
            resolved = pack_dir.resolve()
            if resolved in seen_dirs:
                continue
            manifest = read_json_with_fallback(manifest_path)
            if not isinstance(manifest, dict):
                continue
            # header/modules のどちらも無い JSON は Bedrock パック manifest とみなさない
            if "header" not in manifest and "modules" not in manifest:
                continue
            found.append((pack_dir, manifest))
            seen_dirs.add(resolved)
        except Exception:
            continue

    # 浅い階層から順に処理する。複数パック入りの場合も安定して表示されるようにする。
    found.sort(key=lambda item: (len(item[0].relative_to(extract_dir).parts) if item[0] != extract_dir else 0, str(item[0]).lower()))
    return found


def get_manifest_module_types(manifest: dict):
    """manifest.json の modules[].type を順序を維持して取得します。"""
    types = []
    modules = manifest.get("modules", [])
    if isinstance(modules, list):
        for module in modules:
            if isinstance(module, dict):
                mtype = module.get("type")
                if mtype:
                    types.append(str(mtype))
    return types


def determine_module_type(manifest: dict):
    """
    manifest.json からインストール先を判定します。

    Bedrock/Education のスクリプト型ビヘイビアパックでは modules[0].type が "script"、
    modules[1].type が "data" になることがあります。この場合はビヘイビアパックとして扱います。
    """
    types = get_manifest_module_types(manifest)
    if "resources" in types:
        return "resources"
    if "data" in types or "script" in types:
        return "data"
    if types:
        return types[0]
    return None


def windows_extended_path(path):
    """WindowsのMAX_PATH制限を避けるため、絶対パスを拡張パス形式へ変換します。"""
    value = os.path.abspath(os.fspath(path))
    prefix = "\\\\?\\"
    if os.name != "nt" or value.startswith(prefix):
        return value
    if value.startswith("\\\\"):
        return prefix + "UNC\\" + value.lstrip("\\")
    return prefix + value


def copytree_long_path(source_dir: Path, dest_dir: Path, progress_callback=None):
    """深いtexture階層を含むパックをWindows上でもコピーします。"""
    source = windows_extended_path(source_dir)
    destination = windows_extended_path(dest_dir)
    if os.path.exists(destination):
        raise FileExistsError(os.fspath(dest_dir))
    os.makedirs(destination, exist_ok=False)
    total_size = 0
    if progress_callback is not None:
        for current_root, _dir_names, file_names in os.walk(source):
            for file_name in file_names:
                try:
                    total_size += os.path.getsize(os.path.join(current_root, file_name))
                except OSError:
                    pass
    copied_size = 0
    last_percent = -1

    def report_progress():
        nonlocal last_percent
        percent = int(copied_size * 100 / total_size) if total_size else 100
        if progress_callback is not None and percent != last_percent:
            progress_callback(percent)
            last_percent = percent

    report_progress()
    try:
        for current_root, dir_names, file_names in os.walk(source):
            relative = os.path.relpath(current_root, source)
            target_root = destination if relative == "." else os.path.join(destination, relative)
            os.makedirs(target_root, exist_ok=True)
            for dir_name in dir_names:
                os.makedirs(os.path.join(target_root, dir_name), exist_ok=True)
            for file_name in file_names:
                source_file = os.path.join(current_root, file_name)
                target_file = os.path.join(target_root, file_name)
                if os.path.islink(source_file):
                    raise ValueError(f"シンボリックリンクは読み込めません: {file_name}")
                if progress_callback is not None:
                    with open(source_file, "rb") as source_stream, open(target_file, "wb") as target_stream:
                        while chunk := source_stream.read(1024 * 1024):
                            target_stream.write(chunk)
                            copied_size += len(chunk)
                            report_progress()
                else:
                    shutil.copyfile(source_file, target_file)
                try:
                    shutil.copystat(source_file, target_file)
                except Exception:
                    pass
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise
    return Path(dest_dir)


def safe_extract_zip(zf: zipfile.ZipFile, dest_dir: Path, members=None, progress_callback=None):
    """Zip Slipを防ぎ、Windowsの長い展開先パスにも対応します。"""
    dest_dir = Path(dest_dir).resolve()
    os.makedirs(windows_extended_path(dest_dir), exist_ok=True)
    members = list(zf.infolist() if members is None else members)
    total_size = sum(info.file_size for info in members if not info.is_dir())
    completed_size = 0
    last_percent = -1

    def report_progress():
        nonlocal last_percent
        percent = int(completed_size * 100 / total_size) if total_size else 100
        if progress_callback is not None and percent != last_percent:
            progress_callback(percent)
            last_percent = percent

    report_progress()
    for info in members:
        normalized_name = info.filename.replace("\\", "/")
        target = (dest_dir / normalized_name).resolve()
        try:
            target.relative_to(dest_dir)
        except ValueError:
            raise ValueError("パック内に不正なファイルパスが含まれています。")
        if info.is_dir() or normalized_name.endswith("/"):
            os.makedirs(windows_extended_path(target), exist_ok=True)
            continue
        os.makedirs(windows_extended_path(target.parent), exist_ok=True)
        with zf.open(info, "r") as source, open(windows_extended_path(target), "wb") as output:
            while chunk := source.read(1024 * 1024):
                output.write(chunk)
                completed_size += len(chunk)
                report_progress()
    if total_size == 0:
        report_progress()



def install_pack_from_folder(source_dir: Path, manifest: dict, module_type: str, progress_callback=None):
    """
    展開済みの1パック分のフォルダを、正式な resource_packs / behavior_packs に
    フォルダごとコピー（インストール）します。

    - フォルダ名は manifest.json の header.name をベースにする
    - 同名フォルダがあれば連番を付けて衝突回避する
    """
    if module_type == "resources":
        target_base_dir = get_resource_packs_dir()
    elif module_type == "data":
        target_base_dir = get_behavior_packs_dir()
    else:
        raise ValueError(f"不明なパック種別です: {module_type}")

    ensure_dir(target_base_dir)

    header = manifest.get("header", {})
    pack_name = resolve_pack_localized_name(source_dir, manifest)
    folder_name = sanitize_folder_name(str(pack_name))

    dest_dir = unique_dir_path(target_base_dir, folder_name)

    try:
        copytree_long_path(source_dir, dest_dir, progress_callback=progress_callback)
    except Exception as exc:
        raise RuntimeError(
            "パック内のファイルをコピーできませんでした。長いパスやアクセス権を確認してください。\n"
            f"コピー元: {source_dir}\nコピー先: {dest_dir}\n詳細: {exc}"
        ) from exc

    return dest_dir, module_type


def find_nested_archives(root_dir: Path):
    """指定フォルダ内に含まれる .mcpack / .mcaddon / .zip ファイルを再帰的に探します。"""
    archives = []
    for path in sorted(root_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name.startswith(".") or "__MACOSX" in path.parts:
            continue
        if path.suffix.lower() in (".mcpack", ".mcaddon", ".zip"):
            archives.append(path)
    return archives


def install_mcpack_or_mcaddon(archive_path: Path, _depth=0, _max_depth=5, progress_callback=None):
    """
    .mcpack または .mcaddon ファイルを読み込み、中身を解析して
    resource_packs / behavior_packs に自動振り分けしてインストールします。
    さらに、外側の .mcpack/.mcaddon の中に別の .mcpack/.mcaddon が入っている形式にも対応します。
    """
    if _depth > _max_depth:
        raise ValueError("ネストされたパックファイルが深すぎるため、安全のため読み込みを中止しました。")

    results = []
    with tempfile.TemporaryDirectory(prefix="mcee_util_") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        try:
            with zipfile.ZipFile(archive_path, "r") as zf:
                safe_extract_zip(zf, tmp_dir, progress_callback=progress_callback)
        except zipfile.BadZipFile:
            raise ValueError(
                "このファイルは正しいZIP(.mcpack/.mcaddon)形式ではありません。\n"
                "ファイルが壊れている可能性があります。"
            )

        manifests = find_manifests_in_extracted(tmp_dir)

        if manifests:
            for pack_dir, manifest in manifests:
                header = manifest.get("header", {})
                pack_name = resolve_pack_localized_name(pack_dir, manifest)
                module_type = determine_module_type(manifest)

                if module_type not in ("resources", "data"):
                    results.append({
                        "name": pack_name,
                        "module_type": module_type,
                        "raw_module_types": ",".join(get_manifest_module_types(manifest)),
                        "dest": None,
                        "installed": False,
                    })
                    continue

                dest_dir, mtype = install_pack_from_folder(
                    pack_dir, manifest, module_type, progress_callback=progress_callback,
                )
                results.append({
                    "name": pack_name,
                    "module_type": mtype,
                    "raw_module_types": ",".join(get_manifest_module_types(manifest)),
                    "dest": dest_dir,
                    "installed": True,
                })
            return results

        # 外側自体にmanifest.jsonが無い場合、内部に .mcpack / .mcaddon が入っている形式として処理します。
        nested_archives = find_nested_archives(tmp_dir)
        if nested_archives:
            for nested_archive in nested_archives:
                nested_results = install_mcpack_or_mcaddon(
                    nested_archive, _depth=_depth + 1, _max_depth=_max_depth,
                    progress_callback=progress_callback,
                )
                results.extend(nested_results)
            return results

        raise ValueError(
            "manifest.json が見つかりませんでした。\n"
            "選択したファイルが正しいパックファイルか確認してください。"
        )


def preview_mcpack_or_mcaddon(archive_path: Path, _depth=0, _max_depth=5, progress_callback=None):
    """
    .mcpack / .mcaddon の中身をインストールせずに解析します。
    外側の .mcpack/.mcaddon の中に別の .mcpack/.mcaddon が入っている形式にも対応します。
    戻り値: [{"name": str, "module_type": str|None, "pack_dir": str}, ...]
    """
    if _depth > _max_depth:
        raise ValueError("ネストされたパックファイルが深すぎるため、安全のためプレビューを中止しました。")

    results = []
    with tempfile.TemporaryDirectory(prefix="mcee_preview_") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        try:
            with zipfile.ZipFile(archive_path, "r") as zf:
                safe_extract_zip(zf, tmp_dir, progress_callback=progress_callback)
        except zipfile.BadZipFile:
            raise ValueError(
                "このファイルは正しいZIP(.mcpack/.mcaddon)形式ではありません。\n"
                "ファイルが壊れている可能性があります。"
            )

        manifests = find_manifests_in_extracted(tmp_dir)
        if manifests:
            for pack_dir, manifest in manifests:
                header = manifest.get("header", {})
                results.append({
                    "name": resolve_pack_localized_name(pack_dir, manifest),
                    "module_type": determine_module_type(manifest),
                    "raw_module_types": ",".join(get_manifest_module_types(manifest)),
                    "version": ".".join(map(str, header.get("version", []))) if isinstance(header.get("version"), list) else str(header.get("version", "不明")),
                    "uuid": header.get("uuid", "不明"),
                    "pack_dir": str(pack_dir.relative_to(tmp_dir)) if pack_dir != tmp_dir else ".",
                    "source_archive": archive_path.name,
                })
            return results

        nested_archives = find_nested_archives(tmp_dir)
        if nested_archives:
            for nested_archive in nested_archives:
                nested_results = preview_mcpack_or_mcaddon(
                    nested_archive, _depth=_depth + 1, _max_depth=_max_depth,
                    progress_callback=progress_callback,
                )
                for item in nested_results:
                    item["source_archive"] = f"{archive_path.name} > {item.get('source_archive', nested_archive.name)}"
                results.extend(nested_results)
            return results

        raise ValueError(
            "manifest.json が見つかりませんでした。\n"
            "選択したファイルが正しいパックファイルか確認してください。"
        )


# ワールド管理関連

def read_world_name(world_dir: Path):
    """ワールドフォルダ内の levelname.txt を優先してワールド名を取得します。"""
    levelname_path = world_dir / "levelname.txt"
    if levelname_path.exists():
        try:
            name = levelname_path.read_text(encoding="utf-8", errors="ignore").strip()
            if name:
                return name
        except Exception:
            pass
    return world_dir.name


def is_world_dir(path: Path):
    """Bedrock/Educationのワールドフォルダらしいかを簡易判定します。"""
    return path.is_dir() and ((path / "level.dat").exists() or (path / "levelname.txt").exists() or (path / "db").exists())


def folder_size_bytes(path: Path):
    """フォルダサイズを概算します。"""
    total = 0
    try:
        for p in path.rglob("*"):
            if p.is_file():
                try:
                    total += p.stat().st_size
                except Exception:
                    pass
    except Exception:
        pass
    return total


def format_size(num_bytes: int):
    """バイト数を読みやすい文字列にします。"""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024


def list_worlds_in_dir(base_dir: Path, calculate_size=True):
    """minecraftWorlds 配下のワールド一覧を取得します。"""
    results = []
    if not base_dir.exists():
        return results
    for entry in sorted(base_dir.iterdir()):
        if not is_world_dir(entry):
            continue
        try:
            modified = datetime.fromtimestamp(entry.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        except Exception:
            modified = "不明"
        icon = None
        for icon_name in ("world_icon.jpeg", "world_icon.jpg", "world_icon.png", "world_icon.webp"):
            if (entry / icon_name).exists():
                icon = entry / icon_name
                break
        results.append({
            "name": read_world_name(entry),
            "folder": entry,
            "folder_name": entry.name,
            "modified": modified,
            "size": format_size(folder_size_bytes(entry)) if calculate_size else None,
            "icon": icon,
        })
    return results


def list_recent_worlds(limit=5):
    """ホーム画面用に、更新が新しい順のワールドを軽量に取得します（サイズ計算はしません）。"""
    base = get_minecraft_worlds_dir()
    items = []
    if not base.exists():
        return items
    for entry in base.iterdir():
        try:
            if not is_world_dir(entry):
                continue
            level_dat = entry / "level.dat"
            mtime = level_dat.stat().st_mtime if level_dat.exists() else entry.stat().st_mtime
            icon = None
            for icon_name in ("world_icon.jpeg", "world_icon.jpg", "world_icon.png", "world_icon.webp"):
                if (entry / icon_name).exists():
                    icon = entry / icon_name
                    break
            items.append({
                "name": read_world_name(entry),
                "folder": entry,
                "mtime": mtime,
                "modified": datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M"),
                "icon": icon,
            })
        except Exception:
            continue
    items.sort(key=lambda item: item["mtime"], reverse=True)
    return items[:limit]


def find_imported_world_root(extract_dir: Path):
    """展開済み .mcworld から実際のワールドルートを探します。"""
    if is_world_dir(extract_dir):
        return extract_dir
    candidates = [p for p in extract_dir.iterdir() if is_world_dir(p)]
    if len(candidates) == 1:
        return candidates[0]
    # 少し深い階層まで探す。複数見つかった場合は最初を使わずエラーにする。
    candidates = [p for p in extract_dir.rglob("*") if is_world_dir(p)]
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise ValueError("ワールドデータ(level.dat / levelname.txt / db)が見つかりませんでした。")
    raise ValueError("複数のワールドらしきフォルダが見つかりました。単一ワールドの .mcworld を選択してください。")


def import_mcworld(archive_path: Path, progress_callback=None):
    """.mcworld を minecraftWorlds にインポートします。"""
    ensure_dir(get_minecraft_worlds_dir())
    with tempfile.TemporaryDirectory(prefix="mcee_world_import_") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        try:
            with zipfile.ZipFile(archive_path, "r") as zf:
                safe_extract_zip(zf, tmp_dir, progress_callback=progress_callback)
        except zipfile.BadZipFile:
            raise ValueError("このファイルは正しい .mcworld / ZIP 形式ではありません。")
        world_root = find_imported_world_root(tmp_dir)
        world_name = read_world_name(world_root) or archive_path.stem
        dest_name = sanitize_folder_name(world_name) or sanitize_folder_name(archive_path.stem)
        dest_dir = unique_dir_path(get_minecraft_worlds_dir(), dest_name)
        copytree_long_path(world_root, dest_dir, progress_callback=progress_callback)
        return dest_dir


def export_world_as_mcworld(world_dir: Path, dest_path: Path):
    """ワールドフォルダを .mcworld として書き出します。"""
    world_dir = Path(world_dir)
    if not is_world_dir(world_dir):
        raise ValueError("選択したフォルダはワールドとして認識できません。")
    with zipfile.ZipFile(dest_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in world_dir.rglob("*"):
            if path.is_file():
                zf.write(path, path.relative_to(world_dir))
    return dest_path


# CustomCape リソースパック生成

CUSTOM_CAPE_PACK_NAME = "CustomCape"
CUSTOM_CAPE_PACK_AUTHOR = "MCEE Util"
CAPE_TEXTURE_RELATIVE_PATH = Path("textures") / "entity" / "frameb1.png"
CAPE_TEXTURE_WIDTH = 64
CAPE_TEXTURE_HEIGHT = 32


def get_custom_cape_pack_dir():
    """CustomCape リソースパックの保存先フォルダを返します。"""
    return get_resource_packs_dir() / CUSTOM_CAPE_PACK_NAME


def is_valid_png_file(path: Path):
    """PNGファイルかどうかを軽く検証します。"""
    path = Path(path)
    if not path.exists() or not path.is_file():
        return False
    try:
        with open(path, "rb") as f:
            return f.read(8) == b"\x89PNG\r\n\x1a\n"
    except Exception:
        return False


def get_image_size(path: Path):
    """Pillow が利用できる場合だけ画像サイズを返します。"""
    if not HAS_PILLOW:
        return None
    try:
        with Image.open(path) as img:
            return img.size
    except Exception:
        return None


def normalize_cape_subpack_items(items):
    """GUIから渡されたマント画像一覧を、安全な subpack 定義へ変換します。"""
    normalized = []
    for index, item in enumerate(items or [], start=1):
        texture_path = Path(item.get("texture_path", ""))
        display_name = str(item.get("display_name") or texture_path.stem or f"Cape {index}").strip()
        folder_name = f"cape_{index:02d}"
        normalized.append({
            "folder_name": folder_name,
            "display_name": display_name,
            "texture_path": texture_path,
        })
    return normalized


def read_json_file_safely(path: Path):
    """JSONを安全に読み込みます。失敗時は空dictを返します。"""
    try:
        if Path(path).exists():
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        pass
    return {}


def load_custom_cape_items_from_pack(pack_dir: Path = None):
    """既存の CustomCape からサブパック内のマント画像一覧を読み込みます。"""
    pack_dir = Path(pack_dir) if pack_dir else get_custom_cape_pack_dir()
    manifest = read_json_file_safely(pack_dir / "manifest.json")
    subpacks = manifest.get("subpacks", []) if isinstance(manifest.get("subpacks", []), list) else []
    items = []
    for index, subpack in enumerate(subpacks, start=1):
        if not isinstance(subpack, dict):
            continue
        folder_name = subpack.get("folder_name") or f"cape_{index:02d}"
        texture_path = pack_dir / "subpacks" / folder_name / CAPE_TEXTURE_RELATIVE_PATH
        if texture_path.exists() and is_valid_png_file(texture_path):
            items.append({
                "display_name": subpack.get("name") or folder_name,
                "texture_path": str(texture_path),
            })
    if not items:
        root_texture = pack_dir / CAPE_TEXTURE_RELATIVE_PATH
        if root_texture.exists() and is_valid_png_file(root_texture):
            items.append({"display_name": "Cape 1", "texture_path": str(root_texture)})
    return items


def remove_old_cape_subpack_folders(pack_dir: Path):
    """CustomCape が管理する cape_XX サブパックだけを削除します。"""
    subpacks_dir = Path(pack_dir) / "subpacks"
    if not subpacks_dir.exists():
        return
    for child in subpacks_dir.iterdir():
        if child.is_dir() and re.fullmatch(r"cape_\d+", child.name):
            shutil.rmtree(child)


def create_cape_manifest(subpack_items, existing_manifest=None):
    """CustomCape の manifest.json 内容を作成します。既存UUIDは維持します。"""
    existing_manifest = existing_manifest if isinstance(existing_manifest, dict) else {}
    existing_header = existing_manifest.get("header", {}) if isinstance(existing_manifest.get("header", {}), dict) else {}
    existing_modules = existing_manifest.get("modules", []) if isinstance(existing_manifest.get("modules", []), list) else []
    existing_module = existing_modules[0] if existing_modules and isinstance(existing_modules[0], dict) else {}
    manifest = {
        "format_version": 2,
        "header": {
            "name": CUSTOM_CAPE_PACK_NAME,
            "description": f"{CUSTOM_CAPE_PACK_AUTHOR} generated cape resource pack",
            "uuid": existing_header.get("uuid") or new_uuid(),
            "version": existing_header.get("version") or [1, 0, 0],
            "min_engine_version": existing_header.get("min_engine_version") or [1, 13, 0],
        },
        "modules": [
            {
                "type": "resources",
                "uuid": existing_module.get("uuid") or new_uuid(),
                "version": existing_module.get("version") or [1, 0, 0],
            }
        ],
    }
    if subpack_items:
        manifest["subpacks"] = [
            {
                "folder_name": item["folder_name"],
                "name": item["display_name"],
                "memory_tier": 0,
            }
            for item in subpack_items
        ]
    return manifest


def create_cape_player_entity_json():
    """
    プレイヤー本体の既定描画を壊さず、最後にマント用 render controller だけを追加します。
    minimal entity だとスキン本体が描画されない環境があるため、通常の player 描画用 controller を明示します。
    """
    return {
        "format_version": "1.10.0",
        "minecraft:client_entity": {
            "description": {
                "identifier": "minecraft:player",
                "materials": {
                    "default": "entity_alphatest",
                    "cape": "entity_alphatest",
                    "animated": "player_animated",
                },
                "textures": {
                    "default": "textures/entity/steve",
                    "cape": "textures/entity/cape_invisible",
                    "frameb1": "textures/entity/frameb1",
                },
                "geometry": {
                    "default": "geometry.humanoid.custom",
                    "cape": "geometry.custom",
                    "custom": "geometry.custom",
                },
                "scripts": {
                    "scale": "0.9375",
                    "initialize": [
                        "variable.is_holding_right = 0.0;",
                        "variable.is_blinking = 0.0;",
                        "variable.last_blink_time = 0.0;",
                        "variable.hand_bob = 0.0;",
                    ],
                    "pre_animation": [
                        "variable.helmet_layer_visible = 1.0;",
                        "variable.leg_layer_visible = 1.0;",
                        "variable.boot_layer_visible = 1.0;",
                        "variable.chest_layer_visible = 1.0;",
                        "variable.attack_body_rot_y = Math.sin(360*Math.sqrt(variable.attack_time)) * 5.0;",
                        "variable.tcos0 = (math.cos(query.modified_distance_moved * 38.17) * query.modified_move_speed / variable.gliding_speed_value) * 57.3;",
                        "variable.first_person_rotation_factor = math.sin((1 - variable.attack_time) * 180.0);",
                        "variable.hand_bob = query.life_time < 0.01 ? 0.0 : variable.hand_bob + ((query.is_on_ground && query.is_alive ? math.clamp(math.sqrt(math.pow(query.position_delta(0), 2.0) + math.pow(query.position_delta(2), 2.0)), 0.0, 0.1) : 0.0) - variable.hand_bob) * 0.02;",
                        "variable.map_angle = math.clamp(1 - variable.player_x_rotation / 45.1, 0.0, 1.0);",
                        "variable.item_use_normalized = query.main_hand_item_use_duration / query.main_hand_item_max_duration;",
                    ],
                },
                "animations": {
                    "root": "controller.animation.player.root",
                    "base_controller": "controller.animation.player.base",
                    "hudplayer": "controller.animation.player.hudplayer",
                    "humanoid_base_pose": "animation.humanoid.base_pose",
                    "look_at_target": "controller.animation.humanoid.look_at_target",
                    "look_at_target_ui": "animation.player.look_at_target.ui",
                    "look_at_target_default": "animation.humanoid.look_at_target.default",
                    "look_at_target_gliding": "animation.humanoid.look_at_target.gliding",
                    "look_at_target_swimming": "animation.humanoid.look_at_target.swimming",
                    "look_at_target_inverted": "animation.player.look_at_target.inverted",
                    "cape": "animation.player.cape",
                    "move.arms": "animation.player.move.arms",
                    "move.legs": "animation.player.move.legs",
                    "swimming": "animation.player.swim",
                    "swimming.legs": "animation.player.swim.legs",
                    "riding.arms": "animation.player.riding.arms",
                    "riding.legs": "animation.player.riding.legs",
                    "holding": "animation.player.holding",
                    "brandish_spear": "animation.humanoid.brandish_spear",
                    "charging": "animation.humanoid.charging",
                    "attack.positions": "animation.player.attack.positions",
                    "attack.rotations": "animation.player.attack.rotations",
                    "sneaking": "animation.player.sneaking",
                    "bob": "animation.player.bob",
                    "damage_nearby_mobs": "animation.humanoid.damage_nearby_mobs",
                    "fishing_rod": "animation.humanoid.fishing_rod",
                    "use_item_progress": "animation.humanoid.use_item_progress",
                    "skeleton_attack": "animation.skeleton.attack",
                    "sleeping": "animation.player.sleeping",
                    "first_person_base_pose": "animation.player.first_person.base_pose",
                    "first_person_empty_hand": "animation.player.first_person.empty_hand",
                    "first_person_swap_item": "animation.player.first_person.swap_item",
                    "first_person_attack_controller": "controller.animation.player.first_person_attack",
                    "first_person_attack_rotation": "animation.player.first_person.attack_rotation",
                    "first_person_vr_attack_rotation": "animation.player.first_person.vr_attack_rotation",
                    "first_person_walk": "animation.player.first_person.walk",
                    "first_person_map_controller": "controller.animation.player.first_person_map",
                    "first_person_map_hold": "animation.player.first_person.map_hold",
                    "first_person_map_hold_attack": "animation.player.first_person.map_hold_attack",
                    "first_person_map_hold_off_hand": "animation.player.first_person.map_hold_off_hand",
                    "first_person_map_hold_main_hand": "animation.player.first_person.map_hold_main_hand",
                    "first_person_crossbow_equipped": "animation.player.first_person.crossbow_equipped",
                    "third_person_crossbow_equipped": "animation.player.crossbow_equipped",
                    "third_person_bow_equipped": "animation.player.bow_equipped",
                    "crossbow_hold": "animation.player.crossbow_hold",
                    "crossbow_controller": "controller.animation.player.crossbow",
                    "shield_block_main_hand": "animation.player.shield_block_main_hand",
                    "shield_block_off_hand": "animation.player.shield_block_off_hand",
                    "blink": "controller.animation.persona.blink",
                },
                "render_controllers": [
                    {"controller.render.player.first_person": "variable.is_first_person"},
                    {"controller.render.player.third_person": "!variable.is_first_person && !variable.map_face_icon"},
                    {"controller.render.player.map": "variable.map_face_icon"},
                    {"controller.render.cape": "query.armor_texture_slot(1) != 5 && !variable.is_first_person && !variable.map_face_icon"},
                ],
                "enable_attachables": True,
            }
        },
    }


def create_cape_geometry_json():
    """背中に薄い板状のマントを追加する geometry JSON を作成します。"""
    return {
        "format_version": "1.12.0",
        "minecraft:geometry": [
            {
                "description": {
                    "identifier": "geometry.custom",
                    "texture_width": CAPE_TEXTURE_WIDTH,
                    "texture_height": CAPE_TEXTURE_HEIGHT,
                    "visible_bounds_width": 2,
                    "visible_bounds_height": 3.5,
                    "visible_bounds_offset": [0, 1.25, 0],
                },
                "bones": [
                    {"name": "root", "pivot": [0, 0, 0]},
                    {"name": "waist", "parent": "root", "pivot": [0, 12, 0]},
                    {"name": "body", "parent": "waist", "pivot": [0, 24, 0]},
                    {"name": "cape", "parent": "body", "pivot": [0, 24, 2], "rotation": [0, 180, 0]},
                    {
                        "name": "part1",
                        "parent": "cape",
                        "pivot": [0, 24, 2],
                        "cubes": [
                            {
                                "origin": [-5, 8, 1],
                                "size": [10, 16, 1],
                                "uv": {
                                    # Java/Bedrock cape texture 64x32 のケープ領域をそのまま割り当てます。
                                    # 前面: x=1..10, y=1..16 / 背面: x=12..21, y=1..16
                                    "north": {"uv": [1, 1], "uv_size": [10, 16]},
                                    "east": {"uv": [11, 1], "uv_size": [1, 16]},
                                    "south": {"uv": [12, 1], "uv_size": [10, 16]},
                                    "west": {"uv": [0, 1], "uv_size": [1, 16]},
                                    "up": {"uv": [1, 0], "uv_size": [10, 1]},
                                    "down": {"uv": [11, 0], "uv_size": [10, 1]},
                                },
                            }
                        ],
                    },
                ],
            }
        ],
    }


def create_cape_render_controller_json():
    """マント用 geometry と texture を結びつける render controller JSON を作成します。"""
    return {
        "format_version": "1.8.0",
        "render_controllers": {
            "controller.render.cape": {
                "geometry": "geometry.custom",
                "materials": [{"*": "material.cape"}],
                "textures": ["texture.frameb1"],
            }
        },
    }


def write_json_file(path: Path, data):
    """UTF-8/整形済みJSONを書き込みます。"""
    ensure_dir(path.parent)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def find_app_icon_path():
    """app.ico / icon.ico を APP_DIR と PyInstaller 展開先から探します。"""
    search_roots = [APP_DIR]
    try:
        if getattr(sys, "_MEIPASS", None):
            search_roots.append(Path(sys._MEIPASS))
    except Exception:
        pass
    for root_dir in search_roots:
        for name in ("app.ico", "assets/app.ico", "icon.ico", "assets/icon.ico"):
            path = Path(root_dir) / name
            if path.exists():
                return path
    return None


def create_pack_icon_from_app_icon(dest_path: Path):
    """pack_icon.png は固定で app.ico から作成します。"""
    ensure_dir(dest_path.parent)
    icon_path = find_app_icon_path()
    if icon_path and HAS_PILLOW:
        try:
            with Image.open(icon_path) as img:
                # ICO内に複数サイズがある場合、Pillowが選んだ最大/適切なフレームをRGBA化します。
                img = img.convert("RGBA")
                img.thumbnail((64, 64))
                canvas = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
                canvas.paste(img, ((64 - img.width) // 2, (64 - img.height) // 2), img)
                canvas.save(dest_path)
                return True
        except Exception:
            pass
    # app.ico が無い/変換できない場合だけ、透明PNGを置いてパック自体は壊さないようにします。
    if HAS_PILLOW:
        try:
            Image.new("RGBA", (64, 64), (0, 0, 0, 0)).save(dest_path)
            return False
        except Exception:
            pass
    return False


def create_custom_cape_pack(pack_dir: Path, subpack_items):
    """
    CustomCape リソースパックを生成/更新します。
    スキンパックと同じように既存フォルダとUUIDを維持し、複数マントは subpacks で切り替えます。
    ルートの frameb1.png には先頭画像を置き、各 subpack で同じパスを上書きします。
    """
    pack_dir = Path(pack_dir)
    subpack_items = normalize_cape_subpack_items(subpack_items)
    if not subpack_items:
        raise ValueError("マント画像を1つ以上追加してください。")

    texture_bytes = []
    for item in subpack_items:
        texture_path = Path(item["texture_path"])
        if not is_valid_png_file(texture_path):
            raise ValueError(f"PNGファイルとして読み込めません: {texture_path}")
        size = get_image_size(texture_path)
        if size is not None and size != (CAPE_TEXTURE_WIDTH, CAPE_TEXTURE_HEIGHT):
            raise ValueError(
                f"マントテクスチャは {CAPE_TEXTURE_WIDTH}x{CAPE_TEXTURE_HEIGHT} px のPNGにしてください。\n"
                f"現在のサイズ: {size[0]}x{size[1]} px\n{texture_path}"
            )
        texture_bytes.append(texture_path.read_bytes())

    existing_manifest = read_json_file_safely(pack_dir / "manifest.json")
    ensure_dir(pack_dir)

    write_json_file(pack_dir / "manifest.json", create_cape_manifest(subpack_items, existing_manifest=existing_manifest))
    write_json_file(pack_dir / "entity" / "player.entity.json", create_cape_player_entity_json())
    write_json_file(pack_dir / "models" / "entity" / "custom.geo.json", create_cape_geometry_json())
    write_json_file(pack_dir / "render_controllers" / "cape.render_controllers.json", create_cape_render_controller_json())

    remove_old_cape_subpack_folders(pack_dir)

    root_texture = pack_dir / CAPE_TEXTURE_RELATIVE_PATH
    ensure_dir(root_texture.parent)
    root_texture.write_bytes(texture_bytes[0])

    for item, data in zip(subpack_items, texture_bytes):
        subpack_texture = pack_dir / "subpacks" / item["folder_name"] / CAPE_TEXTURE_RELATIVE_PATH
        ensure_dir(subpack_texture.parent)
        subpack_texture.write_bytes(data)

    create_pack_icon_from_app_icon(pack_dir / "pack_icon.png")
    return pack_dir


def clear_custom_cape_pack_textures(pack_dir: Path):
    """マント一覧が空になったとき、CustomCapeの画像とサブパックだけを整理します。"""
    pack_dir = Path(pack_dir)
    remove_old_cape_subpack_folders(pack_dir)
    root_texture = pack_dir / CAPE_TEXTURE_RELATIVE_PATH
    try:
        if root_texture.exists():
            root_texture.unlink()
    except Exception:
        pass
    manifest = read_json_file_safely(pack_dir / "manifest.json")
    if manifest:
        manifest.pop("subpacks", None)
        write_json_file(pack_dir / "manifest.json", manifest)


def short_text(value, limit=320):
    """長いテキストを詳細表示用に短くします。"""
    value = str(value or "").strip()
    if len(value) <= limit:
        return value
    return value[:limit].rstrip() + "..."


def get_downloads_dir(config=None):
    """x64版インストーラーなどのダウンロード先を返します。相対パスならAPP_DIR基準です。"""
    config = config or {}
    raw = str(config.get("download_dir", "downloads") or "downloads")
    path = Path(raw)
    if not path.is_absolute():
        path = APP_DIR / path
    ensure_dir(path)
    return path


def unique_file_path(base_dir: Path, filename: str):
    """同名ファイルがある場合に連番を付けて衝突しないパスを返します。"""
    safe = sanitize_folder_name(Path(filename).stem)
    suffix = Path(filename).suffix or ".bin"
    candidate = base_dir / f"{safe}{suffix}"
    if not candidate.exists():
        return candidate
    counter = 1
    while True:
        candidate = base_dir / f"{safe}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def filename_from_url_or_headers(url: str, headers=None, fallback="download.bin"):
    """URLまたはContent-Dispositionから保存ファイル名を推定します。"""
    headers = headers or {}
    cd = headers.get("Content-Disposition") if hasattr(headers, "get") else None
    if cd:
        for token in cd.split(";"):
            token = token.strip()
            if token.lower().startswith("filename*="):
                value = token.split("=", 1)[1].strip().strip('"')
                if "''" in value:
                    value = value.split("''", 1)[1]
                name = urllib.parse.unquote(value)
                if name:
                    return name
            if token.lower().startswith("filename="):
                name = token.split("=", 1)[1].strip().strip('"')
                if name:
                    return urllib.parse.unquote(name)
    parsed = urllib.parse.urlparse(url)
    name = Path(urllib.parse.unquote(parsed.path)).name
    fallback_suffix = Path(str(fallback or "")).suffix
    # GAS / Google Drive のリダイレクトでは URL 末尾が exec や uc になり、拡張子が消えることがあります。
    # その場合は fallback_name の拡張子を優先し、後続の導入処理が形式判定できるようにします。
    if not name:
        return fallback
    if fallback_suffix and not Path(name).suffix:
        return fallback
    return name or fallback


def download_url_to_file(url: str, save_dir: Path, fallback_name="download.bin", progress_callback=None):
    """
    指定URLからファイルを保存し、保存先Pathを返します。
    """
    ensure_dir(save_dir)
    temp_dest = None
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "MCEE Util/1.0 (+Python urllib)",
            "Accept": "*/*",
        })
        with urllib.request.urlopen(req, timeout=300) as response:
            filename = filename_from_url_or_headers(response.geturl(), response.headers, fallback=fallback_name)
            dest = unique_file_path(save_dir, filename)
            temp_dest = dest.with_suffix(dest.suffix + ".part")
            try:
                total_size = int(response.headers.get("Content-Length", 0))
            except (TypeError, ValueError):
                total_size = 0
            downloaded = 0
            last_percent = -1
            with open(temp_dest, "wb") as f:
                while chunk := response.read(1024 * 1024):
                    f.write(chunk)
                    downloaded += len(chunk)
                    percent = int(downloaded * 100 / total_size) if total_size > 0 else None
                    if progress_callback is not None and (percent is None or percent != last_percent):
                        progress_callback(downloaded, total_size)
                        last_percent = percent
            if progress_callback is not None and total_size > 0:
                progress_callback(downloaded, total_size)
            temp_dest.replace(dest)
            return dest
    except Exception:
        try:
            if temp_dest is not None and temp_dest.exists():
                temp_dest.unlink()
        except Exception:
            pass
        raise


# 公式Microsoft Store版 Minecraft Education Edition の取得 / 展開 / デベロッパーモード登録
# BedrockLauncher (https://github.com/BedrockLauncher/BedrockLauncher) を参考に、
# Microsoft公式の DisplayCatalog / Windows Update API からパッケージを取得し、
# .appx / .appxbundle / .msixbundle を展開して AppxSignature.p7x を削除したうえで
# Add-AppxPackage -Register でローカル登録することで自動アップデートを無効化します。

MCEE_STORE_PRODUCT_ID = "9NBLGGH4R2R6"
MCEE_DEFAULT_VERSION = "26.32"
MCEE_LATEST_VERSION_OPTION = "latest"
MCEE_PACKAGE_FAMILY_BASE = "Microsoft.MinecraftEducationEdition"
MCEE_DISPLAY_CATALOG_URL = (
    "https://displaycatalog.mp.microsoft.com/v7.0/products"
    "?bigIds={product_id}&market=US&languages=en-us&MS-CV=DGU1mcuYo0WMMp+F.1"
)
MCEE_WU_ENDPOINT = "https://fe3.delivery.mp.microsoft.com/ClientWebService/client.asmx"
MCEE_WU_SECURED_ENDPOINT = "https://fe3.delivery.mp.microsoft.com/ClientWebService/client.asmx/secured"
MCEE_WU_DEVICE_ATTRIBUTES = (
    "E:BranchReadinessLevel=CBB&amp;DchuNvidiaGrfxExists=1"
    "&amp;ProcessorIdentifier=Intel64%20Family%206%20Model%2063%20Stepping%202"
    "&amp;CurrentBranch=rs4_release&amp;DataVer_RS5=1942&amp;FlightRing=Retail"
    "&amp;AttrDataVer=57&amp;InstallLanguage=en-US&amp;DchuAmdGrfxExists=1"
    "&amp;OSUILocale=en-US&amp;InstallationType=Client&amp;FlightingBranchName="
    "&amp;Version_RS5=10.0.17763&amp;UpgEx_RS5=Green&amp;GStatus_RS5=2&amp;OSSkuId=48"
    "&amp;App=WU&amp;InstallDate=1529700913&amp;ProcessorManufacturer=GenuineIntel"
    "&amp;AppVer=10.0.17763.1&amp;OSArchitecture=AMD64&amp;UpdateManagementGroup=2"
    "&amp;IsDeviceRetailDemo=0&amp;DeviceFamily=Windows.Desktop"
    "&amp;UpgEx_CO21H2=Green&amp;IsFlightingEnabled=0&amp;IsWuCondMono=true"
    "&amp;OSVersion=10.0.17763.1"
)

X64_DOWNLOAD_URL = f"https://apps.microsoft.com/detail/{MCEE_STORE_PRODUCT_ID.lower()}"
X64_ZIP_FALLBACK_NAME = "Microsoft.MinecraftEducationEdition.msixbundle"
X64_EXE_NAME = "Minecraft.Windows.exe"
X64_APPX_MANIFEST_NAME = "AppxManifest.xml"
X64_APPX_SIGNATURE_NAME = "AppxSignature.p7x"
X64_INSTALL_INFO_NAME = "mcee_util_install.json"
X64_START_MENU_SHORTCUT_NAME = "Minecraft Education Edition (x64).lnk"
UWP_APP_USER_MODEL_ID = "Microsoft.MinecraftEducationEdition_8wekyb3d8bbwe!Microsoft.MinecraftEducationEdition"

MCEE_OFFICIAL_INSTALL_NOTICE = (
    "Microsoft 公式 Store（製品ID: 9NBLGGH4R2R6）からパッケージを取得・展開し、\n"
    "Windows の開発者モードを使ってローカル登録します。\n\n"
    "・取得元: Microsoft DisplayCatalog / Windows Update 公式API\n"
    "・展開後に AppxSignature.p7x を削除し、Add-AppxPackage -Register で登録します。\n"
    "・公式ストア管理から外れるため、自動アップデートは適用されなくなります。\n"
    "・既にStore版がインストールされている場合は、先に登録解除が必要になる場合があります。\n"
    "  （念のためワールドデータのバックアップをおすすめします）\n\n"
    "続行しますか？"
)


def is_developer_mode_enabled():
    """Windows の開発者モード（AllowDevelopmentWithoutDevLicense）が有効かを判定します。"""
    if os.name != "nt":
        return False
    try:
        import winreg
        key_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
            value, _ = winreg.QueryValueEx(key, "AllowDevelopmentWithoutDevLicense")
            return int(value) == 1
    except Exception:
        return False


def open_developer_mode_settings():
    """Windows の「開発者向け」設定画面を開きます。"""
    if os.name != "nt":
        raise RuntimeError("この機能は Windows 環境専用です。")
    os.startfile("ms-settings:developers")


def _ps_escape(value: str):
    """PowerShell シングルクォート文字列用のエスケープを行います。"""
    return str(value or "").replace("'", "''")


def _run_powershell_command(script: str, timeout: int = 120, operation_name: str = "PowerShell"):
    """PowerShell コマンドを非対話で実行し、標準出力を返します。"""
    if os.name != "nt":
        raise RuntimeError(f"{operation_name} は Windows 環境専用です。")
    system_root = os.environ.get("SystemRoot") or r"C:\Windows"
    ps_path = Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    exe = str(ps_path) if ps_path.is_file() else "powershell"
    result = subprocess.run(
        [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0:
        details = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part and part.strip())
        raise RuntimeError(f"{operation_name} に失敗しました（終了コード {result.returncode}）。\n{details}")
    return result.stdout


def get_installed_mcee_appx_info():
    """現在 Windows に登録されている Minecraft Education Edition の AppX 情報を返します。"""
    if os.name != "nt":
        return None
    script = (
        f"$p = Get-AppxPackage -Name '{_ps_escape(MCEE_PACKAGE_FAMILY_BASE)}' | Select-Object -First 1; "
        "if ($null -ne $p) { "
        "[PSCustomObject]@{ "
        "Name = $p.Name; Version = $p.Version; PackageFullName = $p.PackageFullName; "
        "InstallLocation = $p.InstallLocation; IsDevelopmentMode = [bool]$p.IsDevelopmentMode; "
        "SignatureKind = [string]$p.SignatureKind "
        "} | ConvertTo-Json -Compress }"
    )
    try:
        output = _run_powershell_command(script, timeout=30, operation_name="AppX情報取得").strip()
        if not output:
            return None
        data = json.loads(output)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def unregister_mcee_appx_package(package_full_name: str):
    """Store管理などの AppX パッケージをデータ保持オプション付きで登録解除します。"""
    escaped = _ps_escape(package_full_name)
    command = f"Remove-AppxPackage -Package '{escaped}' -PreserveRoamableApplicationData"
    _run_powershell_command(command, timeout=180, operation_name="AppXパッケージ登録解除")
    return True


def register_mcee_loose_package(manifest_path: Path):
    """展開済みフォルダの AppxManifest.xml を開発者モードで登録します（自動更新なし）。"""
    resolved = str(Path(manifest_path).resolve())
    if not Path(resolved).is_file():
        raise FileNotFoundError(f"{X64_APPX_MANIFEST_NAME} が見つかりません: {resolved}")
    escaped = _ps_escape(resolved)
    command = f"Add-AppxPackage -ForceApplicationShutdown -Register '{escaped}'"
    _run_powershell_command(command, timeout=180, operation_name="AppXローカル登録")
    return True


def _soap_post(url: str, body: str, action: str, timeout: int = 45):
    """Windows Update SOAP API へリクエストを送信します。"""
    req = urllib.request.Request(
        url,
        data=body.encode("utf-8"),
        headers={
            "Content-Type": "application/soap+xml; charset=utf-8",
            "SOAPAction": action,
            "User-Agent": "MCEE-Util",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _wu_security_header(endpoint: str, action: str):
    now = datetime.now(timezone.utc)
    created = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    expires = (now + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"""<s:Header>
    <a:Action s:mustUnderstand="1">{action}</a:Action>
    <a:MessageID>urn:uuid:{uuid.uuid4()}</a:MessageID>
    <a:To s:mustUnderstand="1">{endpoint}</a:To>
    <o:Security s:mustUnderstand="1" xmlns:o="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
      <Timestamp xmlns="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
        <Created>{created}</Created>
        <Expires>{expires}</Expires>
      </Timestamp>
      <wuws:WindowsUpdateTicketsToken wsu:id="ClientMSA" xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd" xmlns:wuws="http://schemas.microsoft.com/msus/2014/10/WindowsUpdateAuthorization">
        <TicketType Name="MSA" Version="1.0" Policy="MBI_SSL"><user/></TicketType>
      </wuws:WindowsUpdateTicketsToken>
    </o:Security>
  </s:Header>""", created, expires


def fetch_store_wu_category_id(product_id: str = MCEE_STORE_PRODUCT_ID):
    """Microsoft Store DisplayCatalog API から WuCategoryId を取得します。"""
    pid = str(product_id or MCEE_STORE_PRODUCT_ID).strip().upper()
    url = MCEE_DISPLAY_CATALOG_URL.format(product_id=urllib.parse.quote(pid))
    req = urllib.request.Request(url, headers={"User-Agent": "MCEE-Util"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    products = data.get("Products") or []
    if not products:
        raise RuntimeError(f"Microsoft Store で製品ID {pid} が見つかりませんでした。")
    for avail in products[0].get("DisplaySkuAvailabilities") or []:
        sku = avail.get("Sku") or {}
        props = sku.get("Properties") or {}
        fulfillment = props.get("FulfillmentData") or {}
        category_id = fulfillment.get("WuCategoryId")
        if category_id:
            return str(category_id).strip()
    raise RuntimeError(f"製品ID {pid} の WuCategoryId を取得できませんでした。")


def fetch_store_mcee_packages(product_id: str = MCEE_STORE_PRODUCT_ID):
    """
    Microsoft 公式 Windows Update API（WUProtocol）経由で
    Minecraft Education Edition の配布パッケージ一覧を取得します。
    """
    category_id = fetch_store_wu_category_id(product_id)
    ns = {"wu": "http://www.microsoft.com/SoftwareDistribution/Server/ClientWebService"}

    # 1. GetCookie
    cookie_action = "http://www.microsoft.com/SoftwareDistribution/Server/ClientWebService/GetCookie"
    header, created, expires = _wu_security_header(MCEE_WU_ENDPOINT, cookie_action)
    get_cookie_body = f"""<s:Envelope xmlns:a="http://www.w3.org/2005/08/addressing" xmlns:s="http://www.w3.org/2003/05/soap-envelope">
  {header}
  <s:Body>
    <GetCookie xmlns="http://www.microsoft.com/SoftwareDistribution/Server/ClientWebService">
      <oldCookie><Expiration>{expires}</Expiration></oldCookie>
      <lastChange>{created}</lastChange>
      <currentTime>{created}</currentTime>
      <protocolVersion>1.40</protocolVersion>
    </GetCookie>
  </s:Body>
</s:Envelope>"""
    cookie_resp = _soap_post(MCEE_WU_ENDPOINT, get_cookie_body, cookie_action)
    cookie_root = ET.fromstring(cookie_resp)
    enc_el = cookie_root.find(".//wu:EncryptedData", ns)
    exp_el = cookie_root.find(".//wu:Expiration", ns)
    if enc_el is None or exp_el is None or not enc_el.text:
        raise RuntimeError("Windows Update API から認証Cookieを取得できませんでした。")

    # 2. SyncUpdates
    sync_action = "http://www.microsoft.com/SoftwareDistribution/Server/ClientWebService/SyncUpdates"
    sync_header, _, _ = _wu_security_header(MCEE_WU_ENDPOINT, sync_action)
    sync_body = f"""<s:Envelope xmlns:a="http://www.w3.org/2005/08/addressing" xmlns:s="http://www.w3.org/2003/05/soap-envelope">
  {sync_header}
  <s:Body>
    <SyncUpdates xmlns="http://www.microsoft.com/SoftwareDistribution/Server/ClientWebService">
      <cookie>
        <Expiration>{exp_el.text}</Expiration>
        <EncryptedData>{enc_el.text}</EncryptedData>
      </cookie>
      <parameters>
        <ExpressQuery>false</ExpressQuery>
        <InstalledNonLeafUpdateIDs>
          <int>1</int><int>2</int><int>3</int><int>11</int><int>19</int><int>2359974</int><int>5169044</int>
          <int>8788830</int><int>23110993</int><int>23110994</int><int>59830006</int><int>59830007</int>
          <int>59830008</int><int>60484010</int><int>62450018</int><int>62450019</int><int>62450020</int>
          <int>98959022</int><int>98959023</int><int>98959024</int><int>98959025</int><int>98959026</int>
          <int>129905029</int><int>130040030</int><int>130040031</int><int>130040032</int><int>130040033</int>
          <int>138372035</int><int>138372036</int><int>139536037</int><int>158941041</int><int>158941042</int>
          <int>158941043</int><int>158941044</int>
        </InstalledNonLeafUpdateIDs>
        <OtherCachedUpdateIDs/>
        <SkipSoftwareSync>false</SkipSoftwareSync>
        <NeedTwoGroupOutOfScopeUpdates>true</NeedTwoGroupOutOfScopeUpdates>
        <FilterAppCategoryIds>
          <CategoryIdentifier><Id>{category_id}</Id></CategoryIdentifier>
        </FilterAppCategoryIds>
        <TreatAppCategoryIdsAsInstalled>true</TreatAppCategoryIdsAsInstalled>
        <AlsoPerformRegularSync>false</AlsoPerformRegularSync>
        <ComputerSpec/>
        <ExtendedUpdateInfoParameters>
          <XmlUpdateFragmentTypes>
            <XmlUpdateFragmentType>Extended</XmlUpdateFragmentType>
          </XmlUpdateFragmentTypes>
          <Locales><string>en-US</string></Locales>
        </ExtendedUpdateInfoParameters>
        <ClientPreferredLanguages><string>en-US</string></ClientPreferredLanguages>
        <ProductsParameters>
          <SyncCurrentVersionOnly>false</SyncCurrentVersionOnly>
          <DeviceAttributes>{MCEE_WU_DEVICE_ATTRIBUTES}</DeviceAttributes>
          <CallerAttributes>Interactive=1;IsSeeker=1;Acquisition=1;Id=Acquisition%3BMicrosoft.WindowsStore_8wekyb3d8bbwe;</CallerAttributes>
          <Products/>
        </ProductsParameters>
      </parameters>
    </SyncUpdates>
  </s:Body>
</s:Envelope>"""
    sync_resp = _soap_post(MCEE_WU_ENDPOINT, sync_body, sync_action)
    sync_root = ET.fromstring(sync_resp)

    packages = []
    seen = set()
    for update_info in sync_root.findall(".//wu:UpdateInfo", ns):
        xml_el = update_info.find("wu:Xml", ns)
        if xml_el is None or not xml_el.text:
            continue
        try:
            ux = ET.fromstring(f"<r>{xml_el.text}</r>")
        except ET.ParseError:
            continue
        ident = ux.find(".//UpdateIdentity")
        meta = ux.find(".//AppxMetadata")
        if ident is None or meta is None:
            continue
        moniker = str(meta.attrib.get("PackageMoniker") or "")
        if not moniker.startswith(MCEE_PACKAGE_FAMILY_BASE + "_"):
            continue
        update_id = str(ident.attrib.get("UpdateID") or "").strip()
        revision = str(ident.attrib.get("RevisionNumber") or "1").strip()
        if not update_id or update_id in seen:
            continue
        seen.add(update_id)
        parts = moniker.split("_")
        pkg_version = parts[1] if len(parts) > 1 else ""
        arch = parts[2] if len(parts) > 2 else "neutral"
        packages.append({
            "package_moniker": moniker,
            "version": pkg_version,
            "update_id": update_id,
            "revision_number": int(revision) if revision.isdigit() else 1,
            "architecture": arch,
            "is_bundle": ("_~_" in moniker),
        })
    return packages


def resolve_store_package_download_urls(update_id: str, revision_number: int = 1):
    """GetExtendedUpdateInfo2 で公式 Microsoft CDN のダウンロードURLを取得します。"""
    ns = {"wu": "http://www.microsoft.com/SoftwareDistribution/Server/ClientWebService"}
    action = "http://www.microsoft.com/SoftwareDistribution/Server/ClientWebService/GetExtendedUpdateInfo2"
    header, _, _ = _wu_security_header(MCEE_WU_SECURED_ENDPOINT, action)
    body = f"""<s:Envelope xmlns:a="http://www.w3.org/2005/08/addressing" xmlns:s="http://www.w3.org/2003/05/soap-envelope">
  {header}
  <s:Body>
    <GetExtendedUpdateInfo2 xmlns="http://www.microsoft.com/SoftwareDistribution/Server/ClientWebService">
      <updateIDs>
        <UpdateIdentity>
          <UpdateID>{update_id}</UpdateID>
          <RevisionNumber>{int(revision_number)}</RevisionNumber>
        </UpdateIdentity>
      </updateIDs>
      <infoTypes>
        <XmlUpdateFragmentType>FileUrl</XmlUpdateFragmentType>
      </infoTypes>
      <deviceAttributes>{MCEE_WU_DEVICE_ATTRIBUTES}</deviceAttributes>
    </GetExtendedUpdateInfo2>
  </s:Body>
</s:Envelope>"""
    resp = _soap_post(MCEE_WU_SECURED_ENDPOINT, body, action)
    root = ET.fromstring(resp)
    locations = []
    for loc in root.findall(".//wu:FileLocation", ns):
        url_el = loc.find("wu:Url", ns)
        dig_el = loc.find("wu:FileDigest", ns)
        if url_el is not None and url_el.text:
            locations.append({
                "url": url_el.text.strip(),
                "digest": (dig_el.text.strip() if dig_el is not None and dig_el.text else ""),
            })
    # 大きい本体パッケージ（tlu.dl.delivery.mp.microsoft.com 等）を優先します。
    locations.sort(key=lambda item: (0 if "tlu.dl.delivery.mp.microsoft.com" in item["url"] else 1, -len(item["url"])))
    return locations


def _version_matches_target(package_version: str, target_version: str):
    """パッケージのバージョン文字列が指定ターゲット（例: 26.32）と一致するかを緩やかに判定します。"""
    target = str(target_version or "").strip().lower()
    if not target or target == MCEE_LATEST_VERSION_OPTION:
        return True
    ver = str(package_version or "").strip().lower()
    if ver == target:
        return True
    # 1.26.3200.0 / 26.32.0 などの表記揺れを吸収します。
    compact_target = target.replace(".", "")
    parts = [p for p in re.findall(r"\d+", target)]
    if len(parts) == 2:
        major, minor = parts
        if re.search(rf"(^|\.)1?\.?{re.escape(major)}\.{re.escape(minor)}\d*(\.|$)", ver):
            return True
    return target in ver or (len(compact_target) >= 4 and compact_target in ver.replace(".", ""))


def read_appx_manifest_version(manifest_path: Path):
    """AppxManifest.xml から Identity/@Version を読み取ります。"""
    try:
        tree = ET.parse(manifest_path)
        root = tree.getroot()
        for el in root:
            if el.tag.endswith("}Identity") or el.tag == "Identity":
                return el.attrib.get("Version", "")
    except Exception:
        pass
    return ""


def get_x64_root_dir():
    """このアプリ専用のx64版保存ルート（%LOCALAPPDATA%\\MCEE-Util\\x64）。"""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise RuntimeError("環境変数 LOCALAPPDATA が見つかりません。\nこのアプリは Windows 環境専用です。")
    return Path(local_app_data) / "MCEE-Util" / "x64"


def get_x64_install_dir():
    """x64版本体の展開先。Minecraft.Windows.exe はこの直下に置きます。"""
    return get_x64_root_dir() / "current"


def find_x64_exe():
    """インストール済みの Minecraft.Windows.exe を返します。無ければ None。"""
    try:
        exe = get_x64_install_dir() / X64_EXE_NAME
        return exe if exe.is_file() else None
    except Exception:
        return None


def is_x64_installed():
    return find_x64_exe() is not None


def read_x64_install_info():
    try:
        return json.loads((get_x64_install_dir() / X64_INSTALL_INFO_NAME).read_text(encoding="utf-8"))
    except Exception:
        return {}


def resolve_edition(setting):
    """UWP版のみサポートするため常に EDITION_UWP を返します。"""
    return EDITION_UWP


def apply_edition_from_config(config):
    """UWP版のみサポートするため _ACTIVE_EDITION を EDITION_UWP に固定します。"""
    global _ACTIVE_EDITION
    _ACTIVE_EDITION = EDITION_UWP
    return _ACTIVE_EDITION


def get_active_edition():
    return _ACTIVE_EDITION


def compute_sha256(path: Path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class _RmUniqueProcess(ctypes.Structure):
    _fields_ = [
        ("process_id", wintypes.DWORD),
        ("process_start_time", wintypes.FILETIME),
    ]


class _RmProcessInfo(ctypes.Structure):
    _fields_ = [
        ("process", _RmUniqueProcess),
        ("app_name", wintypes.WCHAR * 256),
        ("service_short_name", wintypes.WCHAR * 64),
        ("app_type", ctypes.c_int),
        ("app_status", wintypes.ULONG),
        ("terminal_services_session_id", wintypes.DWORD),
        ("restartable", wintypes.BOOL),
    ]


def _get_locking_processes(path):
    if os.name != "nt":
        return []

    restart_manager = ctypes.WinDLL("rstrtmgr", use_last_error=True)
    start_session = restart_manager.RmStartSession
    start_session.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD, wintypes.LPWSTR]
    start_session.restype = wintypes.DWORD
    register_resources = restart_manager.RmRegisterResources
    register_resources.argtypes = [
        wintypes.DWORD, wintypes.UINT, ctypes.POINTER(wintypes.LPCWSTR),
        wintypes.UINT, ctypes.POINTER(_RmUniqueProcess), wintypes.UINT, ctypes.POINTER(wintypes.LPCWSTR),
    ]
    register_resources.restype = wintypes.DWORD
    get_list = restart_manager.RmGetList
    get_list.argtypes = [
        wintypes.DWORD, ctypes.POINTER(wintypes.UINT), ctypes.POINTER(wintypes.UINT),
        ctypes.POINTER(_RmProcessInfo), ctypes.POINTER(wintypes.DWORD),
    ]
    get_list.restype = wintypes.DWORD
    end_session = restart_manager.RmEndSession
    end_session.argtypes = [wintypes.DWORD]
    end_session.restype = wintypes.DWORD

    session = wintypes.DWORD()
    session_key = ctypes.create_unicode_buffer(33)
    result = start_session(ctypes.byref(session), 0, session_key)
    if result:
        raise ctypes.WinError(result)

    try:
        resource = (wintypes.LPCWSTR * 1)(os.path.abspath(os.fspath(path)))
        result = register_resources(session, 1, resource, 0, None, 0, None)
        if result:
            raise ctypes.WinError(result)

        needed = wintypes.UINT()
        count = wintypes.UINT()
        reboot_reasons = wintypes.DWORD()
        result = get_list(session, ctypes.byref(needed), ctypes.byref(count), None, ctypes.byref(reboot_reasons))
        if result == 0:
            return []
        if result != 234:
            raise ctypes.WinError(result)

        for _ in range(3):
            processes = (_RmProcessInfo * needed.value)()
            count = wintypes.UINT(needed.value)
            result = get_list(
                session, ctypes.byref(needed), ctypes.byref(count), processes,
                ctypes.byref(reboot_reasons),
            )
            if result == 0:
                return list(processes[:count.value])
            if result != 234:
                raise ctypes.WinError(result)
        raise RuntimeError("Restart Managerからロック中のプロセス一覧を取得できませんでした。")
    finally:
        result = end_session(session)
        if result:
            raise ctypes.WinError(result)


def find_locking_processes(path: Path):
    """Restart Managerで指定ファイルを使用しているアプリを特定します。"""
    excluded_types = {3, 4, 1000}
    current_pid = os.getpid()
    return [
        {
            "pid": process.process.process_id,
            "name": process.app_name or process.service_short_name or "不明なプロセス",
        }
        for process in _get_locking_processes(path)
        if process.process.process_id != current_pid and process.app_type not in excluded_types
    ]


def shutdown_locking_processes(path: Path):
    """指定ファイルを使用しているアプリへ、強制終了せずに終了を要求します。"""
    if os.name != "nt":
        raise RuntimeError("ロック中のアプリの終了要求は Windows 環境でのみ利用できます。")

    excluded_types = {3, 4, 1000}
    current_pid = os.getpid()
    eligible = [
        item.process for item in _get_locking_processes(path)
        if item.process.process_id != current_pid and item.app_type not in excluded_types
    ]
    if not eligible:
        return False

    restart_manager = ctypes.WinDLL("rstrtmgr", use_last_error=True)
    start_session = restart_manager.RmStartSession
    start_session.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD, wintypes.LPWSTR]
    start_session.restype = wintypes.DWORD
    register_resources = restart_manager.RmRegisterResources
    register_resources.argtypes = [
        wintypes.DWORD, wintypes.UINT, ctypes.POINTER(wintypes.LPCWSTR),
        wintypes.UINT, ctypes.POINTER(_RmUniqueProcess), wintypes.UINT, ctypes.POINTER(wintypes.LPCWSTR),
    ]
    register_resources.restype = wintypes.DWORD
    get_list = restart_manager.RmGetList
    get_list.argtypes = [
        wintypes.DWORD, ctypes.POINTER(wintypes.UINT), ctypes.POINTER(wintypes.UINT),
        ctypes.POINTER(_RmProcessInfo), ctypes.POINTER(wintypes.DWORD),
    ]
    get_list.restype = wintypes.DWORD
    shutdown = restart_manager.RmShutdown
    shutdown.argtypes = [wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    shutdown.restype = wintypes.DWORD
    end_session = restart_manager.RmEndSession
    end_session.argtypes = [wintypes.DWORD]
    end_session.restype = wintypes.DWORD

    session = wintypes.DWORD()
    session_key = ctypes.create_unicode_buffer(33)
    result = start_session(ctypes.byref(session), 0, session_key)
    if result:
        raise ctypes.WinError(result)

    try:
        applications = (_RmUniqueProcess * len(eligible))(*eligible)
        result = register_resources(
            session, 0, None, len(eligible), applications, 0, None,
        )
        if result:
            raise ctypes.WinError(result)
        result = shutdown(session, 0, None)
        if result:
            raise ctypes.WinError(result)
        return True
    finally:
        result = end_session(session)
        if result:
            raise ctypes.WinError(result)


def remove_tree_long_path(path: Path, progress_callback=None):
    if progress_callback is not None:
        target = windows_extended_path(path)

        def is_junction(value):
            return hasattr(os.path, "isjunction") and os.path.isjunction(value)

        def count_entries(value):
            if not os.path.isdir(value) or os.path.islink(value) or is_junction(value):
                return 1
            return 1 + sum(count_entries(entry.path) for entry in os.scandir(value))

        def remove_entry(value):
            try:
                if os.path.islink(value):
                    os.unlink(value)
                elif is_junction(value):
                    os.rmdir(value)
                elif os.path.isdir(value):
                    with os.scandir(value) as entries:
                        for entry in entries:
                            remove_entry(entry.path)
                    os.rmdir(value)
                else:
                    os.unlink(value)
            except PermissionError as error:
                try:
                    os.chmod(value, stat.S_IWRITE)
                    if os.path.isdir(value) and not os.path.islink(value) and not is_junction(value):
                        os.rmdir(value)
                    elif is_junction(value):
                        os.rmdir(value)
                    else:
                        os.unlink(value)
                except OSError as retry_error:
                    raise retry_error from error
            completed[0] += 1
            progress_callback(int(completed[0] * 100 / total_entries))

        if not os.path.lexists(target):
            progress_callback(100)
            return
        progress_callback(0)
        total_entries = count_entries(target)
        completed = [0]
        remove_entry(target)
        progress_callback(100)
        return

    target = windows_extended_path(path)
    if not os.path.lexists(target):
        return

    def remove_readonly(func, target, error):
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except OSError as retry_error:
            if isinstance(retry_error, FileNotFoundError):
                return
            raise retry_error from error

    shutil.rmtree(target, onexc=remove_readonly)


def extract_x64_zip(zip_path: Path, progress_callback=None):
    """
    ZIPを一時フォルダへ安全に展開し、Minecraft.Windows.exe を含むフォルダを install_dir として配置します。
    既存のインストールがある場合は置き換えます（com.mojang のデータは触りません）。
    """
    root = get_x64_root_dir()
    ensure_dir(root)
    tmp_dir = root / "_extract_tmp"
    old_dir = root / "current.old"
    install_dir = get_x64_install_dir()
    remove_tree_long_path(tmp_dir)
    remove_tree_long_path(old_dir)

    try:
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                exe_candidates = []
                for info in zf.infolist():
                    normalized_name = info.filename.replace("\\", "/").rstrip("/")
                    if not normalized_name:
                        continue
                    parts = [part for part in normalized_name.split("/") if part]
                    if not info.is_dir() and parts[-1] == X64_EXE_NAME:
                        exe_candidates.append((len(parts), normalized_name.casefold(), parts))

                if not exe_candidates:
                    raise ValueError(f"ZIP内に {X64_EXE_NAME} が見つかりませんでした。")

                _, _, exe_parts = min(exe_candidates)
                install_root = "/".join(exe_parts[:-1])
                if install_root:
                    selected = []
                    for info in zf.infolist():
                        name = info.filename.replace("\\", "/").rstrip("/")
                        if name == install_root or name.startswith(install_root + "/"):
                            selected.append(info)
                else:
                    selected = zf.infolist()
                safe_extract_zip(zf, tmp_dir, selected, progress_callback=progress_callback)
        except zipfile.BadZipFile:
            raise ValueError("ダウンロードしたファイルが正しいZIPではありません。")

        source_dir = tmp_dir.joinpath(*exe_parts[:-1])

        replaced = False
        if install_dir.exists():
            os.rename(windows_extended_path(install_dir), windows_extended_path(old_dir))
            replaced = True
        try:
            os.rename(windows_extended_path(source_dir), windows_extended_path(install_dir))
        except Exception:
            if replaced:
                os.rename(windows_extended_path(old_dir), windows_extended_path(install_dir))
            raise
        remove_tree_long_path(old_dir)
    finally:
        remove_tree_long_path(tmp_dir)

    return install_dir / X64_EXE_NAME


def _select_inner_appx_from_bundle(zf: zipfile.ZipFile):
    """
    .appxbundle / .msixbundle 内から x64（無ければ neutral / arm64）向けの
    本体 .appx / .msix エントリを選びます。
    """
    candidates = []
    for info in zf.infolist():
        if info.is_dir():
            continue
        name = info.filename.replace("\\", "/")
        lower = name.lower()
        if not (lower.endswith(".appx") or lower.endswith(".msix")):
            continue
        if "scale-" in lower or "language-" in lower or "split" in lower:
            continue
        if "x64" in lower:
            priority = 0
        elif "neutral" in lower:
            priority = 1
        elif "x86" in lower:
            priority = 2
        else:
            priority = 3
        candidates.append((priority, -info.file_size, info))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][2]


def _remove_tree_async(path: Path):
    """一時ディレクトリの削除を別スレッドで行い、OS/セキュリティソフトのスキャン待ちで本処理を止めない。"""
    target = Path(path)
    if not target.exists():
        return

    def _worker():
        try:
            remove_tree_long_path(target)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


def extract_mcee_appx_package(package_path: Path, progress_callback=None):
    """
    公式の .appx / .msix / .appxbundle / .msixbundle を展開し、
    BedrockLauncher と同様に AppxSignature.p7x を削除して install_dir へ配置します。
    戻り値: (exe_path, manifest_version)
    """
    root = get_x64_root_dir()
    ensure_dir(root)
    run_id = uuid.uuid4().hex[:8]
    tmp_dir = root / f"_extract_tmp_{run_id}"
    bundle_tmp = root / f"_bundle_tmp_{run_id}"
    old_dir = root / f"current.old_{run_id}"
    install_dir = get_x64_install_dir()

    # 前回以前の一時ディレクトリが残っている場合も、ロック待ちで止めないよう非同期で掃除する。
    for entry in root.iterdir():
        if not entry.is_dir():
            continue
        name = entry.name
        if (
            name == "_extract_tmp"
            or name.startswith("_extract_tmp_")
            or name == "_bundle_tmp"
            or name.startswith("_bundle_tmp_")
            or name == "current.old"
            or name.startswith("current.old_")
        ):
            _remove_tree_async(entry)

    source_archive = Path(package_path)
    try:
        try:
            with zipfile.ZipFile(source_archive, "r") as zf:
                names_lower = {i.filename.replace("\\", "/").lstrip("./").lower() for i in zf.infolist()}
                has_root_manifest = X64_APPX_MANIFEST_NAME.lower() in names_lower
                if not has_root_manifest:
                    inner_info = _select_inner_appx_from_bundle(zf)
                    if inner_info is None:
                        raise ValueError("バンドル内に展開可能な x64 .appx / .msix が見つかりませんでした。")
                    ensure_dir(bundle_tmp)
                    inner_path = bundle_tmp / Path(inner_info.filename.replace("\\", "/")).name
                    with zf.open(inner_info, "r") as src, open(inner_path, "wb") as dst:
                        shutil.copyfileobj(src, dst, length=1024 * 1024)
                    source_archive = inner_path
        except zipfile.BadZipFile:
            raise ValueError("ダウンロードしたファイルが正しい AppX / MSIX パッケージではありません。")

        try:
            with zipfile.ZipFile(source_archive, "r") as zf:
                safe_extract_zip(zf, tmp_dir, zf.infolist(), progress_callback=progress_callback)
        except zipfile.BadZipFile:
            raise ValueError("展開した内部 AppX / MSIX パッケージが破損しています。")

        manifest_path = tmp_dir / X64_APPX_MANIFEST_NAME
        if not manifest_path.is_file():
            # サブフォルダに展開されている場合にも対応
            found = list(tmp_dir.rglob(X64_APPX_MANIFEST_NAME))
            if found:
                source_dir = found[0].parent
                manifest_path = found[0]
            else:
                raise ValueError(f"パッケージ内に {X64_APPX_MANIFEST_NAME} が見つかりませんでした。")
        else:
            source_dir = tmp_dir

        # BedrockLauncher と同様に AppxSignature.p7x を削除し、
        # 開発者モードでのローカル登録（ストア管理外・自動更新なし）を可能にします。
        sig_path = source_dir / X64_APPX_SIGNATURE_NAME
        if sig_path.is_file():
            try:
                sig_path.unlink()
            except OSError:
                pass

        manifest_version = read_appx_manifest_version(manifest_path)

        replaced = False
        if install_dir.exists():
            os.rename(windows_extended_path(install_dir), windows_extended_path(old_dir))
            replaced = True
        try:
            os.rename(windows_extended_path(source_dir), windows_extended_path(install_dir))
        except Exception:
            if replaced:
                os.rename(windows_extended_path(old_dir), windows_extended_path(install_dir))
            raise
    finally:
        for cleanup_dir in (old_dir, tmp_dir, bundle_tmp):
            _remove_tree_async(cleanup_dir)

    return install_dir / X64_EXE_NAME, manifest_version


def write_x64_install_info(
    sha256="",
    size=0,
    copied_from_uwp=False,
    version="",
    package_moniker="",
    update_id="",
    source="microsoft_store",
    developer_mode_registered=False,
):
    info = {
        "installed_at": datetime.now().isoformat(timespec="seconds"),
        "source": source,
        "product_id": MCEE_STORE_PRODUCT_ID,
        "source_url": X64_DOWNLOAD_URL,
        "version": version,
        "package_moniker": package_moniker,
        "update_id": update_id,
        "zip_sha256": sha256,
        "zip_size": size,
        "copied_from_uwp": bool(copied_from_uwp),
        "developer_mode_registered": bool(developer_mode_registered),
    }
    (get_x64_install_dir() / X64_INSTALL_INFO_NAME).write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def com_mojang_has_data(path: Path):
    """com.mojang 内に、パック・ワールド等のデータがあるかを簡易判定します。"""
    try:
        for name in ("minecraftWorlds", "skin_packs", "resource_packs", "behavior_packs",
                     "development_resource_packs", "development_behavior_packs"):
            folder = Path(path) / name
            if folder.is_dir() and any(folder.iterdir()):
                return True
    except Exception:
        pass
    return False


def copy_com_mojang_data(
    src_dir: Path,
    dst_dir: Path,
    overwrite: bool,
    progress_callback=None,
    progress_percent_callback=None,
):
    """
    com.mojang を丸ごとコピーします。
    overwrite=True : 同名ファイルはコピー元で上書き（コピー先にだけあるファイルは残す）
    overwrite=False: 同名ファイルは上書きせず、足りないものだけ追加（マージ）
    戻り値: (コピー数, スキップ数, 失敗リスト)
    """
    src = windows_extended_path(src_dir)
    dst = windows_extended_path(dst_dir)
    copied = skipped = 0
    failed = []
    last_progress_time = 0.0
    total_files = sum(len(file_names) for _, _, file_names in os.walk(src))
    processed_files = 0
    last_percent = -1

    def report_percent():
        nonlocal last_percent
        percent = int(processed_files * 100 / total_files) if total_files else 100
        if progress_percent_callback is not None and percent != last_percent:
            progress_percent_callback(percent)
            last_percent = percent

    def report_progress(current_root):
        nonlocal last_progress_time
        now = time.monotonic()
        if progress_callback is not None and copied + skipped and (copied + skipped) % 100 == 0 and now - last_progress_time >= 0.5:
            relative = os.path.relpath(current_root, src)
            progress_callback(relative, copied, skipped)
            last_progress_time = now

    def record_walk_error(error):
        failed.append(f"{getattr(error, 'filename', src)}: {error}")

    os.makedirs(dst, exist_ok=True)
    report_percent()
    for current_root, dir_names, file_names in os.walk(src, onerror=record_walk_error):
        dir_names[:] = [
            name for name in dir_names
            if not os.path.islink(os.path.join(current_root, name))
            and not (hasattr(os.path, "isjunction") and os.path.isjunction(os.path.join(current_root, name)))
        ]
        relative = os.path.relpath(current_root, src)
        target_root = dst if relative == "." else os.path.join(dst, relative)
        os.makedirs(target_root, exist_ok=True)
        for name in file_names:
            source_file = os.path.join(current_root, name)
            target_file = os.path.join(target_root, name)
            try:
                if os.path.islink(source_file):
                    skipped += 1
                    processed_files += 1
                    report_percent()
                    continue
                if os.path.exists(target_file) and not overwrite:
                    skipped += 1
                    processed_files += 1
                    report_percent()
                    continue
                shutil.copyfile(source_file, target_file)
                copied += 1
            except Exception as exc:
                failed.append(f"{name}: {exc}")
            processed_files += 1
            report_percent()
            report_progress(current_root)
    if progress_callback is not None:
        progress_callback(os.path.relpath(src, src), copied, skipped)
    if total_files == 0:
        report_percent()
    return copied, skipped, failed


def get_start_menu_shortcut_path():
    app_data = os.environ.get("APPDATA")
    if not app_data:
        raise RuntimeError("環境変数 APPDATA が見つかりません。")
    return Path(app_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / X64_START_MENU_SHORTCUT_NAME


def is_start_menu_registered():
    try:
        return get_start_menu_shortcut_path().exists()
    except Exception:
        return False


def register_start_menu_shortcut():
    """スタートメニュー(現在のユーザー)にx64版のショートカットを作成します。管理者権限は不要です。"""
    if os.name != "nt":
        raise RuntimeError("スタートメニュー登録は Windows 環境でのみ利用できます。")
    exe = find_x64_exe()
    if exe is None:
        raise RuntimeError("x64版がインストールされていません。")
    lnk = get_start_menu_shortcut_path()
    ensure_dir(lnk.parent)
    script = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:MCEE_LNK);"
        "$s.TargetPath=$env:MCEE_TARGET;"
        "$s.WorkingDirectory=$env:MCEE_WORKDIR;"
        "$s.IconLocation=$env:MCEE_TARGET+',0';"
        "$s.Description='Minecraft Education Edition (x64)';"
        "$s.Save()"
    )
    env = dict(os.environ)
    env["MCEE_LNK"] = str(lnk)
    env["MCEE_TARGET"] = str(exe)
    env["MCEE_WORKDIR"] = str(exe.parent)
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        env=env, capture_output=True, text=True, timeout=60,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0 or not lnk.exists():
        raise RuntimeError("ショートカットを作成できませんでした。\n" + (result.stderr or result.stdout or "").strip())
    return lnk


def unregister_start_menu_shortcut():
    lnk = get_start_menu_shortcut_path()
    if lnk.exists():
        lnk.unlink()
    return True


def launch_minecraft(edition=None):
    """UWP版のMinecraft Education Editionを起動します。"""
    try:
        os.startfile("shell:AppsFolder\\" + UWP_APP_USER_MODEL_ID)
    except AttributeError:
        raise RuntimeError("この機能はWindows専用です。")


def uninstall_x64(progress_callback=None):
    """x64版本体とスタートメニュー登録を削除します。x64側の com.mojang（ワールド等）は削除しません。"""
    install_dir = get_x64_install_dir()
    shortcut_error = None
    try:
        unregister_start_menu_shortcut()
    except Exception as exc:
        shortcut_error = exc
    try:
        remove_tree_long_path(install_dir, progress_callback=progress_callback)
    except OSError:
        raise

    errors = []
    if shortcut_error is not None:
        errors.append(f"スタートメニューの登録を解除できませんでした: {shortcut_error}")
    if errors:
        raise RuntimeError("\n".join(errors))
    return True


# テーマ配色の定義
# Adobe製品(Photoshop / Premiere Pro / After Effects 等)の
# 落ち着いたニュートラルグレー + ワンポイントアクセントカラーを意識した配色です。
# 角丸そのものは tkinter 標準では難しいため、
# フラットな面・細い境界線・余白・左サイドバーナビゲーションで「モダンさ」を表現します。

THEME_COLORS = {
    THEME_LIGHT: {
        "bg": "#F3F3F3",             # 全体の背景
        "card_bg": "#FFFFFF",        # カード風Frameの背景
        "sidebar_bg": "#FAFAFA",     # 左サイドバー背景
        "sidebar_active": "#E8F2FF", # サイドバー選択中の背景
        "fg": "#1A1A1A",             # 通常テキスト色
        "sub_fg": "#616161",         # サブテキスト色
        "accent": "#0067C0",         # Adobe Spectrum Blue
        "accent_fg": "#FFFFFF",      # アクセント上の文字色
        "accent_soft": "#F4F9FF",    # アクセントの淡色（ホバー等）
        "border": "#E5E5E5",         # 枠線色
        "select_bg": "#D8EBFF",      # 一覧選択時の背景
        "danger": "#D7373F",         # 削除など警告系ボタンの色
        "tab_bg": "#F3F3F3",
        "titlebar_bg": "#F3F3F3",
        "scrollbar": "#C8C8C8",
    },
    THEME_DARK: {
        # Adobe製品(Premiere Pro / After Effects)のダークUIに近い
        # ニュートラルなチャコールグレーの階調 + Spectrum Blue アクセント
        "bg": "#202020",              # 最背面（ワークスペース）
        "card_bg": "#2B2B2B",         # パネル面
        "sidebar_bg": "#252525",      # サイドバー（さらに一段暗い）
        "sidebar_active": "#323232",  # サイドバー選択中
        "fg": "#F2F2F2",              # 通常テキスト
        "sub_fg": "#C8C8C8",          # サブテキスト
        "accent": "#4CC2FF",          # Adobe Spectrum Blue (Dark)
        "accent_fg": "#FFFFFF",
        "accent_soft": "#303030",     # アクセントの淡色（ホバー等）
        "border": "#3A3A3A",          # 枠線色
        "select_bg": "#004578",       # 一覧選択時の背景
        "danger": "#EC5B62",          # 削除など警告系ボタンの色
        "tab_bg": "#202020",
        "titlebar_bg": "#202020",
        "scrollbar": "#5A5A5A",
    },
}


def get_theme_colors(theme_name):
    """テーマ名から配色辞書を取得します。不明な場合はライトを返します。"""
    return THEME_COLORS.get(theme_name, THEME_COLORS[THEME_LIGHT])


# Windows ファイル関連付け / 関連付け起動インポート

ASSOCIATION_EXTENSIONS = (".mcpack", ".mcaddon", ".mcworld")
ASSOCIATION_PROGIDS = {
    ".mcpack": "MCEEUtil.mcpack",
    ".mcaddon": "MCEEUtil.mcaddon",
    ".mcworld": "MCEEUtil.mcworld",
}
ASSOCIATION_DESCRIPTIONS = {
    ".mcpack": "Minecraft Pack handled by MCEE Util",
    ".mcaddon": "Minecraft Add-On handled by MCEE Util",
    ".mcworld": "Minecraft World handled by MCEE Util",
}


def is_windows_runtime():
    return os.name == "nt"


def get_main_entry_command_for_association():
    """関連付けから起動するためのコマンド文字列を返します。"""
    if getattr(sys, "frozen", False):
        exe_path = Path(sys.executable).resolve()
        return f'"{exe_path}" "%1"', exe_path

    # 開発中の .py 実行向けフォールバック。
    script_path = (APP_DIR / "main.py").resolve()
    python_path = Path(sys.executable).resolve()
    return f'"{python_path}" "{script_path}" "%1"', script_path


def normalize_command_for_compare(value: str):
    return str(value or "").strip().replace("/", "\\").lower()


def is_file_association_configured():
    """HKCU のユーザー単位関連付けが MCEE Util を指しているか確認します。"""
    if not is_windows_runtime():
        return True
    try:
        import winreg
    except Exception:
        return True

    expected_command, _ = get_main_entry_command_for_association()
    expected_norm = normalize_command_for_compare(expected_command)

    try:
        for ext in ASSOCIATION_EXTENSIONS:
            progid = ASSOCIATION_PROGIDS[ext]
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{ext}") as key:
                value, _ = winreg.QueryValueEx(key, "")
                if str(value) != progid:
                    return False
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{progid}\shell\open\command") as key:
                command, _ = winreg.QueryValueEx(key, "")
                if normalize_command_for_compare(command) != expected_norm:
                    return False
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def register_file_associations():
    """mcpack/mcaddon/mcworld を現在の MCEE Util 実行ファイルへユーザー単位で関連付けます。"""
    if not is_windows_runtime():
        raise RuntimeError("ファイル関連付けは Windows 環境でのみ設定できます。")
    try:
        import winreg
    except Exception as e:
        raise RuntimeError(f"Windows レジストリ操作を利用できません: {e}")

    def delete_registry_tree(root_key, sub_key):
        try:
            with winreg.OpenKey(root_key, sub_key, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
                while True:
                    try:
                        child = winreg.EnumKey(key, 0)
                    except OSError:
                        break
                    delete_registry_tree(root_key, sub_key + "\\" + child)
            winreg.DeleteKey(root_key, sub_key)
        except FileNotFoundError:
            pass
        except OSError:
            pass

    command, icon_source = get_main_entry_command_for_association()
    icon_value = f'"{icon_source}",0'

    for ext in ASSOCIATION_EXTENSIONS:
        progid = ASSOCIATION_PROGIDS[ext]
        description = ASSOCIATION_DESCRIPTIONS[ext]

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{ext}") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, progid)
            try:
                with winreg.CreateKey(key, "OpenWithProgids") as ow_key:
                    winreg.SetValueEx(ow_key, progid, 0, winreg.REG_NONE, b"")
            except Exception:
                pass

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{progid}") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, description)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{progid}\DefaultIcon") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, icon_value)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{progid}\shell") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "open")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{progid}\shell\open") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "MCEE Util で開く")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{progid}\shell\open\command") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command)

        # Windows 10/11 では UserChoice が残っていると既定アプリが切り替わらないことがあります。
        # 対象3拡張子のみ、現在ユーザーの UserChoice を消して HKCU\Software\Classes の設定を優先させます。
        delete_registry_tree(winreg.HKEY_CURRENT_USER, rf"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\{ext}\UserChoice")

    # エクスプローラーへ関連付け変更を通知します。失敗しても関連付け自体は完了しています。
    try:
        import ctypes
        SHCNE_ASSOCCHANGED = 0x08000000
        SHCNF_IDLIST = 0x0000
        ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
    except Exception:
        pass
    return True


def get_associated_launch_files(argv=None):
    """コマンドライン引数から関連付け起動されたファイルを抽出します。"""
    argv = list(sys.argv[1:] if argv is None else argv)
    files = []
    for arg in argv:
        if not arg or arg.startswith("-"):
            continue
        path = Path(arg.strip('"'))
        if path.suffix.lower() in ASSOCIATION_EXTENSIONS and path.exists():
            files.append(path)
    return files


def apply_window_icon(root):
    """関連付けインポート画面にもアプリアイコンを適用します。"""
    try:
        icon_path = find_app_icon_path()
        if icon_path:
            root.iconbitmap(str(icon_path))
    except Exception:
        pass


def run_main_window():
    """通常のメイン画面を起動します。"""
    root = tk.Tk()
    if not HAS_CUSTOMTKINTER:
        # 2.0 は customtkinter 必須です。未導入なら案内を出して終了します。
        root.withdraw()
        messagebox.showerror(
            APP_NAME,
            f"{APP_NAME} {APP_VERSION} の実行には customtkinter が必要です。\n\n"
            "コマンドプロンプトで次を実行してからもう一度起動してください。\n\n"
            "    pip install customtkinter\n\n"
            "（exe版を自分でビルドする場合は、customtkinter を同梱してビルドしてください）",
        )
        try:
            root.destroy()
        except Exception:
            pass
        return
    try:
        from .app import MCEEUtilApp
        app = MCEEUtilApp(root)
    except Exception as e:
        detail = traceback.format_exc()
        print(detail)
        try:
            messagebox.showerror(APP_NAME, f"アプリの初期化中に致命的なエラーが発生しました。\n\n{e}")
        except Exception:
            pass
        try:
            root.destroy()
        except Exception:
            pass
        return
    root.mainloop()


def show_associated_import_complete_dialog(root, title, summary, details):
    """関連付け起動の完了画面。メイン画面を起動するかだけ選べるようにします。"""
    result = {"open_main": False}

    dialog = tk.Toplevel(root)
    dialog.title(tr(title))
    dialog.geometry("520x320")
    dialog.resizable(False, False)
    dialog.transient(root)
    dialog.grab_set()
    apply_window_icon(dialog)

    frame = ttk.Frame(dialog, padding=16)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text=summary, font=(UI_FONT, 11, "bold"), justify="left").pack(anchor="w")
    ttk.Label(frame, text=tr('処理結果'), justify="left").pack(anchor="w", pady=(10, 4))

    text_frame = ttk.Frame(frame)
    text_frame.pack(fill="both", expand=True)
    yscroll = ttk.Scrollbar(text_frame, orient="vertical")
    text = tk.Text(text_frame, height=9, wrap="word", yscrollcommand=yscroll.set)
    yscroll.config(command=text.yview)
    text.pack(side="left", fill="both", expand=True)
    yscroll.pack(side="right", fill="y")
    text.insert("1.0", tr(details or "詳細はありません。"))
    text.configure(state="disabled")

    buttons = ttk.Frame(frame)
    buttons.pack(fill="x", pady=(12, 0))

    def open_main():
        result["open_main"] = True
        dialog.destroy()

    ttk.Button(buttons, text=tr('閉じる'), command=dialog.destroy).pack(side="right")
    ttk.Button(buttons, text=tr('メイン画面を起動'), command=open_main).pack(side="right", padx=(0, 8))
    dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)

    try:
        dialog.update_idletasks()
        x = root.winfo_screenwidth() // 2 - dialog.winfo_width() // 2
        y = root.winfo_screenheight() // 2 - dialog.winfo_height() // 2
        dialog.geometry(f"+{x}+{y}")
    except Exception:
        pass

    root.wait_window(dialog)
    return result["open_main"]


def run_associated_file_import_mode(file_paths):
    """
    関連付け起動用の処理です。

    専用の導入ウィンドウは作らず、通常の導入処理で使っている
    preview_mcpack_or_mcaddon() / install_mcpack_or_mcaddon() / import_mcworld()
    と、通常の確認ダイアログ形式を再利用します。
    """
    root = tk.Tk()
    root.withdraw()
    apply_window_icon(root)

    config = load_config()
    apply_edition_from_config(config)
    open_main_after_close = False
    details = []
    ok_count = 0
    error_count = 0

    try:
        ensure_all_dirs()
    except Exception as e:
        messagebox.showerror(APP_NAME, f"Minecraft Education Edition のフォルダを確認できませんでした。\n\n{e}")
        root.destroy()
        return

    # 通常の導入時と同じプレビュー文面を作る。
    preview_items = []
    lines = ["関連付けから開かれたファイルを読み込みますか？", "", f"選択ファイル数: {len(file_paths)}", "", "含まれる内容:"]

    try:
        for path in file_paths:
            suffix = path.suffix.lower()
            lines.append("")
            lines.append(f"ファイル: {path.name}")

            if suffix in (".mcpack", ".mcaddon"):
                preview = preview_mcpack_or_mcaddon(path)
                preview_items.append((path, "pack", preview))
                for item in preview:
                    module_type = item.get("module_type")
                    kind_label = "リソース" if module_type == "resources" else "ビヘイビア" if module_type == "data" else f"不明({module_type})"
                    source = item.get("source_archive", path.name)
                    lines.append(f"- [{kind_label}] {item.get('name')}  v{item.get('version')}  ({source})")
            elif suffix == ".mcworld":
                preview_items.append((path, "world", None))
                lines.append(f"- [ワールド] {path.name}")
            else:
                raise ValueError(f"未対応のファイル形式です: {path.name}")
    except Exception as e:
        messagebox.showerror(APP_NAME, f"読み込み前の確認でエラーが発生しました。\n\n{e}")
        root.destroy()
        return

    if config.get("confirm_dialogs", True):
        if not messagebox.askyesno(APP_NAME, "\n".join(lines)):
            root.destroy()
            return

    for path, kind, preview in preview_items:
        try:
            if kind == "pack":
                results = install_mcpack_or_mcaddon(path)
                installed = [r for r in results if r.get("installed")]
                skipped = [r for r in results if not r.get("installed")]
                for r in installed:
                    label = "リソース" if r.get("module_type") == "resources" else "ビヘイビア" if r.get("module_type") == "data" else "不明"
                    details.append(f"OK: [{label}] {r.get('name')} ({path.name})")
                    ok_count += 1
                for r in skipped:
                    details.append(f"スキップ: {r.get('name')} type={r.get('module_type')} ({path.name})")
                    error_count += 1
            elif kind == "world":
                dest = import_mcworld(path)
                details.append(f"OK: [ワールド] {read_world_name(dest)} ({path.name})")
                ok_count += 1
        except Exception as e:
            details.append(f"エラー: {path.name}: {e}")
            error_count += 1

    if error_count:
        summary = f"完了しました。一部エラーがあります。成功: {ok_count} / エラー: {error_count}"
    else:
        summary = f"完了しました。成功: {ok_count}"

    open_main_after_close = show_associated_import_complete_dialog(
        root,
        f"{APP_NAME} - 読み込み完了",
        summary,
        "\n".join(details),
    )

    try:
        root.destroy()
    except Exception:
        pass

    if open_main_after_close:
        run_main_window()


def ask_file_association_with_checkbox(root, config):
    """関連付け設定の確認ダイアログ。チェックボックス付きのため独自Toplevelで作ります。"""
    result = {"answer": False, "dont_show": False}

    dialog = tk.Toplevel(root)
    dialog.title(tr("ファイル関連付け"))
    dialog.resizable(False, False)
    dialog.transient(root)
    dialog.grab_set()
    apply_window_icon(dialog)

    frame = ttk.Frame(dialog, padding=16)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text=tr('ファイル関連付けを設定しますか？'), font=(UI_FONT, 11, "bold")).pack(anchor="w")
    ttk.Label(
        frame,
        text=tr(
            "MCEE Util を .mcpack / .mcaddon / .mcworld の既定アプリに設定すると、\n"
            "ファイルをダブルクリックしたときに、このアプリで直接読み込めます。\n\n"
            "設定は現在のユーザーにのみ保存され、管理者権限は不要です。"
        ),
        justify="left",
    ).pack(anchor="w", pady=(8, 10))

    dont_show_var = tk.BooleanVar(value=False)
    ttk.Checkbutton(frame, text=tr('このメッセージを二度と表示しない'), variable=dont_show_var).pack(anchor="w", pady=(0, 12))

    buttons = ttk.Frame(frame)
    buttons.pack(fill="x")

    def close(answer):
        result["answer"] = bool(answer)
        result["dont_show"] = bool(dont_show_var.get())
        dialog.destroy()

    ttk.Button(buttons, text=tr('いいえ'), command=lambda: close(False)).pack(side="right")
    ttk.Button(buttons, text=tr('はい'), command=lambda: close(True)).pack(side="right", padx=(0, 8))

    dialog.protocol("WM_DELETE_WINDOW", lambda: close(False))
    try:
        dialog.update_idletasks()
        x = root.winfo_rootx() + max((root.winfo_width() - dialog.winfo_width()) // 2, 0)
        y = root.winfo_rooty() + max((root.winfo_height() - dialog.winfo_height()) // 2, 0)
        dialog.geometry(f"+{x}+{y}")
    except Exception:
        pass
    root.wait_window(dialog)

    if result["dont_show"]:
        config["suppress_file_association_prompt"] = True
        save_config(config)
    return result["answer"]


# GUI 本体
