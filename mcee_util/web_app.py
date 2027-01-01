# -*- coding: utf-8 -*-
"""pywebview window launcher for MCEE Util."""

from __future__ import annotations

import sys
from pathlib import Path

from . import services as svc
from .api import AssociatedImportApi, MCEEApi


def _get_web_dir() -> Path:
    if getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
        candidate = Path(sys._MEIPASS) / "mcee_util" / "web"
        if candidate.is_dir():
            return candidate
    return Path(__file__).resolve().parent / "web"


def run_webview_main_window():
    """Launch the main MCEE Util UI using pywebview."""
    import webview

    web_dir = _get_web_dir()
    index_html = web_dir / "index.html"
    holder: dict = {}
    api = MCEEApi(holder)

    config = svc.load_config()
    resolved_theme = svc.resolve_theme(config.get("theme", svc.THEME_SYSTEM))
    bg_color = svc.get_theme_colors(resolved_theme).get("bg", "#F3F3F3")

    window = webview.create_window(
        title=svc.APP_NAME,
        url=str(index_html),
        js_api=api,
        width=1080,
        height=700,
        min_size=(680, 460),
        background_color=bg_color,
        text_select=False,
    )
    holder["window"] = window
    icon_path = svc.find_app_icon_path()
    start_kwargs = {"gui": "edgechromium", "debug": False}
    if icon_path and icon_path.exists():
        start_kwargs["icon"] = str(icon_path)
    webview.start(**start_kwargs)


def run_webview_associated_import_mode(file_paths: list[Path]):
    """Launch lightweight import confirmation UI for associated files."""
    import webview

    web_dir = _get_web_dir()
    import_html = web_dir / "associated_import.html"
    holder: dict = {}
    api = AssociatedImportApi(holder, file_paths)

    config = svc.load_config()
    resolved_theme = svc.resolve_theme(config.get("theme", svc.THEME_SYSTEM))
    bg_color = svc.get_theme_colors(resolved_theme).get("bg", "#F3F3F3")

    window = webview.create_window(
        title=f"{svc.APP_NAME} - ファイル読み込み",
        url=str(import_html),
        js_api=api,
        width=560,
        height=420,
        min_size=(460, 320),
        resizable=False,
        background_color=bg_color,
    )
    holder["window"] = window
    icon_path = svc.find_app_icon_path()
    start_kwargs = {"gui": "edgechromium", "debug": False}
    if icon_path and icon_path.exists():
        start_kwargs["icon"] = str(icon_path)
    webview.start(**start_kwargs)

    if api.open_main_after_close:
        run_webview_main_window()
