# -*- coding: utf-8 -*-
"""UWP Minecraft Education Mod (DLL) loader, catalog, and shortcut manager.

Ported from EducationDLL (https://github.com/naoano0415/EducationDLL) and extended
with ModMenu API v3 support and Start Menu / Taskbar shortcut creation.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

DEFAULT_UWP_AUMID = (
    "Microsoft.MinecraftEducationEdition_8wekyb3d8bbwe!Microsoft.MinecraftEducationEdition"
)
UWP_PACKAGE_PREFIX = "Microsoft.MinecraftEducationEdition"
OPTIONAL_INIT_EXPORT = "InitializeHooks"
MOD_SHORTCUT_NAME = "Minecraft Education (Mod).lnk"
MOD_SHORTCUT_AUMID = "MCEEUtil.ModLauncher"
MANIFEST_FILENAME = "mods_manifest.json"
MOD_STATE_FILENAME = "mod_state.json"


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_mods_dir(app_dir: Path | None = None) -> Path:
    base = Path(app_dir) if app_dir else get_app_dir()
    mods = base / "mods"
    mods.mkdir(parents=True, exist_ok=True)
    return mods


def get_local_manifest_path(app_dir: Path | None = None) -> Path:
    base = Path(app_dir) if app_dir else get_app_dir()
    candidate = base / MANIFEST_FILENAME
    if candidate.is_file():
        return candidate
    if getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
        bundled = Path(sys._MEIPASS) / MANIFEST_FILENAME
        if bundled.is_file():
            return bundled
    return candidate


def _get_mod_state_path(app_dir: Path | None = None) -> Path:
    return get_mods_dir(app_dir) / MOD_STATE_FILENAME


def load_mod_state(app_dir: Path | None = None) -> dict[str, Any]:
    path = _get_mod_state_path(app_dir)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_mod_state(state: dict[str, Any], app_dir: Path | None = None) -> None:
    path = _get_mod_state_path(app_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# Version / Filename / Hash helpers
# ---------------------------------------------------------------------------

def is_safe_dll_filename(name: str) -> bool:
    if not name or not isinstance(name, str):
        return False
    if "/" in name or "\\" in name or ".." in name or ":" in name:
        return False
    if len(name) > 200:
        return False
    return name.lower().endswith(".dll")


def extract_filename_from_url(url: str) -> str:
    try:
        parsed = urllib.parse.urlparse(url)
        name = Path(urllib.parse.unquote(parsed.path)).name
        return name if name else ""
    except Exception:
        return ""


def parse_version_nums(ver: str) -> list[int]:
    if not ver:
        return []
    cleaned = ver.strip().lstrip("vV")
    nums = [int(m) for m in re.findall(r"\d+", cleaned)]
    return nums


def compare_versions(a: str, b: str) -> int:
    va = parse_version_nums(a)
    vb = parse_version_nums(b)
    if not va and not vb:
        return 0
    length = max(len(va), len(vb))
    for i in range(length):
        na = va[i] if i < len(va) else 0
        nb = vb[i] if i < len(vb) else 0
        if na < nb:
            return -1
        if na > nb:
            return 1
    return 0


def format_byte_size(num_bytes: int) -> str:
    if num_bytes <= 0:
        return "—"
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def compute_sha256_hex(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def verify_pe_header(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            magic = f.read(2)
        return magic == b"MZ"
    except OSError:
        return False


def is_dll_file_name(filename: str) -> tuple[bool, bool, str]:
    """Return (is_mod, enabled, base_dll_name)."""
    lower = filename.lower()
    if lower.endswith(".dll"):
        return True, True, filename
    if lower.endswith(".dll.disabled"):
        return True, False, filename[: -len(".disabled")]
    return False, False, ""


# ---------------------------------------------------------------------------
# Mod list / install / toggle / delete
# ---------------------------------------------------------------------------

def list_installed_mods(app_dir: Path | None = None) -> list[dict[str, Any]]:
    mods_dir = get_mods_dir(app_dir)
    state = load_mod_state(app_dir)
    installed_meta = state.get("installed", {}) if isinstance(state.get("installed"), dict) else {}

    items: list[dict[str, Any]] = []
    for entry in sorted(mods_dir.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file():
            continue
        is_mod, enabled, dll_name = is_dll_file_name(entry.name)
        if not is_mod:
            continue
        try:
            st = entry.stat()
            size = st.st_size
            mtime = int(st.st_mtime)
        except OSError:
            size = 0
            mtime = 0
        ini_path = mods_dir / (Path(dll_name).stem + ".ini")
        meta = installed_meta.get(dll_name.lower(), {}) if isinstance(installed_meta, dict) else {}
        items.append({
            "fileName": dll_name,
            "actualFileName": entry.name,
            "path": str(entry),
            "enabled": enabled,
            "sizeBytes": size,
            "sizeText": format_byte_size(size),
            "modified": mtime,
            "iniPath": str(ini_path) if ini_path.is_file() else "",
            "hasIni": ini_path.is_file(),
            "installedVersion": str(meta.get("version", "")),
            "sourceRepo": str(meta.get("repo", "")),
            "catalogId": str(meta.get("id", "")),
            "hasModMenu": bool(meta.get("hasModMenu", False)),
            "apiVersion": int(meta.get("apiVersion", 0) or 0),
            "displayName": str(meta.get("name", "")) or Path(dll_name).stem,
            "author": str(meta.get("author", "")),
            "description": str(meta.get("description", "")),
            "homepage": str(meta.get("homepage", "")),
            "flags": int(meta.get("flags", 0) or 0),
        })
    return items


def set_mod_enabled(dll_name: str, enabled: bool, app_dir: Path | None = None) -> dict[str, Any]:
    if not is_safe_dll_filename(dll_name):
        raise ValueError(f"不正なファイル名です: {dll_name}")
    mods_dir = get_mods_dir(app_dir)
    enabled_path = mods_dir / dll_name
    disabled_path = mods_dir / (dll_name + ".disabled")

    if enabled:
        if enabled_path.is_file():
            return {"fileName": dll_name, "enabled": True, "path": str(enabled_path)}
        if not disabled_path.is_file():
            raise FileNotFoundError(f"Mod が見つかりません: {dll_name}")
        disabled_path.rename(enabled_path)
        return {"fileName": dll_name, "enabled": True, "path": str(enabled_path)}
    else:
        if disabled_path.is_file():
            return {"fileName": dll_name, "enabled": False, "path": str(disabled_path)}
        if not enabled_path.is_file():
            raise FileNotFoundError(f"Mod が見つかりません: {dll_name}")
        enabled_path.rename(disabled_path)
        return {"fileName": dll_name, "enabled": False, "path": str(disabled_path)}


def delete_mod(dll_name: str, app_dir: Path | None = None) -> bool:
    if not is_safe_dll_filename(dll_name):
        raise ValueError(f"不正なファイル名です: {dll_name}")
    mods_dir = get_mods_dir(app_dir)
    removed = False
    for p in (mods_dir / dll_name, mods_dir / (dll_name + ".disabled")):
        if p.is_file():
            p.unlink()
            removed = True
    if not removed:
        raise FileNotFoundError(f"Mod が見つかりません: {dll_name}")
    state = load_mod_state(app_dir)
    installed = state.get("installed", {})
    if isinstance(installed, dict) and dll_name.lower() in installed:
        installed.pop(dll_name.lower(), None)
        save_mod_state(state, app_dir)
    return True


def add_local_mod_dll(src_path: Path, app_dir: Path | None = None) -> dict[str, Any]:
    src = Path(src_path)
    if not src.is_file():
        raise FileNotFoundError(f"ファイルが見つかりません: {src}")
    if not is_safe_dll_filename(src.name):
        raise ValueError(f".dll ファイルを選択してください: {src.name}")
    if not verify_pe_header(src):
        raise ValueError(f"有効な Windows DLL (PE/MZ) ではありません: {src.name}")
    mods_dir = get_mods_dir(app_dir)
    dst = mods_dir / src.name
    shutil.copy2(src, dst)
    # Remove disabled twin if present to avoid confusion
    disabled = mods_dir / (src.name + ".disabled")
    if disabled.is_file():
        try:
            disabled.unlink()
        except OSError:
            pass
    return {"fileName": src.name, "path": str(dst), "sizeBytes": dst.stat().st_size}


def update_mod_cached_info(dll_name: str, info: dict[str, Any], app_dir: Path | None = None) -> None:
    state = load_mod_state(app_dir)
    installed = state.setdefault("installed", {})
    if not isinstance(installed, dict):
        installed = {}
        state["installed"] = installed
    key = dll_name.lower()
    entry = dict(installed.get(key, {}))
    for k in ("id", "name", "version", "author", "description", "homepage", "repo", "apiVersion", "flags"):
        if k in info and info[k] not in (None, ""):
            entry[k] = info[k]
    if "hasModMenu" in info:
        entry["hasModMenu"] = bool(info["hasModMenu"])
    installed[key] = entry
    save_mod_state(state, app_dir)


# ---------------------------------------------------------------------------
# Manifest / Catalog & Downloader
# ---------------------------------------------------------------------------

def _http_get_bytes(url: str, timeout: int = 20, headers: dict[str, str] | None = None) -> tuple[bytes, dict[str, str]]:
    req_headers = {"User-Agent": "MCEE-Util/2.0 (ModLoader)"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
        resp_headers = {k.lower(): v for k, v in resp.headers.items()}
    return data, resp_headers


def _parse_manifest_json(raw: dict[str, Any], source: str, is_remote: bool) -> dict[str, Any]:
    mods_out: list[dict[str, Any]] = []
    for item in raw.get("mods", []) if isinstance(raw.get("mods"), list) else []:
        if not isinstance(item, dict):
            continue
        file_name = str(item.get("fileName", "")).strip()
        if not file_name:
            file_name = extract_filename_from_url(str(item.get("downloadUrl", "")))
        mods_out.append({
            "id": str(item.get("id", "")).strip(),
            "name": str(item.get("name", file_name)).strip(),
            "version": str(item.get("version", "")).strip(),
            "author": str(item.get("author", "")).strip(),
            "description": str(item.get("description", "")).strip(),
            "category": str(item.get("category", "")).strip(),
            "repo": str(item.get("repo", "")).strip(),
            "fileName": file_name,
            "downloadUrl": str(item.get("downloadUrl", "")).strip(),
            "homepage": str(item.get("homepage", "")).strip(),
            "sha256": str(item.get("sha256", "")).strip().lower(),
            "sizeBytes": int(item.get("sizeBytes", 0) or 0),
            "tags": [str(t) for t in item.get("tags", [])] if isinstance(item.get("tags"), list) else [],
            "versionResolved": False,
        })
    return {
        "schemaVersion": int(raw.get("schemaVersion", 1) or 1),
        "name": str(raw.get("name", "Mod Catalog")),
        "updatedAt": str(raw.get("updatedAt", "")),
        "source": source,
        "isRemote": is_remote,
        "mods": mods_out,
    }


def load_manifest(remote_url: str = "", app_dir: Path | None = None, resolve_releases: bool = True) -> dict[str, Any]:
    url = (remote_url or "").strip()
    if url:
        data, _ = _http_get_bytes(url, timeout=15)
        raw = json.loads(data.decode("utf-8-sig"))
        manifest = _parse_manifest_json(raw, source=url, is_remote=True)
    else:
        path = get_local_manifest_path(app_dir)
        if not path.is_file():
            return {
                "schemaVersion": 2,
                "name": "MCEE Util Mod Catalog",
                "updatedAt": "",
                "source": str(path),
                "isRemote": False,
                "mods": [],
            }
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        manifest = _parse_manifest_json(raw, source=str(path), is_remote=False)

    if resolve_releases:
        resolve_manifest_latest_releases(manifest)
    return manifest


def resolve_manifest_latest_releases(manifest: dict[str, Any]) -> None:
    """Best-effort lookup of latest GitHub Release info for catalog mods with `repo`."""
    for mod in manifest.get("mods", []):
        repo = str(mod.get("repo", "")).strip()
        if not repo or "/" not in repo:
            continue
        api_url = f"https://api.github.com/repos/{repo}/releases/latest"
        try:
            data, _ = _http_get_bytes(api_url, timeout=8, headers={"Accept": "application/vnd.github+json"})
            rel = json.loads(data.decode("utf-8"))
            tag = str(rel.get("tag_name", "")).strip()
            if tag:
                mod["version"] = tag.lstrip("vV")
                mod["versionResolved"] = True
            target_file = str(mod.get("fileName", "")).lower()
            assets = rel.get("assets", [])
            if isinstance(assets, list):
                matched = None
                for a in assets:
                    name = str(a.get("name", ""))
                    if name.lower() == target_file:
                        matched = a
                        break
                if matched is None:
                    for a in assets:
                        if str(a.get("name", "")).lower().endswith(".dll"):
                            matched = a
                            break
                if matched:
                    mod["downloadUrl"] = str(matched.get("browser_download_url", mod["downloadUrl"]))
                    mod["sizeBytes"] = int(matched.get("size", mod["sizeBytes"]) or 0)
                    if not mod["fileName"]:
                        mod["fileName"] = str(matched.get("name", ""))
        except Exception:
            # Rate limit or offline: keep manifest fallback URL
            continue


def download_mod_dll(
    url: str,
    file_name: str = "",
    expected_sha256: str = "",
    meta: dict[str, Any] | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
    app_dir: Path | None = None,
) -> dict[str, Any]:
    url = (url or "").strip()
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("HTTP または HTTPS の URL を指定してください。")

    target_name = (file_name or "").strip() or extract_filename_from_url(url)
    if not is_safe_dll_filename(target_name):
        raise ValueError(f"無効な DLL ファイル名です: {target_name}")

    mods_dir = get_mods_dir(app_dir)
    dest = mods_dir / target_name
    tmp_fd, tmp_name = tempfile.mkstemp(prefix=".mcee_mod_", suffix=".tmp", dir=str(mods_dir))
    os.close(tmp_fd)
    tmp_path = Path(tmp_name)

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MCEE-Util/2.0 (ModLoader)"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            total = int(resp.headers.get("Content-Length", "0") or 0)
            downloaded = 0
            with open(tmp_path, "wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback:
                        progress_callback(downloaded, total)

        if not verify_pe_header(tmp_path):
            raise ValueError("ダウンロードされたファイルは有効な Windows DLL (PE/MZ) ではありません。")

        expected = (expected_sha256 or "").strip().lower()
        actual_sha = compute_sha256_hex(tmp_path)
        if expected and actual_sha != expected:
            raise ValueError(f"SHA-256 チェックサムが一致しません。\n期待値: {expected}\n実際値: {actual_sha}")

        # Replace atomically; also remove .disabled twin if updating
        os.replace(tmp_path, dest)
        disabled = mods_dir / (target_name + ".disabled")
        if disabled.is_file():
            try:
                disabled.unlink()
            except OSError:
                pass

        if meta:
            update_mod_cached_info(target_name, meta, app_dir)

        return {
            "fileName": target_name,
            "path": str(dest),
            "sizeBytes": dest.stat().st_size,
            "sha256": actual_sha,
        }
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# UWP AppContainer ACL, Process Management, Launch & DLL Injection
# ---------------------------------------------------------------------------

def grant_appcontainer_access(path: Path, is_dir: bool = True, write: bool = True) -> bool:
    """Grant ALL APPLICATION PACKAGES (S-1-15-2-1) access on a file/folder."""
    if os.name != "nt" or not path.exists():
        return False
    perm = "(OI)(CI)(RX,W,DC)" if (is_dir and write) else "(OI)(CI)(RX)" if is_dir else "(RX,W)" if write else "(RX)"
    cmd = ["icacls", str(path), "/grant", f"*S-1-15-2-1:{perm}", "/Q"]
    if is_dir:
        cmd.append("/T")
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return res.returncode == 0
    except Exception:
        return False


def find_running_uwp_minecraft_pids() -> list[int]:
    """Return PIDs of running UWP Minecraft Education (Minecraft.Windows.exe)."""
    if os.name != "nt":
        return []
    script = (
        "$p = Get-CimInstance Win32_Process -Filter \"Name='Minecraft.Windows.exe'\" | "
        "Where-Object { $_.ExecutablePath -like '*Microsoft.MinecraftEducationEdition*' } | "
        "Select-Object -ExpandProperty ProcessId; "
        "if ($p) { $p -join ',' }"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = (res.stdout or "").strip()
        if not out:
            return []
        return [int(x) for x in out.split(",") if x.strip().isdigit()]
    except Exception:
        return []


def terminate_pids_and_wait(pids: list[int], timeout_sec: float = 5.0) -> None:
    if os.name != "nt" or not pids:
        return
    kernel32 = ctypes.windll.kernel32
    PROCESS_TERMINATE = 0x0001
    SYNCHRONIZE = 0x00100000
    handles = []
    for pid in pids:
        h = kernel32.OpenProcess(PROCESS_TERMINATE | SYNCHRONIZE, False, int(pid))
        if h:
            kernel32.TerminateProcess(h, 0)
            handles.append(h)
    deadline = time.time() + timeout_sec
    for h in handles:
        remaining = max(0, int((deadline - time.time()) * 1000))
        kernel32.WaitForSingleObject(h, remaining)
        kernel32.CloseHandle(h)
    if handles:
        time.sleep(0.4)


def _activate_uwp_app_com(aumid: str) -> int:
    """Launch UWP app via IApplicationActivationManager::ActivateApplication and return PID."""
    ole32 = ctypes.oledll.ole32
    COINIT_APARTMENTTHREADED = 0x2
    CLSCTX_LOCAL_SERVER = 0x4
    RPC_E_CHANGED_MODE = -2147417850  # 0x80010106

    class GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    def make_guid(s: str) -> GUID:
        g = GUID()
        ole32.CLSIDFromString(ctypes.c_wchar_p(s), ctypes.byref(g))
        return g

    clsid = make_guid("{45BA127D-10A8-46EA-8AB7-56EA9078943C}")
    iid = make_guid("{2E941141-7F97-4756-BA1D-9DECDE894A3D}")

    hr = ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED)
    need_uninit = hr >= 0
    if hr < 0 and hr != RPC_E_CHANGED_MODE:
        raise OSError(f"CoInitializeEx failed: 0x{hr & 0xFFFFFFFF:08X}")

    p_act = ctypes.c_void_p()
    try:
        hr = ole32.CoCreateInstance(
            ctypes.byref(clsid),
            None,
            CLSCTX_LOCAL_SERVER,
            ctypes.byref(iid),
            ctypes.byref(p_act),
        )
        if hr < 0 or not p_act.value:
            raise OSError(f"CoCreateInstance(ApplicationActivationManager) failed: 0x{hr & 0xFFFFFFFF:08X}")

        # vtable: 0=QI, 1=AddRef, 2=Release, 3=ActivateApplication
        vtable = ctypes.cast(
            ctypes.cast(p_act, ctypes.POINTER(ctypes.c_void_p)).contents,
            ctypes.POINTER(ctypes.c_void_p),
        )
        release_fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
        activate_fn = ctypes.WINFUNCTYPE(
            ctypes.c_long,
            ctypes.c_void_p,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
        )(vtable[3])

        pid = wintypes.DWORD(0)
        try:
            hr = activate_fn(p_act, aumid, None, 0, ctypes.byref(pid))
            if hr < 0 or pid.value == 0:
                raise OSError(f"ActivateApplication failed: 0x{hr & 0xFFFFFFFF:08X}")
            return int(pid.value)
        finally:
            release_fn(p_act)
    finally:
        if need_uninit:
            ole32.CoUninitialize()


def _find_remote_module_base(pid: int, module_filename: str, retries: int = 30) -> int:
    class MODULEENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("th32ModuleID", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("GlblcntUsage", wintypes.DWORD),
            ("ProccntUsage", wintypes.DWORD),
            ("modBaseAddr", ctypes.c_void_p),
            ("modBaseSize", wintypes.DWORD),
            ("hModule", wintypes.HMODULE),
            ("szModule", ctypes.c_wchar * 256),
            ("szExePath", ctypes.c_wchar * 260),
        ]

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    TH32CS_SNAPMODULE = 0x00000008
    TH32CS_SNAPMODULE32 = 0x00000010
    INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value
    target = module_filename.lower()

    for _ in range(retries):
        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
        if snap and snap != INVALID_HANDLE_VALUE:
            try:
                me = MODULEENTRY32W()
                me.dwSize = ctypes.sizeof(me)
                if kernel32.Module32FirstW(snap, ctypes.byref(me)):
                    while True:
                        if me.szModule.lower() == target:
                            return int(me.modBaseAddr or 0)
                        if not kernel32.Module32NextW(snap, ctypes.byref(me)):
                            break
            finally:
                kernel32.CloseHandle(snap)
        time.sleep(0.05)
    return 0


def _get_optional_export_rva(dll_path: Path, export_name: str) -> int:
    kernel32 = ctypes.windll.kernel32
    kernel32.LoadLibraryExW.restype = wintypes.HMODULE
    kernel32.GetProcAddress.restype = ctypes.c_void_p
    DONT_RESOLVE_DLL_REFERENCES = 0x00000001
    hmod = kernel32.LoadLibraryExW(str(dll_path), None, DONT_RESOLVE_DLL_REFERENCES)
    if not hmod:
        return 0
    try:
        proc = kernel32.GetProcAddress(hmod, export_name.encode("ascii"))
        if not proc:
            return 0
        return int(proc) - int(hmod)
    finally:
        kernel32.FreeLibrary(hmod)


def _inject_single_dll(h_process: int, pid: int, dll_path: Path) -> None:
    kernel32 = ctypes.windll.kernel32
    kernel32.VirtualAllocEx.restype = ctypes.c_void_p
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    kernel32.GetProcAddress.restype = ctypes.c_void_p
    kernel32.CreateRemoteThread.restype = wintypes.HANDLE

    MEM_COMMIT = 0x1000
    MEM_RESERVE = 0x2000
    MEM_RELEASE = 0x8000
    PAGE_READWRITE = 0x04
    WAIT_OBJECT_0 = 0x00000000

    dll_str = str(dll_path.resolve())
    buf = ctypes.create_unicode_buffer(dll_str)
    size = ctypes.sizeof(buf)

    remote_mem = kernel32.VirtualAllocEx(h_process, None, size, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
    if not remote_mem:
        raise OSError(f"VirtualAllocEx failed (error={kernel32.GetLastError()})")

    try:
        written = ctypes.c_size_t(0)
        if not kernel32.WriteProcessMemory(h_process, remote_mem, buf, size, ctypes.byref(written)):
            raise OSError(f"WriteProcessMemory failed (error={kernel32.GetLastError()})")

        h_k32 = kernel32.GetModuleHandleW("kernel32.dll")
        p_loadlib = kernel32.GetProcAddress(h_k32, b"LoadLibraryW")
        if not p_loadlib:
            raise OSError("kernel32!LoadLibraryW not found")

        h_thread = kernel32.CreateRemoteThread(h_process, None, 0, p_loadlib, remote_mem, 0, None)
        if not h_thread:
            raise OSError(f"CreateRemoteThread(LoadLibraryW) failed (error={kernel32.GetLastError()})")
        try:
            res = kernel32.WaitForSingleObject(h_thread, 15000)
            if res != WAIT_OBJECT_0:
                raise TimeoutError("LoadLibraryW timed out")
        finally:
            kernel32.CloseHandle(h_thread)
    finally:
        kernel32.VirtualFreeEx(h_process, remote_mem, 0, MEM_RELEASE)

    remote_base = _find_remote_module_base(pid, dll_path.name)
    if not remote_base:
        raise RuntimeError("DLL が UWP プロセス内にロードされませんでした (ACL またはアーキテクチャを確認してください)")

    # Call optional InitializeHooks export (e.g. 4DSkin.dll)
    init_rva = _get_optional_export_rva(dll_path, OPTIONAL_INIT_EXPORT)
    if init_rva:
        remote_init = ctypes.c_void_p(remote_base + init_rva)
        h_init = kernel32.CreateRemoteThread(h_process, None, 0, remote_init, None, 0, None)
        if h_init:
            try:
                kernel32.WaitForSingleObject(h_init, 15000)
            finally:
                kernel32.CloseHandle(h_init)


def launch_uwp_with_mods(
    aumid: str = "",
    restart_running: bool = True,
    app_dir: Path | None = None,
) -> dict[str, Any]:
    """Launch UWP Minecraft Education and inject all enabled DLLs in mods/."""
    if os.name != "nt":
        raise RuntimeError("Mod 入り起動は Windows 環境専用です。")

    base = Path(app_dir) if app_dir else get_app_dir()
    mods_dir = get_mods_dir(base)
    target_aumid = (aumid or "").strip() or DEFAULT_UWP_AUMID

    dlls = sorted(
        [p for p in mods_dir.iterdir() if p.is_file() and p.name.lower().endswith(".dll")],
        key=lambda p: p.name.lower(),
    )

    running = find_running_uwp_minecraft_pids()
    if running:
        if not restart_running:
            return {"launched": False, "alreadyRunning": True, "pids": running, "loaded": [], "errors": []}
        terminate_pids_and_wait(running)

    # Grant AppContainer permissions on mods/ and optional companion folders
    grant_appcontainer_access(mods_dir, is_dir=True, write=True)
    for opt_dir_name in ("persona", "shaders"):
        opt_dir = base / opt_dir_name
        if opt_dir.is_dir():
            grant_appcontainer_access(opt_dir, is_dir=True, write=False)
    ini_file = base / "config.ini"
    if ini_file.is_file():
        grant_appcontainer_access(ini_file, is_dir=False, write=False)

    pid = _activate_uwp_app_com(target_aumid)
    if not dlls:
        return {"launched": True, "pid": pid, "loaded": [], "errors": []}

    kernel32 = ctypes.windll.kernel32
    PROCESS_ACCESS = 0x0002 | 0x0400 | 0x0008 | 0x0020 | 0x0010  # CREATE_THREAD|QUERY_INFO|VM_OP|VM_WRITE|VM_READ
    h_proc = None
    for _ in range(20):
        h_proc = kernel32.OpenProcess(PROCESS_ACCESS, False, pid)
        if h_proc:
            break
        time.sleep(0.025)
    if not h_proc:
        raise OSError(f"UWP プロセスのオープンに失敗しました (PID={pid}, error={kernel32.GetLastError()})")

    loaded: list[str] = []
    errors: list[dict[str, str]] = []
    try:
        for dll in dlls:
            try:
                _inject_single_dll(h_proc, pid, dll)
                loaded.append(dll.name)
            except Exception as exc:
                errors.append({"fileName": dll.name, "error": str(exc)})
    finally:
        kernel32.CloseHandle(h_proc)

    return {"launched": True, "pid": pid, "loaded": loaded, "errors": errors}


# ---------------------------------------------------------------------------
# Start Menu & Taskbar Shortcut Helpers
# ---------------------------------------------------------------------------

def _get_launcher_target_and_args() -> tuple[str, str, str]:
    """Return (target_exe, arguments, working_dir) for --launch-mods shortcut."""
    app_dir = get_app_dir()
    if getattr(sys, "frozen", False):
        return str(Path(sys.executable).resolve()), "--launch-mods", str(app_dir)
    main_py = (app_dir / "main.py").resolve()
    py_exe = Path(sys.executable).resolve()
    pyw = py_exe.with_name("pythonw.exe")
    target = pyw if pyw.is_file() else py_exe
    return str(target), f'"{main_py}" --launch-mods', str(app_dir)


def _find_mod_shortcut_icon() -> str:
    app_dir = get_app_dir()
    ico = app_dir / "app.ico"
    if ico.is_file():
        return f"{ico},0"
    if getattr(sys, "frozen", False):
        return f"{Path(sys.executable).resolve()},0"
    return ""


def get_mod_start_menu_shortcut_path() -> Path:
    app_data = os.environ.get("APPDATA")
    if not app_data:
        raise RuntimeError("環境変数 APPDATA が見つかりません。")
    return Path(app_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / MOD_SHORTCUT_NAME


def get_mod_desktop_shortcut_path() -> Path:
    home = Path.home()
    return home / "Desktop" / MOD_SHORTCUT_NAME


def get_mod_app_shortcut_path() -> Path:
    return get_app_dir() / MOD_SHORTCUT_NAME


def get_mod_shortcut_status() -> dict[str, Any]:
    start_menu = False
    desktop = False
    start_path = ""
    desktop_path = ""
    try:
        sp = get_mod_start_menu_shortcut_path()
        start_path = str(sp)
        start_menu = sp.is_file()
    except Exception:
        pass
    try:
        dp = get_mod_desktop_shortcut_path()
        desktop_path = str(dp)
        desktop = dp.is_file()
    except Exception:
        pass
    return {
        "startMenuRegistered": start_menu,
        "startMenuPath": start_path,
        "desktopExists": desktop,
        "desktopPath": desktop_path,
        "appShortcutPath": str(get_mod_app_shortcut_path()),
        "appShortcutExists": get_mod_app_shortcut_path().is_file(),
    }


def _create_windows_shortcut(lnk_path: Path, description: str = "Minecraft Education (Mod入り起動)") -> Path:
    if os.name != "nt":
        raise RuntimeError("ショートカット作成は Windows 環境専用です。")
    target, args, workdir = _get_launcher_target_and_args()
    icon = _find_mod_shortcut_icon()
    lnk_path.parent.mkdir(parents=True, exist_ok=True)

    script = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:MCEE_LNK);"
        "$s.TargetPath=$env:MCEE_TARGET;"
        "$s.Arguments=$env:MCEE_ARGS;"
        "$s.WorkingDirectory=$env:MCEE_WORKDIR;"
        "if($env:MCEE_ICON){$s.IconLocation=$env:MCEE_ICON};"
        "$s.Description=$env:MCEE_DESC;"
        "$s.Save()"
    )
    env = dict(os.environ)
    env["MCEE_LNK"] = str(lnk_path)
    env["MCEE_TARGET"] = target
    env["MCEE_ARGS"] = args
    env["MCEE_WORKDIR"] = workdir
    env["MCEE_ICON"] = icon
    env["MCEE_DESC"] = description

    res = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if res.returncode != 0 or not lnk_path.is_file():
        raise RuntimeError("ショートカットを作成できませんでした。\n" + (res.stderr or res.stdout or "").strip())
    return lnk_path


def register_mod_start_menu_shortcut() -> Path:
    return _create_windows_shortcut(get_mod_start_menu_shortcut_path())


def unregister_mod_start_menu_shortcut() -> bool:
    lnk = get_mod_start_menu_shortcut_path()
    if lnk.is_file():
        lnk.unlink()
    return True


def create_mod_desktop_shortcut() -> Path:
    return _create_windows_shortcut(get_mod_desktop_shortcut_path())


def open_mod_shortcut_for_pinning() -> Path:
    """Ensure the Start Menu shortcut exists and reveal it in Explorer for taskbar pinning."""
    lnk = get_mod_start_menu_shortcut_path()
    if not lnk.is_file():
        _create_windows_shortcut(lnk)
    if os.name == "nt":
        subprocess.Popen(["explorer", "/select,", str(lnk)], close_fds=True)
    return lnk
