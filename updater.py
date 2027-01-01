#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MCEE-Util updater / updater.py

目的:
  updater.exe --latest --gui
を実行したとき、GitHub Releases の最新 ZIP を取得して、
updater.exe と同じ階層へ MCEE-Util.exe などを上書き/追加する。

通常動作:
  - ZIP にあるファイルは updater.exe と同じ階層へ上書き/追加
  - ZIP にない既存ファイルは残す
  - --clean を付けたときだけ、ZIP にない既存ファイルを削除

対応 ZIP 構成:
  - ZIP 直下に MCEE-Util.exe がある形式
  - ZIP 内に単一フォルダがあり、その中に MCEE-Util.exe がある形式

例:
  updater.exe --latest --gui
  updater.exe --version v1.1.0 --gui
  updater.exe --latest --gui --restart
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import uuid
import zipfile
from pathlib import Path, PurePosixPath
from typing import Optional

DEFAULT_REPO = "naoano0415/mcee-util"
DEFAULT_APP_EXE = "MCEE-Util.exe"
DEFAULT_ASSET_TEMPLATE = "MCEE-Util-{version}-win-x64.zip"
DEFAULT_USER_AGENT = "MCEE-Util-Updater/1.3"


class UpdateError(Exception):
    pass


class Progress:
    def __init__(self) -> None:
        self.gui = None
        self.last_percent = -1
        self.last_time = 0.0

    def attach_gui(self, gui) -> None:
        self.gui = gui

    def status(self, text: str, percent: Optional[int] = None, force: bool = False) -> None:
        if percent is not None:
            percent = max(0, min(100, int(percent)))
        now = time.time()
        if force or percent != self.last_percent or now - self.last_time > 0.2:
            print(f"[updater] {text}" + (f" {percent}%" if percent is not None else ""), flush=True)
            if self.gui:
                self.gui.post(text, percent)
            self.last_time = now
            if percent is not None:
                self.last_percent = percent

    def log(self, text: str) -> None:
        print(f"[updater] {text}", flush=True)
        if self.gui:
            self.gui.post(text, None)


progress = Progress()


def is_windows() -> bool:
    return os.name == "nt"


def exe_or_script_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve()
    return Path(__file__).resolve()


def launch_dir() -> Path:
    return exe_or_script_path().parent


def normalize_version(version: str) -> str:
    v = version.strip()
    if not v:
        raise UpdateError("version が空です")
    return v if v.startswith("v") else "v" + v


def make_request(url: str, timeout: int = 60):
    req = urllib.request.Request(url, headers={"User-Agent": DEFAULT_USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def get_latest_version(repo: str) -> str:
    progress.status("最新版を確認中...", 2, True)
    api = f"https://api.github.com/repos/{repo}/releases/latest"
    with make_request(api, timeout=30) as res:
        data = json.loads(res.read().decode("utf-8"))
    tag = data.get("tag_name")
    if not tag:
        raise UpdateError("GitHub Releases latest の tag_name を取得できませんでした")
    return normalize_version(tag)


def build_download_url(repo: str, version: str, template: str) -> str:
    v = normalize_version(version)
    asset = template.format(version=v)
    return f"https://github.com/{repo}/releases/download/{v}/{asset}"


def download_file(url: str, dest: Path) -> None:
    progress.status("ダウンロード中...", 5, True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with make_request(url, timeout=120) as res, tmp.open("wb") as f:
        total = int(res.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = res.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if total:
                progress.status("ダウンロード中...", 5 + int(done * 35 / total))
    if tmp.stat().st_size <= 0:
        tmp.unlink(missing_ok=True)
        raise UpdateError("ダウンロードした ZIP が空です")
    tmp.replace(dest)
    progress.status("ダウンロード完了", 40, True)


def wait_pid_windows(pid: int, timeout_sec: int) -> None:
    SYNCHRONIZE = 0x00100000
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(SYNCHRONIZE, False, int(pid))
    if not handle:
        return
    try:
        kernel32.WaitForSingleObject(handle, int(timeout_sec * 1000))
    finally:
        kernel32.CloseHandle(handle)


def wait_for_pid(pid: Optional[int], timeout: int) -> None:
    if not pid:
        return
    progress.status("アプリ終了待ち...", 3, True)
    if is_windows():
        wait_pid_windows(pid, timeout)
    else:
        end = time.time() + timeout
        while time.time() < end:
            try:
                os.kill(pid, 0)
            except OSError:
                return
            time.sleep(0.1)


def close_app(app_exe: str) -> None:
    if not is_windows():
        return
    # updater 自身を殺さないよう、app_exe だけを終了する
    if app_exe.lower() in {"updater.exe", Path(sys.executable).name.lower()}:
        return
    progress.status("アプリを終了中...", 4, True)
    subprocess.run(["taskkill", "/IM", app_exe, "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    time.sleep(0.15)


def safe_name(name: str) -> str:
    name = name.replace("\\", "/")
    while name.startswith("/"):
        name = name[1:]
    return name


def zip_file_names(zf: zipfile.ZipFile) -> list[str]:
    out: list[str] = []
    for info in zf.infolist():
        if info.is_dir():
            continue
        name = safe_name(info.filename)
        if not name or name.startswith("__MACOSX/"):
            continue
        parts = PurePosixPath(name).parts
        if ".." in parts:
            raise UpdateError(f"危険な ZIP パスです: {info.filename}")
        out.append(name)
    return out


def detect_strip_root(names: list[str]) -> Optional[str]:
    """ZIP 内が単一トップフォルダだけなら、そのフォルダを剥がす。直下ファイルがあれば剥がさない。"""
    if not names:
        return None
    parts = [PurePosixPath(n).parts for n in names]
    if any(len(p) == 1 for p in parts):
        return None
    roots = {p[0] for p in parts if len(p) >= 2}
    return next(iter(roots)) if len(roots) == 1 else None


def mapped_rel(name: str, strip_root: Optional[str]) -> Optional[str]:
    name = safe_name(name)
    if strip_root:
        prefix = strip_root.rstrip("/") + "/"
        if not name.startswith(prefix):
            return None
        name = name[len(prefix):]
    if not name or name.endswith("/") or name.startswith("__MACOSX/"):
        return None
    parts = PurePosixPath(name).parts
    if ".." in parts:
        raise UpdateError(f"危険な ZIP パスです: {name}")
    return "/".join(parts)


def is_excluded(rel: str, excludes: set[str]) -> bool:
    rel = rel.replace("\\", "/")
    parts = set(PurePosixPath(rel).parts)
    return rel in excludes or bool(parts & excludes)


def clean_old_files(target: Path, keep: set[str], excludes: set[str]) -> None:
    progress.status("不要ファイルを整理中...", 42, True)
    for p in sorted(target.rglob("*"), key=lambda x: len(x.parts), reverse=True):
        rel = str(p.relative_to(target)).replace("\\", "/")
        if is_excluded(rel, excludes):
            continue
        if p.is_file() and rel not in keep:
            p.unlink(missing_ok=True)
        elif p.is_dir():
            try:
                p.rmdir()
            except OSError:
                pass


def apply_zip(zip_path: Path, target: Path, clean: bool, excludes: set[str]) -> None:
    progress.status("ZIPを確認中...", 41, True)
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zip_file_names(zf)
        strip = detect_strip_root(names)
        if strip:
            progress.log(f"ZIP内の先頭フォルダを無視: {strip}")

        items: list[tuple[zipfile.ZipInfo, str]] = []
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = mapped_rel(info.filename, strip)
            if not rel or is_excluded(rel, excludes):
                continue
            items.append((info, rel))

        if not items:
            raise UpdateError("ZIP内に更新対象ファイルがありません")

        keep = {rel for _, rel in items}
        if clean:
            clean_old_files(target, keep, excludes)

        total = len(items)
        progress.status("ファイル更新中...", 45, True)
        for i, (info, rel) in enumerate(items, 1):
            dst = target / Path(*PurePosixPath(rel).parts)
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(dst.name + ".new-" + uuid.uuid4().hex)
            try:
                with zf.open(info, "r") as src, tmp.open("wb") as out:
                    shutil.copyfileobj(src, out, length=1024 * 1024)
                os.replace(tmp, dst)
            except PermissionError as e:
                tmp.unlink(missing_ok=True)
                raise UpdateError(f"ファイルを置き換えできません。起動中の可能性: {dst}") from e
            except Exception:
                tmp.unlink(missing_ok=True)
                raise
            progress.status("ファイル更新中...", 45 + int(i * 50 / total))
    progress.status("ファイル更新完了", 95, True)


def has_arg(argv: list[str], name: str) -> bool:
    return any(a == name or a.startswith(name + "=") for a in argv)


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="MCEE-Util updater")
    p.add_argument("--repo", default=DEFAULT_REPO)
    p.add_argument("--version")
    p.add_argument("--latest", action="store_true")
    p.add_argument("--url")
    p.add_argument("--asset-template", default=DEFAULT_ASSET_TEMPLATE)
    p.add_argument("--target-dir", default=str(launch_dir()))
    p.add_argument("--app-exe", default=DEFAULT_APP_EXE)
    p.add_argument("--wait-pid", type=int)
    p.add_argument("--wait-timeout", type=int, default=15)
    p.add_argument("--clean", action="store_true")
    p.add_argument("--exclude", action="append", default=[])
    p.add_argument("--restart", action="store_true")
    p.add_argument("--restart-arg", action="append", default=[])
    p.add_argument("--status-file")
    p.add_argument("--gui", action="store_true")
    p.add_argument("--no-self-relocate", action="store_true")
    p.add_argument("--_child", action="store_true", help=argparse.SUPPRESS)
    return p.parse_args(argv)


def self_relocate_if_needed(argv: list[str], ns: argparse.Namespace) -> None:
    """
    updater.exe と同じ階層を更新するため、実行中の updater.exe をロックしないよう temp コピーから実行する。

    重要:
      temp コピーへ移った後も target-dir は元の updater.exe の階層に固定する。
      これがないと updater.exe --latest --gui が temp フォルダを更新してしまう。
    """
    if ns.no_self_relocate or ns._child:
        return

    original_dir = launch_dir().resolve()
    target = Path(ns.target_dir).resolve()
    me = exe_or_script_path()

    if me.parent.resolve() != target:
        return

    tmp_dir = Path(tempfile.mkdtemp(prefix="mcee_updater_"))
    tmp_me = tmp_dir / me.name
    shutil.copy2(me, tmp_me)

    new_args = list(argv)
    if not has_arg(new_args, "--target-dir"):
        new_args += ["--target-dir", str(original_dir)]
    new_args.append("--_child")

    if getattr(sys, "frozen", False):
        cmd = [str(tmp_me), *new_args]
    else:
        cmd = [sys.executable, str(tmp_me), *new_args]

    subprocess.Popen(cmd, cwd=str(original_dir), close_fds=True)
    raise SystemExit(0)


def run_app(target: Path, app_exe: str, args: list[str]) -> None:
    exe = target / app_exe
    if exe.exists():
        progress.status("アプリを起動中...", 98, True)
        subprocess.Popen([str(exe), *args], cwd=str(target), close_fds=True)


def write_status(path: Optional[str], ok: bool, msg: str) -> None:
    if not path:
        return
    p = Path(path).resolve()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"ok": ok, "message": msg}, ensure_ascii=False, indent=2), encoding="utf-8")


class SimpleGUI:
    def __init__(self) -> None:
        import tkinter as tk
        from tkinter import ttk
        self.root = tk.Tk()
        self.root.title("MCEE-Util 更新")
        self.root.geometry("390x115")
        self.root.resizable(False, False)
        self.q: queue.Queue[tuple] = queue.Queue()
        self.done = False
        self.code = 1
        frame = ttk.Frame(self.root, padding=14)
        frame.pack(fill="both", expand=True)
        self.text = tk.StringVar(value="更新を開始しています...")
        ttk.Label(frame, textvariable=self.text).pack(anchor="w", fill="x")
        self.bar = ttk.Progressbar(frame, maximum=100)
        self.bar.pack(fill="x", pady=(10, 8))
        self.button = ttk.Button(frame, text="閉じる", state="disabled", command=self.root.destroy)
        self.button.pack(anchor="e")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def close(self) -> None:
        if self.done:
            self.root.destroy()

    def post(self, text: str, percent: Optional[int]) -> None:
        self.q.put((text, percent, None))

    def finish(self, code: int, text: str) -> None:
        self.q.put((text, 100 if code == 0 else None, code))
        if code == 0:
            # 更新成功時は GUI を自動で閉じる。
            # root.after は GUI スレッドから実行される必要があるため、pump 側で処理する。
            self.q.put(("__AUTO_CLOSE__", None, code))

    def pump(self) -> None:
        try:
            while True:
                text, percent, code = self.q.get_nowait()
                if text == "__AUTO_CLOSE__":
                    self.done = True
                    self.code = code if code is not None else 0
                    self.root.after(250, self.root.destroy)
                    continue
                self.text.set(text)
                if percent is not None:
                    self.bar["value"] = percent
                if code is not None:
                    self.done = True
                    self.code = code
                    if code == 0:
                        self.root.after(250, self.root.destroy)
                    else:
                        self.button.config(state="normal")
        except queue.Empty:
            pass
        self.root.after(80, self.pump)

    def run(self, worker) -> int:
        threading.Thread(target=worker, daemon=True).start()
        self.root.after(80, self.pump)
        self.root.mainloop()
        return self.code


def update(argv: list[str]) -> int:
    ns = parse_args(argv)
    target = Path(ns.target_dir).resolve()
    try:
        version = normalize_version(ns.version) if ns.version else None
        if ns.latest:
            version = get_latest_version(ns.repo)
        if not ns.url and not version:
            raise UpdateError("--latest、--version、--url のどれかを指定してください")
        url = ns.url or build_download_url(ns.repo, version, ns.asset_template)  # type: ignore[arg-type]

        progress.log(f"更新先フォルダ: {target}")
        wait_for_pid(ns.wait_pid, ns.wait_timeout)
        close_app(ns.app_exe)

        excludes = {"updater.exe", "updater.py", ".git", "__pycache__"}
        excludes |= {x.replace("\\", "/") for x in ns.exclude}

        with tempfile.TemporaryDirectory(prefix="mcee_update_zip_") as td:
            zip_path = Path(td) / "release.zip"
            download_file(url, zip_path)
            apply_zip(zip_path, target, ns.clean, excludes)

        if ns.restart:
            run_app(target, ns.app_exe, ns.restart_arg)

        msg = "更新が完了しました"
        progress.status(msg, 100, True)
        write_status(ns.status_file, True, msg)
        return 0
    except Exception as e:
        msg = f"更新に失敗しました: {e}"
        progress.log(msg)
        traceback.print_exc()
        write_status(ns.status_file, False, msg)
        return 1


def main(argv: Optional[list[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ns = parse_args(argv)
    self_relocate_if_needed(argv, ns)

    if not ns.gui:
        return update(argv)

    try:
        gui = SimpleGUI()
        progress.attach_gui(gui)
    except Exception:
        return update(argv)

    def worker() -> None:
        code = update(argv)
        gui.finish(code, "更新が完了しました" if code == 0 else "更新に失敗しました")

    return gui.run(worker)


if __name__ == "__main__":
    raise SystemExit(main())
