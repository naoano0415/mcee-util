# -*- coding: utf-8 -*-
"""Isolated ModMenu API v1/v2/v3 host runner.

Loads mod DLLs in a short-lived subprocess with EDUDLL_OPTION_HOST=1 and
MCEE_MODMENU_HOST=1 so that:
  1. DLL files are never left locked in the main MCEE Util process.
  2. A misbehaving DLL cannot crash the main UI.
  3. v1, v2, and v3 C/C++ callbacks plus v3 JSON Schema & command bridge all work.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Public helper (invokes isolated subprocess)
# ---------------------------------------------------------------------------

def run_host_action(dll_path: str | Path, action: str, payload: dict[str, Any] | None = None, timeout: int = 30) -> dict[str, Any]:
    """Run a ModMenu host operation in a fresh subprocess and return parsed JSON."""
    req = {
        "dllPath": str(Path(dll_path).resolve()),
        "action": action,
        "payload": payload or {},
    }
    env = dict(os.environ)
    env["EDUDLL_OPTION_HOST"] = "1"
    env["MCEE_MODMENU_HOST"] = "1"
    env["MCEE_MODMENU_API_VERSION"] = "3"
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--modmenu-host"]
    else:
        cmd = [sys.executable, "-m", "mcee_util.modmenu_host"]

    kwargs: dict[str, Any] = {
        "input": json.dumps(req, ensure_ascii=True),
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "env": env,
        "timeout": timeout,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    proc = subprocess.run(cmd, **kwargs)
    stdout = (proc.stdout or "").strip()
    if not stdout:
        err = (proc.stderr or "").strip() or f"modmenu_host exited with code {proc.returncode}"
        return {"ok": False, "error": err}
    # Take the last non-empty JSON line in case a DLL printed to stdout
    last_line = stdout.splitlines()[-1].strip()
    try:
        return json.loads(last_line)
    except Exception:
        try:
            return json.loads(stdout)
        except Exception:
            return {"ok": False, "error": stdout[:500]}


# ---------------------------------------------------------------------------
# C ABI definitions matching include/edu_mod_api.h (v1 + v2 + v3)
# ---------------------------------------------------------------------------

class EduModInfo(ctypes.Structure):
    _fields_ = [
        ("structSize", ctypes.c_uint32),
        ("apiVersion", ctypes.c_uint32),
        ("id", ctypes.c_wchar * 64),
        ("name", ctypes.c_wchar * 128),
        ("version", ctypes.c_wchar * 32),
        ("author", ctypes.c_wchar * 128),
        ("description", ctypes.c_wchar * 512),
        ("homepage", ctypes.c_wchar * 256),
        ("iconPath", ctypes.c_wchar * 512),
        ("flags", ctypes.c_uint32),
    ]


CB_ADD_CATEGORY = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR)
CB_ADD_BOOL = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)
CB_ADD_INT = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int)
CB_ADD_FLOAT = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double)
CB_ADD_STRING = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)
CB_ADD_CHOICE = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int, ctypes.POINTER(wintypes.LPCWSTR), ctypes.c_int)
CB_ADD_FILEPATH = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)
CB_ADD_BUTTON = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR)
CB_ADD_COLOR = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_uint32, ctypes.c_int)
CB_ADD_KEYBIND = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)
CB_ADD_MULTILINE = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int, ctypes.c_int)
CB_ADD_INFOTEXT = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)
CB_ADD_SEPARATOR = ctypes.WINFUNCTYPE(None, ctypes.c_void_p)
# v3
CB_ADD_TOGGLE = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int, wintypes.LPCWSTR, wintypes.LPCWSTR)
CB_ADD_STRING_LIST = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR)
CB_ADD_KV_MAP = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR)
CB_ADD_JSON_EDITOR = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)
CB_ADD_IMAGE = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR)
CB_ADD_PROGRESS = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_double)
CB_ADD_BADGE = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)
CB_ADD_COLLAPSIBLE_START = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)
CB_ADD_COLLAPSIBLE_END = ctypes.WINFUNCTYPE(None, ctypes.c_void_p)
CB_ADD_CUSTOM_HTML = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)
CB_SET_META = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR)
CB_SET_VISIBLE_WHEN = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR)


class EduModConfigHost(ctypes.Structure):
    _fields_ = [
        ("structSize", ctypes.c_uint32),
        ("apiVersion", ctypes.c_uint32),
        ("addCategory", CB_ADD_CATEGORY),
        ("addBool", CB_ADD_BOOL),
        ("addInt", CB_ADD_INT),
        ("addFloat", CB_ADD_FLOAT),
        ("addString", CB_ADD_STRING),
        ("addChoice", CB_ADD_CHOICE),
        ("addFilePath", CB_ADD_FILEPATH),
        ("addButton", CB_ADD_BUTTON),
        ("addIntSlider", CB_ADD_INT),
        ("addFloatSlider", CB_ADD_FLOAT),
        ("addColor", CB_ADD_COLOR),
        ("addKeybind", CB_ADD_KEYBIND),
        ("addMultiline", CB_ADD_MULTILINE),
        ("addInfoText", CB_ADD_INFOTEXT),
        ("addSeparator", CB_ADD_SEPARATOR),
        ("addToggle", CB_ADD_TOGGLE),
        ("addSegmented", CB_ADD_CHOICE),
        ("addPassword", CB_ADD_STRING),
        ("addStringList", CB_ADD_STRING_LIST),
        ("addKeyValueMap", CB_ADD_KV_MAP),
        ("addJsonEditor", CB_ADD_JSON_EDITOR),
        ("addImagePicker", CB_ADD_IMAGE),
        ("addProgressBar", CB_ADD_PROGRESS),
        ("addBadge", CB_ADD_BADGE),
        ("addCollapsibleStart", CB_ADD_COLLAPSIBLE_START),
        ("addCollapsibleEnd", CB_ADD_COLLAPSIBLE_END),
        ("addCustomHtml", CB_ADD_CUSTOM_HTML),
        ("setControlMeta", CB_SET_META),
        ("setVisibleWhen", CB_SET_VISIBLE_WHEN),
    ]


GET_BOOL = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int)
GET_INT = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int)
GET_FLOAT = ctypes.WINFUNCTYPE(ctypes.c_double, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_double)
GET_STRING = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_int)
GET_CHOICE = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int)
GET_COLOR = ctypes.WINFUNCTYPE(ctypes.c_uint32, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_uint32)
GET_KEYBIND = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_int)
GET_RAW_JSON = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, wintypes.LPWSTR, ctypes.c_int)


class EduModConfigValues(ctypes.Structure):
    _fields_ = [
        ("structSize", ctypes.c_uint32),
        ("apiVersion", ctypes.c_uint32),
        ("ctx", ctypes.c_void_p),
        ("getBool", GET_BOOL),
        ("getInt", GET_INT),
        ("getFloat", GET_FLOAT),
        ("getString", GET_STRING),
        ("getChoice", GET_CHOICE),
        ("getColor", GET_COLOR),
        ("getKeybind", GET_KEYBIND),
        ("getRawJson", GET_RAW_JSON),
    ]


def _copy_to_wchar_buf(text: str, out_buf: Any, cap: int) -> int:
    if not out_buf or cap <= 0:
        return -1
    if text is None:
        out_buf[0] = "\0"
        return 0
    s = str(text)
    max_chars = max(0, int(cap) - 1)
    if len(s) > max_chars:
        s = s[:max_chars]
    ctypes.memmove(out_buf, ctypes.create_unicode_buffer(s), (len(s) + 1) * ctypes.sizeof(ctypes.c_wchar))
    return len(s)


def _get_export(lib: ctypes.WinDLL, name: str, argtypes: list[Any], restype: Any = ctypes.c_int):
    try:
        fn = getattr(lib, name)
        fn.argtypes = argtypes
        fn.restype = restype
        return fn
    except AttributeError:
        return None


def _execute_in_process(req: dict[str, Any]) -> dict[str, Any]:
    os.environ["EDUDLL_OPTION_HOST"] = "1"
    os.environ["MCEE_MODMENU_HOST"] = "1"
    os.environ["MCEE_MODMENU_API_VERSION"] = "3"

    dll_path = Path(req.get("dllPath", ""))
    action = str(req.get("action", "inspect"))
    payload = req.get("payload") or {}

    if not dll_path.is_file():
        return {"ok": False, "error": f"DLL not found: {dll_path}"}

    # Add DLL directory to search path for companion libs
    if hasattr(os, "add_dll_directory"):
        try:
            os.add_dll_directory(str(dll_path.parent))
        except Exception:
            pass

    lib = ctypes.WinDLL(str(dll_path))

    # Inspect exported capabilities
    def has_sym(name: str) -> bool:
        try:
            getattr(lib, name)
            return True
        except AttributeError:
            return False

    caps = {
        "getInfo": has_sym("EduMod_GetInfo"),
        "getInfoEx": has_sym("EduMod_GetInfoEx"),
        "getMenuSchema": has_sym("EduMod_GetMenuSchema"),
        "registerConfig": has_sym("EduMod_RegisterConfig"),
        "saveConfig": has_sym("EduMod_SaveConfig"),
        "onAction": has_sym("EduMod_OnAction"),
        "resetConfig": has_sym("EduMod_ResetConfig"),
        "openConfigWindow": has_sym("EduMod_OpenConfigWindow"),
        "handleCommand": has_sym("EduMod_HandleCommand"),
        "validateConfig": has_sym("EduMod_ValidateConfig"),
        "getPresets": has_sym("EduMod_GetPresets"),
        "applyPreset": has_sym("EduMod_ApplyPreset"),
        "exportConfig": has_sym("EduMod_ExportConfig"),
        "importConfig": has_sym("EduMod_ImportConfig"),
    }

    has_any = any(caps.values())

    if action == "inspect":
        info: dict[str, Any] = {
            "id": dll_path.stem.lower(),
            "name": dll_path.stem,
            "version": "",
            "author": "",
            "description": "",
            "homepage": "",
            "iconPath": "",
            "apiVersion": 0,
            "flags": 0,
            "hasModMenu": has_any,
            "capabilities": caps,
        }
        fn_info = _get_export(lib, "EduMod_GetInfo", [ctypes.POINTER(EduModInfo)])
        if fn_info:
            st = EduModInfo()
            st.structSize = ctypes.sizeof(EduModInfo)
            st.apiVersion = 3
            if fn_info(ctypes.byref(st)):
                info.update({
                    "id": st.id or info["id"],
                    "name": st.name or info["name"],
                    "version": st.version or "",
                    "author": st.author or "",
                    "description": st.description or "",
                    "homepage": st.homepage or "",
                    "iconPath": st.iconPath or "",
                    "apiVersion": int(st.apiVersion or 1),
                    "flags": int(st.flags or 0),
                })

        fn_info_ex = _get_export(lib, "EduMod_GetInfoEx", [wintypes.LPWSTR, ctypes.c_int])
        if fn_info_ex:
            buf = ctypes.create_unicode_buffer(65536)
            if fn_info_ex(buf, len(buf)):
                try:
                    ex = json.loads(buf.value)
                    if isinstance(ex, dict):
                        info.update(ex)
                        info["apiVersion"] = max(int(info.get("apiVersion", 0) or 0), 3)
                except Exception:
                    pass

        controls: list[dict[str, Any]] = []
        schema_json: dict[str, Any] | None = None
        presets: list[dict[str, Any]] = []

        if payload.get("includeSchema", True):
            fn_schema = _get_export(lib, "EduMod_GetMenuSchema", [wintypes.LPWSTR, ctypes.c_int])
            if fn_schema:
                buf = ctypes.create_unicode_buffer(262144)
                if fn_schema(buf, len(buf)) and buf.value.strip():
                    try:
                        parsed = json.loads(buf.value)
                        if isinstance(parsed, dict):
                            schema_json = parsed
                    except Exception:
                        pass

            fn_reg = _get_export(lib, "EduMod_RegisterConfig", [ctypes.POINTER(EduModConfigHost), ctypes.c_void_p])
            if fn_reg and schema_json is None:
                def find_ctrl(key: str | None) -> dict[str, Any] | None:
                    if not key:
                        return controls[-1] if controls else None
                    for c in reversed(controls):
                        if c.get("key") == key:
                            return c
                    return controls[-1] if controls else None

                def read_opts(opts_ptr, count: int) -> list[str]:
                    out = []
                    if opts_ptr and count > 0:
                        for i in range(int(count)):
                            out.append(str(opts_ptr[i] or ""))
                    return out

                def parse_json_safe(text: str | None, fallback: Any):
                    if not text:
                        return fallback
                    try:
                        return json.loads(text)
                    except Exception:
                        return fallback

                cbs: list[Any] = []

                def add_cb(cb_type, fn):
                    wrapped = cb_type(fn)
                    cbs.append(wrapped)
                    return wrapped

                host = EduModConfigHost()
                host.structSize = ctypes.sizeof(EduModConfigHost)
                host.apiVersion = 3
                host.addCategory = add_cb(CB_ADD_CATEGORY, lambda _c, title: controls.append({"type": "category", "title": title or ""}))
                host.addBool = add_cb(CB_ADD_BOOL, lambda _c, k, l, d, v: controls.append({"type": "bool", "key": k or "", "label": l or "", "description": d or "", "value": bool(v)}))
                host.addInt = add_cb(CB_ADD_INT, lambda _c, k, l, d, v, mn, mx, st: controls.append({"type": "int", "key": k or "", "label": l or "", "description": d or "", "value": int(v), "min": int(mn), "max": int(mx), "step": int(st or 1)}))
                host.addFloat = add_cb(CB_ADD_FLOAT, lambda _c, k, l, d, v, mn, mx, st: controls.append({"type": "float", "key": k or "", "label": l or "", "description": d or "", "value": float(v), "min": float(mn), "max": float(mx), "step": float(st or 0.1)}))
                host.addString = add_cb(CB_ADD_STRING, lambda _c, k, l, d, v, ml: controls.append({"type": "string", "key": k or "", "label": l or "", "description": d or "", "value": v or "", "maxLen": int(ml or 512)}))
                host.addChoice = add_cb(CB_ADD_CHOICE, lambda _c, k, l, d, idx, opts, cnt: controls.append({"type": "choice", "key": k or "", "label": l or "", "description": d or "", "value": int(idx), "options": read_opts(opts, cnt)}))
                host.addFilePath = add_cb(CB_ADD_FILEPATH, lambda _c, k, l, d, v, flt, is_dir: controls.append({"type": "filepath", "key": k or "", "label": l or "", "description": d or "", "value": v or "", "filter": flt or "", "isFolder": bool(is_dir)}))
                host.addButton = add_cb(CB_ADD_BUTTON, lambda _c, ak, l, d, bt: controls.append({"type": "button", "actionKey": ak or "", "label": l or "", "description": d or "", "buttonText": bt or "実行"}))
                host.addIntSlider = add_cb(CB_ADD_INT, lambda _c, k, l, d, v, mn, mx, st: controls.append({"type": "intSlider", "key": k or "", "label": l or "", "description": d or "", "value": int(v), "min": int(mn), "max": int(mx), "step": int(st or 1)}))
                host.addFloatSlider = add_cb(CB_ADD_FLOAT, lambda _c, k, l, d, v, mn, mx, st: controls.append({"type": "floatSlider", "key": k or "", "label": l or "", "description": d or "", "value": float(v), "min": float(mn), "max": float(mx), "step": float(st or 0.1)}))
                host.addColor = add_cb(CB_ADD_COLOR, lambda _c, k, l, d, col, a: controls.append({"type": "color", "key": k or "", "label": l or "", "description": d or "", "value": int(col), "includeAlpha": bool(a)}))
                host.addKeybind = add_cb(CB_ADD_KEYBIND, lambda _c, k, l, d, vk: controls.append({"type": "keybind", "key": k or "", "label": l or "", "description": d or "", "value": int(vk)}))
                host.addMultiline = add_cb(CB_ADD_MULTILINE, lambda _c, k, l, d, v, ml, hl: controls.append({"type": "multiline", "key": k or "", "label": l or "", "description": d or "", "value": v or "", "maxLen": int(ml or 2048), "heightLines": int(hl or 4)}))
                host.addInfoText = add_cb(CB_ADD_INFOTEXT, lambda _c, t, txt, sty: controls.append({"type": "infoText", "title": t or "", "text": txt or "", "style": int(sty)}))
                host.addSeparator = add_cb(CB_ADD_SEPARATOR, lambda _c: controls.append({"type": "separator"}))
                host.addToggle = add_cb(CB_ADD_TOGGLE, lambda _c, k, l, d, v, on_t, off_t: controls.append({"type": "toggle", "key": k or "", "label": l or "", "description": d or "", "value": bool(v), "onText": on_t or "ON", "offText": off_t or "OFF"}))
                host.addSegmented = add_cb(CB_ADD_CHOICE, lambda _c, k, l, d, idx, opts, cnt: controls.append({"type": "segmented", "key": k or "", "label": l or "", "description": d or "", "value": int(idx), "options": read_opts(opts, cnt)}))
                host.addPassword = add_cb(CB_ADD_STRING, lambda _c, k, l, d, v, ml: controls.append({"type": "password", "key": k or "", "label": l or "", "description": d or "", "value": v or "", "maxLen": int(ml or 512)}))
                host.addStringList = add_cb(CB_ADD_STRING_LIST, lambda _c, k, l, d, j, ph: controls.append({"type": "stringList", "key": k or "", "label": l or "", "description": d or "", "value": parse_json_safe(j, []), "placeholder": ph or ""}))
                host.addKeyValueMap = add_cb(CB_ADD_KV_MAP, lambda _c, k, l, d, j: controls.append({"type": "keyValueMap", "key": k or "", "label": l or "", "description": d or "", "value": parse_json_safe(j, {})}))
                host.addJsonEditor = add_cb(CB_ADD_JSON_EDITOR, lambda _c, k, l, d, j, hl: controls.append({"type": "jsonEditor", "key": k or "", "label": l or "", "description": d or "", "value": j or "{}", "heightLines": int(hl or 6)}))
                host.addImagePicker = add_cb(CB_ADD_IMAGE, lambda _c, k, l, d, v: controls.append({"type": "imagePicker", "key": k or "", "label": l or "", "description": d or "", "value": v or ""}))
                host.addProgressBar = add_cb(CB_ADD_PROGRESS, lambda _c, l, st, pct: controls.append({"type": "progressBar", "label": l or "", "statusText": st or "", "percent": float(pct)}))
                host.addBadge = add_cb(CB_ADD_BADGE, lambda _c, l, bt, sty: controls.append({"type": "badge", "label": l or "", "badgeText": bt or "", "style": int(sty)}))
                host.addCollapsibleStart = add_cb(CB_ADD_COLLAPSIBLE_START, lambda _c, cid, t, opened: controls.append({"type": "collapsibleStart", "id": cid or "", "title": t or "", "defaultOpen": bool(opened)}))
                host.addCollapsibleEnd = add_cb(CB_ADD_COLLAPSIBLE_END, lambda _c: controls.append({"type": "collapsibleEnd"}))
                host.addCustomHtml = add_cb(CB_ADD_CUSTOM_HTML, lambda _c, k, html, hpx: controls.append({"type": "customHtml", "key": k or "", "html": html or "", "heightPx": int(hpx or 0)}))
                host.setControlMeta = add_cb(CB_SET_META, lambda _c, k, meta_j: (find_ctrl(k) or {}).setdefault("meta", {}).update(parse_json_safe(meta_j, {})))
                host.setVisibleWhen = add_cb(CB_SET_VISIBLE_WHEN, lambda _c, k, expr: (find_ctrl(k) or {}).__setitem__("visibleWhen", expr or ""))

                fn_reg(ctypes.byref(host), None)

            fn_presets = _get_export(lib, "EduMod_GetPresets", [wintypes.LPWSTR, ctypes.c_int])
            if fn_presets:
                buf = ctypes.create_unicode_buffer(65536)
                if fn_presets(buf, len(buf)) and buf.value.strip():
                    try:
                        p = json.loads(buf.value)
                        if isinstance(p, list):
                            presets = p
                    except Exception:
                        pass

        return {
            "ok": True,
            "info": info,
            "schema": schema_json,
            "controls": controls,
            "presets": presets,
        }

    if action == "save":
        fn_save = _get_export(lib, "EduMod_SaveConfig", [ctypes.POINTER(EduModConfigValues), wintypes.LPWSTR, ctypes.c_int])
        if not fn_save:
            return {"ok": False, "error": "This mod does not export EduMod_SaveConfig"}
        vals: dict[str, Any] = payload.get("values") or {}
        raw_json = json.dumps(vals, ensure_ascii=False)

        def g_bool(_c, k, d):
            v = vals.get(k)
            if v is None:
                return int(d)
            return 1 if bool(v) else 0

        def g_int(_c, k, d):
            try:
                return int(vals[k]) if k in vals and vals[k] is not None else int(d)
            except Exception:
                return int(d)

        def g_float(_c, k, d):
            try:
                return float(vals[k]) if k in vals and vals[k] is not None else float(d)
            except Exception:
                return float(d)

        def g_str(_c, k, out_buf, cap):
            if k not in vals:
                return -1
            v = vals[k]
            if isinstance(v, (dict, list)):
                s = json.dumps(v, ensure_ascii=False)
            else:
                s = str(v if v is not None else "")
            return _copy_to_wchar_buf(s, out_buf, cap)

        def g_color(_c, k, d):
            try:
                v = vals.get(k)
                if v is None:
                    return int(d) & 0xFFFFFFFF
                if isinstance(v, str) and v.startswith("#"):
                    hx = v.lstrip("#")
                    return int(hx, 16) & 0xFFFFFFFF
                return int(v) & 0xFFFFFFFF
            except Exception:
                return int(d) & 0xFFFFFFFF

        def g_raw(_c, out_buf, cap):
            return _copy_to_wchar_buf(raw_json, out_buf, cap)

        cb_b = GET_BOOL(g_bool)
        cb_i = GET_INT(g_int)
        cb_f = GET_FLOAT(g_float)
        cb_s = GET_STRING(g_str)
        cb_ch = GET_CHOICE(g_int)
        cb_col = GET_COLOR(g_color)
        cb_kb = GET_KEYBIND(g_int)
        cb_raw = GET_RAW_JSON(g_raw)

        cv = EduModConfigValues()
        cv.structSize = ctypes.sizeof(EduModConfigValues)
        cv.apiVersion = 3
        cv.ctx = None
        cv.getBool = cb_b
        cv.getInt = cb_i
        cv.getFloat = cb_f
        cv.getString = cb_s
        cv.getChoice = cb_ch
        cv.getColor = cb_col
        cv.getKeybind = cb_kb
        cv.getRawJson = cb_raw

        err_buf = ctypes.create_unicode_buffer(2048)
        rc = fn_save(ctypes.byref(cv), err_buf, len(err_buf))
        if rc:
            return {"ok": True, "message": err_buf.value or "保存しました"}
        return {"ok": False, "error": err_buf.value or "保存に失敗しました"}

    if action == "action":
        fn_act = _get_export(lib, "EduMod_OnAction", [wintypes.LPCWSTR, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int])
        if not fn_act:
            return {"ok": False, "error": "This mod does not export EduMod_OnAction"}
        msg_buf = ctypes.create_unicode_buffer(4096)
        rc = fn_act(str(payload.get("actionKey", "")), None, msg_buf, len(msg_buf))
        return {"ok": bool(rc), "message": msg_buf.value, "error": "" if rc else (msg_buf.value or "アクションに失敗しました")}

    if action == "reset":
        fn_rst = _get_export(lib, "EduMod_ResetConfig", [wintypes.LPWSTR, ctypes.c_int])
        if not fn_rst:
            return {"ok": False, "error": "This mod does not export EduMod_ResetConfig"}
        err_buf = ctypes.create_unicode_buffer(2048)
        rc = fn_rst(err_buf, len(err_buf))
        return {"ok": bool(rc), "message": err_buf.value or "初期値に戻しました", "error": "" if rc else (err_buf.value or "リセットに失敗しました")}

    if action == "open_window":
        fn_open = _get_export(lib, "EduMod_OpenConfigWindow", [wintypes.HWND, wintypes.LPCWSTR])
        if not fn_open:
            return {"ok": False, "error": "This mod does not export EduMod_OpenConfigWindow"}
        rc = fn_open(None, str(dll_path.parent))
        return {"ok": bool(rc)}

    if action == "command":
        fn_cmd = _get_export(lib, "EduMod_HandleCommand", [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_int])
        if not fn_cmd:
            return {"ok": False, "error": "This mod does not export EduMod_HandleCommand"}
        res_buf = ctypes.create_unicode_buffer(131072)
        cmd_name = str(payload.get("command", ""))
        cmd_payload = json.dumps(payload.get("data", {}), ensure_ascii=False)
        rc = fn_cmd(cmd_name, cmd_payload, res_buf, len(res_buf))
        raw = res_buf.value
        parsed: Any = raw
        if raw:
            try:
                parsed = json.loads(raw)
            except Exception:
                pass
        return {"ok": bool(rc), "response": parsed}

    if action == "validate":
        fn_val = _get_export(lib, "EduMod_ValidateConfig", [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_int])
        if not fn_val:
            return {"ok": True, "errors": {}}
        err_buf = ctypes.create_unicode_buffer(65536)
        raw_vals = json.dumps(payload.get("values") or {}, ensure_ascii=False)
        rc = fn_val(raw_vals, err_buf, len(err_buf))
        errors = {}
        if err_buf.value.strip():
            try:
                errors = json.loads(err_buf.value)
            except Exception:
                pass
        return {"ok": bool(rc), "errors": errors}

    if action == "apply_preset":
        fn_ap = _get_export(lib, "EduMod_ApplyPreset", [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_int])
        if not fn_ap:
            return {"ok": False, "error": "This mod does not export EduMod_ApplyPreset"}
        err_buf = ctypes.create_unicode_buffer(2048)
        rc = fn_ap(str(payload.get("presetId", "")), err_buf, len(err_buf))
        return {"ok": bool(rc), "message": err_buf.value, "error": "" if rc else (err_buf.value or "プリセット適用に失敗しました")}

    if action == "export":
        fn_exp = _get_export(lib, "EduMod_ExportConfig", [wintypes.LPWSTR, ctypes.c_int])
        if not fn_exp:
            return {"ok": False, "error": "This mod does not export EduMod_ExportConfig"}
        buf = ctypes.create_unicode_buffer(131072)
        rc = fn_exp(buf, len(buf))
        return {"ok": bool(rc), "json": buf.value}

    if action == "import":
        fn_imp = _get_export(lib, "EduMod_ImportConfig", [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_int])
        if not fn_imp:
            return {"ok": False, "error": "This mod does not export EduMod_ImportConfig"}
        err_buf = ctypes.create_unicode_buffer(2048)
        rc = fn_imp(str(payload.get("json", "")), err_buf, len(err_buf))
        return {"ok": bool(rc), "message": err_buf.value, "error": "" if rc else (err_buf.value or "インポートに失敗しました")}

    return {"ok": False, "error": f"Unknown action: {action}"}


def main() -> int:
    # Ensure UTF-8 stdio on Japanese/non-UTF-8 Windows locales (CP932)
    try:
        if hasattr(sys.stdin, "reconfigure"):
            sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    try:
        raw = sys.stdin.read() if sys.stdin else ""
        req = json.loads(raw) if raw.strip() else {}
        result = _execute_in_process(req)
    except Exception as exc:
        result = {"ok": False, "error": str(exc)}
    # Use ensure_ascii=True so stdout JSON is pure ASCII and immune to CP932/console codepage corruption
    sys.stdout.write(json.dumps(result, ensure_ascii=True))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
