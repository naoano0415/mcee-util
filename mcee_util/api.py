# -*- coding: utf-8 -*-
"""pywebview JavaScript API bridge for MCEE Util."""

from __future__ import annotations

import base64
import functools
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import traceback
import webbrowser
from pathlib import Path

from . import services as svc
from . import mods as mod_svc
from . import modmenu_host

try:
    import webview
except Exception:
    webview = None


def _api_method(fn):
    """Wrap API methods so exceptions return a structured dict instead of breaking JS."""
    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        try:
            result = fn(self, *args, **kwargs)
            return {"ok": True, "data": result}
        except Exception as exc:
            code = getattr(exc, "code", "")
            traceback.print_exc()
            return {"ok": False, "error": str(exc), "code": code}
    return wrapper


def _image_to_data_uri(img, fmt="PNG") -> str:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    mime = "image/png" if fmt.upper() == "PNG" else "image/jpeg"
    return f"data:{mime};base64,{encoded}"


def _file_to_data_uri(path: Path, size=None, square=False) -> str:
    if not path or not Path(path).is_file():
        return ""
    p = Path(path)
    if svc.HAS_PILLOW:
        try:
            with svc.Image.open(p) as source:
                img = source.convert("RGBA")
                if square:
                    w, h = img.size
                    side = min(w, h)
                    left = (w - side) // 2
                    top = (h - side) // 2
                    img = img.crop((left, top, left + side, top + side))
                resampling = getattr(svc.Image, "Resampling", svc.Image).LANCZOS
                if isinstance(size, int):
                    img = img.resize((size, size), resampling)
                elif isinstance(size, tuple) and len(size) == 2:
                    img.thumbnail(size, resampling)
                return _image_to_data_uri(img, "PNG")
        except Exception:
            pass
    try:
        suffix = p.suffix.lower()
        mime = "image/x-icon" if suffix == ".ico" else "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png"
        data = base64.b64encode(p.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{data}"
    except Exception:
        return ""


def _skin_face_data_uri(png_path: Path, size=44, bg_hex="#FFFFFF") -> str:
    if not png_path or not Path(png_path).is_file():
        return ""
    if not svc.HAS_PILLOW:
        return _file_to_data_uri(png_path, size=size, square=True)
    try:
        with svc.Image.open(png_path) as src:
            src = src.convert("RGBA")
            w, h = src.size
            scale = max(1, round(w / 64))
            if w < 16 * scale or h < 16 * scale:
                return _file_to_data_uri(png_path, size=size, square=True)
            face = src.crop((8 * scale, 8 * scale, 16 * scale, 16 * scale))
            if w >= 48 * scale and h >= 16 * scale:
                hat = src.crop((40 * scale, 8 * scale, 48 * scale, 16 * scale))
                if hat.getbbox() is not None:
                    face.alpha_composite(hat)
            if face.getbbox() is None:
                return _file_to_data_uri(png_path, size=size, square=True)
            resample = getattr(getattr(svc.Image, "Resampling", svc.Image), "NEAREST", svc.Image.NEAREST)
            face = face.resize((size, size), resample)
            if isinstance(bg_hex, str) and bg_hex.startswith("#") and len(bg_hex) == 7:
                bg_rgb = tuple(int(bg_hex[i:i + 2], 16) for i in (1, 3, 5))
            else:
                bg_rgb = (255, 255, 255)
            canvas = svc.Image.new("RGBA", (size, size), (*bg_rgb, 255))
            canvas.paste(face, (0, 0), face)
            return _image_to_data_uri(canvas, "PNG")
    except Exception:
        return _file_to_data_uri(png_path, size=size, square=True)


class MCEEApi:
    """Exposed to JavaScript as window.pywebview.api."""

    def __init__(self, window_holder: dict):
        self._window_holder = window_holder
        self._config = svc.load_config()
        svc.apply_edition_from_config(self._config)
        svc.I18N.set_language(self._config.get("language", svc.LANGUAGE_SYSTEM))
        self._world_size_cache: dict[str, str] = {}
        self._world_size_pending: set[str] = set()
        self._thumb_cache: dict[tuple, str] = {}
        self._lock = threading.Lock()
        self._store_packages_cache: list[dict] = []

    @property
    def _window(self):
        return self._window_holder.get("window")

    def _emit_event(self, event_type: str, payload=None):
        """Push an event from Python to the frontend JS safely."""
        win = self._window
        if win is None:
            return
        try:
            data = json.dumps({"type": event_type, "payload": payload}, ensure_ascii=False)
            win.evaluate_js(f"window.__mceeEvent && window.__mceeEvent({data})")
        except Exception as exc:
            print(f"[_emit_event] failed ({event_type}): {exc}", file=sys.stderr)

    def _cached_thumb(self, key: tuple, builder):
        with self._lock:
            if key in self._thumb_cache:
                return self._thumb_cache[key]
        val = builder()
        with self._lock:
            if len(self._thumb_cache) > 512:
                self._thumb_cache.clear()
            self._thumb_cache[key] = val
        return val

    def _file_sig(self, path: Path):
        try:
            st = Path(path).stat()
            return (str(path), st.st_mtime_ns, st.st_size)
        except Exception:
            return (str(path), 0, 0)

    def _get_translations(self) -> dict:
        merged = dict(getattr(svc.I18N, "fallback", {}))
        merged.update(getattr(svc.I18N, "strings", {}))
        return merged

    def _get_theme_payload(self) -> dict:
        setting = self._config.get("theme", svc.THEME_SYSTEM)
        resolved = svc.resolve_theme(setting)
        return {
            "setting": setting,
            "resolved": resolved,
            "colors": svc.get_theme_colors(resolved),
        }

    def _dialog_open(self, allow_multiple=False, file_types=(), directory=None):
        win = self._window
        if win is None or webview is None:
            return []
        dialog_type = getattr(webview, "FileDialog", webview).OPEN if hasattr(webview, "FileDialog") else webview.OPEN_DIALOG
        kwargs = {"allow_multiple": allow_multiple}
        if directory and Path(directory).exists():
            kwargs["directory"] = str(directory)
        if file_types:
            kwargs["file_types"] = tuple(file_types)
        result = win.create_file_dialog(dialog_type, **kwargs)
        if not result:
            return []
        return [str(p) for p in result]

    def _dialog_folder(self, directory=None):
        win = self._window
        if win is None or webview is None:
            return ""
        dialog_type = getattr(webview, "FileDialog", webview).FOLDER if hasattr(webview, "FileDialog") else webview.FOLDER_DIALOG
        kwargs = {}
        if directory and Path(directory).exists():
            kwargs["directory"] = str(directory)
        result = win.create_file_dialog(dialog_type, **kwargs)
        if not result:
            return ""
        return str(result[0])

    def _dialog_save(self, save_filename="", file_types=(), directory=None):
        win = self._window
        if win is None or webview is None:
            return ""
        dialog_type = getattr(webview, "FileDialog", webview).SAVE if hasattr(webview, "FileDialog") else webview.SAVE_DIALOG
        kwargs = {"save_filename": save_filename}
        if directory and Path(directory).exists():
            kwargs["directory"] = str(directory)
        if file_types:
            kwargs["file_types"] = tuple(file_types)
        result = win.create_file_dialog(dialog_type, **kwargs)
        if not result:
            return ""
        return str(result[0]) if isinstance(result, (list, tuple)) else str(result)

    # ---- Bootstrap / Config / Theme / Language ----

    @_api_method
    def get_bootstrap_state(self):
        init_error = ""
        try:
            svc.ensure_all_dirs()
        except Exception as exc:
            init_error = str(exc)

        icon_path = svc.find_app_icon_path()
        app_icon = _file_to_data_uri(icon_path, size=48) if icon_path else ""
        return {
            "appName": svc.APP_NAME,
            "appVersion": svc.APP_VERSION,
            "updateRepo": svc.UPDATE_REPO,
            "storeProductId": svc.MCEE_STORE_PRODUCT_ID,
            "defaultMceeVersion": svc.MCEE_DEFAULT_VERSION,
            "latestMceeOption": svc.MCEE_LATEST_VERSION_OPTION,
            "config": dict(self._config),
            "language": svc.I18N.language,
            "translations": self._get_translations(),
            "theme": self._get_theme_payload(),
            "activeEdition": svc.get_active_edition(),
            "appIcon": app_icon,
            "initError": init_error,
        }

    @_api_method
    def set_language(self, language_code: str):
        if language_code not in svc.SUPPORTED_LANGUAGES:
            language_code = svc.LANGUAGE_SYSTEM
        self._config["language"] = language_code
        svc.save_config(self._config)
        svc.I18N.set_language(language_code)
        return {
            "language": svc.I18N.language,
            "setting": language_code,
            "translations": self._get_translations(),
        }

    @_api_method
    def set_theme(self, theme_setting: str):
        if theme_setting not in (svc.THEME_LIGHT, svc.THEME_DARK, svc.THEME_SYSTEM):
            theme_setting = svc.THEME_SYSTEM
        self._config["theme"] = theme_setting
        svc.save_config(self._config)
        with self._lock:
            self._thumb_cache.clear()
        return self._get_theme_payload()

    @_api_method
    def set_confirm_dialogs(self, enabled: bool):
        self._config["confirm_dialogs"] = bool(enabled)
        svc.save_config(self._config)
        return {"confirm_dialogs": self._config["confirm_dialogs"]}

    @_api_method
    def set_download_dir(self, value: str):
        cleaned = str(value or "").strip() or "downloads"
        self._config["download_dir"] = cleaned
        svc.save_config(self._config)
        return {"download_dir": cleaned, "resolved": str(svc.get_downloads_dir(self._config))}

    @_api_method
    def browse_download_dir(self):
        selected = self._dialog_folder(directory=str(svc.get_downloads_dir(self._config)))
        if not selected:
            return None
        self._config["download_dir"] = selected
        svc.save_config(self._config)
        return {"download_dir": selected, "resolved": str(svc.get_downloads_dir(self._config))}

    @_api_method
    def set_update_settings(self, check_on_startup: bool, include_prerelease: bool):
        self._config["check_updates_on_startup"] = bool(check_on_startup)
        self._config["include_prerelease_updates"] = bool(include_prerelease)
        svc.save_config(self._config)
        return {
            "check_updates_on_startup": self._config["check_updates_on_startup"],
            "include_prerelease_updates": self._config["include_prerelease_updates"],
        }

    @_api_method
    def open_folder(self, path_str: str):
        p = Path(path_str)
        svc.ensure_dir(p)
        svc.open_folder_in_explorer(p)
        return True

    @_api_method
    def open_config_folder(self):
        svc.open_folder_in_explorer(svc.APP_DIR)
        return True

    @_api_method
    def open_downloads_folder(self):
        d = svc.get_downloads_dir(self._config)
        svc.ensure_dir(d)
        svc.open_folder_in_explorer(d)
        return True

    @_api_method
    def open_url(self, url: str):
        webbrowser.open(str(url))
        return True

    @_api_method
    def get_paths_info(self):
        rows = []
        try:
            items = [
                ("com.mojang フォルダ", svc.get_com_mojang_dir()),
                ("スキンパック保存先", svc.get_skin_packs_dir()),
                ("リソースパック保存先", svc.get_resource_packs_dir()),
                ("ビヘイビアパック保存先", svc.get_behavior_packs_dir()),
                ("ワールド保存先", svc.get_minecraft_worlds_dir()),
            ]
            for label, path_obj in items:
                rows.append({"label": label, "path": str(path_obj), "isPath": True})
        except Exception as exc:
            rows.append({"label": "Minecraftデータ", "path": f"取得できませんでした ({exc})", "isPath": False})
        return rows

    @_api_method
    def should_prompt_file_association(self):
        if not svc.is_windows_runtime():
            return False
        if self._config.get("suppress_file_association_prompt", False):
            return False
        return not svc.is_file_association_configured()

    @_api_method
    def respond_file_association_prompt(self, register: bool, dont_show_again: bool):
        if dont_show_again:
            self._config["suppress_file_association_prompt"] = True
            svc.save_config(self._config)
        if register:
            svc.register_file_associations()
            return {"registered": True}
        return {"registered": False}

    # ---- Home ----

    @_api_method
    def get_home_state(self, load_recent: bool = True):
        try:
            com_mojang = str(svc.get_uwp_com_mojang_dir())
        except Exception as exc:
            com_mojang = f"取得できません ({exc})"

        recent_worlds = []
        if load_recent:
            for info in svc.list_recent_worlds(limit=5):
                icon_path = info.get("icon")
                icon_uri = ""
                if icon_path and Path(icon_path).is_file():
                    sig = ("home_world",) + self._file_sig(icon_path)
                    icon_uri = self._cached_thumb(sig, lambda p=Path(icon_path): _file_to_data_uri(p, size=(900, 600)))
                recent_worlds.append({
                    "name": info.get("name", ""),
                    "folder": str(info.get("folder", "")),
                    "folder_name": info.get("folder_name", ""),
                    "modified": info.get("modified", ""),
                    "icon": icon_uri,
                })

        stats = {"skins": 0, "resourcePacks": 0, "behaviorPacks": 0, "worlds": 0, "mods": 0}
        try:
            skins_data = svc.load_skins_json()
            stats["skins"] = len(skins_data.get("skins", []))
        except Exception:
            pass
        try:
            stats["resourcePacks"] = len(svc.list_packs_in_dir(svc.get_resource_packs_dir()))
        except Exception:
            pass
        try:
            stats["behaviorPacks"] = len(svc.list_packs_in_dir(svc.get_behavior_packs_dir()))
        except Exception:
            pass
        try:
            stats["worlds"] = len(svc.list_worlds_in_dir(svc.get_minecraft_worlds_dir(), calculate_size=False))
        except Exception:
            pass
        try:
            stats["mods"] = sum(1 for m in mod_svc.list_installed_mods(svc.APP_DIR) if m.get("enabled"))
        except Exception:
            pass

        return {
            "activeEdition": svc.EDITION_UWP,
            "editionSetting": svc.EDITION_UWP,
            "x64Installed": False,
            "comMojangDir": com_mojang,
            "recentWorlds": recent_worlds,
            "stats": stats,
        }

    @_api_method
    def set_edition(self, edition_setting: str = "uwp"):
        self._config["mcee_edition"] = svc.EDITION_UWP
        svc.save_config(self._config)
        svc.apply_edition_from_config(self._config)
        return {
            "activeEdition": svc.EDITION_UWP,
            "editionSetting": svc.EDITION_UWP,
        }

    @_api_method
    def launch_minecraft(self, edition: str | None = None):
        svc.launch_minecraft(svc.EDITION_UWP)
        return {"edition": svc.EDITION_UWP}

    @_api_method
    def open_mcee_play(self):
        executable = svc.APP_DIR / "mcee_play.exe"
        if not executable.is_file():
            raise FileNotFoundError(f"mcee_play.exe が見つかりません。\n{executable}")
        subprocess.Popen([str(executable)], cwd=str(svc.APP_DIR), close_fds=True)
        return True

    # ---- Skins ----

    @_api_method
    def list_skins(self, query: str = ""):
        svc.ensure_custom_skin_pack()
        data = svc.load_skins_json()
        pack_dir = svc.get_custom_skin_pack_dir()
        q = (query or "").lower().strip()
        bg_hex = svc.get_theme_colors(svc.resolve_theme(self._config.get("theme", svc.THEME_SYSTEM))).get("card_bg", "#FFFFFF")
        all_skins = data.get("skins", [])
        items = []
        for idx, skin in enumerate(all_skins):
            name = skin.get("localization_name", "(名称不明)")
            texture = skin.get("texture", "")
            cape = skin.get("cape", "")
            geometry = skin.get("geometry", "geometry.humanoid.custom")
            model_label = "Alex/細腕" if geometry == "geometry.humanoid.customSlim" else "Steve/標準"
            if q and q not in name.lower() and q not in texture.lower() and q not in model_label.lower():
                continue
            thumb = ""
            if texture:
                tex_path = pack_dir / texture
                sig = ("skin_face", bg_hex) + self._file_sig(tex_path)
                thumb = self._cached_thumb(sig, lambda p=tex_path, bg=bg_hex: _skin_face_data_uri(p, size=44, bg_hex=bg))
            items.append({
                "id": f"skin_{idx}",
                "name": name,
                "model": model_label,
                "geometry": geometry,
                "texture": texture,
                "cape": cape,
                "thumb": thumb,
            })
        return {"items": items, "total": len(all_skins)}

    @_api_method
    def add_skins(self):
        paths = self._dialog_open(allow_multiple=True, file_types=("PNG画像 (*.png)", "すべてのファイル (*.*)"))
        if not paths:
            return None
        added = svc.add_skins_to_pack([Path(p) for p in paths])
        return {"count": len(added), "added": added}

    @_api_method
    def pick_cape_file(self):
        paths = self._dialog_open(allow_multiple=False, file_types=("PNG画像 (*.png)", "すべてのファイル (*.*)"))
        return paths[0] if paths else ""

    @_api_method
    def edit_skin(self, texture: str, display_name: str, geometry: str, cape_path: str = "", clear_cape: bool = False):
        cape_arg = None
        if clear_cape:
            cape_arg = ""
        elif cape_path:
            cape_arg = cape_path
        svc.edit_skin_metadata(texture, display_name, geometry, cape_texture=cape_arg)
        return True

    @_api_method
    def set_cape_for_skins(self, textures: list[str]):
        if not textures:
            return None
        paths = self._dialog_open(allow_multiple=False, file_types=("PNG画像 (*.png)", "すべてのファイル (*.*)"))
        if not paths:
            return None
        count = svc.set_cape_for_skins(textures, Path(paths[0]))
        return {"count": count, "cape": Path(paths[0]).name}

    @_api_method
    def clear_cape_for_skins(self, textures: list[str]):
        if not textures:
            return {"count": 0}
        count = svc.set_cape_for_skins(textures, None)
        return {"count": count}

    @_api_method
    def remove_skins(self, textures: list[str]):
        if not textures:
            return {"count": 0}
        removed = svc.remove_skins_from_pack(textures)
        return {"count": removed}

    @_api_method
    def export_skin_pack(self):
        dest = self._dialog_save(
            save_filename="CustomSkin.mcpack",
            file_types=("Minecraft Pack (*.mcpack)", "ZIP (*.zip)"),
        )
        if not dest:
            return None
        svc.export_skin_pack_as_mcpack(Path(dest))
        return {"dest": dest}

    @_api_method
    def open_skin_folder(self):
        svc.ensure_custom_skin_pack()
        svc.open_folder_in_explorer(svc.get_custom_skin_pack_dir())
        return True

    @_api_method
    def open_skin_file(self, texture: str):
        path = svc.get_custom_skin_pack_dir() / texture
        if path.exists():
            os.startfile(str(path))
        return True

    # ---- Packs (resource / behavior) ----

    def _get_pack_dir(self, pack_kind: str) -> Path:
        return svc.get_resource_packs_dir() if pack_kind == "resource" else svc.get_behavior_packs_dir()

    @_api_method
    def list_packs(self, pack_kind: str, query: str = ""):
        base_dir = self._get_pack_dir(pack_kind)
        svc.ensure_dir(base_dir)
        packs = svc.list_packs_in_dir(base_dir)
        q = (query or "").lower().strip()
        items = []
        for info in packs:
            haystack = " ".join([
                str(info.get("name", "")),
                str(info.get("uuid", "")),
                str(info.get("version", "")),
                str(info.get("folder", "")),
            ]).lower()
            if q and q not in haystack:
                continue
            folder = Path(info["folder"])
            icon_path = folder / "pack_icon.png"
            thumb = ""
            if icon_path.is_file():
                sig = ("pack_icon",) + self._file_sig(icon_path)
                thumb = self._cached_thumb(sig, lambda p=icon_path: _file_to_data_uri(p, size=44, square=True))
            items.append({
                "folder": str(folder),
                "folderName": folder.name,
                "name": str(info.get("name", folder.name)),
                "version": str(info.get("version", "不明")),
                "uuid": str(info.get("uuid", "不明")),
                "description": str(info.get("description", "")),
                "thumb": thumb,
            })
        return {"items": items, "total": len(packs)}

    @_api_method
    def pick_and_preview_packs(self, pack_kind: str):
        paths = self._dialog_open(
            allow_multiple=True,
            file_types=("Minecraft Pack (*.mcpack;*.mcaddon;*.zip)", "すべてのファイル (*.*)"),
        )
        if not paths:
            return None
        previews = []
        for p in paths:
            path_obj = Path(p)
            items = svc.preview_mcpack_or_mcaddon(path_obj)
            previews.append({
                "path": str(path_obj),
                "filename": path_obj.name,
                "items": [
                    {
                        "name": it.get("name", ""),
                        "version": it.get("version", ""),
                        "module_type": it.get("module_type", ""),
                        "source_archive": it.get("source_archive", path_obj.name),
                    }
                    for it in items
                ],
            })
        return {"files": previews}

    @_api_method
    def install_packs(self, pack_kind: str, file_paths: list[str]):
        paths = [Path(p) for p in file_paths]

        def worker():
            try:
                all_results = []
                total = len(paths)
                for idx, path_obj in enumerate(paths):
                    self._emit_event("progress", {
                        "title": "パックのインストール",
                        "message": f"インストール中 ({idx + 1}/{total}): {path_obj.name}",
                        "percent": int((idx / max(1, total)) * 100),
                    })

                    def cb(percent, name=path_obj.name, i=idx):
                        overall = int(((i + (percent / 100.0)) / max(1, total)) * 100)
                        self._emit_event("progress", {
                            "title": "パックのインストール",
                            "message": f"{name}: {percent}%",
                            "percent": overall,
                        })

                    res = svc.install_mcpack_or_mcaddon(path_obj, progress_callback=cb)
                    all_results.append({"file": path_obj.name, "results": res})
                self._emit_event("progress_close")
                self._emit_event("packs_installed", {"kind": pack_kind, "results": all_results})
            except Exception as exc:
                self._emit_event("progress_close")
                self._emit_event("task_error", {"error": str(exc), "code": getattr(exc, "code", "")})

        threading.Thread(target=worker, daemon=True).start()
        return {"started": True}

    @_api_method
    def rename_pack(self, pack_kind: str, folder: str, new_name: str):
        svc.update_pack_display_name(Path(folder), new_name.strip())
        return True

    @_api_method
    def export_pack(self, pack_kind: str, folder: str):
        pack_dir = Path(folder)
        info = svc.read_manifest_info(pack_dir)
        default_name = svc.sanitize_folder_name(info.get("name", pack_dir.name)) + ".mcpack"
        dest = self._dialog_save(
            save_filename=default_name,
            file_types=("Minecraft Pack (*.mcpack)", "ZIP (*.zip)"),
        )
        if not dest:
            return None
        svc.export_pack_folder_as_mcpack(pack_dir, Path(dest))
        return {"dest": dest}

    @_api_method
    def delete_pack(self, pack_kind: str, folder: str):
        pack_dir = Path(folder)
        if pack_dir.exists():
            shutil.rmtree(pack_dir)
        return True

    @_api_method
    def open_pack_folder(self, pack_kind: str):
        d = self._get_pack_dir(pack_kind)
        svc.ensure_dir(d)
        svc.open_folder_in_explorer(d)
        return True

    @_api_method
    def open_selected_pack_folder(self, pack_kind: str, folder: str):
        p = Path(folder)
        if p.exists():
            svc.open_folder_in_explorer(p)
        return True

    @_api_method
    def get_global_resources(self):
        original_entries = svc.load_global_resource_packs()
        installed = svc.list_packs_in_dir(svc.get_resource_packs_dir())
        installed_by_uuid = {}
        for info in installed:
            pack_uuid = str(info.get("uuid", "")).strip().lower()
            if pack_uuid and pack_uuid != "不明":
                installed_by_uuid[pack_uuid] = info

        def ver_text(value):
            if isinstance(value, list):
                return ".".join(str(v) for v in value)
            return str(value if value not in (None, "") else "不明")

        active_items = []
        active_uuids = set()
        for index, entry in enumerate(original_entries):
            if isinstance(entry, dict):
                pack_id = str(entry.get("pack_id", "")).strip()
                info = installed_by_uuid.get(pack_id.lower()) if pack_id else None
                name = info.get("name") if info else (pack_id or f"不明な設定 #{index + 1}")
                version = ver_text(entry.get("version", info.get("version") if info else "不明"))
                if pack_id:
                    active_uuids.add(pack_id.lower())
            else:
                pack_id, info = "", None
                name, version = f"不明な設定 #{index + 1}", "不明"
            active_items.append({
                "key": f"orig_{index}",
                "pack_id": pack_id,
                "name": str(name),
                "version": version,
                "missing": info is None,
                "entry": entry,
                "had_original_entry": True,
            })

        inactive_items = []
        for index, info in enumerate(installed):
            pack_id = str(info.get("uuid", "")).strip()
            if not pack_id or pack_id == "不明" or pack_id.lower() in active_uuids:
                continue
            ver_str = ver_text(info.get("version", "不明"))
            ver_list = []
            for part in ver_str.split("."):
                try:
                    ver_list.append(int(part))
                except ValueError:
                    ver_list.append(0)
            while len(ver_list) < 3:
                ver_list.append(0)
            inactive_items.append({
                "key": f"inst_{index}_{pack_id}",
                "pack_id": pack_id,
                "name": str(info.get("name", info.get("folder", "不明"))),
                "version": ver_str,
                "missing": False,
                "entry": {"pack_id": pack_id, "version": ver_list[:3]},
                "had_original_entry": False,
            })
        inactive_items.sort(key=lambda it: it["name"].casefold())
        return {
            "path": str(svc.get_global_resource_packs_path()),
            "active": active_items,
            "inactive": inactive_items,
        }

    @_api_method
    def save_global_resources(self, active_entries: list):
        svc.save_global_resource_packs(active_entries)
        return True

    # ---- Worlds ----

    @_api_method
    def list_worlds(self, query: str = "", recalculate_sizes: bool = False):
        svc.ensure_dir(svc.get_minecraft_worlds_dir())
        worlds = svc.list_worlds_in_dir(svc.get_minecraft_worlds_dir(), calculate_size=False)
        if recalculate_sizes:
            for info in worlds:
                self._world_size_cache.pop(str(info["folder"]), None)
        q = (query or "").lower().strip()
        items = []
        to_measure = []
        for info in worlds:
            world_key = str(info["folder"])
            size = self._world_size_cache.get(world_key)
            display_size = size or "計算中..."
            haystack = " ".join([info["name"], info["folder_name"], info["modified"], display_size]).lower()
            if q and q not in haystack:
                continue
            icon_path = info.get("icon")
            thumb = ""
            if icon_path and Path(icon_path).is_file():
                sig = ("world_icon",) + self._file_sig(icon_path)
                thumb = self._cached_thumb(sig, lambda p=Path(icon_path): _file_to_data_uri(p, size=44, square=True))
            items.append({
                "folder": world_key,
                "folderName": info["folder_name"],
                "name": info["name"],
                "modified": info["modified"],
                "size": display_size,
                "thumb": thumb,
            })
            if size is None and world_key not in self._world_size_pending:
                to_measure.append((world_key, Path(info["folder"])))

        if to_measure:
            for k, _ in to_measure:
                self._world_size_pending.add(k)

            def measure():
                updates = {}
                for k, folder in to_measure:
                    updates[k] = svc.format_size(svc.folder_size_bytes(folder))
                    self._world_size_cache[k] = updates[k]
                    self._world_size_pending.discard(k)
                self._emit_event("world_sizes_updated", updates)

            threading.Thread(target=measure, daemon=True).start()

        return {"items": items, "total": len(worlds)}

    @_api_method
    def pick_world_file(self):
        paths = self._dialog_open(
            allow_multiple=False,
            file_types=("Minecraft World (*.mcworld;*.zip)", "すべてのファイル (*.*)"),
        )
        return paths[0] if paths else ""

    @_api_method
    def import_world(self, file_path: str):
        archive_path = Path(file_path)
        if archive_path.suffix.lower() not in (".mcworld", ".zip"):
            raise ValueError(".mcworld または .zip ファイルを選択してください。")

        def worker():
            try:
                self._emit_event("progress", {
                    "title": "ワールドのインポート",
                    "message": "ワールドを展開・インポート中...",
                    "percent": 0,
                })
                dest = svc.import_mcworld(
                    archive_path,
                    progress_callback=lambda pct: self._emit_event("progress", {
                        "title": "ワールドのインポート",
                        "message": f"ワールドを展開・インポート中: {pct}%",
                        "percent": pct,
                    }),
                )
                self._world_size_cache.clear()
                self._emit_event("progress_close")
                self._emit_event("world_imported", {"dest": str(dest)})
            except Exception as exc:
                self._emit_event("progress_close")
                self._emit_event("task_error", {"error": str(exc), "code": getattr(exc, "code", "")})

        threading.Thread(target=worker, daemon=True).start()
        return {"started": True}

    @_api_method
    def export_world(self, folder: str):
        world_dir = Path(folder)
        default_name = svc.sanitize_folder_name(svc.read_world_name(world_dir)) + ".mcworld"
        dest = self._dialog_save(
            save_filename=default_name,
            file_types=("Minecraft World (*.mcworld)", "ZIP (*.zip)"),
        )
        if not dest:
            return None
        svc.export_world_as_mcworld(world_dir, Path(dest))
        return {"dest": dest}

    @_api_method
    def delete_world(self, folder: str):
        world_dir = Path(folder)
        if world_dir.exists():
            shutil.rmtree(world_dir)
        self._world_size_cache.pop(str(world_dir), None)
        return True

    @_api_method
    def open_worlds_folder(self):
        d = svc.get_minecraft_worlds_dir()
        svc.ensure_dir(d)
        svc.open_folder_in_explorer(d)
        return True

    @_api_method
    def open_selected_world_folder(self, folder: str):
        p = Path(folder)
        if p.exists():
            svc.open_folder_in_explorer(p)
        return True

    # ---- Edition / Backup / Updates ----

    @_api_method
    def get_edition_status(self):
        active = svc.get_active_edition()
        dev_mode = svc.is_developer_mode_enabled()
        appx_info = svc.get_installed_mcee_appx_info()
        try:
            com_mojang = str(svc.get_com_mojang_dir())
        except Exception as exc:
            com_mojang = f"取得できません ({exc})"
        result = {
            "editionSetting": svc.EDITION_UWP if not svc.X64_FEATURES_ENABLED else self._config.get("mcee_edition", svc.EDITION_AUTO),
            "activeEdition": active,
            "comMojangDir": com_mojang,
            "devModeEnabled": dev_mode,
            "targetVersion": str(self._config.get("mcee_target_version", svc.MCEE_DEFAULT_VERSION) or svc.MCEE_DEFAULT_VERSION),
            "appxInfo": appx_info,
        }
        if svc.X64_FEATURES_ENABLED:
            result.update({
                "x64Installed": svc.is_x64_installed(),
                "startMenuRegistered": svc.is_start_menu_registered(),
                "installInfo": svc.read_x64_install_info(),
                "installDir": str(svc.get_x64_install_dir()),
            })
        return result

    @_api_method
    def open_developer_mode_settings(self):
        svc.open_developer_mode_settings()
        return True

    @_api_method
    def set_mcee_target_version(self, value: str):
        cleaned = str(value or "").strip() or svc.MCEE_DEFAULT_VERSION
        self._config["mcee_target_version"] = cleaned
        svc.save_config(self._config)
        return {"targetVersion": cleaned}

    @_api_method
    def fetch_store_versions(self):
        packages = svc.fetch_store_mcee_packages()
        self._store_packages_cache = packages
        return packages

    @_api_method
    def register_start_menu(self):
        if not svc.X64_FEATURES_ENABLED:
            raise RuntimeError("この機能は現在利用できません。")
        path = svc.register_start_menu_shortcut()
        return {"path": str(path)}

    @_api_method
    def unregister_start_menu(self):
        if not svc.X64_FEATURES_ENABLED:
            raise RuntimeError("この機能は現在利用できません。")
        svc.unregister_start_menu_shortcut()
        return True

    def _register_extracted_mcee(self, manifest_path: Path):
        appx_info = svc.get_installed_mcee_appx_info()
        if appx_info and not appx_info.get("IsDevelopmentMode") and appx_info.get("PackageFullName"):
            self._emit_event("progress", {
                "title": "インストール",
                "message": "既存のStore版を登録解除中（データは保持）...",
                "percent": None,
            })
            svc.unregister_mcee_appx_package(appx_info["PackageFullName"])
        self._emit_event("progress", {"title": "インストール", "message": "ローカル登録中...", "percent": None})
        svc.register_mcee_loose_package(manifest_path)

    @_api_method
    def install_local_appx(self):
        if not svc.X64_FEATURES_ENABLED:
            raise RuntimeError("この機能は現在利用できません。")
        paths = self._dialog_open(
            allow_multiple=False,
            file_types=("AppX Package (*.appx;*.appxbundle;*.msix;*.msixbundle;*.zip)", "すべてのファイル (*.*)"),
        )
        if not paths:
            return None
        pkg_path = Path(paths[0])

        def worker():
            try:
                self._emit_event("progress", {"title": "インストール", "message": "パッケージを展開中...", "percent": 0})
                _exe_path, manifest_version = svc.extract_mcee_appx_package(
                    pkg_path,
                    progress_callback=lambda pct: self._emit_event("progress", {
                        "title": "インストール",
                        "message": "ファイルを配置・整理中..." if pct >= 100 else f"パッケージを展開中: {pct}%",
                        "percent": None if pct >= 100 else pct,
                    }),
                )
                manifest_path = svc.get_x64_install_dir() / svc.X64_APPX_MANIFEST_NAME
                self._register_extracted_mcee(manifest_path)
                svc.write_x64_install_info(
                    version=manifest_version,
                    source="local_appx",
                    developer_mode_registered=True,
                )
                self._emit_event("progress_close")
                self._emit_event("edition_task_done", {"action": "install", "version": manifest_version})
            except Exception as exc:
                self._emit_event("progress_close")
                self._emit_event("task_error", {"error": str(exc), "code": getattr(exc, "code", "")})

        threading.Thread(target=worker, daemon=True).start()
        return {"started": True}

    @_api_method
    def install_from_store(self):
        if not svc.X64_FEATURES_ENABLED:
            raise RuntimeError("この機能は現在利用できません。")
        target_ver = str(self._config.get("mcee_target_version", svc.MCEE_DEFAULT_VERSION) or svc.MCEE_DEFAULT_VERSION)

        def worker():
            try:
                self._emit_event("progress", {"title": "Store取得", "message": "Microsoft Store パッケージを検索中...", "percent": None})
                packages = svc.fetch_store_mcee_packages()
                if not packages:
                    raise RuntimeError("Microsoft Store からパッケージ情報を取得できませんでした。")
                selected = None
                if target_ver == svc.MCEE_LATEST_VERSION_OPTION:
                    selected = packages[0]
                else:
                    for pkg in packages:
                        if svc._version_matches_target(pkg.get("version", ""), target_ver):
                            selected = pkg
                            break
                if selected is None:
                    raise RuntimeError(f"指定バージョン ({target_ver}) のパッケージが見つかりませんでした。")
                self._emit_event("progress", {"title": "Store取得", "message": "ダウンロードURLを解決中...", "percent": None})
                urls = svc.resolve_store_package_download_urls(selected["update_id"], selected.get("revision_number", 1))
                if not urls:
                    raise RuntimeError("ダウンロードURLを取得できませんでした。")
                download_url = urls[0]["url"] if isinstance(urls[0], dict) else urls[0]
                save_dir = svc.get_downloads_dir(self._config)
                pkg_path = svc.download_url_to_file(
                    download_url,
                    save_dir,
                    fallback_name=f"MCEE-{selected.get('version', 'store')}.appx",
                    progress_callback=lambda dl, total: self._emit_event("progress", {
                        "title": "Storeダウンロード",
                        "message": f"ダウンロード中: {svc.format_size(dl)}" + (f" / {svc.format_size(total)}" if total else ""),
                        "percent": int(dl * 100 / total) if total else None,
                    }),
                )
                self._emit_event("progress", {"title": "インストール", "message": "パッケージを展開中...", "percent": 0})
                _exe_path, manifest_version = svc.extract_mcee_appx_package(
                    pkg_path,
                    progress_callback=lambda pct: self._emit_event("progress", {
                        "title": "インストール",
                        "message": "ファイルを配置・整理中..." if pct >= 100 else f"パッケージを展開中: {pct}%",
                        "percent": None if pct >= 100 else pct,
                    }),
                )
                manifest_path = svc.get_x64_install_dir() / svc.X64_APPX_MANIFEST_NAME
                version_str = manifest_version or selected.get("version", "")
                self._register_extracted_mcee(manifest_path)
                svc.write_x64_install_info(
                    version=version_str,
                    package_moniker=selected.get("moniker", ""),
                    update_id=selected.get("update_id", ""),
                    source="microsoft_store",
                    developer_mode_registered=True,
                )
                self._emit_event("progress_close")
                self._emit_event("edition_task_done", {"action": "install", "version": version_str})
            except Exception as exc:
                self._emit_event("progress_close")
                self._emit_event("task_error", {"error": str(exc), "code": getattr(exc, "code", "")})

        threading.Thread(target=worker, daemon=True).start()
        return {"started": True}

    @_api_method
    def uninstall_x64(self):
        if not svc.X64_FEATURES_ENABLED:
            raise RuntimeError("この機能は現在利用できません。")
        def worker():
            try:
                self._emit_event("progress", {"title": "アンインストール", "message": "アンインストール中...", "percent": 0})
                svc.uninstall_x64(
                    progress_callback=lambda pct: self._emit_event("progress", {
                        "title": "アンインストール",
                        "message": f"アンインストール中: {pct}%",
                        "percent": pct,
                    })
                )
                if self._config.get("mcee_edition") == svc.EDITION_X64:
                    self._config["mcee_edition"] = svc.EDITION_AUTO
                    svc.save_config(self._config)
                    svc.apply_edition_from_config(self._config)
                self._emit_event("progress_close")
                self._emit_event("edition_task_done", {"action": "uninstall"})
            except Exception as exc:
                self._emit_event("progress_close")
                self._emit_event("task_error", {"error": str(exc), "code": getattr(exc, "code", "")})

        threading.Thread(target=worker, daemon=True).start()
        return {"started": True}

    @_api_method
    def sync_uwp_to_x64(self, mode: str):
        if not svc.X64_FEATURES_ENABLED:
            raise RuntimeError("この機能は現在利用できません。")
        src = svc.get_uwp_com_mojang_dir()
        dst = svc.get_x64_com_mojang_dir()
        overwrite = mode == "overwrite"

        def worker():
            try:
                self._emit_event("progress", {"title": "データコピー", "message": "UWP版からコピー中...", "percent": None})
                result = svc.copy_com_mojang_data(
                    src,
                    dst,
                    overwrite=overwrite,
                    progress_callback=lambda rel, copied, skipped: self._emit_event("progress", {
                        "title": "データコピー",
                        "message": f"コピー済み: {copied} / スキップ: {skipped}\n{rel}",
                        "percent": None,
                    }),
                )
                self._emit_event("progress_close")
                self._emit_event("edition_task_done", {"action": "sync", "result": result})
            except Exception as exc:
                self._emit_event("progress_close")
                self._emit_event("task_error", {"error": str(exc), "code": getattr(exc, "code", "")})

        threading.Thread(target=worker, daemon=True).start()
        return {"started": True}

    @_api_method
    def create_backup(self):
        default_name = f"mcee-backup-{svc.datetime.now().strftime('%Y%m%d-%H%M%S')}.zip"
        dest = self._dialog_save(save_filename=default_name, file_types=("ZIP (*.zip)",))
        if not dest:
            return None
        svc.create_backup_zip(Path(dest))
        return {"dest": dest}

    @_api_method
    def restore_backup(self):
        paths = self._dialog_open(allow_multiple=False, file_types=("ZIP (*.zip)",))
        if not paths:
            return None
        svc.restore_backup_zip(Path(paths[0]))
        self._world_size_cache.clear()
        return {"src": paths[0]}

    @_api_method
    def check_for_updates(self, silent: bool = False):
        include_pre = bool(self._config.get("include_prerelease_updates", False))
        release = svc.get_latest_github_release(include_prerelease=include_pre)
        tag = str(release.get("tag_name", "")).strip()
        is_newer = svc.is_newer_version(svc.APP_VERSION, tag) if tag else False
        has_asset, _expected_asset = svc.release_has_expected_asset(release, tag) if is_newer else (False, "")
        has_updater = svc.find_updater_command() is not None
        return {
            "silent": silent,
            "currentVersion": svc.APP_VERSION,
            "latestTag": tag,
            "isNewer": is_newer,
            "hasAsset": has_asset,
            "hasUpdater": has_updater,
            "htmlUrl": release.get("html_url", svc.UPDATE_RELEASES_PAGE),
            "name": release.get("name", tag),
            "body": svc.short_text(release.get("body", ""), 400),
        }

    @_api_method
    def launch_updater(self, latest_tag: str):
        svc.launch_updater(latest_tag, restart=True)
        return True

    # ---- Mods (EducationDLL port + ModMenu API v3) ----

    @_api_method
    def get_mods_state(self):
        mods = mod_svc.list_installed_mods(svc.APP_DIR)
        return {
            "modsDir": str(mod_svc.get_mods_dir(svc.APP_DIR)),
            "aumid": str(self._config.get("mod_aumid", mod_svc.DEFAULT_UWP_AUMID) or mod_svc.DEFAULT_UWP_AUMID),
            "manifestUrl": str(self._config.get("mod_manifest_url", "") or ""),
            "mods": mods,
            "shortcuts": mod_svc.get_mod_shortcut_status(),
            "runningPids": mod_svc.find_running_uwp_minecraft_pids(),
        }

    @_api_method
    def save_mod_settings(self, aumid: str, manifest_url: str):
        self._config["mod_aumid"] = (aumid or "").strip() or mod_svc.DEFAULT_UWP_AUMID
        self._config["mod_manifest_url"] = (manifest_url or "").strip()
        svc.save_config(self._config)
        return {
            "aumid": self._config["mod_aumid"],
            "manifestUrl": self._config["mod_manifest_url"],
        }

    @_api_method
    def set_mod_enabled(self, dll_name: str, enabled: bool):
        return mod_svc.set_mod_enabled(dll_name, bool(enabled), svc.APP_DIR)

    @_api_method
    def delete_mod(self, dll_name: str):
        return mod_svc.delete_mod(dll_name, svc.APP_DIR)

    @_api_method
    def add_mod_dll_dialog(self):
        paths = self._dialog_open(allow_multiple=True, file_types=("DLL (*.dll)",))
        if not paths:
            return []
        added = []
        for p in paths:
            res = mod_svc.add_local_mod_dll(Path(p), svc.APP_DIR)
            added.append(res)
        return added

    @_api_method
    def add_mod_dll_paths(self, paths: list[str]):
        added = []
        for p in paths or []:
            added.append(mod_svc.add_local_mod_dll(Path(p), svc.APP_DIR))
        return added

    @_api_method
    def open_mods_folder(self):
        svc.open_folder_in_explorer(mod_svc.get_mods_dir(svc.APP_DIR))
        return True

    @_api_method
    def reveal_mod_in_explorer(self, dll_name: str):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        target = mods_dir / dll_name
        if not target.is_file():
            target = mods_dir / (dll_name + ".disabled")
        if target.is_file() and os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(target)], close_fds=True)
        else:
            svc.open_folder_in_explorer(mods_dir)
        return True

    @_api_method
    def open_mod_ini(self, dll_name: str):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        ini_path = mods_dir / (Path(dll_name).stem + ".ini")
        if not ini_path.is_file():
            raise FileNotFoundError(f"設定ファイル (.ini) が見つかりません: {ini_path.name}")
        if os.name == "nt":
            os.startfile(str(ini_path))
        return True

    @_api_method
    def load_mod_catalog(self, resolve_releases: bool = True):
        remote_url = str(self._config.get("mod_manifest_url", "") or "")
        return mod_svc.load_manifest(remote_url=remote_url, app_dir=svc.APP_DIR, resolve_releases=bool(resolve_releases))

    @_api_method
    def download_mod_from_url(self, url: str, file_name: str = "", expected_sha256: str = "", meta: dict | None = None):
        def on_progress(done: int, total: int):
            pct = int(done * 100 / total) if total > 0 else None
            self._emit_event("progress", {
                "title": "Mod ダウンロード",
                "message": f"{file_name or mod_svc.extract_filename_from_url(url)}\n{mod_svc.format_byte_size(done)}" + (f" / {mod_svc.format_byte_size(total)}" if total > 0 else ""),
                "percent": pct,
            })

        try:
            res = mod_svc.download_mod_dll(
                url=url,
                file_name=file_name,
                expected_sha256=expected_sha256,
                meta=meta,
                progress_callback=on_progress,
                app_dir=svc.APP_DIR,
            )
            return res
        finally:
            self._emit_event("progress_close")

    @_api_method
    def launch_minecraft_with_mods(self, restart_running: bool = True):
        aumid = str(self._config.get("mod_aumid", mod_svc.DEFAULT_UWP_AUMID) or mod_svc.DEFAULT_UWP_AUMID)
        return mod_svc.launch_uwp_with_mods(aumid=aumid, restart_running=bool(restart_running), app_dir=svc.APP_DIR)

    @_api_method
    def inspect_mod_menu(self, dll_name: str, include_schema: bool = True):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        dll_path = mods_dir / dll_name
        if not dll_path.is_file():
            dll_path = mods_dir / (dll_name + ".disabled")
        if not dll_path.is_file():
            raise FileNotFoundError(f"Mod DLL が見つかりません: {dll_name}")
        res = modmenu_host.run_host_action(dll_path, "inspect", {"includeSchema": bool(include_schema)})
        if res.get("ok") and isinstance(res.get("info"), dict):
            mod_svc.update_mod_cached_info(dll_name, res["info"], svc.APP_DIR)
        return res

    @_api_method
    def save_mod_menu_config(self, dll_name: str, values: dict):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        dll_path = mods_dir / dll_name
        if not dll_path.is_file():
            dll_path = mods_dir / (dll_name + ".disabled")
        return modmenu_host.run_host_action(dll_path, "save", {"values": values or {}})

    @_api_method
    def run_mod_menu_action(self, dll_name: str, action_key: str):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        dll_path = mods_dir / dll_name
        if not dll_path.is_file():
            dll_path = mods_dir / (dll_name + ".disabled")
        return modmenu_host.run_host_action(dll_path, "action", {"actionKey": action_key})

    @_api_method
    def reset_mod_menu_config(self, dll_name: str):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        dll_path = mods_dir / dll_name
        if not dll_path.is_file():
            dll_path = mods_dir / (dll_name + ".disabled")
        return modmenu_host.run_host_action(dll_path, "reset")

    @_api_method
    def open_mod_custom_window(self, dll_name: str):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        dll_path = mods_dir / dll_name
        if not dll_path.is_file():
            dll_path = mods_dir / (dll_name + ".disabled")
        threading.Thread(
            target=lambda: modmenu_host.run_host_action(dll_path, "open_window", timeout=600),
            daemon=True,
        ).start()
        return {"started": True}

    @_api_method
    def send_mod_menu_command(self, dll_name: str, command: str, data: dict | None = None):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        dll_path = mods_dir / dll_name
        if not dll_path.is_file():
            dll_path = mods_dir / (dll_name + ".disabled")
        return modmenu_host.run_host_action(dll_path, "command", {"command": command, "data": data or {}})

    @_api_method
    def apply_mod_menu_preset(self, dll_name: str, preset_id: str):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        dll_path = mods_dir / dll_name
        if not dll_path.is_file():
            dll_path = mods_dir / (dll_name + ".disabled")
        return modmenu_host.run_host_action(dll_path, "apply_preset", {"presetId": preset_id})

    @_api_method
    def export_mod_menu_config(self, dll_name: str):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        dll_path = mods_dir / dll_name
        if not dll_path.is_file():
            dll_path = mods_dir / (dll_name + ".disabled")
        return modmenu_host.run_host_action(dll_path, "export")

    @_api_method
    def import_mod_menu_config(self, dll_name: str, raw_json: str):
        mods_dir = mod_svc.get_mods_dir(svc.APP_DIR)
        dll_path = mods_dir / dll_name
        if not dll_path.is_file():
            dll_path = mods_dir / (dll_name + ".disabled")
        return modmenu_host.run_host_action(dll_path, "import", {"json": raw_json})

    @_api_method
    def browse_mod_file_path(self, is_folder: bool = False, file_filter: str = ""):
        if is_folder:
            return self._dialog_folder()
        file_types = ()
        if file_filter:
            file_types = (file_filter,)
        paths = self._dialog_open(allow_multiple=False, file_types=file_types)
        return paths[0] if paths else ""

    @_api_method
    def register_mod_start_menu(self):
        lnk = mod_svc.register_mod_start_menu_shortcut()
        return {"path": str(lnk), "status": mod_svc.get_mod_shortcut_status()}

    @_api_method
    def unregister_mod_start_menu(self):
        mod_svc.unregister_mod_start_menu_shortcut()
        return {"status": mod_svc.get_mod_shortcut_status()}

    @_api_method
    def create_mod_desktop_shortcut(self):
        lnk = mod_svc.create_mod_desktop_shortcut()
        return {"path": str(lnk), "status": mod_svc.get_mod_shortcut_status()}

    @_api_method
    def open_mod_shortcut_for_pinning(self):
        lnk = mod_svc.open_mod_shortcut_for_pinning()
        return {"path": str(lnk), "status": mod_svc.get_mod_shortcut_status()}

    @_api_method
    def close_window(self):
        win = self._window
        if win is not None:
            win.destroy()
        return True


class AssociatedImportApi:
    """Lightweight API for .mcpack / .mcaddon / .mcworld associated file launch mode."""

    def __init__(self, window_holder: dict, file_paths: list[Path]):
        self._window_holder = window_holder
        self._file_paths = file_paths
        self._config = svc.load_config()
        svc.apply_edition_from_config(self._config)
        svc.I18N.set_language(self._config.get("language", svc.LANGUAGE_SYSTEM))
        self.open_main_after_close = False
        self._preview_items = []

    @property
    def _window(self):
        return self._window_holder.get("window")

    @_api_method
    def get_state(self):
        resolved = svc.resolve_theme(self._config.get("theme", svc.THEME_SYSTEM))
        entries = []
        self._preview_items = []
        error = ""
        try:
            svc.ensure_all_dirs()
            for path in self._file_paths:
                suffix = path.suffix.lower()
                if suffix in (".mcpack", ".mcaddon"):
                    preview = svc.preview_mcpack_or_mcaddon(path)
                    self._preview_items.append((path, "pack", preview))
                    entries.append({
                        "filename": path.name,
                        "kind": "pack",
                        "items": preview,
                    })
                elif suffix == ".mcworld":
                    self._preview_items.append((path, "world", None))
                    entries.append({
                        "filename": path.name,
                        "kind": "world",
                        "items": [{"name": path.name, "module_type": "world", "version": ""}],
                    })
                else:
                    raise ValueError(f"未対応のファイル形式です: {path.name}")
        except Exception as exc:
            error = str(exc)

        return {
            "appName": svc.APP_NAME,
            "theme": {"resolved": resolved, "colors": svc.get_theme_colors(resolved)},
            "entries": entries,
            "error": error,
            "autoImport": not self._config.get("confirm_dialogs", True),
        }

    @_api_method
    def run_import(self):
        details = []
        ok_count = 0
        error_count = 0
        for path, kind, _preview in self._preview_items:
            try:
                if kind == "pack":
                    results = svc.install_mcpack_or_mcaddon(path)
                    for r in results:
                        if r.get("installed"):
                            label = "リソース" if r.get("module_type") == "resources" else "ビヘイビア" if r.get("module_type") == "data" else "不明"
                            details.append(f"OK: [{label}] {r.get('name')} ({path.name})")
                            ok_count += 1
                        else:
                            details.append(f"スキップ: {r.get('name')} type={r.get('module_type')} ({path.name})")
                            error_count += 1
                elif kind == "world":
                    dest = svc.import_mcworld(path)
                    details.append(f"OK: [ワールド] {svc.read_world_name(dest)} ({path.name})")
                    ok_count += 1
            except Exception as exc:
                details.append(f"エラー: {path.name}: {exc}")
                error_count += 1
        return {
            "okCount": ok_count,
            "errorCount": error_count,
            "details": "\n".join(details),
        }

    @_api_method
    def close(self, open_main: bool = False):
        self.open_main_after_close = bool(open_main)
        win = self._window
        if win is not None:
            win.destroy()
        return True
