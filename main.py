"""MCEE Util application entry point.

Default UI: pywebview (WebView2).
CLI modes:
  --modmenu-host  Isolated ModMenu API v3 DLL host (reads JSON on stdin, writes JSON on stdout)
  --launch-mods   Directly launch UWP Minecraft Education with all enabled DLL mods
  --silent        Suppress interactive dialogs when used with --launch-mods
  --aumid <id>    Override UWP AppUserModelId when used with --launch-mods
  --tk            Launch the legacy Tkinter/CustomTkinter UI
"""

import os
import sys
import traceback

if "--modmenu-host" in sys.argv:
    from mcee_util.modmenu_host import main as _modmenu_host_main
    raise SystemExit(_modmenu_host_main())

from mcee_util.services import *


def _use_legacy_tk() -> bool:
    if "--tk" in sys.argv:
        return True
    return os.environ.get("MCEE_UI", "").strip().lower() == "tk"


def _run_launch_mods_mode() -> None:
    from mcee_util import mods as mod_svc

    cfg = load_config()
    aumid = str(cfg.get("mod_aumid", mod_svc.DEFAULT_UWP_AUMID) or mod_svc.DEFAULT_UWP_AUMID)
    silent = "--silent" in sys.argv
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == "--aumid" and i + 1 < len(args):
            aumid = args[i + 1]

    try:
        result = mod_svc.launch_uwp_with_mods(aumid=aumid, restart_running=True, app_dir=APP_DIR)
        errs = result.get("errors") or []
        if errs and not silent and HAS_TKINTER and messagebox is not None:
            detail = "\n".join(f"- {e.get('fileName')}: {e.get('error')}" for e in errs)
            try:
                root = tk.Tk()
                root.withdraw()
                messagebox.showwarning(APP_NAME, f"一部の Mod DLL の読み込みに失敗しました:\n\n{detail}")
                root.destroy()
            except Exception:
                pass
    except Exception as e:
        print(traceback.format_exc(), file=sys.stderr)
        if not silent and HAS_TKINTER and messagebox is not None:
            try:
                root = tk.Tk()
                root.withdraw()
                messagebox.showerror(APP_NAME, f"Mod 入り起動に失敗しました。\n\n{e}")
                root.destroy()
            except Exception:
                pass


def main():
    """
    アプリのエントリーポイントです。
    - --modmenu-host: 隔離 ModMenu ホスト
    - --launch-mods: Mod 入りで UWP Minecraft Education を直接起動
    - 通常起動: メインウィンドウを表示 (既定: pywebview / --tk で旧UI)
    - .mcpack/.mcaddon/.mcworld からの関連付け起動: 軽量インポート画面のみ表示
    """
    if "--launch-mods" in sys.argv:
        _run_launch_mods_mode()
        return

    use_tk = _use_legacy_tk()
    launch_files = get_associated_launch_files()
    if launch_files:
        try:
            if use_tk:
                run_associated_file_import_mode(launch_files)
            else:
                from mcee_util.web_app import run_webview_associated_import_mode
                run_webview_associated_import_mode(launch_files)
        except Exception as e:
            detail = traceback.format_exc()
            print(detail)
            if HAS_TKINTER and messagebox is not None:
                try:
                    root = tk.Tk()
                    root.withdraw()
                    messagebox.showerror(APP_NAME, f"ファイル読み込み中にエラーが発生しました。\n\n{e}")
                    root.destroy()
                except Exception:
                    pass
        return

    if use_tk:
        run_main_window()
    else:
        from mcee_util.web_app import run_webview_main_window
        run_webview_main_window()


if __name__ == "__main__":
    main()
