# -*- coding: utf-8 -*-
"""
MCEE Util
=========

Minecraft Education Edition (MCEE) 向けの
「カスタムスキンパック / リソースパック / ビヘイビアパック」を
GUIで簡単に管理するための軽量ユーティリティです。

特徴:
- Python 標準ライブラリのみで動作します（外部ライブラリのインストール不要）
- tkinter / ttk を使ったシンプルなタブ切り替えGUIです
- 1ファイル(main.py)だけで完結します

対応パック保存先 (Minecraft Education Edition専用):
    %LOCALAPPDATA%\\Packages\\Microsoft.MinecraftEducationEdition_8wekyb3d8bbwe
        \\LocalState\\games\\com.mojang\\skin_packs
        \\LocalState\\games\\com.mojang\\resource_packs
        \\LocalState\\games\\com.mojang\\behavior_packs

このファイルは初心者の方でも読みやすいように、コメントを多めに入れています。
"""

import os
import sys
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
import ssl
import webbrowser
import threading
import hashlib
import base64
import re
from datetime import datetime
from pathlib import Path

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox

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
APP_VERSION = "1.0.1"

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
    APP_DIR = Path(os.path.abspath(__file__)).parent

CONFIG_PATH = APP_DIR / "config.json"

THEME_LIGHT = "light"
THEME_DARK = "dark"
THEME_SYSTEM = "system"

DEFAULT_CONFIG = {
    "theme": THEME_SYSTEM,
    "language": "system",
    "confirm_dialogs": True,
    "download_dir": "downloads",
    "auto_import_after_download": False,
    "allow_insecure_download_ssl_fallback": False,
"use_download_proxy": True,
"check_updates_on_startup": False,
"include_prerelease_updates": False,
    "suppress_file_association_prompt": False,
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

def get_com_mojang_dir():
    """
    Minecraft Education Edition の com.mojang フォルダのパスを返します。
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
    return get_skin_packs_dir() / CUSTOM_SKIN_PACK_NAME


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
    pack_dir = get_custom_skin_pack_dir()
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
        data = create_default_skins_json()
        save_skins_json(data)
        return data


def save_skins_json(data):
    """skins.json を保存します。"""
    pack_dir = get_custom_skin_pack_dir()
    skins_json_path = pack_dir / "skins.json"
    with open(skins_json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def add_skin_to_pack(png_path: Path, display_name=None, geometry="geometry.humanoid.custom"):
    """
    指定されたPNGファイルを CustomSkin パックに追加します。
    display_name: Minecraft内の表示名。未指定ならファイル名ベース。
    geometry: Steve標準腕=geometry.humanoid.custom / Alex細腕=geometry.humanoid.customSlim
    """
    pack_dir = ensure_custom_skin_pack()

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
    data["skins"].append(new_entry)
    save_skins_json(data)

    return new_entry

def remove_skin_from_pack(texture_filename: str):
    """
    指定されたテクスチャファイル名のスキンを CustomSkin パックから削除します。
    - skins.json からエントリを削除
    - skins フォルダ内のPNGファイルも削除
    """
    pack_dir = ensure_custom_skin_pack()
    data = load_skins_json()

    # 該当エントリを除いた新しいリストを作る
    new_skins = [s for s in data.get("skins", []) if s.get("texture") != texture_filename]
    removed_count = len(data.get("skins", [])) - len(new_skins)
    data["skins"] = new_skins
    save_skins_json(data)

    png_path = pack_dir / texture_filename
    if png_path.exists():
        png_path.unlink()

    return removed_count > 0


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


def edit_skin_metadata(texture_filename: str, display_name: str, geometry: str):
    """skins.json内の指定スキンの表示名・腕幅モデルを更新します。"""
    data = load_skins_json()
    updated = False
    for skin in data.get("skins", []):
        if skin.get("texture") == texture_filename:
            skin["localization_name"] = sanitize_folder_name(display_name) if display_name else skin.get("localization_name", "Skin")
            skin["geometry"] = geometry or "geometry.humanoid.custom"
            updated = True
            break
    if updated:
        save_skins_json(data)
    return updated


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
        info["name"] = str(header["name"])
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


def copytree_long_path(source_dir: Path, dest_dir: Path):
    """深いtexture階層を含むパックをWindows上でもコピーします。"""
    source = windows_extended_path(source_dir)
    destination = windows_extended_path(dest_dir)
    if os.path.exists(destination):
        raise FileExistsError(os.fspath(dest_dir))
    os.makedirs(destination, exist_ok=False)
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
                shutil.copyfile(source_file, target_file)
                try:
                    shutil.copystat(source_file, target_file)
                except Exception:
                    pass
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise
    return Path(dest_dir)


def safe_extract_zip(zf: zipfile.ZipFile, dest_dir: Path):
    """Zip Slipを防ぎ、Windowsの長い展開先パスにも対応します。"""
    dest_dir = Path(dest_dir).resolve()
    os.makedirs(windows_extended_path(dest_dir), exist_ok=True)
    for info in zf.infolist():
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
            shutil.copyfileobj(source, output, length=1024 * 1024)



def install_pack_from_folder(source_dir: Path, manifest: dict, module_type: str):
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
    pack_name = header.get("name", "unnamed_pack")
    folder_name = sanitize_folder_name(str(pack_name))

    dest_dir = unique_dir_path(target_base_dir, folder_name)

    try:
        copytree_long_path(source_dir, dest_dir)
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


def install_mcpack_or_mcaddon(archive_path: Path, _depth=0, _max_depth=5):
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
                safe_extract_zip(zf, tmp_dir)
        except zipfile.BadZipFile:
            raise ValueError(
                "このファイルは正しいZIP(.mcpack/.mcaddon)形式ではありません。\n"
                "ファイルが壊れている可能性があります。"
            )

        manifests = find_manifests_in_extracted(tmp_dir)

        if manifests:
            for pack_dir, manifest in manifests:
                header = manifest.get("header", {})
                pack_name = header.get("name", pack_dir.name)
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

                dest_dir, mtype = install_pack_from_folder(pack_dir, manifest, module_type)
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
                nested_results = install_mcpack_or_mcaddon(nested_archive, _depth=_depth + 1, _max_depth=_max_depth)
                results.extend(nested_results)
            return results

        raise ValueError(
            "manifest.json が見つかりませんでした。\n"
            "選択したファイルが正しいパックファイルか確認してください。"
        )


def preview_mcpack_or_mcaddon(archive_path: Path, _depth=0, _max_depth=5):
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
                safe_extract_zip(zf, tmp_dir)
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
                    "name": header.get("name", pack_dir.name),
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
                nested_results = preview_mcpack_or_mcaddon(nested_archive, _depth=_depth + 1, _max_depth=_max_depth)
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


def list_worlds_in_dir(base_dir: Path):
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
            "size": format_size(folder_size_bytes(entry)),
            "icon": icon,
        })
    return results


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


def import_mcworld(archive_path: Path):
    """.mcworld を minecraftWorlds にインポートします。"""
    ensure_dir(get_minecraft_worlds_dir())
    with tempfile.TemporaryDirectory(prefix="mcee_world_import_") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        try:
            with zipfile.ZipFile(archive_path, "r") as zf:
                safe_extract_zip(zf, tmp_dir)
        except zipfile.BadZipFile:
            raise ValueError("このファイルは正しい .mcworld / ZIP 形式ではありません。")
        world_root = find_imported_world_root(tmp_dir)
        world_name = read_world_name(world_root) or archive_path.stem
        dest_name = sanitize_folder_name(world_name) or sanitize_folder_name(archive_path.stem)
        dest_dir = unique_dir_path(get_minecraft_worlds_dir(), dest_name)
        shutil.copytree(str(world_root), str(dest_dir))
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


# MCPEDL GAS Web API クライアント

MCPEDL_API_BASE = "https://script.google.com/macros/s/AKfycbxeksbkuu_jPJehUG-5H912KXcz_aE6MW0vtE1GeQuRPtnbz2WA36FbTJYCe7yyT1Ht/exec"
MCPEDL_DOWNLOAD_PROXY_BASE = "https://sky-ymst.onrender.com/proxy/"
MCPEDL_IMAGE_PROXY_BASE = "https://wsrv.nl/"
MCPEDL_DOWNLOAD_TIMEOUT_SECONDS = 300


class McpedlApiError(Exception):
    """MCPEDL API 呼び出しで発生したエラーです。"""

    def __init__(self, message, code="UNKNOWN", status=None):
        super().__init__(message)
        self.code = code
        self.status = status


def call_mcpedl_api(params: dict, api_key: str = "", timeout=45):
    """MCPEDL GAS Web APIをGETで呼び出し、dataを返します。"""
    query = dict(params or {})
    if api_key:
        query["key"] = api_key
    url = MCPEDL_API_BASE + "?" + urllib.parse.urlencode(query)
    req = urllib.request.Request(url, headers={
        "User-Agent": "MCEE Util/1.0 (+Python urllib)",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise McpedlApiError(f"APIへの接続に失敗しました。HTTP {e.code}", code="HTTP_ERROR", status=e.code)
    except urllib.error.URLError as e:
        raise McpedlApiError(f"APIへの接続に失敗しました。{e.reason}", code="NETWORK_ERROR")
    except Exception as e:
        raise McpedlApiError(f"APIへの接続に失敗しました。{e}", code="REQUEST_FAILED")

    try:
        data = json.loads(raw)
    except Exception:
        raise McpedlApiError("APIレスポンスをJSONとして解析できませんでした。", code="INVALID_JSON")

    if not data.get("ok"):
        err = data.get("error", {}) or {}
        raise McpedlApiError(
            err.get("message", "APIエラーが発生しました。"),
            code=err.get("code", "API_ERROR"),
            status=err.get("status"),
        )
    return data.get("data")


def _normalize_mcpedl_search_items(items):
    """API結果のnameが欠ける場合にslug等から補完します。"""
    normalized = []
    for item in items or []:
        item = dict(item or {})
        url = item.get("url") or ""
        post_id = item.get("id") or ""
        name = item.get("name") or item.get("title") or ""
        if not name:
            slug = post_id or Path(urllib.parse.urlparse(url).path.strip("/")).name
            name = re.sub(r"[-_]+", " ", slug).strip().title() if slug else "不明なパック"
        item["name"] = name or "不明なパック"
        item["id"] = post_id or Path(urllib.parse.urlparse(url).path.strip("/")).name
        normalized.append(item)
    return normalized


def search_mcpedl(query: str, page=1, api_key: str = ""):
    data = call_mcpedl_api({"action": "search", "q": query, "page": page}, api_key=api_key)
    data = dict(data or {})
    data["list"] = _normalize_mcpedl_search_items(data.get("list", []))
    return data


def get_mcpedl_detail(post_id: str, api_key: str = ""):
    data = call_mcpedl_api({"action": "detail", "id": post_id}, api_key=api_key)
    data = dict(data or {})
    # detail側のtitleが欠けても、表示が空にならないよう最低限補完します。
    if not data.get("title"):
        data["title"] = re.sub(r"[-_]+", " ", str(post_id or "")).strip().title() or "不明なパック"
    return data


def get_mcpedl_download_url(file_id, api_key: str = ""):
    """download APIを呼び出し、data.url を返す仕様です。"""
    return call_mcpedl_api({"action": "download", "id": file_id}, api_key=api_key)


def get_mcpedl_latest(page=1, api_key: str = ""):
    data = call_mcpedl_api({"action": "latest", "page": page}, api_key=api_key)
    data = dict(data or {})
    data["list"] = _normalize_mcpedl_search_items(data.get("list", []))
    return data


def short_text(value, limit=320):
    """長いテキストを詳細表示用に短くします。"""
    value = str(value or "").strip()
    if len(value) <= limit:
        return value
    return value[:limit].rstrip() + "..."


def proxied_download_url(download_url: str):
    """取得済みのダウンロードURLをRenderプロキシ経由のURLに変換します。

    sky-ymst.onrender.com 側は /proxy/[url] 形式を想定しているため、
    URL全体を percent-encode せず、そのまま後ろへ連結します。
    空白など明らかにURLとして危険な文字だけ最小限エンコードします。
    """
    if not download_url:
        return download_url
    raw = str(download_url).strip().replace(" ", "%20")
    return MCPEDL_DOWNLOAD_PROXY_BASE + raw


def normalize_bool(value, default=False):
    """configなどから来る値を安全にboolへ変換します。"""
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on", "y")
    return bool(value)


def proxied_mcpedl_image_url(image_url: str, size=64):
    """MCPEDL画像URLをwsrv.nlの画像プロキシ経由URLへ変換します。"""
    if not image_url:
        return ""
    return (
        MCPEDL_IMAGE_PROXY_BASE
        + "?url=" + urllib.parse.quote(str(image_url), safe="")
        + f"&w={size}&h={size}&fit=cover&output=png"
    )


def cache_mcpedl_image(image_url: str, size=64):
    """検索結果アイコン用にwsrv.nl経由で画像をキャッシュし、ローカルパスを返します。失敗時はNone。"""
    if not image_url:
        return None
    cache_dir = APP_DIR / "cache" / "mcpedl_images"
    ensure_dir(cache_dir)
    proxy_url = proxied_mcpedl_image_url(image_url, size=size)
    key = hashlib.sha1(proxy_url.encode("utf-8")).hexdigest()
    dest = cache_dir / f"{key}.png"
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    req = urllib.request.Request(proxy_url, headers={
        "User-Agent": "MCEE Util/1.0 (+Python urllib)",
        "Accept": "image/png,image/*,*/*",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = response.read()
        if data:
            dest.write_bytes(data)
            return dest
    except Exception:
        return None
    return None


def get_downloads_dir(config=None):
    """アプリのダウンロード保存先を返します。相対パスならAPP_DIR基準です。"""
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


def download_url_to_file(url: str, save_dir: Path, fallback_name="download.bin", allow_insecure_ssl_fallback=False, forbid_external_redirect=False):
    """
    指定URLからファイルを保存し、保存先Pathを返します。
    通常はSSL証明書を検証しますが、一部の配布サイトで証明書チェーン不備がある場合に限り、
    allow_insecure_ssl_fallback=True なら検証なしで再試行します。
    """
    ensure_dir(save_dir)

    def _attempt(context=None):
        req = urllib.request.Request(url, headers={
            "User-Agent": "MCEE Util/1.0 (+Python urllib)",
            "Accept": "*/*",
        })

        if forbid_external_redirect:
            original_host = urllib.parse.urlparse(url).netloc.lower()

            class _NoExternalRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, req, fp, code, msg, headers, newurl):
                    new_host = urllib.parse.urlparse(newurl).netloc.lower()
                    if new_host and new_host != original_host:
                        raise McpedlApiError(
                            f"プロキシが外部URLへリダイレクトしました。プロキシモード時は直接接続を防ぐため中止します。\n{newurl}",
                            code="PROXY_REDIRECT_BLOCKED"
                        )
                    return super().redirect_request(req, fp, code, msg, headers, newurl)

            handlers = [_NoExternalRedirect()]
            if context is not None:
                handlers.append(urllib.request.HTTPSHandler(context=context))
            opener = urllib.request.build_opener(*handlers)
            response_ctx = opener.open(req, timeout=MCPEDL_DOWNLOAD_TIMEOUT_SECONDS)
        else:
            response_ctx = urllib.request.urlopen(req, timeout=MCPEDL_DOWNLOAD_TIMEOUT_SECONDS, context=context)

        with response_ctx as response:
            filename = filename_from_url_or_headers(response.geturl(), response.headers, fallback=fallback_name)
            dest = unique_file_path(save_dir, filename)
            temp_dest = dest.with_suffix(dest.suffix + ".part")
            with open(temp_dest, "wb") as f:
                shutil.copyfileobj(response, f)
            temp_dest.replace(dest)
            return dest

    temp_dest = None
    try:
        return _attempt(context=None)
    except Exception as first_error:
        # 一部の外部ダウンロード先で CA 証明書の basicConstraints が不正なケースがあるため、
        # 設定が許可している場合のみ、実ファイル取得でSSL検証なし再試行を行います。
        is_ssl_verify_error = False
        if isinstance(first_error, urllib.error.URLError):
            reason = getattr(first_error, "reason", None)
            is_ssl_verify_error = isinstance(reason, ssl.SSLError) or "CERTIFICATE_VERIFY_FAILED" in str(reason)
        is_ssl_verify_error = is_ssl_verify_error or isinstance(first_error, ssl.SSLError) or "CERTIFICATE_VERIFY_FAILED" in str(first_error)
        if allow_insecure_ssl_fallback and is_ssl_verify_error:
            try:
                ctx = ssl._create_unverified_context()
                return _attempt(context=ctx)
            except Exception:
                try:
                    if temp_dest is not None and temp_dest.exists():
                        temp_dest.unlink()
                except Exception:
                    pass
                raise
        try:
            if temp_dest is not None and temp_dest.exists():
                temp_dest.unlink()
        except Exception:
            pass
        raise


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
    script_path = Path(__file__).resolve()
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
    try:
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

class MCEEUtilApp:
    """
    MCEE Util のメインアプリケーションクラスです。
    tkinter の Tk ルートウィンドウを1つ持ち、その中に ttk.Notebook (タブ) を配置します。
    """

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_NAME)
        self.apply_app_icon()
        self.root.geometry("1080x700")
        self.root.minsize(860, 560)
        # スマホアプリ風に見えるよう、起動時の最大化は行わず、コンパクトな初期サイズにします。
        # 必要な場合はユーザーが手動で広げられます。

        self.config = load_config()
        I18N.set_language(self.config.get("language", LANGUAGE_SYSTEM))
        self.tr = tr
        self.current_theme = resolve_theme(self.config.get("theme", THEME_SYSTEM))
        self.colors = get_theme_colors(self.current_theme)

        # Windows標準のゴシック系UIフォントを全体に適用します。
        self.configure_default_fonts()

        self.style = ttk.Style(self.root)
        # "clam" テーマはカスタム色をつけやすいため採用します
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass  # clam が無い環境では標準テーマのまま続行

        self.apply_theme_colors()

        # 起動時に必要なフォルダを作成しておく（失敗してもアプリは継続する）
        try:
            ensure_all_dirs()
        except Exception as e:
            self.show_error(
                "初期化中にエラーが発生しました。\n"
                "Minecraft Education Edition のフォルダを確認できませんでしたが、"
                "アプリは起動を続けます。\n\n"
                f"詳細: {e}"
            )

        # ルート全体のレイアウト: 左サイドバー + 右コンテンツエリア
        # (Adobe製品のパネルレイアウトを意識し、上ではなく左にナビゲーションを配置)
        self.root_container = tk.Frame(self.root, bg=self.colors["bg"])
        self.root_container.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(self.root_container, width=172, bg=self.colors["sidebar_bg"], highlightthickness=1, highlightbackground=self.colors["border"])
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.content_area = tk.Frame(self.root_container, bg=self.colors["bg"])
        self.content_area.pack(side="left", fill="both", expand=True)

        self.tab_skin = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_resource = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_behavior = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_cape = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_world = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_download = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_settings = ttk.Frame(self.content_area, style="Card.TFrame")

        # ナビゲーション項目の定義。絵文字ではなく Segoe MDL2 Assets のWindows風アイコンを使います。
        self.nav_items = [
            {"key": "skin", "icon": "", "label": tr('カスタムスキン'), "frame": self.tab_skin},
            {"key": "resource", "icon": "", "label": tr('リソースパック'), "frame": self.tab_resource},
            {"key": "behavior", "icon": "", "label": tr('ビヘイビアパック'), "frame": self.tab_behavior},
            {"key": "cape", "icon": "", "label": tr('マント作成'), "frame": self.tab_cape},
            {"key": "world", "icon": "", "label": tr('ワールド'), "frame": self.tab_world},
            {"key": "download", "icon": "", "label": tr('ダウンロード'), "frame": self.tab_download},
            {"key": "settings", "icon": "", "label": tr('設定'), "frame": self.tab_settings},
        ]
        self.nav_buttons = {}
        self.active_nav_key = "skin"

        self.build_skin_tab(self.tab_skin)
        self.build_pack_tab(
            self.tab_resource,
            pack_kind="resource",
            get_dir_func=get_resource_packs_dir,
        )
        self.build_pack_tab(
            self.tab_behavior,
            pack_kind="behavior",
            get_dir_func=get_behavior_packs_dir,
        )
        self.build_cape_tab(self.tab_cape)
        self.build_world_tab(self.tab_world)
        self.build_download_tab(self.tab_download)
        self.build_settings_tab(self.tab_settings)

        self.build_sidebar()
        self.translate_widget_tree(self.root_container)
        self.show_tab("skin")

        self.refresh_skin_list()
        self.refresh_pack_list("resource")
        self.refresh_pack_list("behavior")
        self.refresh_world_list()

        if self.config.get("check_updates_on_startup", False):
            self.root.after(1500, lambda: self.safe_call(lambda: self.on_check_for_updates(silent=True)))

        # Windowsのファイル関連付けが未設定なら、起動後に一度だけ確認します。
        self.root.after(700, lambda: self.safe_call(self.maybe_prompt_file_association))

    # 共通ヘルパー: メッセージ表示

    def show_error(self, message: str):
        messagebox.showerror(APP_NAME, tr(message))

    def show_info(self, message: str):
        messagebox.showinfo(APP_NAME, tr(message))

    def show_toast(self, message: str, kind="success", duration=2600):
        """操作を止めない軽量通知を右下に表示します。"""
        try:
            old = getattr(self, "_toast_window", None)
            if old is not None and old.winfo_exists():
                old.destroy()
        except Exception:
            pass
        colors = {
            "success": ("#107C10", "#FFFFFF"),
            "info": (self.colors["accent"], "#FFFFFF"),
            "warning": ("#9D5D00", "#FFFFFF"),
        }
        bg, fg = colors.get(kind, colors["info"])
        toast = tk.Toplevel(self.root)
        toast.overrideredirect(True)
        toast.attributes("-topmost", True)
        frame = tk.Frame(toast, bg=bg, padx=14, pady=10)
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text=message, bg=bg, fg=fg, font=(UI_FONT, 10), justify="left", wraplength=420).pack()
        toast.update_idletasks()
        x = self.root.winfo_rootx() + self.root.winfo_width() - toast.winfo_width() - 22
        y = self.root.winfo_rooty() + self.root.winfo_height() - toast.winfo_height() - 22
        toast.geometry(f"+{max(0, x)}+{max(0, y)}")
        self._toast_window = toast
        toast.after(duration, lambda: toast.destroy() if toast.winfo_exists() else None)

    @staticmethod
    def set_buttons_enabled(buttons, enabled):
        """ttk/customtkinterのボタン状態をまとめて更新します。"""
        state = "normal" if enabled else "disabled"
        for button in buttons or []:
            try:
                button.configure(state=state)
            except Exception:
                pass

    def update_context_buttons(self, tree, buttons):
        selection = tree.selection()
        enabled = bool(selection) and not str(selection[0]).startswith("__empty_")
        self.set_buttons_enabled(buttons, enabled)

    def ask_yes_no(self, message: str) -> bool:
        if not self.config.get("confirm_dialogs", True):
            return True
        return messagebox.askyesno(APP_NAME, tr(message))

    def safe_call(self, func, error_title="エラーが発生しました"):
        """
        例外が起きても messagebox で日本語表示し、アプリ全体は落とさないための
        ラッパー関数です。ボタンのコマンドはこの関数経由で呼び出します。
        """
        try:
            func()
        except Exception as e:
            detail = traceback.format_exc()
            self.show_error(f"{error_title}\n\n{e}")
            print(detail)  # デバッグ用にコンソールにも出力する

    def apply_app_icon(self):
        """ウィンドウ左上・タスクバー用アイコンを設定します。

        優先順:
        1. app.ico / assets/app.ico / icon.ico
        2. app.png / assets/app.png / icon.png

        PyInstaller実行時は sys._MEIPASS も探します。
        exe自体のアイコンはビルド時の --icon で別途設定します。
        """
        search_roots = [APP_DIR]
        try:
            if getattr(sys, "_MEIPASS", None):
                search_roots.append(Path(sys._MEIPASS))
        except Exception:
            pass

        icon_names = ["app.ico", "icon.ico", "assets/app.ico", "assets/icon.ico"]
        png_names = ["app.png", "icon.png", "assets/app.png", "assets/icon.png"]

        for root_dir in search_roots:
            for name in icon_names:
                path = root_dir / name
                if path.exists():
                    try:
                        self.root.iconbitmap(str(path))
                        return
                    except Exception:
                        # 環境によって iconbitmap が .ico を受け付けない場合は、PNG化して iconphoto に渡します。
                        if HAS_PILLOW:
                            try:
                                with Image.open(path) as img:
                                    img = img.convert("RGBA")
                                    image = ImageTk.PhotoImage(img)
                                    self.root.iconphoto(True, image)
                                    self._app_icon_image = image
                                    return
                            except Exception:
                                pass

        for root_dir in search_roots:
            for name in png_names:
                path = root_dir / name
                if path.exists():
                    try:
                        image = tk.PhotoImage(file=str(path))
                        self.root.iconphoto(True, image)
                        self._app_icon_image = image  # 参照保持しないと消える場合がある
                        return
                    except Exception:
                        pass

    def configure_default_fonts(self):
        """tk/ttkの既定フォントをYu Gothic UIに揃え、明朝体フォールバックを避けます。"""
        for font_name in (
            "TkDefaultFont", "TkTextFont", "TkFixedFont",
            "TkMenuFont", "TkHeadingFont", "TkCaptionFont",
            "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont",
        ):
            try:
                tkfont.nametofont(font_name).configure(family=UI_FONT, size=10)
            except Exception:
                pass
        self.root.option_add("*Font", (UI_FONT, 10))

    def create_card(self, parent, padding=10, radius=6):
        """互換用: 軽い角丸が使える環境では丸めた面、無い場合はttk面を返します。"""
        return self.create_surface(parent, padding=padding, radius=radius)

    def create_surface(self, parent, padding=(8, 6), radius=6, border_width=1):
        """
        軽めの角丸Surfaceを作ります。customtkinterがある場合だけ角丸を有効化し、
        無い環境では通常のttk.Frameにフォールバックします。
        border_width=0 にすると表まわりの白い縁取りを消せます。
        """
        c = self.colors
        if isinstance(padding, int):
            padx = pady = padding
        else:
            padx, pady = padding

        if HAS_CUSTOMTKINTER:
            outer = ctk.CTkFrame(
                parent,
                fg_color=c["card_bg"],
                bg_color=c["bg"],
                border_color=c["border"],
                border_width=border_width,
                corner_radius=radius,
            )
            inner = tk.Frame(outer, bg=c["card_bg"], bd=0, highlightthickness=0)
            inner.pack(fill="both", expand=True, padx=padx, pady=pady)
            return outer, inner

        outer = ttk.Frame(parent, style="Surface.TFrame", padding=(padx, pady))
        return outer, outer

    def create_button(self, parent, text, command, kind="normal", width=None):
        """角丸ボタンを作ります。表示文字列は現在の言語へ翻訳します。"""
        text = tr(text)
        c = self.colors
        if HAS_CUSTOMTKINTER:
            if kind == "accent":
                fg_color = c["accent"]
                hover_color = c["select_bg"] if self.current_theme == THEME_LIGHT else c["select_bg"]
                text_color = c["accent_fg"]
                border_width = 0
                border_color = c["accent"]
            elif kind == "danger":
                fg_color = c["card_bg"]
                hover_color = c["accent_soft"]
                text_color = c["danger"]
                border_width = 1
                border_color = c["border"]
            else:
                fg_color = c["card_bg"]
                hover_color = c["accent_soft"]
                text_color = c["fg"]
                border_width = 1
                border_color = c["border"]
            return ctk.CTkButton(
                parent,
                text=text,
                command=command,
                fg_color=fg_color,
                bg_color=c["card_bg"],
                hover_color=hover_color,
                text_color=text_color,
                border_width=border_width,
                border_color=border_color,
                corner_radius=6,
                height=28,
                width=width if width is not None else 68,
                font=(UI_FONT, 12 if kind == "accent" else 11),
            )

        style = "Accent.TButton" if kind == "accent" else "Danger.TButton" if kind == "danger" else "TButton"
        return ttk.Button(parent, text=text, style=style, command=command)

    # テーマ適用

    def apply_theme_colors(self):
        """
        現在の self.colors (配色辞書) を使って ttk.Style と root ウィンドウに
        色を適用します。「角丸」そのものは表現できませんが、
        フラットな配色・余白・枠線でモダンな見た目を目指します。
        """
        c = self.colors
        style = self.style

        self.root.configure(bg=c["bg"])
        if HAS_CUSTOMTKINTER:
            ctk.set_appearance_mode("Dark" if self.current_theme == THEME_DARK else "Light")
            ctk.set_default_color_theme("blue")
        # tk標準ウィジェットにもテーマ色を回して、ダークモード時の白抜けを抑えます。
        self.root.option_add("*Background", c["bg"])
        self.root.option_add("*Foreground", c["fg"])
        self.root.option_add("*Entry.Background", c["card_bg"])
        self.root.option_add("*Entry.Foreground", c["fg"])
        self.root.option_add("*Text.Background", c["card_bg"])
        self.root.option_add("*Text.Foreground", c["fg"])

        # 全体のベーススタイル
        style.configure(".", background=c["bg"], foreground=c["fg"],
                         font=(UI_FONT, 9))

        # カード風フレーム（白背景の角丸っぽいパネルを演出）
        style.configure("Card.TFrame", background=c["bg"])
        # Surface は各コンテンツの面。角丸ではなく、静かな背景差と細い余白で整えます。
        style.configure("Surface.TFrame", background=c["card_bg"], relief="flat", borderwidth=0)
        style.configure("Toolbar.TFrame", background=c["card_bg"], relief="flat", borderwidth=0)
        style.configure("Card.TLabel", background=c["card_bg"], foreground=c["fg"])

        style.configure("TFrame", background=c["bg"])
        style.configure("TLabel", background=c["bg"], foreground=c["fg"])
        style.configure("Sub.TLabel", background=c["bg"], foreground=c["sub_fg"],
                         font=(UI_FONT, 9))
        style.configure("CardSub.TLabel", background=c["card_bg"], foreground=c["sub_fg"],
                         font=(UI_FONT, 9))
        style.configure("Heading.TLabel", background=c["bg"], foreground=c["fg"],
                         font=(UI_FONT, 14, "bold"))
        style.configure("CardHeading.TLabel", background=c["card_bg"], foreground=c["fg"],
                         font=(UI_FONT, 14, "bold"))

        # ノートブック（タブ）
        style.configure("MCEE.TNotebook", background=c["bg"], borderwidth=0)
        style.configure("MCEE.TNotebook.Tab",
                         background=c["tab_bg"], foreground=c["fg"],
                         padding=(16, 8), font=(UI_FONT, 9))
        style.map("MCEE.TNotebook.Tab",
                  background=[("selected", c["accent"])],
                  foreground=[("selected", c["accent_fg"])])

        style.configure("TButton",
                         background=c["card_bg"], foreground=c["fg"],
                         borderwidth=1, focusthickness=0,
                         padding=(8, 3), font=(UI_FONT, 9),
                         relief="flat")
        style.map("TButton",
                  background=[("active", c["select_bg"])])

        # アクセントボタン（主要な操作用: 追加・インストール等）
        style.configure("Accent.TButton",
                         background=c["accent"], foreground=c["accent_fg"],
                         borderwidth=0, padding=(9, 4),
                         font=(UI_FONT, 9, "bold"), relief="flat")
        style.map("Accent.TButton",
                  background=[("active", c["accent"])])

        # 危険操作ボタン（削除など）
        style.configure("Danger.TButton",
                         background=c["card_bg"], foreground=c["danger"],
                         borderwidth=1, padding=(10, 5),
                         font=(UI_FONT, 10), relief="flat")
        style.map("Danger.TButton",
                  background=[("active", c["select_bg"])])

        # Treeview（一覧表示）
        style.configure("Treeview",
                         background=c["card_bg"], fieldbackground=c["card_bg"],
                         foreground=c["fg"], rowheight=46,
                         borderwidth=0, relief="flat",
                         bordercolor=c["card_bg"], lightcolor=c["card_bg"], darkcolor=c["card_bg"],
                         font=(UI_FONT, 9))
        style.configure("Treeview.Heading",
                         background=c["tab_bg"], foreground=c["fg"],
                         borderwidth=0, relief="flat",
                         bordercolor=c["tab_bg"], lightcolor=c["tab_bg"], darkcolor=c["tab_bg"],
                         font=(UI_FONT, 9, "bold"))
        style.map("Treeview",
                  background=[("selected", c["select_bg"])],
                  foreground=[("selected", c["fg"])])

        # コンボボックス・ラジオボタン
        style.configure("TRadiobutton", background=c["card_bg"], foreground=c["fg"],
                         font=(UI_FONT, 9))
        style.configure("TCombobox", fieldbackground=c["card_bg"], background=c["card_bg"],
                         foreground=c["fg"], arrowcolor=c["fg"], bordercolor=c["border"], lightcolor=c["border"], darkcolor=c["border"])
        style.configure("TEntry", fieldbackground=c["card_bg"], background=c["card_bg"],
                         foreground=c["fg"], insertcolor=c["fg"], bordercolor=c["border"], lightcolor=c["border"], darkcolor=c["border"])
        style.map("TEntry", fieldbackground=[("readonly", c["card_bg"]), ("disabled", c["card_bg"])],
                  foreground=[("readonly", c["fg"]), ("disabled", c["sub_fg"])])
        style.configure("Vertical.TScrollbar", background=c["scrollbar"], troughcolor=c["bg"],
                         bordercolor=c["bg"], arrowcolor=c["fg"], relief="flat")

        # サイドバー・コンテンツエリア（tk標準Frameのため個別に色を当てる）
        if hasattr(self, "root_container"):
            self.root_container.configure(bg=c["bg"])
            self.content_area.configure(bg=c["bg"])
            self.sidebar.configure(bg=c["sidebar_bg"], highlightbackground=c["border"])
            self.build_sidebar_refresh()

    def build_sidebar_refresh(self):
        """テーマ変更時、既存のサイドバーを一旦作り直して新しい配色を反映します。"""
        for widget in self.sidebar.winfo_children():
            widget.destroy()
        self.build_sidebar()
        self.show_tab(self.active_nav_key)

    def translate_widget_tree(self, widget):
        """Translate existing widget labels, notebook tabs, headings, and row values."""
        try:
            if "text" in widget.keys():
                current = widget.cget("text")
                translated = tr(current)
                if translated != current:
                    widget.configure(text=translated)
        except Exception:
            pass
        if isinstance(widget, ttk.Treeview):
            try:
                for column in ("#0",) + tuple(widget.cget("columns")):
                    info = widget.heading(column)
                    if info.get("text"):
                        widget.heading(column, text=tr(info["text"]))
                for iid in widget.get_children(""):
                    item = widget.item(iid)
                    widget.item(iid, text=tr(item.get("text", "")), values=tuple(tr(v) for v in item.get("values", ())))
            except Exception:
                pass
        if isinstance(widget, ttk.Notebook):
            try:
                for tab_id in widget.tabs():
                    widget.tab(tab_id, text=tr(widget.tab(tab_id, "text")))
            except Exception:
                pass
        try:
            for child in widget.winfo_children():
                self.translate_widget_tree(child)
        except Exception:
            pass

    def rebuild_application(self):
        """Preserve window/page state and rebuild all widgets for theme/language changes."""
        page = getattr(self, "active_nav_key", "skin")
        geometry = self.root.geometry()
        state = self.root.state()
        try:
            self.root.option_clear()
        except Exception:
            pass
        for child in list(self.root.winfo_children()):
            try:
                child.destroy()
            except Exception:
                pass
        new_app = MCEEUtilApp(self.root)
        try:
            new_app.show_tab(page)
            self.root.geometry(geometry)
            if state == "zoomed":
                self.root.state("zoomed")
        except Exception:
            pass

    def change_language(self, language_code):
        if language_code not in SUPPORTED_LANGUAGES:
            language_code = LANGUAGE_SYSTEM
        self.config["language"] = language_code
        save_config(self.config)
        self.rebuild_application()

    def change_theme(self, new_theme_setting):
        """テーマ設定を保存し、UI全体を新しい配色で再構築します。"""
        if new_theme_setting not in (THEME_LIGHT, THEME_DARK, THEME_SYSTEM):
            new_theme_setting = THEME_SYSTEM
        self.config["theme"] = new_theme_setting
        save_config(self.config)
        self.rebuild_application()

    # サイドバーナビゲーション（左側タブ）

    def build_sidebar(self):
        """
        画面左側に配置するナビゲーションを構築します。
        Adobe製品のような、アイコン＋ラベルを縦に並べたシンプルな構成です。
        """
        c = self.colors

        # 上部のアプリタイトル部分。左に小さなアプリアイコン、右にタイトルを配置します。
        title_frame = tk.Frame(self.sidebar, bg=c["sidebar_bg"])
        title_frame.pack(fill="x", pady=(10, 8), padx=10)

        # app.ico をアプリ左上のアイコンとして表示します。見つからない場合だけ簡易アイコンにフォールバックします。
        icon_path = find_app_icon_path()
        if icon_path and HAS_PILLOW:
            try:
                with Image.open(icon_path) as img:
                    img = img.convert("RGBA")
                    img.thumbnail((28, 28))
                    self._sidebar_app_icon_image = ImageTk.PhotoImage(img)
                tk.Label(title_frame, image=self._sidebar_app_icon_image, bg=c["sidebar_bg"], bd=0).pack(side="left", padx=(0, 8))
            except Exception:
                icon_path = None
        if not icon_path or not HAS_PILLOW:
            app_icon = tk.Canvas(title_frame, width=28, height=28, bg=c["sidebar_bg"], highlightthickness=0, bd=0)
            app_icon.pack(side="left", padx=(0, 8))
            try:
                app_icon.create_rectangle(1, 1, 27, 27, fill=c["accent"], outline=c["accent"], width=0)
                app_icon.create_text(14, 14, text="", fill=c["accent_fg"], font=(UI_ICON_FONT, 14))
            except Exception:
                pass

        title_text = tk.Frame(title_frame, bg=c["sidebar_bg"])
        title_text.pack(side="left", fill="x", expand=True)
        tk.Label(
            title_text, text=APP_NAME, bg=c["sidebar_bg"], fg=c["fg"],
            font=(UI_FONT, 11, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            title_text, text="Minecraft Education", bg=c["sidebar_bg"], fg=c["sub_fg"],
            font=(UI_FONT, 8), anchor="w",
        ).pack(fill="x", pady=(1, 0))

        self.nav_buttons = {}
        for item in self.nav_items:
            self.nav_buttons[item["key"]] = self._create_nav_button(item)

        # 下部にバージョン情報だけ小さく表示（余白を活かして軽やかに）
        version_label = tk.Label(
            self.sidebar, text=f"v{APP_VERSION}", bg=c["sidebar_bg"], fg=c["sub_fg"],
            font=(UI_FONT, 8),
        )
        version_label.pack(side="bottom", pady=12)

    def _create_nav_button(self, item):
        """サイドバー内の1つのナビゲーション項目（アイコン＋ラベル）を作ります。"""
        c = self.colors
        key = item["key"]

        row = tk.Frame(self.sidebar, bg=c["sidebar_bg"], cursor="hand2")
        row.pack(fill="x", padx=6, pady=1)

        # 選択中であることを示す左端のアクセントバー
        indicator = tk.Frame(row, bg=c["sidebar_bg"], width=3)
        indicator.pack(side="left", fill="y")

        inner = tk.Frame(row, bg=c["sidebar_bg"])
        inner.pack(side="left", fill="both", expand=True, ipady=6)

        icon_label = tk.Label(
            inner, text=item["icon"], bg=c["sidebar_bg"], fg=c["fg"],
            font=(UI_ICON_FONT, 13), width=2,
        )
        icon_label.pack(side="left", padx=(7, 5))

        text_label = tk.Label(
            inner, text=item["label"], bg=c["sidebar_bg"], fg=c["fg"],
            font=(UI_FONT, 9), anchor="w",
        )
        text_label.pack(side="left", fill="x", expand=True)

        widgets = [row, indicator, inner, icon_label, text_label]
        for w in widgets:
            w.bind("<Button-1>", lambda e, k=key: self.show_tab(k))
        # ホバー時にうっすら色を変える（Adobe製品らしい軽快な反応）
        for w in [row, inner, icon_label, text_label]:
            w.bind("<Enter>", lambda e, k=key: self._on_nav_hover(k, True))
            w.bind("<Leave>", lambda e, k=key: self._on_nav_hover(k, False))

        return {"row": row, "indicator": indicator, "inner": inner,
                "icon": icon_label, "text": text_label}

    def _on_nav_hover(self, key, hovering):
        """ナビゲーション項目にマウスが乗った際の軽いハイライト表現。"""
        if key == self.active_nav_key:
            return  # 選択中の項目は常時ハイライトなのでホバー処理は不要
        c = self.colors
        btn = self.nav_buttons.get(key)
        if not btn:
            return
        bg = c["accent_soft"] if hovering else c["sidebar_bg"]
        for w in (btn["row"], btn["inner"], btn["icon"], btn["text"]):
            w.configure(bg=bg)

    def show_tab(self, key):
        """指定したキーのページをコンテンツエリアに表示し、サイドバーの選択状態を更新します。"""
        self.active_nav_key = key
        c = self.colors

        for item in self.nav_items:
            item["frame"].pack_forget()

        for item in self.nav_items:
            if item["key"] == key:
                item["frame"].pack(fill="both", expand=True, padx=8, pady=8)

        for k, btn in self.nav_buttons.items():
            is_active = (k == key)
            bg = c["sidebar_active"] if is_active else c["sidebar_bg"]
            bar_color = c["accent"] if is_active else c["sidebar_bg"]
            fg = c["accent"] if is_active else c["fg"]
            font_weight = "bold" if is_active else "normal"
            btn["row"].configure(bg=bg)
            btn["inner"].configure(bg=bg)
            btn["icon"].configure(bg=bg, fg=fg)
            btn["text"].configure(bg=bg, fg=fg, font=(UI_FONT, 9, font_weight))
            btn["indicator"].configure(bg=bar_color)

    def _transparent_thumbnail(self, size=44):
        """アイコン無し行でも位置がずれないよう、透明な固定サイズ画像を返します。"""
        if not hasattr(self, "_transparent_thumbnails"):
            self._transparent_thumbnails = {}
        if size not in self._transparent_thumbnails:
            if HAS_PILLOW:
                img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                self._transparent_thumbnails[size] = ImageTk.PhotoImage(img)
            else:
                self._transparent_thumbnails[size] = tk.PhotoImage(width=size, height=size)
        return self._transparent_thumbnails[size]

    def _load_square_thumbnail(self, image_path: Path, size=44):
        """
        画像を固定サイズの透明キャンバスに中央配置して返します。
        元画像の解像度や縦横比が違っても、Treeview内で横位置・縦位置が揃います。
        """
        if not image_path.exists():
            return self._transparent_thumbnail(size)

        if HAS_PILLOW:
            try:
                with Image.open(image_path) as src:
                    src = src.convert("RGBA")
                    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.BICUBIC)
                    src.thumbnail((size, size), resample)
                    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                    x = (size - src.width) // 2
                    y = (size - src.height) // 2
                    canvas.paste(src, (x, y), src)
                    return ImageTk.PhotoImage(canvas)
            except Exception:
                return self._transparent_thumbnail(size)

        # Pillow未導入の場合の簡易フォールバック。
        # 高品質リサイズはできませんが、透明プレースホルダーで行のずれは抑えます。
        try:
            img = tk.PhotoImage(file=str(image_path))
            w, h = img.width(), img.height()
            if w <= 0 or h <= 0:
                return self._transparent_thumbnail(size)
            factor = max(1, max(w, h) // size)
            if factor > 1:
                img = img.subsample(factor, factor)
            return img
        except Exception:
            return self._transparent_thumbnail(size)

    def load_pack_icon_thumbnail(self, pack_dir: Path, size=44):
        """pack_icon.pngを固定サイズに正規化して読み込みます。"""
        return self._load_square_thumbnail(pack_dir / "pack_icon.png", size=size)

    def make_tree_sortable(self, tree, columns, column_types=None):
        """列見出しクリックでソートし、現在方向を矢印で表示します。"""
        tree._sort_reverse = {}
        tree._sort_labels = {}
        tree._sort_types = column_types or {}
        for col in columns:
            heading = tree.heading(col)
            text = heading.get("text", "") if isinstance(heading, dict) else ""
            tree._sort_labels[col] = text
            tree.heading(col, text=text, command=lambda c=col: self.sort_tree_by_column(tree, c))

    def sort_tree_by_column(self, tree, col):
        reverse = bool(getattr(tree, "_sort_reverse", {}).get(col, False))
        value_type = getattr(tree, "_sort_types", {}).get(col, "text")

        def key(value):
            text = str(value or "").strip()
            if value_type == "number":
                try:
                    return float(re.sub(r"[^0-9.\-]", "", text) or 0)
                except Exception:
                    return 0.0
            if value_type == "version":
                return parse_version_tuple(text)
            if value_type == "size":
                match = re.match(r"([0-9.]+)\s*(B|KB|MB|GB|TB)?", text.upper())
                if not match:
                    return 0
                units = {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3, "TB": 1024**4}
                return float(match.group(1)) * units.get(match.group(2) or "B", 1)
            return text.casefold()

        rows = [(key(tree.set(iid, col)), iid) for iid in tree.get_children("") if not str(iid).startswith("__empty_")]
        rows.sort(reverse=reverse)
        for index, (_, iid) in enumerate(rows):
            tree.move(iid, "", index)
        tree._sort_reverse[col] = not reverse
        for column, label in getattr(tree, "_sort_labels", {}).items():
            suffix = (" ▼" if reverse else " ▲") if column == col else ""
            tree.heading(column, text=label + suffix)
    # 1. カスタムスキン管理タブ

    def build_skin_tab(self, parent):
        """
        カスタムスキン管理タブのUIを構築します。
        スキンプレビューは一覧の先頭列に表示し、検索・名前編集・腕幅変更に対応します。
        """
        toolbar_outer, toolbar = self.create_surface(parent, padding=(8, 6), radius=6, border_width=1)
        toolbar_outer.pack(fill="x", padx=0, pady=(0, 6))

        title_area = ttk.Frame(toolbar, style="Toolbar.TFrame")
        title_area.pack(side="left", fill="x", expand=True)
        ttk.Label(title_area, text=tr('カスタムスキン'), style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(title_area, text=f"{CUSTOM_SKIN_PACK_NAME} のPNGスキンを管理", style="CardSub.TLabel").pack(anchor="w")

        actions = ttk.Frame(toolbar, style="Toolbar.TFrame")
        actions.pack(side="right")
        self.create_button(actions, "＋ 追加", lambda: self.safe_call(self.on_add_skin), "accent", width=78).pack(side="left", padx=(0, 4))
        self.skin_edit_button = self.create_button(actions, "名前・腕幅", lambda: self.safe_call(self.on_edit_skin), "normal", width=96)
        self.skin_edit_button.pack(side="left", padx=(0, 4))
        self.skin_delete_button = self.create_button(actions, "削除", lambda: self.safe_call(self.on_remove_skin), "danger", width=62)
        self.skin_delete_button.pack(side="left", padx=(12, 4))
        self.create_button(actions, "更新", lambda: self.safe_call(self.refresh_skin_list), "normal", width=62).pack(side="left", padx=(0, 4))
        self.create_button(actions, "開く", lambda: self.safe_call(self.on_open_skin_folder), "normal", width=62).pack(side="left", padx=(0, 4))
        self.create_button(actions, "エクスポート", lambda: self.safe_call(self.on_export_skin_pack), "normal", width=96).pack(side="left")

        # 検索バーはヘッダーではなく、表のすぐ上に配置します。
        self.skin_search_var = tk.StringVar(value="")
        self.skin_search_var.trace_add("write", lambda *args: self.safe_call(self.refresh_skin_list))
        search_outer, search_frame = self.create_surface(parent, padding=(8, 4), radius=6, border_width=1)
        search_outer.pack(fill="x", padx=0, pady=(0, 6))
        ttk.Label(search_frame, text=tr('検索'), style="CardSub.TLabel").pack(side="left", padx=(0, 6))
        ttk.Entry(search_frame, textvariable=self.skin_search_var, font=(UI_FONT, 10)).pack(side="left", fill="x", expand=True)
        self.create_button(search_frame, "クリア", lambda: self.skin_search_var.set(""), "normal", width=62).pack(side="left", padx=(6, 0))
        self.skin_count_label = ttk.Label(search_frame, text="", style="CardSub.TLabel")
        self.skin_count_label.pack(side="right", padx=(8, 0))

        list_outer, list_frame = self.create_surface(parent, padding=(2, 2), radius=6, border_width=0)
        list_outer.pack(fill="both", expand=True)

        columns = ("name", "model", "texture")
        self.skin_tree = ttk.Treeview(list_frame, columns=columns, show="tree headings", selectmode="browse", height=10)
        self.skin_tree.heading("#0", text="")
        self.skin_tree.heading("name", text=tr('スキン名'))
        self.skin_tree.heading("model", text=tr('腕幅'))
        self.skin_tree.heading("texture", text=tr('テクスチャファイル'))
        self.skin_tree.column("#0", width=64, anchor="center", stretch=False)
        self.skin_tree.column("name", width=220, anchor="w")
        self.skin_tree.column("model", width=90, anchor="center")
        self.skin_tree.column("texture", width=280, anchor="w")
        self.make_tree_sortable(self.skin_tree, columns)
        self.skin_tree.pack(side="left", fill="both", expand=True)
        self.skin_tree.bind("<<TreeviewSelect>>", lambda e: self.update_context_buttons(self.skin_tree, [self.skin_edit_button, self.skin_delete_button]))
        self.skin_tree.bind("<Double-1>", lambda e: self.safe_call(self.on_edit_skin))
        self.skin_tree.bind("<Button-3>", self.show_skin_context_menu)
        self.skin_tree.bind("<Button-2>", self.show_skin_context_menu)

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.skin_tree.yview)
        self.skin_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.update_context_buttons(self.skin_tree, [self.skin_edit_button, self.skin_delete_button])

    def refresh_skin_list(self):
        """CustomSkin パックのスキン一覧を Treeview に反映します。"""
        ensure_custom_skin_pack()
        data = load_skins_json()
        for item in self.skin_tree.get_children():
            self.skin_tree.delete(item)
        self._skin_thumb_images = {}
        pack_dir = get_custom_skin_pack_dir()
        q = ""
        if hasattr(self, "skin_search_var"):
            q = (self.skin_search_var.get() or "").lower().strip()
        total_count = len(data.get("skins", []))
        shown_count = 0
        for idx, skin in enumerate(data.get("skins", [])):
            name = skin.get("localization_name", "(名称不明)")
            texture = skin.get("texture", "")
            geometry = skin.get("geometry", "geometry.humanoid.custom")
            model_label = "Alex/細腕" if geometry == "geometry.humanoid.customSlim" else "Steve/標準"
            if q and q not in name.lower() and q not in texture.lower() and q not in model_label.lower():
                continue
            thumb = self._load_skin_face_thumbnail(pack_dir / texture, size=44) if texture else None
            iid = f"skin_{idx}"
            if thumb is not None:
                self._skin_thumb_images[iid] = thumb
            self.skin_tree.insert("", "end", iid=iid, image=thumb if thumb is not None else "", values=(name, model_label, texture))
            shown_count += 1
        if hasattr(self, "skin_count_label"):
            self.skin_count_label.configure(text=tr(f"{shown_count} / {total_count} 件"))
        if shown_count == 0:
            message = tr("検索条件に一致するスキンはありません" if q else "まだスキンがありません。［＋ 追加］から登録できます")
            self.skin_tree.insert("", "end", iid="__empty_skin", values=(message, ""), tags=("empty",))
        self.update_context_buttons(self.skin_tree, [self.skin_edit_button, self.skin_delete_button])

    def _load_texture_thumbnail(self, png_path: Path, size=36):
        """スキンPNGも固定サイズの透明キャンバスに中央配置して読み込みます。"""
        return self._load_square_thumbnail(png_path, size=size)

    def _load_skin_face_thumbnail(self, png_path: Path, size=44):
        """
        Minecraftスキンの一覧用プレビューを作ります。
        顔の正面 8x8 部分を切り出し、背景を付けて見やすく拡大します。
        顔部分が透明または取得できない場合は、全体サムネイルへフォールバックします。
        """
        if not png_path.exists():
            return self._transparent_thumbnail(size)

        if HAS_PILLOW:
            try:
                with Image.open(png_path) as src:
                    src = src.convert("RGBA")
                    w, h = src.size
                    scale = max(1, round(w / 64))
                    if w < 16 * scale or h < 16 * scale:
                        return self._load_square_thumbnail(png_path, size=size)

                    face = src.crop((8 * scale, 8 * scale, 16 * scale, 16 * scale))
                    # 帽子/外側レイヤーを合成します。
                    if w >= 48 * scale and h >= 16 * scale:
                        hat = src.crop((40 * scale, 8 * scale, 48 * scale, 16 * scale))
                        if hat.getbbox() is not None:
                            face.alpha_composite(hat)

                    # 顔が完全透明なら、全体サムネイルへフォールバックします。
                    if face.getbbox() is None:
                        return self._load_square_thumbnail(png_path, size=size)

                    resample = getattr(getattr(Image, "Resampling", Image), "NEAREST", Image.NEAREST)
                    face = face.resize((size, size), resample)
                    bg_hex = self.colors.get("card_bg", "#FFFFFF")
                    bg_rgb = tuple(int(bg_hex.lstrip("#")[i:i+2], 16) for i in (0, 2, 4)) if isinstance(bg_hex, str) and bg_hex.startswith("#") and len(bg_hex) == 7 else (255, 255, 255)
                    canvas = Image.new("RGBA", (size, size), (*bg_rgb, 255))
                    canvas.paste(face, (0, 0), face)
                    return ImageTk.PhotoImage(canvas)
            except Exception:
                return self._load_square_thumbnail(png_path, size=size)

        return self._load_square_thumbnail(png_path, size=size)

    def _ask_skin_name_and_geometry(self, default_name, current_geometry="geometry.humanoid.custom"):
        """スキン表示名と腕幅モデルを取得します。現在値を反映した小さなダイアログを表示します。"""
        result = {"ok": False, "name": None, "geometry": None}
        dialog = tk.Toplevel(self.root)
        dialog.title(tr("スキン情報"))
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.configure(bg=self.colors["card_bg"])

        name_var = tk.StringVar(value=default_name)
        geometry_var = tk.StringVar(
            value=current_geometry if current_geometry in ("geometry.humanoid.custom", "geometry.humanoid.customSlim") else "geometry.humanoid.custom"
        )

        body = ttk.Frame(dialog, style="Surface.TFrame", padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=tr('スキン名'), style="CardSub.TLabel").pack(anchor="w")
        name_entry = ttk.Entry(body, textvariable=name_var, font=(UI_FONT, 9), width=32)
        name_entry.pack(fill="x", pady=(2, 10))
        ttk.Label(body, text=tr('腕幅'), style="CardSub.TLabel").pack(anchor="w")
        ttk.Radiobutton(body, text=tr('Steve / 標準腕'), variable=geometry_var, value="geometry.humanoid.custom").pack(anchor="w", pady=(2, 0))
        ttk.Radiobutton(body, text=tr('Alex / 細腕'), variable=geometry_var, value="geometry.humanoid.customSlim").pack(anchor="w", pady=(2, 8))

        buttons = ttk.Frame(body, style="Surface.TFrame")
        buttons.pack(fill="x")

        def on_ok():
            result["ok"] = True
            result["name"] = (name_var.get() or default_name).strip() or default_name
            result["geometry"] = geometry_var.get()
            dialog.destroy()

        def on_cancel():
            dialog.destroy()

        self.create_button(buttons, "OK", on_ok, "accent", width=72).pack(side="right", padx=(4, 0))
        self.create_button(buttons, "キャンセル", on_cancel, "normal", width=90).pack(side="right")
        name_entry.focus_set()
        try:
            dialog.grab_set()
            self.root.wait_window(dialog)
        except Exception:
            # テスト環境などでwait_windowが無い場合はキャンセル扱いにします。
            return None, None
        if not result["ok"]:
            return None, None
        return result["name"], result["geometry"]

    def on_add_skin(self):
        """PNGファイルを選択して CustomSkin パックへ追加します。"""
        file_path = filedialog.askopenfilename(
            title=tr("追加するPNGスキンを選択してください"),
            filetypes=[("PNG画像", "*.png")],
        )
        if not file_path:
            return
        png_path = Path(file_path)
        if png_path.suffix.lower() != ".png":
            self.show_error("PNG形式のファイルを選択してください。")
            return
        name, geometry = self._ask_skin_name_and_geometry(png_path.stem)
        if name is None:
            return
        entry = add_skin_to_pack(png_path, display_name=name, geometry=geometry)
        self.refresh_skin_list()
        self.show_info(f"スキンを追加しました。\n\n名前: {entry.get('localization_name')}\n腕幅: {'Alex/細腕' if geometry == 'geometry.humanoid.customSlim' else 'Steve/標準'}")

    def on_edit_skin(self):
        """選択したスキンの表示名と腕幅モデルを変更します。"""
        selection = self.skin_tree.selection()
        if not selection:
            self.show_error("編集するスキンを選択してください。")
            return
        values = self.skin_tree.item(selection[0], "values")
        if len(values) < 3:
            self.show_error("選択したスキン情報を取得できませんでした。")
            return
        current_name, _, texture = values[0], values[1], values[2]
        data = load_skins_json()
        current_geometry = "geometry.humanoid.custom"
        for s in data.get("skins", []):
            if s.get("texture") == texture:
                current_geometry = s.get("geometry", current_geometry)
                break
        name, geometry = self._ask_skin_name_and_geometry(current_name, current_geometry)
        if name is None:
            return
        if edit_skin_metadata(texture, name, geometry):
            self.refresh_skin_list()
            self.show_info("スキン情報を更新しました。")
        else:
            self.show_error("skins.json 内の対象スキンを見つけられませんでした。")

    def on_remove_skin(self):
        """選択中のスキンを削除します。"""
        selection = self.skin_tree.selection()
        if not selection:
            self.show_error("削除するスキンを一覧から選択してください。")
            return

        values = self.skin_tree.item(selection[0], "values")
        name = values[0] if len(values) > 0 else ""
        texture = values[2] if len(values) > 2 else values[1] if len(values) > 1 else ""

        if not self.ask_yes_no(f"スキン「{name}」を削除します。よろしいですか？"):
            return

        removed = remove_skin_from_pack(texture)
        self.refresh_skin_list()
        if removed:
            self.show_info(f"スキン「{name}」を削除しました。")
        else:
            self.show_error("スキンの削除に失敗しました（既に存在しない可能性があります）。")

    def on_export_skin_pack(self):
        """CustomSkin パックを .mcpack としてエクスポートします。"""
        dest_path = filedialog.asksaveasfilename(
            title=tr("エクスポート先を選択してください"),
            defaultextension=".mcpack",
            filetypes=[("Minecraft パックファイル", "*.mcpack")],
            initialfile=f"{CUSTOM_SKIN_PACK_NAME}.mcpack",
        )
        if not dest_path:
            return

        export_skin_pack_as_mcpack(Path(dest_path))
        self.show_info(f"エクスポートが完了しました。\n保存先: {dest_path}")

    def _select_tree_item_under_pointer(self, tree, event):
        """右クリック位置の行を選択状態にします。空白ならNoneを返します。"""
        iid = tree.identify_row(event.y)
        if iid:
            tree.selection_set(iid)
            tree.focus(iid)
            return iid
        return None

    def _popup_menu(self, menu, event):
        """tk.Menuを安全に表示します。"""
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except Exception:
                pass

    def show_skin_context_menu(self, event):
        """カスタムスキン一覧の右クリックメニューを表示します。"""
        iid = self._select_tree_item_under_pointer(self.skin_tree, event)
        if not iid:
            return
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label=tr("名前/腕幅を変更"), command=lambda: self.safe_call(self.on_edit_skin))
        menu.add_command(label=tr("PNGファイルを開く"), command=lambda: self.safe_call(self.on_open_selected_skin_file))
        menu.add_separator()
        menu.add_command(label=tr("削除"), command=lambda: self.safe_call(self.on_remove_skin))
        menu.add_separator()
        menu.add_command(label=tr("CustomSkinフォルダを開く"), command=lambda: self.safe_call(self.on_open_skin_folder))
        self._popup_menu(menu, event)

    def on_open_selected_skin_file(self):
        """選択中スキンのPNGファイルを開きます。"""
        selection = self.skin_tree.selection()
        if not selection:
            self.show_error("開くスキンを選択してください。")
            return
        values = self.skin_tree.item(selection[0], "values")
        texture = values[2] if len(values) > 2 else values[1] if len(values) > 1 else ""
        if not texture:
            self.show_error("スキンのテクスチャファイル名を取得できませんでした。")
            return
        png_path = get_custom_skin_pack_dir() / texture
        if not png_path.exists():
            self.show_error(f"PNGファイルが見つかりません。\n{png_path}")
            return
        try:
            os.startfile(str(png_path))
        except AttributeError:
            open_folder_in_explorer(png_path.parent)

    def show_pack_context_menu(self, pack_kind, event):
        """リソース/ビヘイビアパック一覧の右クリックメニューを表示します。"""
        state = getattr(self, f"pack_state_{pack_kind}")
        tree = state["tree"]
        iid = self._select_tree_item_under_pointer(tree, event)
        if not iid:
            return
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label=tr("名前を変更"), command=lambda k=pack_kind: self.safe_call(lambda: self.on_edit_pack_name(k)))
        menu.add_command(label=tr(".mcpackとして書き出す"), command=lambda k=pack_kind: self.safe_call(lambda: self.on_export_pack(k)))
        menu.add_command(label=tr("フォルダを開く"), command=lambda k=pack_kind: self.safe_call(lambda: self.on_open_selected_pack_folder(k)))
        menu.add_separator()
        menu.add_command(label=tr("削除"), command=lambda k=pack_kind: self.safe_call(lambda: self.on_delete_pack(k)))
        self._popup_menu(menu, event)

    def on_open_selected_pack_folder(self, pack_kind):
        """選択中パックのフォルダを開きます。"""
        pack_dir = self._selected_pack_dir(pack_kind)
        if pack_dir is None:
            return
        open_folder_in_explorer(pack_dir)

    def on_open_skin_folder(self):
        """CustomSkin パックのフォルダをエクスプローラーで開きます。"""
        pack_dir = ensure_custom_skin_pack()
        open_folder_in_explorer(pack_dir)

    # グローバルリソース管理
    def open_global_resource_manager(self):
        """有効/無効の2一覧で global_resource_packs.json を編集します。"""
        try:
            original_entries = load_global_resource_packs()
        except Exception as e:
            self.show_error(
                "グローバルリソース設定を読み込めませんでした。現在のファイルは変更していません。\n\n"
                f"{get_global_resource_packs_path()}\n\n{e}"
            )
            return

        installed = list_packs_in_dir(get_resource_packs_dir())
        installed_by_uuid = {}
        for info in installed:
            pack_uuid = str(info.get("uuid", "")).strip().lower()
            if pack_uuid and pack_uuid != "不明":
                installed_by_uuid[pack_uuid] = info

        # 既存エントリは順番・未知フィールド・未検出パックも含め、そのまま保持します。
        active_items = []
        active_uuids = set()
        for index, entry in enumerate(original_entries):
            if isinstance(entry, dict):
                pack_id = str(entry.get("pack_id", "")).strip()
                info = installed_by_uuid.get(pack_id.lower()) if pack_id else None
                name = info.get("name") if info else (pack_id or f"不明な設定 #{index + 1}")
                version = entry.get("version", info.get("version") if info else "不明")
                if pack_id:
                    active_uuids.add(pack_id.lower())
            else:
                pack_id, info = "", None
                name, version = f"不明な設定 #{index + 1}", "不明"
            active_items.append({
                "entry": entry, "had_original_entry": True, "pack_id": pack_id,
                "info": info, "name": str(name), "version": version,
            })

        inactive_items = []
        for info in installed:
            pack_id = str(info.get("uuid", "")).strip()
            if not pack_id or pack_id == "不明" or pack_id.lower() in active_uuids:
                continue
            inactive_items.append({
                "entry": None, "had_original_entry": False, "pack_id": pack_id,
                "info": info,
                "name": str(info.get("name", info.get("folder", "不明"))),
                "version": info.get("version", "不明"),
            })
        inactive_items.sort(key=lambda item: item["name"].casefold())

        window = tk.Toplevel(self.root)
        window.title(tr("グローバルリソース管理"))
        window.transient(self.root)
        window.configure(bg=self.colors["bg"])
        apply_window_icon(window)

        # 画面内に確実に収まる初期サイズ。最大化に頼らず、小さい画面でも操作可能にします。
        window.update_idletasks()
        screen_w = max(640, window.winfo_screenwidth())
        screen_h = max(480, window.winfo_screenheight())
        window_w = min(1080, max(600, screen_w - 40))
        window_h = min(680, max(380, screen_h - 100))
        pos_x = max(0, (screen_w - window_w) // 2)
        pos_y = max(0, (screen_h - window_h) // 2)
        window.geometry(f"{window_w}x{window_h}+{pos_x}+{pos_y}")
        window.minsize(min(600, screen_w), min(380, screen_h))

        def version_text(value):
            if isinstance(value, list):
                return ".".join(str(v) for v in value)
            return str(value if value not in (None, "") else "不明")

        def save_changes():
            saved_entries = []
            for item in active_items:
                if item.get("had_original_entry"):
                    saved_entries.append(item["entry"])
                    continue
                info = item.get("info") or {}
                pack_id = item.get("pack_id") or str(info.get("uuid", "")).strip()
                if not pack_id:
                    continue
                version = info.get("version", item.get("version", [1, 0, 0]))
                if isinstance(version, str):
                    parts = version.split(".")
                    if parts and all(part.isdigit() for part in parts):
                        version = [int(part) for part in parts]
                saved_entries.append({"pack_id": pack_id, "version": version})
            save_global_resource_packs(saved_entries)
            messagebox.showinfo(
                APP_NAME,
                tr("保存しました。\n\n反映されない場合は体験版で設定を開いて閉じてください"),
                parent=window,
            )
            window.destroy()

        # メイン画面と同様、重要な操作は最上部のツールバーへ固定します。
        toolbar = ttk.Frame(window, style="Card.TFrame", padding=(10, 7))
        toolbar.pack(fill="x")
        title_area = ttk.Frame(toolbar, style="Card.TFrame")
        title_area.pack(side="left", fill="x", expand=True)
        ttk.Label(title_area, text=tr("グローバルリソース管理"), style="Heading.TLabel").pack(anchor="w")
        ttk.Label(
            title_area, text=tr("選択したパックを矢印で移動し、保存してください。"),
            style="Sub.TLabel",
        ).pack(anchor="w")
        self.create_button(toolbar, "保存", lambda: self.safe_call(save_changes), "accent", width=82).pack(side="right")
        self.create_button(toolbar, "閉じる", window.destroy, "normal", width=72).pack(side="right", padx=(0, 6))

        # 一覧だけが残り領域を使う、無駄の少ない3列レイアウトです。
        body = ttk.Frame(window, style="Card.TFrame", padding=(8, 6, 8, 8))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1, uniform="pack_columns")
        body.columnconfigure(1, weight=0)
        body.columnconfigure(2, weight=1, uniform="pack_columns")
        body.rowconfigure(1, weight=1)

        active_title = ttk.Label(body, text="", style="Heading.TLabel")
        inactive_title = ttk.Label(body, text="", style="Heading.TLabel")
        active_title.grid(row=0, column=0, sticky="w", pady=(0, 4))
        inactive_title.grid(row=0, column=2, sticky="w", pady=(0, 4))

        def make_tree(column):
            frame = ttk.Frame(body, style="Card.TFrame")
            frame.grid(row=1, column=column, sticky="nsew")
            frame.columnconfigure(0, weight=1)
            frame.rowconfigure(0, weight=1)
            tree = ttk.Treeview(
                frame, columns=("name", "version"), show="headings",
                selectmode="extended", height=8,
            )
            tree.heading("name", text=tr("パック名"))
            tree.heading("version", text=tr("バージョン"))
            tree.column("name", width=160, minwidth=70, anchor="w", stretch=True)
            tree.column("version", width=74, minwidth=54, anchor="center", stretch=False)
            y_scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
            x_scroll = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
            tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
            tree.grid(row=0, column=0, sticky="nsew")
            y_scroll.grid(row=0, column=1, sticky="ns")
            x_scroll.grid(row=1, column=0, sticky="ew")
            return tree

        active_tree = make_tree(0)
        inactive_tree = make_tree(2)
        item_maps = {"active": {}, "inactive": {}}

        def refresh_trees():
            active_tree.delete(*active_tree.get_children())
            inactive_tree.delete(*inactive_tree.get_children())
            item_maps["active"].clear()
            item_maps["inactive"].clear()
            active_title.configure(text=f"{tr('有効化済み')}  ({len(active_items)})")
            inactive_title.configure(text=f"{tr('無効')}  ({len(inactive_items)})")
            for side, tree, items in (
                ("active", active_tree, active_items),
                ("inactive", inactive_tree, inactive_items),
            ):
                for index, item in enumerate(items):
                    iid = f"{side}_{index}"
                    item_maps[side][iid] = item
                    suffix = "" if item.get("info") else "  (未検出)"
                    tree.insert("", "end", iid=iid, values=(
                        item["name"] + suffix, version_text(item["version"]),
                    ))

        def move_selected(source_tree, source_name, source_items, target_items):
            selected = list(source_tree.selection())
            moving = [item_maps[source_name][iid] for iid in selected if iid in item_maps[source_name]]
            for item in moving:
                if item in source_items:
                    source_items.remove(item)
                    target_items.append(item)
            if moving:
                refresh_trees()

        controls = ttk.Frame(body, style="Card.TFrame", padding=(5, 0))
        controls.grid(row=1, column=1, sticky="ns")
        controls.rowconfigure(0, weight=1)
        controls.rowconfigure(3, weight=1)
        self.create_button(
            controls, "→", lambda: move_selected(active_tree, "active", active_items, inactive_items),
            "normal", width=42,
        ).grid(row=1, column=0, pady=(0, 5))
        self.create_button(
            controls, "←", lambda: move_selected(inactive_tree, "inactive", inactive_items, active_items),
            "accent", width=42,
        ).grid(row=2, column=0)

        active_tree.bind("<Double-1>", lambda e: move_selected(active_tree, "active", active_items, inactive_items))
        inactive_tree.bind("<Double-1>", lambda e: move_selected(inactive_tree, "inactive", inactive_items, active_items))
        window.bind("<Control-s>", lambda e: self.safe_call(save_changes))
        window.bind("<Escape>", lambda e: window.destroy())
        refresh_trees()

    # 2. & 3. リソースパック / ビヘイビアパック 共通タブ
    # 両タブはロジックがほぼ共通のため、pack_kind ("resource" / "behavior") を
    # パラメータとして受け取り、同じ構築関数を使い回します。

    def build_pack_tab(self, parent, pack_kind, get_dir_func):
        """リソースパック / ビヘイビアパック共通の管理タブUIを構築します。"""
        label_jp = "リソースパック" if pack_kind == "resource" else "ビヘイビアパック"
        state_key = f"pack_state_{pack_kind}"
        search_var = tk.StringVar(value="")
        setattr(self, state_key, {"get_dir_func": get_dir_func, "tree": None, "kind": pack_kind, "search_var": search_var, "details_label": None, "action_buttons": [], "count_label": None})
        search_var.trace_add("write", lambda *args, k=pack_kind: self.safe_call(lambda: self.refresh_pack_list(k)))

        toolbar_outer, toolbar = self.create_surface(parent, padding=(8, 6), radius=6, border_width=1)
        toolbar_outer.pack(fill="x", padx=0, pady=(0, 6))
        title_area = ttk.Frame(toolbar, style="Toolbar.TFrame")
        title_area.pack(side="left", fill="x", expand=True)
        ttk.Label(title_area, text=tr(label_jp), style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(title_area, text=tr('.mcpack / .mcaddon の読み込み・削除・検索・編集'), style="CardSub.TLabel").pack(anchor="w")
        actions = ttk.Frame(toolbar, style="Toolbar.TFrame")
        actions.pack(side="right")
        self.create_button(actions, "＋ 追加", lambda: self.safe_call(lambda: self.on_install_pack(pack_kind)), "accent", width=78).pack(side="left", padx=(0, 4))
        edit_button = self.create_button(actions, "名前変更", lambda: self.safe_call(lambda: self.on_edit_pack_name(pack_kind)), "normal", width=82)
        edit_button.pack(side="left", padx=(0, 4))
        export_button = self.create_button(actions, "エクスポート", lambda: self.safe_call(lambda: self.on_export_pack(pack_kind)), "normal", width=104)
        export_button.pack(side="left", padx=(0, 4))
        delete_button = self.create_button(actions, "削除", lambda: self.safe_call(lambda: self.on_delete_pack(pack_kind)), "danger", width=62)
        delete_button.pack(side="left", padx=(12, 4))
        getattr(self, state_key)["action_buttons"] = [edit_button, export_button, delete_button]
        if pack_kind == "resource":
            self.create_button(
                actions, "グローバル管理",
                lambda: self.safe_call(self.open_global_resource_manager),
                "normal", width=112,
            ).pack(side="left", padx=(0, 4))
        self.create_button(actions, "更新", lambda: self.safe_call(lambda: self.refresh_pack_list(pack_kind)), "normal", width=62).pack(side="left", padx=(0, 4))
        self.create_button(actions, "フォルダ", lambda: self.safe_call(lambda: self.on_open_pack_folder(pack_kind)), "normal", width=72).pack(side="left")

        search_outer, search_frame = self.create_surface(parent, padding=(8, 4), radius=6, border_width=1)
        search_outer.pack(fill="x", padx=0, pady=(0, 6))
        ttk.Label(search_frame, text=tr('検索'), style="CardSub.TLabel").pack(side="left", padx=(0, 6))
        ttk.Entry(search_frame, textvariable=search_var, font=(UI_FONT, 10)).pack(side="left", fill="x", expand=True)
        self.create_button(search_frame, "クリア", lambda v=search_var: v.set(""), "normal", width=62).pack(side="left", padx=(6, 0))
        count_label = ttk.Label(search_frame, text="", style="CardSub.TLabel")
        count_label.pack(side="right", padx=(8, 0))
        getattr(self, state_key)["count_label"] = count_label

        list_outer, list_frame = self.create_surface(parent, padding=(2, 2), radius=6, border_width=0)
        list_outer.pack(fill="both", expand=True)
        columns = ("name", "version")
        tree = ttk.Treeview(list_frame, columns=columns, show="tree headings", selectmode="browse", height=10)
        tree.heading("#0", text="")
        tree.heading("name", text=tr('パック名'))
        tree.heading("version", text=tr('バージョン'))
        tree.column("#0", width=64, anchor="center", stretch=False)
        tree.column("name", width=260, anchor="w")
        tree.column("version", width=86, anchor="center")
        self.make_tree_sortable(tree, columns, {"version": "version"})
        tree.pack(side="left", fill="both", expand=True)
        tree.bind("<<TreeviewSelect>>", lambda e, k=pack_kind: (self.update_pack_details(k), self.update_context_buttons(tree, getattr(self, f"pack_state_{k}")["action_buttons"])))
        tree.bind("<Double-1>", lambda e, k=pack_kind: self.safe_call(lambda: self.on_open_selected_pack_folder(k)))
        tree.bind("<Button-3>", lambda e, k=pack_kind: self.show_pack_context_menu(k, e))
        tree.bind("<Button-2>", lambda e, k=pack_kind: self.show_pack_context_menu(k, e))
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        getattr(self, state_key)["tree"] = tree
        detail_outer, detail_frame = self.create_surface(parent, padding=(8, 6), radius=6, border_width=1)
        detail_outer.pack(fill="x", pady=(6, 0))
        detail_label = ttk.Label(detail_frame, text=tr('パックを選択すると詳細を表示します。'), style="CardSub.TLabel", justify="left")
        detail_label.pack(anchor="w")
        getattr(self, state_key)["details_label"] = detail_label

    def refresh_pack_list(self, pack_kind):
        """指定パック種別の一覧を Treeview に反映します。"""
        state = getattr(self, f"pack_state_{pack_kind}")
        tree = state["tree"]
        base_dir = state["get_dir_func"]()
        for item in tree.get_children():
            tree.delete(item)
        if not hasattr(self, "_pack_icon_images"):
            self._pack_icon_images = {}
        self._pack_icon_images[pack_kind] = {}
        q = (state.get("search_var").get() if state.get("search_var") else "").lower().strip()
        packs = list_packs_in_dir(base_dir)
        shown_count = 0
        for info in packs:
            haystack = " ".join([str(info.get("name", "")), str(info.get("uuid", "")), str(info.get("version", "")), str(info.get("folder", ""))]).lower()
            if q and q not in haystack:
                continue
            thumb = self.load_pack_icon_thumbnail(info["folder"])
            iid = str(info["folder"])
            if thumb is not None:
                self._pack_icon_images[pack_kind][iid] = thumb
            tree.insert("", "end", iid=iid, image=thumb if thumb is not None else "", values=(info["name"], info["version"]))
            shown_count += 1
        count_label = state.get("count_label")
        if count_label:
            count_label.configure(text=tr(f"{shown_count} / {len(packs)} 件"))
        if shown_count == 0:
            message = tr("検索条件に一致するパックはありません" if q else "インストール済みのパックはありません")
            tree.insert("", "end", iid=f"__empty_{pack_kind}", values=(message, "", ""), tags=("empty",))
        self.update_context_buttons(tree, state.get("action_buttons"))
        self.update_pack_details(pack_kind)

    def update_pack_details(self, pack_kind):
        """選択中パックの詳細情報を表示します。"""
        state = getattr(self, f"pack_state_{pack_kind}")
        label = state.get("details_label")
        tree = state.get("tree")
        if not label or not tree:
            return
        selection = tree.selection()
        if not selection:
            label.configure(text=tr('パックを選択すると詳細を表示します。'))
            return
        if str(selection[0]).startswith("__empty_"):
            label.configure(text=tr('パックを追加すると、ここに詳細が表示されます。'))
            return
        pack_dir = Path(selection[0])
        info = read_manifest_info(pack_dir)
        text = f"名前: {info.get('name')}    バージョン: {info.get('version')}    UUID: {info.get('uuid')}\nフォルダ: {pack_dir}"
        label.configure(text=tr(text))

    def _selected_pack_dir(self, pack_kind):
        state = getattr(self, f"pack_state_{pack_kind}")
        tree = state["tree"]
        selection = tree.selection()
        if not selection:
            self.show_error("対象のパックを選択してください。")
            return None
        return Path(selection[0])

    def ask_text_dialog(self, title, label_text, initial_value=""):
        """ネイティブのsimpledialogではなく、アプリの見た目に合わせた入力ダイアログを表示します。"""
        result = {"ok": False, "value": None}
        dialog = tk.Toplevel(self.root)
        dialog.title(tr(title))
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.configure(bg=self.colors["card_bg"])

        body = ttk.Frame(dialog, style="Surface.TFrame", padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=tr(label_text), style="CardSub.TLabel").pack(anchor="w")
        value_var = tk.StringVar(value=initial_value or "")
        entry = ttk.Entry(body, textvariable=value_var, font=(UI_FONT, 9), width=40)
        entry.pack(fill="x", pady=(4, 10))

        buttons = ttk.Frame(body, style="Surface.TFrame")
        buttons.pack(fill="x")

        def on_ok():
            result["ok"] = True
            result["value"] = value_var.get().strip()
            dialog.destroy()

        def on_cancel():
            dialog.destroy()

        self.create_button(buttons, "OK", on_ok, "accent", width=72).pack(side="right", padx=(4, 0))
        self.create_button(buttons, "キャンセル", on_cancel, "normal", width=90).pack(side="right")
        entry.focus_set()
        try:
            dialog.grab_set()
            self.root.wait_window(dialog)
        except Exception:
            return None
        if not result["ok"]:
            return None
        return result["value"]

    def on_edit_pack_name(self, pack_kind):
        """選択したパックの manifest.json header.name を編集します。"""
        pack_dir = self._selected_pack_dir(pack_kind)
        if pack_dir is None:
            return
        info = read_manifest_info(pack_dir)
        new_name = self.ask_text_dialog(APP_NAME, "新しいパック名を入力してください", info.get("name", ""))
        if not new_name:
            return
        update_pack_display_name(pack_dir, new_name.strip())
        self.refresh_pack_list(pack_kind)
        self.show_info("パック名を更新しました。\n※安全のためフォルダ名は変更していません。")

    def on_export_pack(self, pack_kind):
        """選択したリソース/ビヘイビアパックを .mcpack として書き出します。"""
        pack_dir = self._selected_pack_dir(pack_kind)
        if pack_dir is None:
            return
        default_name = sanitize_folder_name(read_manifest_info(pack_dir).get("name", pack_dir.name)) + ".mcpack"
        dest = filedialog.asksaveasfilename(title=tr(".mcpack としてエクスポート"), defaultextension=".mcpack", initialfile=default_name, filetypes=[("Minecraft Pack", "*.mcpack"), ("ZIP", "*.zip")])
        if not dest:
            return
        export_pack_folder_as_mcpack(pack_dir, Path(dest))
        self.show_info(f"エクスポートしました。\n{dest}")

    def on_install_pack(self, pack_kind):
        """.mcpack / .mcaddon / .zip を複数選択して、内容プレビュー確認後にインストールします。"""
        label_jp = "リソースパック" if pack_kind == "resource" else "ビヘイビアパック"
        file_paths = filedialog.askopenfilenames(
            title=f"インストールする{label_jp}ファイルを選択してください（複数選択可）",
            filetypes=[
                ("Minecraftパック/ZIP", "*.mcpack *.mcaddon *.zip"),
                ("mcpackファイル", "*.mcpack"),
                ("mcaddonファイル", "*.mcaddon"),
                ("ZIPファイル", "*.zip"),
                ("すべてのファイル", "*.*"),
            ],
        )
        if not file_paths:
            return

        archive_paths = [Path(path) for path in file_paths]
        invalid = [path for path in archive_paths if path.suffix.lower() not in (".mcpack", ".mcaddon", ".zip")]
        if invalid:
            self.show_error(".mcpack / .mcaddon / .zip ファイルだけを選択してください。\n\n" + "\n".join(str(p) for p in invalid))
            return

        all_previews = []
        lines = [f"選択ファイル数: {len(archive_paths)}", "", "含まれるパック:"]
        try:
            for archive_path in archive_paths:
                preview = preview_mcpack_or_mcaddon(archive_path)
                all_previews.append((archive_path, preview))
                lines.append("")
                lines.append(f"ファイル: {archive_path.name}")
                for item in preview:
                    module_type = item.get("module_type")
                    kind_label = "リソース" if module_type == "resources" else "ビヘイビア" if module_type == "data" else f"不明({module_type})"
                    source = item.get("source_archive", archive_path.name)
                    lines.append(f"- [{kind_label}] {item.get('name')}  v{item.get('version')}  ({source})")
        except Exception as e:
            self.show_error(f"プレビュー中にエラーが発生しました。\n{e}")
            return

        lines.append("")
        lines.append("この内容をまとめてインストールしますか？")
        if not self.ask_yes_no("\n".join(lines)):
            return

        installed = []
        skipped = []
        errors = []
        for archive_path, _ in all_previews:
            try:
                results = install_mcpack_or_mcaddon(archive_path)
                for r in results:
                    r = dict(r)
                    r["source_archive"] = archive_path.name
                    if r.get("installed"):
                        installed.append(r)
                    else:
                        skipped.append(r)
            except Exception as e:
                errors.append((archive_path.name, str(e)))

        self.refresh_pack_list("resource")
        self.refresh_pack_list("behavior")
        msg_lines = ["読み込みが完了しました。", ""]
        if installed:
            msg_lines.append("インストール済み:")
            for r in installed:
                kind = "リソース" if r.get("module_type") == "resources" else "ビヘイビア" if r.get("module_type") == "data" else "不明"
                msg_lines.append(f"- [{kind}] {r.get('name')} ({r.get('source_archive')})")
        if skipped:
            msg_lines.append("")
            msg_lines.append("スキップ:")
            for r in skipped:
                msg_lines.append(f"- {r.get('name')} (type={r.get('module_type')}, {r.get('source_archive')})")
        if errors:
            msg_lines.append("")
            msg_lines.append("エラー:")
            for filename, detail in errors:
                msg_lines.append(f"- {filename}: {detail}")
        self.show_info("\n".join(msg_lines))

    def on_delete_pack(self, pack_kind):
        """選択中のパックフォルダを削除します。"""
        state = getattr(self, f"pack_state_{pack_kind}")
        tree = state["tree"]
        selection = tree.selection()
        if not selection:
            self.show_error("削除するパックを一覧から選択してください。")
            return

        folder_path = Path(selection[0])
        pack_name = tree.item(selection[0], "values")[0]

        if not self.ask_yes_no(f"パック「{pack_name}」を削除します。\nこの操作は取り消せません。よろしいですか？"):
            return

        if folder_path.exists():
            shutil.rmtree(str(folder_path))

        self.refresh_pack_list(pack_kind)
        self.show_info(f"パック「{pack_name}」を削除しました。")

    def on_open_pack_folder(self, pack_kind):
        """パック種別のベースフォルダ（resource_packs / behavior_packs）を開きます。"""
        state = getattr(self, f"pack_state_{pack_kind}")
        base_dir = state["get_dir_func"]()
        ensure_dir(base_dir)
        open_folder_in_explorer(base_dir)


    # 4. マント作成タブ

    def build_cape_tab(self, parent):
        """CustomCape リソースパックのマント画像を subpacks で管理するUIを構築します。"""
        self.cape_items = load_custom_cape_items_from_pack()
        self.cape_preview_image = None

        toolbar_outer, toolbar = self.create_surface(parent, padding=(8, 6), radius=6, border_width=1)
        toolbar_outer.pack(fill="x", padx=0, pady=(0, 6))

        title_area = ttk.Frame(toolbar, style="Toolbar.TFrame")
        title_area.pack(side="left", fill="x", expand=True)
        ttk.Label(title_area, text=tr('マント作成'), style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(title_area, text=tr('複数のマントを登録し、サブパックで切り替えます。'), style="CardSub.TLabel").pack(anchor="w")

        actions = ttk.Frame(toolbar, style="Toolbar.TFrame")
        actions.pack(side="right")
        self.create_button(actions, "画像追加", lambda: self.safe_call(self.on_add_cape_images), "accent", width=86).pack(side="left", padx=(0, 4))
        self.create_button(actions, "名前変更", lambda: self.safe_call(self.on_rename_cape_image), "normal", width=86).pack(side="left", padx=(0, 4))
        self.create_button(actions, "削除", lambda: self.safe_call(self.on_remove_cape_image), "danger", width=62).pack(side="left", padx=(0, 4))
        self.create_button(actions, "再反映", lambda: self.safe_call(self.on_generate_cape_pack), "normal", width=72).pack(side="left", padx=(0, 4))
        self.create_button(actions, "パック出力", lambda: self.safe_call(self.on_export_cape_mcpack), "normal", width=104).pack(side="left", padx=(0, 4))
        self.create_button(actions, "開く", lambda: self.safe_call(self.on_open_cape_pack_folder), "normal", width=62).pack(side="left")

        note_outer, note = self.create_surface(parent, padding=(10, 8), radius=6, border_width=1)
        note_outer.pack(fill="x", padx=0, pady=(0, 6))
        ttk.Label(
            note,
            text=tr('対応形式: PNG・64 x 32 px。追加・名前変更・削除は CustomCape に自動反映されます。'),
            style="CardSub.TLabel",
            wraplength=800,
            justify="left",
        ).pack(anchor="w")

        outer, body = self.create_surface(parent, padding=(8, 6), radius=6, border_width=1)
        outer.pack(fill="both", expand=True, padx=0, pady=0)

        list_area = ttk.Frame(body, style="Surface.TFrame")
        list_area.pack(side="left", fill="both", expand=True, padx=(0, 8))

        columns = ("name", "folder", "file", "size")
        tree = ttk.Treeview(list_area, columns=columns, show="headings", height=12, style="MCEE.Treeview")
        tree.heading("name", text=tr('マント名'))
        tree.heading("folder", text=tr('サブパック'))
        tree.heading("file", text=tr('画像ファイル'))
        tree.heading("size", text=tr('画像サイズ'))
        tree.column("name", width=160, anchor="w")
        tree.column("folder", width=90, anchor="center")
        tree.column("file", width=320, anchor="w")
        tree.column("size", width=100, anchor="center")
        yscroll = ttk.Scrollbar(list_area, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=yscroll.set)
        tree.pack(side="left", fill="both", expand=True)
        yscroll.pack(side="right", fill="y")
        tree.bind("<<TreeviewSelect>>", lambda event: self.safe_call(self.update_cape_preview))
        tree.bind("<Double-1>", lambda event: self.safe_call(self.on_rename_cape_image))
        self.cape_tree = tree
        self.make_tree_sortable(tree, columns)

        preview_area = ttk.Frame(body, style="Surface.TFrame", width=180)
        preview_area.pack(side="right", fill="y")
        preview_area.pack_propagate(False)
        ttk.Label(preview_area, text=tr('プレビュー'), style="CardHeading.TLabel").pack(anchor="w", pady=(0, 6))
        self.cape_preview_label = ttk.Label(preview_area, text=tr('画像を選択してください'), style="CardSub.TLabel", anchor="center")
        self.cape_preview_label.pack(fill="x", pady=(0, 8))
        self.cape_preview_info = ttk.Label(preview_area, text="", style="CardSub.TLabel", wraplength=160, justify="left")
        self.cape_preview_info.pack(anchor="w", fill="x")

        self.refresh_cape_list()

    def refresh_cape_list(self):
        """マント画像一覧を更新します。"""
        if not hasattr(self, "cape_tree"):
            return
        tree = self.cape_tree
        selected_iid = tree.selection()[0] if tree.selection() else None
        tree.delete(*tree.get_children())
        normalized = normalize_cape_subpack_items(self.cape_items)
        for index, item in enumerate(normalized):
            path = Path(item["texture_path"])
            size = get_image_size(path)
            size_text = f"{size[0]} x {size[1]}" if size else tr("不明")
            values = (item.get("display_name") or path.stem, item.get("folder_name"), str(path), size_text)
            iid = str(index)
            tree.insert("", "end", iid=iid, values=values)
        if selected_iid and tree.exists(selected_iid):
            tree.selection_set(selected_iid)
        elif normalized:
            tree.selection_set("0")
        self.update_cape_preview()

    def update_cape_preview(self):
        """選択中のマント画像を簡易プレビューします。"""
        if not hasattr(self, "cape_preview_label"):
            return
        selection = self.cape_tree.selection() if hasattr(self, "cape_tree") else []
        if not selection:
            self.cape_preview_image = None
            self.cape_preview_label.configure(image="", text=tr('画像を選択してください'))
            self.cape_preview_info.configure(text="")
            return
        index = int(selection[0])
        if index < 0 or index >= len(self.cape_items):
            return
        item = normalize_cape_subpack_items(self.cape_items)[index]
        path = Path(item["texture_path"])
        size = get_image_size(path)
        info = f"名前: {item.get('display_name')}\nサブパック: {item.get('folder_name')}\nサイズ: {size[0]} x {size[1]}" if size else f"名前: {item.get('display_name')}\nサブパック: {item.get('folder_name')}"
        self.cape_preview_info.configure(text=tr(info))
        try:
            if HAS_PILLOW:
                with Image.open(path) as img:
                    img = img.convert("RGBA")
                    # 64x32を見やすいように8倍表示します。
                    img = img.resize((CAPE_TEXTURE_WIDTH * 2, CAPE_TEXTURE_HEIGHT * 2), Image.Resampling.NEAREST)
                    self.cape_preview_image = ImageTk.PhotoImage(img)
            else:
                self.cape_preview_image = tk.PhotoImage(file=str(path))
            self.cape_preview_label.configure(image=self.cape_preview_image, text="")
        except Exception:
            self.cape_preview_image = None
            self.cape_preview_label.configure(image="", text=tr('プレビューできません'))

    def apply_cape_items(self, show_message=False):
        """現在の一覧を CustomCape に自動反映します。"""
        if self.cape_items:
            pack_dir = create_custom_cape_pack(get_custom_cape_pack_dir(), self.cape_items)
            self.cape_items = load_custom_cape_items_from_pack(pack_dir)
        else:
            pack_dir = get_custom_cape_pack_dir()
            clear_custom_cape_pack_textures(pack_dir)
        self.refresh_cape_list()
        self.refresh_pack_list("resource")
        if show_message:
            self.show_info("CustomCape に反映しました。\nMinecraft 側では CustomCape の歯車設定からサブパックを選択してください。")

    def on_add_cape_images(self):
        """PNG画像を選択して、CustomCape のサブパックへ即時反映します。"""
        paths = filedialog.askopenfilenames(
            title=tr("マント画像PNGを選択"),
            filetypes=[("PNG画像", "*.png"), ("すべてのファイル", "*.*")],
        )
        if not paths:
            return
        added = 0
        for raw_path in paths:
            path = Path(raw_path)
            if not is_valid_png_file(path):
                self.show_error(f"PNGファイルとして読み込めません。\n{path}")
                continue
            size = get_image_size(path)
            if size is not None and size != (CAPE_TEXTURE_WIDTH, CAPE_TEXTURE_HEIGHT):
                self.show_error(
                    f"マントテクスチャは {CAPE_TEXTURE_WIDTH}x{CAPE_TEXTURE_HEIGHT} px のPNGにしてください。\n"
                    f"現在のサイズ: {size[0]}x{size[1]} px\n{path}"
                )
                continue
            self.cape_items.append({"display_name": path.stem, "texture_path": str(path)})
            added += 1
        if added:
            self.apply_cape_items(show_message=True)

    def on_rename_cape_image(self):
        """選択中のマント名を変更し、manifest の subpack 名へ反映します。"""
        selection = self.cape_tree.selection()
        if not selection:
            self.show_error("名前を変更するマントを選択してください。")
            return
        index = int(selection[0])
        if index < 0 or index >= len(self.cape_items):
            return
        current = str(self.cape_items[index].get("display_name") or Path(self.cape_items[index].get("texture_path", "")).stem)
        new_name = self.ask_text_dialog(APP_NAME, "新しいマント名を入力してください", current)
        if not new_name:
            return
        self.cape_items[index]["display_name"] = new_name.strip()
        self.apply_cape_items(show_message=True)

    def on_remove_cape_image(self):
        """選択中のマント画像を一覧から削除し、自動反映します。"""
        selection = self.cape_tree.selection()
        if not selection:
            self.show_error("削除するマント画像を選択してください。")
            return
        indexes = sorted([int(iid) for iid in selection], reverse=True)
        for index in indexes:
            if 0 <= index < len(self.cape_items):
                del self.cape_items[index]
        self.apply_cape_items(show_message=True)

    def on_generate_cape_pack(self):
        """現在のマント一覧を CustomCape に再反映します。"""
        if not self.cape_items:
            self.show_error("反映するマント画像がありません。")
            return
        self.apply_cape_items(show_message=True)

    def on_export_cape_mcpack(self):
        """CustomCape を .mcpack として保存します。"""
        if not self.cape_items:
            self.show_error("出力するマント画像がありません。")
            return
        pack_dir = create_custom_cape_pack(get_custom_cape_pack_dir(), self.cape_items)
        self.cape_items = load_custom_cape_items_from_pack(pack_dir)
        self.refresh_cape_list()
        dest = filedialog.asksaveasfilename(
            title=tr("CustomCape を .mcpack として保存"),
            defaultextension=".mcpack",
            initialfile=f"{CUSTOM_CAPE_PACK_NAME}.mcpack",
            filetypes=[("Minecraft Pack", "*.mcpack"), ("すべてのファイル", "*.*")],
        )
        if not dest:
            return
        export_pack_folder_as_mcpack(pack_dir, Path(dest))
        self.refresh_pack_list("resource")
        self.show_info(f".mcpack 出力が完了しました。\n保存先: {dest}")

    def on_open_cape_pack_folder(self):
        """CustomCape フォルダを開きます。"""
        pack_dir = get_custom_cape_pack_dir()
        ensure_dir(pack_dir)
        open_folder_in_explorer(pack_dir)

    # 5. ワールド管理タブ

    def load_world_icon_thumbnail(self, icon_path: Path, size=44):
        """world_icon.jpeg/png を固定サイズで読み込みます。"""
        if icon_path is None:
            return self._transparent_thumbnail(size)
        return self._load_square_thumbnail(icon_path, size=size)

    def build_world_tab(self, parent):
        """Minecraft Education の minecraftWorlds を管理するタブです。"""
        self.world_state = {"tree": None, "search_var": tk.StringVar(value=""), "details_label": None, "action_buttons": [], "count_label": None}
        self.world_state["search_var"].trace_add("write", lambda *args: self.safe_call(self.refresh_world_list))

        toolbar_outer, toolbar = self.create_surface(parent, padding=(8, 6), radius=6, border_width=1)
        toolbar_outer.pack(fill="x", padx=0, pady=(0, 6))
        title_area = ttk.Frame(toolbar, style="Toolbar.TFrame")
        title_area.pack(side="left", fill="x", expand=True)
        ttk.Label(title_area, text=tr('ワールド'), style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(title_area, text=tr('minecraftWorlds のインポート・エクスポート・削除'), style="CardSub.TLabel").pack(anchor="w")
        actions = ttk.Frame(toolbar, style="Toolbar.TFrame")
        actions.pack(side="right")
        self.create_button(actions, "＋ 読込", lambda: self.safe_call(self.on_import_world), "accent", width=78).pack(side="left", padx=(0, 4))
        export_button = self.create_button(actions, "エクスポート", lambda: self.safe_call(self.on_export_world), "normal", width=104)
        export_button.pack(side="left", padx=(0, 4))
        delete_button = self.create_button(actions, "削除", lambda: self.safe_call(self.on_delete_world), "danger", width=62)
        delete_button.pack(side="left", padx=(12, 4))
        self.world_state["action_buttons"] = [export_button, delete_button]
        self.create_button(actions, "更新", lambda: self.safe_call(self.refresh_world_list), "normal", width=62).pack(side="left", padx=(0, 4))
        self.create_button(actions, "フォルダ", lambda: self.safe_call(self.on_open_worlds_folder), "normal", width=72).pack(side="left")

        search_outer, search_frame = self.create_surface(parent, padding=(8, 4), radius=6, border_width=1)
        search_outer.pack(fill="x", padx=0, pady=(0, 6))
        ttk.Label(search_frame, text=tr('検索'), style="CardSub.TLabel").pack(side="left", padx=(0, 6))
        ttk.Entry(search_frame, textvariable=self.world_state["search_var"], font=(UI_FONT, 10)).pack(side="left", fill="x", expand=True)
        self.create_button(search_frame, "クリア", lambda: self.world_state["search_var"].set(""), "normal", width=62).pack(side="left", padx=(6, 0))
        self.world_state["count_label"] = ttk.Label(search_frame, text="", style="CardSub.TLabel")
        self.world_state["count_label"].pack(side="right", padx=(8, 0))

        list_outer, list_frame = self.create_surface(parent, padding=(2, 2), radius=6, border_width=0)
        list_outer.pack(fill="both", expand=True)
        columns = ("name", "folder", "modified", "size")
        tree = ttk.Treeview(list_frame, columns=columns, show="tree headings", selectmode="browse", height=10)
        tree.heading("#0", text="")
        tree.heading("name", text=tr('ワールド名'))
        tree.heading("folder", text=tr('フォルダ'))
        tree.heading("modified", text=tr('更新日時'))
        tree.heading("size", text=tr('サイズ'))
        tree.column("#0", width=64, anchor="center", stretch=False)
        tree.column("name", width=260, anchor="w")
        tree.column("folder", width=180, anchor="w")
        tree.column("modified", width=130, anchor="center")
        tree.column("size", width=90, anchor="center")
        self.make_tree_sortable(tree, columns, {"size": "size"})
        tree.pack(side="left", fill="both", expand=True)
        tree.bind("<<TreeviewSelect>>", lambda e: (self.update_world_details(), self.update_context_buttons(tree, self.world_state["action_buttons"])))
        tree.bind("<Double-1>", lambda e: self.safe_call(self.on_open_selected_world_folder))
        tree.bind("<Button-3>", self.show_world_context_menu)
        tree.bind("<Button-2>", self.show_world_context_menu)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.world_state["tree"] = tree

        detail_outer, detail_frame = self.create_surface(parent, padding=(8, 6), radius=6, border_width=1)
        detail_outer.pack(fill="x", pady=(6, 0))
        label = ttk.Label(detail_frame, text=tr('ワールドを選択すると詳細を表示します。'), style="CardSub.TLabel", justify="left")
        label.pack(anchor="w")
        self.world_state["details_label"] = label

    def refresh_world_list(self):
        """ワールド一覧を更新します。"""
        if not hasattr(self, "world_state") or self.world_state.get("tree") is None:
            return
        tree = self.world_state["tree"]
        for item in tree.get_children():
            tree.delete(item)
        if not hasattr(self, "_world_icon_images"):
            self._world_icon_images = {}
        self._world_icon_images = {}
        q = (self.world_state["search_var"].get() or "").lower().strip()
        ensure_dir(get_minecraft_worlds_dir())
        worlds = list_worlds_in_dir(get_minecraft_worlds_dir())
        shown_count = 0
        for info in worlds:
            haystack = " ".join([info["name"], info["folder_name"], info["modified"], info["size"]]).lower()
            if q and q not in haystack:
                continue
            thumb = self.load_world_icon_thumbnail(info.get("icon"), size=44)
            iid = str(info["folder"])
            self._world_icon_images[iid] = thumb
            tree.insert("", "end", iid=iid, image=thumb, values=(info["name"], info["folder_name"], info["modified"], info["size"]))
            shown_count += 1
        if self.world_state.get("count_label"):
            self.world_state["count_label"].configure(text=tr(f"{shown_count} / {len(worlds)} 件"))
        if shown_count == 0:
            message = tr("検索条件に一致するワールドはありません" if q else "ワールドはありません。［＋ インポート］から追加できます")
            tree.insert("", "end", iid="__empty_world", values=(message, "", "", ""), tags=("empty",))
        self.update_context_buttons(tree, self.world_state.get("action_buttons"))
        self.update_world_details()

    def update_world_details(self):
        """選択中ワールドの詳細を表示します。"""
        tree = self.world_state.get("tree")
        label = self.world_state.get("details_label")
        if not tree or not label:
            return
        selection = tree.selection()
        if not selection:
            label.configure(text=tr('ワールドを選択すると詳細を表示します。'))
            return
        if str(selection[0]).startswith("__empty_"):
            label.configure(text=tr('ワールドをインポートすると、ここに詳細が表示されます。'))
            return
        world_dir = Path(selection[0])
        name = read_world_name(world_dir)
        text = f"名前: {name}    フォルダ: {world_dir.name}\n場所: {world_dir}"
        label.configure(text=tr(text))

    def _selected_world_dir(self):
        tree = self.world_state.get("tree")
        selection = tree.selection() if tree else []
        if not selection:
            self.show_error("対象のワールドを選択してください。")
            return None
        return Path(selection[0])

    def on_import_world(self):
        """.mcworld をインポートします。"""
        file_path = filedialog.askopenfilename(title=tr("インポートするワールドを選択"), filetypes=[("Minecraft World", "*.mcworld"), ("ZIP", "*.zip"), ("すべてのファイル", "*.*")])
        if not file_path:
            return
        if Path(file_path).suffix.lower() not in (".mcworld", ".zip"):
            self.show_error(".mcworld または .zip ファイルを選択してください。")
            return
        if self.config.get("confirm_dialogs", True):
            if not self.ask_yes_no(f"ワールドをインポートしますか？\n{Path(file_path).name}"):
                return
        dest = import_mcworld(Path(file_path))
        self.refresh_world_list()
        self.show_info(f"ワールドをインポートしました。\n{dest}")

    def on_export_world(self):
        """選択中ワールドを .mcworld としてエクスポートします。"""
        world_dir = self._selected_world_dir()
        if world_dir is None:
            return
        default_name = sanitize_folder_name(read_world_name(world_dir)) + ".mcworld"
        dest = filedialog.asksaveasfilename(title=tr(".mcworld としてエクスポート"), defaultextension=".mcworld", initialfile=default_name, filetypes=[("Minecraft World", "*.mcworld"), ("ZIP", "*.zip")])
        if not dest:
            return
        export_world_as_mcworld(world_dir, Path(dest))
        self.show_info(f"ワールドをエクスポートしました。\n{dest}")

    def on_delete_world(self):
        """選択中ワールドを削除します。"""
        world_dir = self._selected_world_dir()
        if world_dir is None:
            return
        name = read_world_name(world_dir)
        if not self.ask_yes_no(f"ワールド「{name}」を削除します。\nこの操作は取り消せません。よろしいですか？"):
            return
        if world_dir.exists():
            shutil.rmtree(world_dir)
        self.refresh_world_list()
        self.show_info(f"ワールド「{name}」を削除しました。")

    def on_open_worlds_folder(self):
        """minecraftWorlds フォルダを開きます。"""
        ensure_dir(get_minecraft_worlds_dir())
        open_folder_in_explorer(get_minecraft_worlds_dir())

    def on_open_selected_world_folder(self):
        """選択中ワールドフォルダを開きます。"""
        world_dir = self._selected_world_dir()
        if world_dir is not None:
            open_folder_in_explorer(world_dir)

    def show_world_context_menu(self, event):
        """ワールド一覧の右クリックメニューを表示します。"""
        tree = self.world_state.get("tree")
        if not tree:
            return
        iid = self._select_tree_item_under_pointer(tree, event)
        if not iid:
            return
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label=tr(".mcworldとして書き出す"), command=lambda: self.safe_call(self.on_export_world))
        menu.add_command(label=tr("フォルダを開く"), command=lambda: self.safe_call(self.on_open_selected_world_folder))
        menu.add_separator()
        menu.add_command(label=tr("削除"), command=lambda: self.safe_call(self.on_delete_world))
        self._popup_menu(menu, event)

    # 5. MCPEDL ダウンロードタブ

    def build_download_tab(self, parent):
        """MCPEDL GAS Web APIを使った検索・詳細確認・インストールタブです。"""
        self.download_state = {
            "mode": "search",
            "page": 1,
            "has_next": False,
            "next_page": None,
            "results": {},
            "download_files": {},
            "download_groups": {},
            "current_post_url": "",
        }
        self._mcpedl_result_images = {}

        toolbar_outer, toolbar = self.create_surface(parent, padding=(8, 6), radius=6, border_width=1)
        toolbar_outer.pack(fill="x", padx=0, pady=(0, 6))
        title_area = ttk.Frame(toolbar, style="Toolbar.TFrame")
        title_area.pack(side="left", fill="x", expand=True)
        ttk.Label(title_area, text=tr('MCPEDL ダウンロード'), style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(title_area, text=tr('検索してバージョンを選び、すぐ読み込みます'), style="CardSub.TLabel").pack(anchor="w")

        search_outer, search_frame = self.create_surface(parent, padding=(8, 6), radius=6, border_width=1)
        search_outer.pack(fill="x", padx=0, pady=(0, 6))
        search_line = ttk.Frame(search_frame, style="Surface.TFrame")
        search_line.pack(fill="x")
        ttk.Label(search_line, text=tr('検索'), style="CardSub.TLabel").pack(side="left", padx=(0, 6))
        self.mcpedl_search_var = tk.StringVar(value="")
        entry = ttk.Entry(search_line, textvariable=self.mcpedl_search_var, font=(UI_FONT, 10))
        entry.pack(side="left", fill="x", expand=True, ipady=2)
        entry.bind("<Return>", lambda e: self.safe_call(self.on_mcpedl_search))
        self.create_button(search_line, "検索", lambda: self.safe_call(self.on_mcpedl_search), "accent", width=68).pack(side="left", padx=(6, 0))
        self.create_button(search_line, "最新", lambda: self.safe_call(self.on_mcpedl_latest), "normal", width=62).pack(side="left", padx=(4, 0))
        self.create_button(search_line, "前へ", lambda: self.safe_call(self.on_mcpedl_prev_page), "normal", width=56).pack(side="left", padx=(4, 0))
        self.create_button(search_line, "次へ", lambda: self.safe_call(self.on_mcpedl_next_page), "normal", width=56).pack(side="left", padx=(4, 0))
        self.mcpedl_status_label = ttk.Label(search_frame, text=tr('キーワードを入力して検索'), style="CardSub.TLabel")
        self.mcpedl_status_label.pack(anchor="w", pady=(5, 0))

        body = ttk.Frame(parent, style="Card.TFrame")
        body.pack(fill="both", expand=True)

        # Prism Launcher風: 左にリスト、右上に詳細、右下にバージョン/インストール。
        left_outer, left_frame = self.create_surface(body, padding=(2, 2), radius=6, border_width=0)
        left_outer.pack(side="left", fill="both", expand=True, padx=(0, 6))
        columns = ("name", "rating", "id")
        self.mcpedl_result_tree = ttk.Treeview(left_frame, columns=columns, show="tree headings", selectmode="browse", height=12)
        self.mcpedl_result_tree.heading("#0", text="")
        self.mcpedl_result_tree.heading("name", text=tr('名前'))
        self.mcpedl_result_tree.heading("rating", text=tr('評価'))
        self.mcpedl_result_tree.heading("id", text="ID")
        self.mcpedl_result_tree.column("#0", width=56, anchor="center", stretch=False)
        self.mcpedl_result_tree.column("name", width=330, anchor="w")
        self.mcpedl_result_tree.column("rating", width=68, anchor="center")
        self.mcpedl_result_tree.column("id", width=150, anchor="w")
        self.make_tree_sortable(self.mcpedl_result_tree, columns)
        self.mcpedl_result_tree.pack(side="left", fill="both", expand=True)
        self.mcpedl_result_tree.bind("<<TreeviewSelect>>", lambda e: self.safe_call(self.on_mcpedl_result_selected))
        result_scroll = ttk.Scrollbar(left_frame, orient="vertical", command=self.mcpedl_result_tree.yview)
        self.mcpedl_result_tree.configure(yscrollcommand=result_scroll.set)
        result_scroll.pack(side="right", fill="y")

        right = ttk.Frame(body, style="Card.TFrame")
        right.pack(side="right", fill="both", expand=True)
        detail_outer, detail_frame = self.create_surface(right, padding=(8, 6), radius=6, border_width=1)
        detail_outer.pack(fill="both", expand=True, pady=(0, 6))
        ttk.Label(detail_frame, text=tr('パック詳細'), style="CardHeading.TLabel").pack(anchor="w")
        self.mcpedl_detail_label = ttk.Label(detail_frame, text=tr('左のリストからパックを選択してください。'), style="CardSub.TLabel", justify="left", wraplength=440)
        self.mcpedl_detail_label.pack(anchor="w", fill="both", expand=True, pady=(4, 0))

        install_outer, install_frame = self.create_surface(right, padding=(8, 6), radius=6, border_width=1)
        install_outer.pack(fill="x", expand=False)
        version_row = ttk.Frame(install_frame, style="Surface.TFrame")
        version_row.pack(fill="x")
        ttk.Label(version_row, text=tr('ダウンロード'), style="CardSub.TLabel").pack(side="left", padx=(0, 6))
        self.mcpedl_version_var = tk.StringVar(value="")
        self.mcpedl_version_combo = ttk.Combobox(version_row, textvariable=self.mcpedl_version_var, state="readonly", font=(UI_FONT, 9), width=24)
        self.mcpedl_version_combo.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.mcpedl_version_combo.bind("<<ComboboxSelected>>", lambda e: self.safe_call(self.on_mcpedl_version_changed))
        self.create_button(version_row, "インストール", lambda: self.safe_call(lambda: self.on_download_mcpedl_file(import_after=True)), "accent", width=100).pack(side="left")

        file_tree_frame = ttk.Frame(install_frame, style="Surface.TFrame")
        file_tree_frame.pack(fill="both", expand=True, pady=(6, 0))
        file_columns = ("type", "title", "id")
        self.mcpedl_file_tree = ttk.Treeview(file_tree_frame, columns=file_columns, show="tree headings", selectmode="browse", height=4)
        self.mcpedl_file_tree.heading("type", text=tr('種類'))
        self.mcpedl_file_tree.heading("title", text=tr('内容'))
        self.mcpedl_file_tree.heading("id", text="ID")
        self.mcpedl_file_tree.column("type", width=86, anchor="center")
        self.mcpedl_file_tree.column("title", width=240, anchor="w")
        self.mcpedl_file_tree.column("id", width=78, anchor="center")
        self.make_tree_sortable(self.mcpedl_file_tree, file_columns)
        self.mcpedl_file_tree.pack(side="left", fill="both", expand=True)
        file_scroll = ttk.Scrollbar(file_tree_frame, orient="vertical", command=self.mcpedl_file_tree.yview)
        self.mcpedl_file_tree.configure(yscrollcommand=file_scroll.set)
        file_scroll.pack(side="right", fill="y")

    def _is_download_proxy_enabled(self):
        """設定画面の現在値を優先して、プロキシモードのON/OFFを返します。"""
        if hasattr(self, "use_download_proxy_var"):
            return bool(self.use_download_proxy_var.get())
        return normalize_bool(self.config.get("use_download_proxy", True), default=True)

    def _set_mcpedl_status(self, text):
        if hasattr(self, "mcpedl_status_label"):
            self.mcpedl_status_label.configure(text=tr(text))
        if hasattr(self, "_progress_message_label") and self._progress_message_label is not None:
            try:
                self._progress_message_label.configure(text=tr(text))
            except Exception:
                pass

    def show_progress_popup(self, title=tr("処理中"), message="読み込み中..."):
        """小さな進行状況ポップアップを表示します。"""
        try:
            if getattr(self, "_progress_popup", None) is not None and self._progress_popup.winfo_exists():
                self._progress_title_label.configure(text=tr(title))
                self._progress_message_label.configure(text=tr(message))
                return
        except Exception:
            pass

        popup = tk.Toplevel(self.root)
        popup.title(tr(title))
        popup.transient(self.root)
        popup.resizable(False, False)
        popup.configure(bg=self.colors["card_bg"])
        popup.protocol("WM_DELETE_WINDOW", lambda: None)

        frame = ttk.Frame(popup, style="Card.TFrame", padding=14)
        frame.pack(fill="both", expand=True)
        self._progress_title_label = ttk.Label(frame, text=tr(title), style="CardHeading.TLabel")
        self._progress_title_label.pack(anchor="w")
        self._progress_message_label = ttk.Label(frame, text=tr(message), style="CardSub.TLabel")
        self._progress_message_label.pack(anchor="w", pady=(8, 0))
        bar = ttk.Progressbar(frame, mode="indeterminate", length=260)
        bar.pack(fill="x", pady=(12, 0))
        bar.start(12)
        self._progress_bar = bar
        self._progress_popup = popup

        try:
            self.root.update_idletasks()
            x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - 320) // 2)
            y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - 140) // 2)
            popup.geometry(f"320x130+{x}+{y}")
        except Exception:
            popup.geometry("320x130")

    def close_progress_popup(self):
        """進行状況ポップアップを閉じます。"""
        try:
            if getattr(self, "_progress_bar", None) is not None:
                self._progress_bar.stop()
        except Exception:
            pass
        try:
            if getattr(self, "_progress_popup", None) is not None and self._progress_popup.winfo_exists():
                self._progress_popup.destroy()
        except Exception:
            pass
        self._progress_popup = None
        self._progress_bar = None
        self._progress_title_label = None
        self._progress_message_label = None

    def run_mcpedl_background(self, status_text, work, on_success):
        """MCPEDL通信やダウンロードを別スレッドで実行し、UIフリーズを防ぎます。"""
        self.show_progress_popup("処理中", status_text)
        self._set_mcpedl_status(status_text)

        def worker():
            try:
                result = work()
            except Exception as e:
                def fail(err=e):
                    self.close_progress_popup()
                    self._set_mcpedl_status("エラー")
                    code = getattr(err, "code", "")
                    prefix = f"[{code}] " if code else ""
                    self.show_error(prefix + str(err))
                self.root.after(0, fail)
                return

            def done():
                try:
                    on_success(result)
                finally:
                    self.close_progress_popup()
            self.root.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def on_mcpedl_search(self):
        query = (self.mcpedl_search_var.get() or "").strip()
        if not query:
            self.show_error("検索キーワードを入力してください。")
            return
        self.download_state["mode"] = "search"
        self.download_state["page"] = 1
        self.load_mcpedl_results()

    def on_mcpedl_latest(self):
        self.download_state["mode"] = "latest"
        self.download_state["page"] = 1
        self.load_mcpedl_results()

    def on_mcpedl_prev_page(self):
        page = max(1, int(self.download_state.get("page", 1)) - 1)
        if page == self.download_state.get("page", 1):
            return
        self.download_state["page"] = page
        self.load_mcpedl_results()

    def on_mcpedl_next_page(self):
        if not self.download_state.get("has_next"):
            return
        self.download_state["page"] = self.download_state.get("next_page") or (self.download_state.get("page", 1) + 1)
        self.load_mcpedl_results()

    def load_mcpedl_results(self):
        """検索/最新の結果一覧をバックグラウンドで読み込みます。"""
        mode = self.download_state.get("mode", "search")
        page = int(self.download_state.get("page", 1))
        query = (self.mcpedl_search_var.get() or "").strip()

        def work():
            if mode == "latest":
                data = get_mcpedl_latest(page=page, api_key="")
            else:
                data = search_mcpedl(query, page=page, api_key="")
            items = data.get("list", [])
            # アイコンはwsrv.nl経由でキャッシュします。失敗しても一覧表示は続行します。
            for item in items:
                item["_icon_path"] = cache_mcpedl_image(item.get("img", ""), size=64)
            return data, items, page

        def success(payload):
            data, items, loaded_page = payload
            self.download_state["has_next"] = bool(data.get("hasNextPage", False))
            self.download_state["next_page"] = data.get("nextPage")
            self.fill_mcpedl_results(items)
            self._set_mcpedl_status(f"{len(items)}件 / {loaded_page}ページ")

        self.run_mcpedl_background("読み込み中...", work, success)

    def fill_mcpedl_results(self, items):
        for item in self.mcpedl_result_tree.get_children():
            self.mcpedl_result_tree.delete(item)
        for item in self.mcpedl_file_tree.get_children():
            self.mcpedl_file_tree.delete(item)
        self.download_state["results"] = {}
        self.download_state["download_files"] = {}
        self.download_state["download_groups"] = {}
        self.download_state["current_post_url"] = ""
        self._mcpedl_result_images = {}
        if hasattr(self, "mcpedl_version_combo"):
            self.mcpedl_version_combo.configure(values=[])
            self.mcpedl_version_var.set("")
        self.mcpedl_detail_label.configure(text=tr('左のリストからパックを選択してください。'))
        for idx, item in enumerate(items or []):
            iid = f"result_{idx}"
            self.download_state["results"][iid] = item
            thumb = None
            icon_path = item.get("_icon_path")
            if icon_path:
                thumb = self._load_square_thumbnail(Path(icon_path), size=44)
            if thumb is not None:
                self._mcpedl_result_images[iid] = thumb
            self.mcpedl_result_tree.insert(
                "", "end", iid=iid, image=thumb if thumb is not None else "",
                values=(item.get("name", ""), item.get("rating", ""), item.get("id", ""))
            )

    def on_mcpedl_result_selected(self):
        selection = self.mcpedl_result_tree.selection()
        if not selection:
            return
        item = self.download_state.get("results", {}).get(selection[0])
        if not item:
            return
        post_id = item.get("id")
        if not post_id:
            self.show_error("投稿IDを取得できませんでした。")
            return

        def work():
            return item, get_mcpedl_detail(post_id, api_key="")

        def success(payload):
            base_item, detail = payload
            self.download_state["current_post_url"] = base_item.get("url", "")
            info = detail.get("info", {}) or {}
            rating = detail.get("rating", {}) or {}
            detail_text = (
                f"{detail.get('title', base_item.get('name', ''))}\n"
                f"カテゴリ: {info.get('category', '不明')}    投稿者: {info.get('author', '不明')}    投稿日: {info.get('postDate', '不明')}\n"
                f"評価: {rating.get('value', base_item.get('rating', ''))} ({rating.get('count', '')})\n\n"
                f"{short_text(detail.get('content', ''), 520)}"
            )
            self.mcpedl_detail_label.configure(text=tr(detail_text))
            self.fill_mcpedl_download_files(detail.get("list", []))
            self._set_mcpedl_status("詳細取得完了")

        self.run_mcpedl_background("詳細取得中...", work, success)

    def fill_mcpedl_download_files(self, download_list):
        """detail.data.list をファイル単位にフラット化し、コンボボックスで直接選べるようにします。"""
        for item in self.mcpedl_file_tree.get_children():
            self.mcpedl_file_tree.delete(item)
        self.download_state["download_files"] = {}
        self.download_state["download_file_choices"] = {}

        labels = []
        idx = 0
        for group in download_list or []:
            version = str(group.get("version") or "").strip()
            group_name = str(group.get("name") or "").strip()
            for f in group.get("files", []) or []:
                file_id = f.get("id")
                if not file_id:
                    continue
                f2 = dict(f)
                f2["_group_name"] = group_name
                f2["_version"] = version
                title = f2.get("meta_title") or group_name or "Download"
                dtype = f2.get("type") or "link"
                bits = [b for b in (version, dtype, title) if b]
                label_base = " / ".join(bits) or f"Download {idx + 1}"
                label = label_base
                counter = 2
                while label in self.download_state["download_file_choices"]:
                    label = f"{label_base} ({counter})"
                    counter += 1
                iid = f"file_{idx}"
                idx += 1
                self.download_state["download_files"][iid] = f2
                self.download_state["download_file_choices"][label] = f2
                labels.append(label)
                self.mcpedl_file_tree.insert("", "end", iid=iid, values=(dtype, title, file_id))

        if hasattr(self, "mcpedl_version_combo"):
            self.mcpedl_version_combo.configure(values=labels)
            self.mcpedl_version_var.set(labels[0] if labels else "")

    def on_mcpedl_version_changed(self):
        """ダウンロードファイル選択が変わったとき、対応する行を選択します。"""
        label = self.mcpedl_version_var.get() if hasattr(self, "mcpedl_version_var") else ""
        selected = self.download_state.get("download_file_choices", {}).get(label)
        if not selected:
            return
        for iid, item in self.download_state.get("download_files", {}).items():
            if item is selected or item.get("id") == selected.get("id"):
                try:
                    self.mcpedl_file_tree.selection_set(iid)
                    self.mcpedl_file_tree.focus(iid)
                    self.mcpedl_file_tree.see(iid)
                except Exception:
                    pass
                break

    def fill_mcpedl_files_for_selected_version(self):
        # 互換用: 旧コードから呼ばれても何もしません。
        return

    def _selected_mcpedl_file_id(self):
        label = self.mcpedl_version_var.get() if hasattr(self, "mcpedl_version_var") else ""
        f = self.download_state.get("download_file_choices", {}).get(label)
        if f and f.get("id"):
            return f.get("id")
        selection = self.mcpedl_file_tree.selection()
        if not selection:
            self.show_error("ダウンロードするファイルを選択してください。")
            return None
        values = self.mcpedl_file_tree.item(selection[0], "values")
        if len(values) < 3 or not values[2]:
            self.show_error("ダウンロードIDを取得できませんでした。")
            return None
        return values[2]

    def get_selected_mcpedl_download_url(self):
        file_id = self._selected_mcpedl_file_id()
        if file_id is None:
            return None
        self._set_mcpedl_status("URL取得中...")
        data = get_mcpedl_download_url(file_id, api_key="")
        url = data.get("url") if isinstance(data, dict) else None
        if not url:
            self.show_error("ダウンロードURLを取得できませんでした。対象ファイルが削除されている可能性があります。")
            self._set_mcpedl_status("URL取得失敗")
            return None
        final_url = proxied_download_url(url) if self._is_download_proxy_enabled() else url
        self._set_mcpedl_status("URL取得完了")
        return final_url

    def on_open_mcpedl_download_url(self):
        url = self.get_selected_mcpedl_download_url()
        if url:
            webbrowser.open(url)

    def on_copy_mcpedl_download_url(self):
        url = self.get_selected_mcpedl_download_url()
        if url:
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
            self.show_info("ダウンロードURLをクリップボードにコピーしました。")

    def on_download_mcpedl_file(self, import_after=True):
        """選択中のMCPEDLファイルを保存し、既定で読み込みます。"""
        file_id = self._selected_mcpedl_file_id()
        if file_id is None:
            return

        def work():
            self.root.after(0, lambda: self._set_mcpedl_status("URL取得中..."))
            data = get_mcpedl_download_url(file_id, api_key="")
            url = data.get("url") if isinstance(data, dict) else None
            if not url:
                raise McpedlApiError("ダウンロードURLを取得できませんでした。対象ファイルが削除されている可能性があります。", code="NO_DOWNLOAD_URL")
            use_proxy = self._is_download_proxy_enabled()
            download_url = proxied_download_url(url) if use_proxy else url
            status_text = "プロキシ経由でダウンロード中..." if use_proxy else "直接ダウンロード中..."
            self.root.after(0, lambda: self._set_mcpedl_status(status_text))
            fallback = f"download_{file_id}.zip"
            save_dir = get_downloads_dir(self.config)
            return download_url_to_file(
                download_url, save_dir, fallback_name=fallback,
                allow_insecure_ssl_fallback=bool(self.config.get("allow_insecure_download_ssl_fallback", True)),
            )

        def success(saved_path):
            self._set_mcpedl_status("保存完了")
            if import_after or self.config.get("auto_import_after_download", False):
                self.import_downloaded_file(saved_path)
            else:
                self.show_info(f"ファイルを保存しました。\n{saved_path}")

        self.run_mcpedl_background("準備中...", work, success)

    def import_downloaded_file(self, path: Path):
        """保存済みファイルを拡張子に応じて既存の読み込み機構へ接続します。"""
        path = Path(path)
        suffix = path.suffix.lower()
        try:
            if suffix in (".mcpack", ".mcaddon"):
                preview = preview_mcpack_or_mcaddon(path)
                if self.config.get("confirm_dialogs", True):
                    lines = [f"{path.name} を読み込みますか？", "", "含まれるパック:"]
                    for item in preview:
                        module_type = item.get("module_type")
                        kind_label = "リソース" if module_type == "resources" else "ビヘイビア" if module_type == "data" else f"不明({module_type})"
                        lines.append(f"- [{kind_label}] {item.get('name')}  v{item.get('version')}")
                    if not self.ask_yes_no("\n".join(lines)):
                        self.show_info(f"保存のみ完了しました。\n{path}")
                        return
                results = install_mcpack_or_mcaddon(path)
                self.refresh_pack_list("resource")
                self.refresh_pack_list("behavior")
                installed = [r for r in results if r.get("installed")]
                self.show_info("読み込みが完了しました。\n" + "\n".join(f"- {r.get('name')}" for r in installed))
                return

            if suffix == ".mcworld":
                if self.config.get("confirm_dialogs", True):
                    if not self.ask_yes_no(f"ワールドを読み込みますか？\n{path.name}"):
                        self.show_info(f"保存のみ完了しました。\n{path}")
                        return
                dest = import_mcworld(path)
                self.refresh_world_list()
                self.show_info(f"ワールドを読み込みました。\n{dest}")
                return

            if suffix == ".zip":
                # まずパックとして判定し、失敗したらワールドとして試します。
                try:
                    preview = preview_mcpack_or_mcaddon(path)
                    if self.config.get("confirm_dialogs", True):
                        if not self.ask_yes_no(f"ZIPをパックとして読み込みますか？\n{path.name}"):
                            self.show_info(f"保存のみ完了しました。\n{path}")
                            return
                    results = install_mcpack_or_mcaddon(path)
                    self.refresh_pack_list("resource")
                    self.refresh_pack_list("behavior")
                    installed = [r for r in results if r.get("installed")]
                    self.show_info("パックとして読み込みました。\n" + "\n".join(f"- {r.get('name')}" for r in installed))
                    return
                except Exception:
                    try:
                        if self.config.get("confirm_dialogs", True):
                            if not self.ask_yes_no(f"ZIPをワールドとして読み込みますか？\n{path.name}"):
                                self.show_info(f"保存のみ完了しました。\n{path}")
                                return
                        dest = import_mcworld(path)
                        self.refresh_world_list()
                        self.show_info(f"ワールドとして読み込みました。\n{dest}")
                        return
                    except Exception:
                        self.show_info(f"保存しました。自動判定できなかったため読み込みは行っていません。\n{path}")
                        return

            self.show_info(f"保存しました。未対応の拡張子のため読み込みは行っていません。\n{path}")
        except Exception as e:
            self.show_error(f"保存後の読み込みに失敗しました。\n保存先: {path}\n\n{e}")

    def on_open_mcpedl_downloads_folder(self):
        """MCPEDLダウンロード保存先を開きます。"""
        open_folder_in_explorer(get_downloads_dir(self.config))

    def on_open_mcpedl_post(self):
        url = self.download_state.get("current_post_url")
        if not url:
            self.show_error("開く投稿URLがありません。")
            return
        webbrowser.open(url)

    # 4. 設定タブ

    def on_create_backup(self):
        """全パックのバックアップZIPを作成します。"""
        default_name = f"mcee_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        dest = filedialog.asksaveasfilename(title=tr("バックアップの保存先"), defaultextension=".zip", initialfile=default_name, filetypes=[("ZIP", "*.zip")])
        if not dest:
            return
        create_backup_zip(Path(dest))
        self.show_info(f"バックアップを作成しました。\n{dest}")

    def on_restore_backup(self):
        """バックアップZIPから復元します。"""
        src = filedialog.askopenfilename(title=tr("復元するバックアップZIPを選択"), filetypes=[("ZIP", "*.zip")])
        if not src:
            return
        if not self.ask_yes_no("現在の skin_packs / resource_packs / behavior_packs / minecraftWorlds をバックアップ内容で置き換えます。\n続行しますか？"):
            return
        restore_backup_zip(Path(src))
        self.refresh_skin_list()
        self.refresh_pack_list("resource")
        self.refresh_pack_list("behavior")
        self.refresh_world_list()
        self.show_info("バックアップから復元しました。")

    # 設定タブ
    def build_settings_tab(self, parent):
        """設定を4つのカテゴリタブに分けて構築します。"""
        header_outer, header = self.create_surface(parent, padding=(10, 8), radius=6, border_width=1)
        header_outer.pack(fill="x", pady=(0, 6))
        ttk.Label(header, text=tr("設定"), style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text=tr("表示、ダウンロード、更新、データ管理の設定をカテゴリ別に変更できます。"),
            style="CardSub.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        notebook = ttk.Notebook(parent, style="MCEE.TNotebook")
        notebook.pack(fill="both", expand=True)
        self.settings_notebook = notebook

        general_tab = ttk.Frame(notebook, style="Card.TFrame", padding=8)
        download_tab = ttk.Frame(notebook, style="Card.TFrame", padding=8)
        update_tab = ttk.Frame(notebook, style="Card.TFrame", padding=8)
        advanced_tab = ttk.Frame(notebook, style="Card.TFrame", padding=8)

        notebook.add(general_tab, text=tr("一般"))
        notebook.add(download_tab, text=tr("ダウンロード"))
        notebook.add(update_tab, text=tr("アップデート"))
        notebook.add(advanced_tab, text=tr("詳細・データ"))

        self.build_general_settings_tab(general_tab)
        self.build_download_settings_tab(download_tab)
        self.build_update_settings_tab(update_tab)
        advanced_content = self.create_scrollable_settings_area(advanced_tab)
        self.build_advanced_settings_tab(advanced_content)

    def create_settings_section(self, parent, title, description=""):
        """設定タブで共通利用するカード状セクションを作ります。"""
        card, frame = self.create_card(parent, padding=12, radius=6)
        card.pack(fill="x", pady=(0, 8))
        ttk.Label(frame, text=tr(title), style="CardHeading.TLabel").pack(anchor="w")
        if description:
            ttk.Label(
                frame, text=tr(description), style="CardSub.TLabel",
                justify="left", wraplength=760,
            ).pack(anchor="w", pady=(3, 8))
        return frame

    def create_scrollable_settings_area(self, parent):
        """内容が多い設定タブ用の縦スクロール領域を作ります。"""
        c = self.colors
        container = ttk.Frame(parent, style="Card.TFrame")
        container.pack(fill="both", expand=True)
        canvas = tk.Canvas(container, bg=c["bg"], highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        content = ttk.Frame(canvas, style="Card.TFrame")
        window_id = canvas.create_window((0, 0), window=content, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window_id, width=e.width))

        def on_wheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", on_wheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return content

    def build_general_settings_tab(self, parent):
        """言語、テーマ、確認ダイアログを構築します。"""
        display = self.create_settings_section(parent, "表示", "アプリの表示言語と配色を変更します。")

        language_row = ttk.Frame(display, style="Surface.TFrame")
        language_row.pack(fill="x", pady=(0, 10))
        ttk.Label(language_row, text=tr("言語"), style="CardSub.TLabel", width=18).pack(side="left")
        language_labels = {
            tr("システム設定に合わせる"): LANGUAGE_SYSTEM,
            "日本語": LANGUAGE_JAPANESE,
            "English": LANGUAGE_ENGLISH,
        }
        current_language = self.config.get("language", LANGUAGE_SYSTEM)
        current_label = next(
            (label for label, code in language_labels.items() if code == current_language),
            tr("システム設定に合わせる"),
        )
        self.language_var = tk.StringVar(value=current_label)
        language_combo = ttk.Combobox(
            language_row, textvariable=self.language_var,
            values=list(language_labels.keys()), state="readonly", width=28,
        )
        language_combo.pack(side="left")
        language_combo.bind(
            "<<ComboboxSelected>>",
            lambda e: self.change_language(language_labels.get(self.language_var.get(), LANGUAGE_SYSTEM)),
        )

        ttk.Label(display, text=tr("テーマ"), style="CardSub.TLabel").pack(anchor="w", pady=(0, 3))
        self.theme_var = tk.StringVar(value=self.config.get("theme", THEME_SYSTEM))
        theme_row = ttk.Frame(display, style="Surface.TFrame")
        theme_row.pack(fill="x")
        for value, label_text in (
            (THEME_LIGHT, "ライト"),
            (THEME_DARK, "ダーク"),
            (THEME_SYSTEM, "システム設定に合わせる"),
        ):
            ttk.Radiobutton(
                theme_row, text=tr(label_text), value=value, variable=self.theme_var,
                command=lambda: self.safe_call(self.on_theme_changed),
            ).pack(side="left", padx=(0, 14))

        operation = self.create_settings_section(parent, "操作", "確認メッセージなど、アプリの操作方法を設定します。")
        self.confirm_dialogs_var = tk.BooleanVar(value=bool(self.config.get("confirm_dialogs", True)))
        ttk.Checkbutton(
            operation, text=tr("確認ダイアログを表示する"),
            variable=self.confirm_dialogs_var,
            command=lambda: self.safe_call(self.on_confirm_dialogs_changed),
        ).pack(anchor="w")
        ttk.Label(
            operation,
            text=tr("削除、復元、インポート前の確認を省略したくない場合は有効にしてください。"),
            style="CardSub.TLabel", wraplength=760,
        ).pack(anchor="w", pady=(4, 0))

    def build_download_settings_tab(self, parent):
        """保存先、自動インポート、通信方法を構築します。"""
        storage = self.create_settings_section(parent, "保存", "ダウンロードしたファイルの保存先と処理方法を設定します。")
        row = ttk.Frame(storage, style="Surface.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text=tr("保存先"), style="CardSub.TLabel", width=10).pack(side="left")
        self.download_dir_var = tk.StringVar(value=self.config.get("download_dir", "downloads"))
        ttk.Entry(row, textvariable=self.download_dir_var, font=(UI_FONT, 9)).pack(side="left", fill="x", expand=True, padx=(0, 6))

        def choose_download_dir():
            selected = filedialog.askdirectory(
                title=tr("ダウンロード保存先を選択"),
                initialdir=str(get_downloads_dir(self.config)),
            )
            if selected:
                self.download_dir_var.set(selected)
                self.on_download_settings_saved()
                self.show_toast("ダウンロード保存先を変更しました")

        self.create_button(row, "参照", choose_download_dir, "normal", width=72).pack(side="left", padx=(0, 6))
        self.create_button(row, "開く", lambda: self.safe_call(self.on_open_mcpedl_downloads_folder), "normal", width=62).pack(side="left")

        self.auto_import_after_download_var = tk.BooleanVar(value=bool(self.config.get("auto_import_after_download", False)))
        ttk.Checkbutton(
            storage, text=tr("ダウンロード後に自動で読み込む"),
            variable=self.auto_import_after_download_var,
            command=lambda: self.safe_call(self.on_download_settings_saved),
        ).pack(anchor="w", pady=(10, 0))

        connection = self.create_settings_section(parent, "接続", "MCPEDLからファイルを取得するときの接続方法を設定します。")
        self.use_download_proxy_var = tk.BooleanVar(value=bool(self.config.get("use_download_proxy", True)))
        ttk.Checkbutton(
            connection, text=tr("プロキシモードを使用する（推奨・初期オン） sky-ymst.onrender.com"),
            variable=self.use_download_proxy_var,
            command=lambda: self.safe_call(self.on_download_settings_saved),
        ).pack(anchor="w")

        self.allow_insecure_download_ssl_var = tk.BooleanVar(value=bool(self.config.get("allow_insecure_download_ssl_fallback", False)))
        ttk.Checkbutton(
            connection, text=tr("証明書を確認できない場合、検証なしで再試行する（非推奨）"),
            variable=self.allow_insecure_download_ssl_var,
            command=lambda: self.safe_call(self.on_download_settings_saved),
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(
            connection,
            text=tr("注意: 通常は無効のまま使用してください。有効にすると接続先の安全性を確認できない場合があります。"),
            style="CardSub.TLabel", wraplength=760,
        ).pack(anchor="w", pady=(4, 0))

    def build_update_settings_tab(self, parent):
        """バージョン情報と更新確認設定を構築します。"""
        info = self.create_settings_section(parent, "バージョン情報", "GitHub Releasesから新しいバージョンを確認します。")
        ttk.Label(
            info,
            text=f"{APP_NAME}  v{APP_VERSION}\nRepository: {UPDATE_REPO}",
            style="CardSub.TLabel", justify="left",
        ).pack(anchor="w")

        settings = self.create_settings_section(parent, "更新確認", "更新を確認するタイミングと対象を設定します。")
        self.check_updates_on_startup_var = tk.BooleanVar(value=bool(self.config.get("check_updates_on_startup", False)))
        ttk.Checkbutton(
            settings, text=tr("起動時に更新を確認する"),
            variable=self.check_updates_on_startup_var,
            command=lambda: self.safe_call(self.on_update_settings_saved),
        ).pack(anchor="w")
        self.include_prerelease_updates_var = tk.BooleanVar(value=bool(self.config.get("include_prerelease_updates", False)))
        ttk.Checkbutton(
            settings, text=tr("プレリリースも対象にする"),
            variable=self.include_prerelease_updates_var,
            command=lambda: self.safe_call(self.on_update_settings_saved),
        ).pack(anchor="w", pady=(6, 0))
        self.create_button(
            settings, "更新を確認",
            lambda: self.safe_call(lambda: self.on_check_for_updates(silent=False)),
            "accent", width=120,
        ).pack(anchor="w", pady=(12, 0))

    def build_advanced_settings_tab(self, parent):
        """Minecraftフォルダ、バックアップ、アプリ情報を構築します。"""
        paths = self.create_settings_section(parent, "Minecraftデータフォルダ", "現在使用している保存場所を確認できます。")
        try:
            path_rows = [
                ("com.mojang フォルダ", get_com_mojang_dir()),
                ("スキンパック保存先", get_skin_packs_dir()),
                ("リソースパック保存先", get_resource_packs_dir()),
                ("ビヘイビアパック保存先", get_behavior_packs_dir()),
                ("ワールド保存先", get_minecraft_worlds_dir()),
            ]
        except Exception as exc:
            path_rows = [("Minecraftデータ", f"取得できませんでした ({exc})")]

        for label_text, path_value in path_rows:
            row = ttk.Frame(paths, style="Surface.TFrame")
            row.pack(fill="x", pady=(6, 0))
            ttk.Label(row, text=tr(label_text), style="CardSub.TLabel", width=20).pack(side="left")
            entry = ttk.Entry(row, font=(UI_FONT, 9))
            entry.insert(0, str(path_value))
            entry.configure(state="readonly")
            entry.pack(side="left", fill="x", expand=True, padx=(8, 6))
            if isinstance(path_value, Path):
                self.create_button(
                    row, "開く",
                    lambda p=path_value: self.safe_call(lambda: (ensure_dir(p), open_folder_in_explorer(p))),
                    "normal", width=62,
                ).pack(side="left")

        backup = self.create_settings_section(parent, "バックアップと復元", "パックとワールドをまとめて保護・復元します。")
        buttons = ttk.Frame(backup, style="Surface.TFrame")
        buttons.pack(fill="x")
        self.create_button(buttons, "バックアップ作成", lambda: self.safe_call(self.on_create_backup), "accent", width=130).pack(side="left", padx=(0, 6))
        self.create_button(buttons, "バックアップ復元", lambda: self.safe_call(self.on_restore_backup), "normal", width=130).pack(side="left")
        ttk.Label(
            backup,
            text=tr("復元すると、現在の対象フォルダはバックアップ内容で置き換えられます。"),
            style="CardSub.TLabel",
        ).pack(anchor="w", pady=(8, 0))

        app_data = self.create_settings_section(parent, "アプリデータ", "設定ファイルやダウンロード保存場所を開きます。")
        data_buttons = ttk.Frame(app_data, style="Surface.TFrame")
        data_buttons.pack(fill="x")
        self.create_button(
            data_buttons, "config.json の保存場所を開く",
            lambda: self.safe_call(self.on_open_config_folder), "normal", width=190,
        ).pack(side="left", padx=(0, 6))
        self.create_button(
            data_buttons, "ダウンロード保存先を開く",
            lambda: self.safe_call(self.on_open_mcpedl_downloads_folder), "normal", width=180,
        ).pack(side="left")

        about = self.create_settings_section(parent, "アプリ情報")
        ttk.Label(
            about,
            text=f"{APP_NAME}  v{APP_VERSION}\nMinecraft Education Edition 専用のパック管理ツールです。",
            style="CardSub.TLabel", justify="left",
        ).pack(anchor="w")

    def on_update_settings_saved(self):
        """アップデート確認設定を保存します。"""
        if hasattr(self, "check_updates_on_startup_var"):
            self.config["check_updates_on_startup"] = bool(self.check_updates_on_startup_var.get())
        if hasattr(self, "include_prerelease_updates_var"):
            self.config["include_prerelease_updates"] = bool(self.include_prerelease_updates_var.get())
        save_config(self.config)

    def on_check_for_updates(self, silent=False):
        """GitHub Releases を確認し、新しいバージョンがあれば updater.exe 経由で更新します。"""
        include_pre = bool(self.config.get("include_prerelease_updates", False))
        if hasattr(self, "include_prerelease_updates_var"):
            include_pre = bool(self.include_prerelease_updates_var.get())

        def work():
            return get_latest_github_release(include_prerelease=include_pre)

        def success(release):
            latest_tag = release.get("tag_name", "")
            html_url = release.get("html_url") or UPDATE_RELEASES_PAGE
            release_name = release.get("name") or latest_tag or "最新リリース"
            body = short_text(release.get("body", ""), 700)
            if latest_tag and is_newer_version(APP_VERSION, latest_tag):
                has_asset, expected_asset = release_has_expected_asset(release, latest_tag)
                asset_note = ""
                if expected_asset and not has_asset:
                    asset_note = (
                        f"\n注意: Release 内に想定ZIP {expected_asset} が見つかりませんでした。"
                        "\nZIP名が異なる場合、更新ツール側で失敗する可能性があります。\n"
                    )
                msg = (
                    "新しいバージョンがあります。\n\n"
                    f"現在: {APP_VERSION}\n"
                    f"最新: {latest_tag}\n\n"
                    f"{release_name}\n\n"
                    f"{body}\n"
                    f"{asset_note}\n"
                    "今すぐアプリ経由でアップデートしますか？\n"
                    "※ updater.exe を起動し、このアプリはいったん終了します。"
                )
                if messagebox.askyesno(APP_NAME, msg):
                    try:
                        launch_updater(latest_tag, restart=True)
                        self.show_info("更新ツールを起動しました。\nこのアプリを終了して更新を続行します。")
                        try:
                            self.root.after(200, self.root.destroy)
                        except Exception:
                            pass
                    except Exception as e:
                        fallback_msg = (
                            f"更新ツールを起動できませんでした。\n\n{e}\n\n"
                            "GitHub Releases をブラウザで開きますか？"
                        )
                        if messagebox.askyesno(APP_NAME, fallback_msg):
                            webbrowser.open(html_url)
            else:
                if not silent:
                    self.show_info(f"現在のバージョンは最新です。\n現在: {APP_VERSION}\n最新: {latest_tag or '不明'}")

        self.run_mcpedl_background("アップデートを確認中...", work, success)

    def maybe_prompt_file_association(self):
        """ファイル関連付けが未設定なら、ユーザーへ設定確認を表示します。"""
        if not is_windows_runtime():
            return
        if self.config.get("suppress_file_association_prompt", False):
            return
        try:
            if is_file_association_configured():
                return
        except Exception:
            # 判定に失敗した場合も、何度もエラーを出すより通常起動を優先します。
            return

        if ask_file_association_with_checkbox(self.root, self.config):
            try:
                register_file_associations()
                self.show_info("ファイル関連付けを設定しました。\n.mcpack / .mcaddon / .mcworld を MCEE Util で開けるようになりました。")
            except Exception as e:
                self.show_error(f"ファイル関連付けの設定に失敗しました。\n\n{e}")

    def on_theme_changed(self):
        """ラジオボタンでテーマが変更されたときの処理。"""
        new_theme = self.theme_var.get()
        self.change_theme(new_theme)

    def on_confirm_dialogs_changed(self):
        """確認ダイアログ表示設定を保存します。"""
        self.config["confirm_dialogs"] = bool(self.confirm_dialogs_var.get())
        save_config(self.config)

    def on_download_settings_saved(self):
        """MCPEDLダウンロード設定を保存します。"""
        if hasattr(self, "download_dir_var"):
            self.config["download_dir"] = self.download_dir_var.get().strip() or "downloads"
        if hasattr(self, "auto_import_after_download_var"):
            self.config["auto_import_after_download"] = bool(self.auto_import_after_download_var.get())
        if hasattr(self, "allow_insecure_download_ssl_var"):
            self.config["allow_insecure_download_ssl_fallback"] = bool(self.allow_insecure_download_ssl_var.get())
        if hasattr(self, "use_download_proxy_var"):
            self.config["use_download_proxy"] = bool(self.use_download_proxy_var.get())
        save_config(self.config)

    def on_open_config_folder(self):
        """config.json が保存されているフォルダを開きます。"""
        open_folder_in_explorer(APP_DIR)


# エントリーポイント

def main():
    """
    アプリのエントリーポイントです。
    - 通常起動: メインウィンドウを表示
    - .mcpack/.mcaddon/.mcworld からの関連付け起動: 軽量インポート画面のみ表示
    """
    launch_files = get_associated_launch_files()
    if launch_files:
        try:
            run_associated_file_import_mode(launch_files)
        except Exception as e:
            detail = traceback.format_exc()
            print(detail)
            try:
                root = tk.Tk()
                root.withdraw()
                messagebox.showerror(APP_NAME, f"ファイル読み込み中にエラーが発生しました。\n\n{e}")
                root.destroy()
            except Exception:
                pass
        return

    run_main_window()


if __name__ == "__main__":
    main()
