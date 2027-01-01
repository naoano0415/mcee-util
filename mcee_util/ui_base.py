"""AppBaseMixin implementation."""

from .services import *


class AppBaseMixin:
    """Shared application initialization and navigation."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_NAME)
        self.apply_app_icon()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        initial_width = min(1080, max(520, screen_width - 40))
        initial_height = min(700, max(360, screen_height - 80))
        minimum_width = min(680, max(520, screen_width - 40))
        minimum_height = min(460, max(360, screen_height - 80))
        self.root.geometry(f"{initial_width}x{initial_height}")
        self.root.minsize(minimum_width, minimum_height)

        self.config = load_config()
        apply_edition_from_config(self.config)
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

        self.tab_home = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_skin = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_resource = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_behavior = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_world = ttk.Frame(self.content_area, style="Card.TFrame")
        self.tab_settings = ttk.Frame(self.content_area, style="Card.TFrame")

        # ナビゲーション項目の定義。絵文字ではなく Segoe MDL2 Assets のWindows風アイコンを使います。
        self.nav_items = [
            {"key": "home", "icon": "", "label": tr('ホーム'), "frame": self.tab_home},
            {"key": "skin", "icon": "", "label": tr('カスタムスキン'), "frame": self.tab_skin},
            {"key": "resource", "icon": "", "label": tr('リソースパック'), "frame": self.tab_resource},
            {"key": "behavior", "icon": "", "label": tr('ビヘイビアパック'), "frame": self.tab_behavior},
            {"key": "world", "icon": "", "label": tr('ワールド'), "frame": self.tab_world},
            {"key": "settings", "icon": "", "label": tr('設定'), "frame": self.tab_settings},
        ]
        self.nav_buttons = {}
        self.active_nav_key = "home"

        self._tab_builders = {
            "home": lambda: self.build_home_tab(self.tab_home),
            "skin": lambda: self.build_skin_tab(self.tab_skin),
            "resource": lambda: self.build_pack_tab(
                self.tab_resource, pack_kind="resource", get_dir_func=get_resource_packs_dir,
            ),
            "behavior": lambda: self.build_pack_tab(
                self.tab_behavior, pack_kind="behavior", get_dir_func=get_behavior_packs_dir,
            ),
            "world": lambda: self.build_world_tab(self.tab_world),
            "settings": lambda: self.build_settings_tab(self.tab_settings),
        }
        self._initialized_tabs = set()
        self._initialize_tab("home")

        self.build_sidebar()
        self.translate_widget_tree(self.root_container)
        self.show_tab("home")
        self.root.bind("<Configure>", self._on_window_resize, add="+")
        self.root.after_idle(self._update_responsive_layout)

        if self.config.get("check_updates_on_startup", False):
            self.root.after(1500, lambda: self.safe_call(lambda: self.on_check_for_updates(silent=True)))

        # Windowsのファイル関連付けが未設定なら、起動後に一度だけ確認します。
        self.root.after(700, lambda: self.safe_call(self.maybe_prompt_file_association))

    # 共通ヘルパー: メッセージ表示

    def show_progress_popup(self, title=tr("処理中"), message="読み込み中...", determinate=False):
        """小さな進行状況ポップアップを表示します。"""
        try:
            if getattr(self, "_progress_popup", None) is not None and self._progress_popup.winfo_exists():
                self._progress_title_label.configure(text=tr(title))
                self._progress_message_label.configure(text=tr(message))
                if determinate:
                    self._progress_bar.stop()
                    self._progress_bar.configure(mode="determinate", maximum=100, value=0)
                else:
                    self._progress_bar.stop()
                    self._progress_bar.configure(mode="indeterminate")
                    self._progress_bar.start(12)
                self._progress_determinate = determinate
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
        self._progress_message_label = ttk.Label(
            frame, text=tr(message), style="CardSub.TLabel", wraplength=286, justify="left",
        )
        self._progress_message_label.pack(anchor="w", pady=(8, 0))
        bar = ttk.Progressbar(
            frame, mode="determinate" if determinate else "indeterminate",
            maximum=100, value=0, length=260,
        )
        bar.pack(fill="x", pady=(12, 0))
        if not determinate:
            bar.start(12)
        self._progress_bar = bar
        self._progress_popup = popup
        self._progress_determinate = determinate

        try:
            self.root.update_idletasks()
            x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - 320) // 2)
            y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - 150) // 2)
            popup.geometry(f"320x140+{x}+{y}")
        except Exception:
            popup.geometry("320x140")

    def update_progress_popup(self, percent, message):
        """進捗ポップアップの説明と割合を更新します。"""
        if getattr(self, "_progress_popup", None) is None:
            return
        self._progress_message_label.configure(text=tr(message))
        if percent is None:
            if getattr(self, "_progress_determinate", False):
                self._progress_bar.stop()
                self._progress_bar.configure(mode="indeterminate")
                self._progress_bar.start(12)
                self._progress_determinate = False
        else:
            if not getattr(self, "_progress_determinate", False):
                self._progress_bar.stop()
                self._progress_bar.configure(mode="determinate", maximum=100)
                self._progress_determinate = True
            self._progress_bar.configure(value=max(0, min(100, percent)))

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
        self._progress_determinate = False

    def run_background_task(
        self, status_text, work, on_success, title="処理中", determinate=False, on_error=None,
    ):
        """時間のかかる処理を別スレッドで実行し、進捗と結果をUIへ反映します。"""
        self.show_progress_popup(title, status_text, determinate=determinate)

        def worker():
            try:
                result = work()
            except Exception as e:
                def fail(err=e):
                    self.close_progress_popup()
                    code = getattr(err, "code", "")
                    prefix = f"[{code}] " if code else ""
                    if on_error is not None:
                        on_error(err)
                    else:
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
        new_app = self.__class__(self.root)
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
        self._sidebar_title_frame = title_frame

        # app.ico をアプリ左上のアイコンとして表示します。見つからない場合だけ簡易アイコンにフォールバックします。
        icon_path = find_app_icon_path()
        if icon_path and HAS_PILLOW:
            try:
                with Image.open(icon_path) as img:
                    img = img.convert("RGBA")
                    img.thumbnail((28, 28))
                    self._sidebar_app_icon_image = ImageTk.PhotoImage(img)
                    self._sidebar_icon_widget = tk.Label(title_frame, image=self._sidebar_app_icon_image, bg=c["sidebar_bg"], bd=0)
                    self._sidebar_icon_widget.pack(side="left", padx=(0, 8))
            except Exception:
                icon_path = None
        if not icon_path or not HAS_PILLOW:
            app_icon = tk.Canvas(title_frame, width=28, height=28, bg=c["sidebar_bg"], highlightthickness=0, bd=0)
            self._sidebar_icon_widget = app_icon
            app_icon.pack(side="left", padx=(0, 8))
            try:
                app_icon.create_rectangle(1, 1, 27, 27, fill=c["accent"], outline=c["accent"], width=0)
                app_icon.create_text(14, 14, text="", fill=c["accent_fg"], font=(UI_ICON_FONT, 14))
            except Exception:
                pass

        title_text = tk.Frame(title_frame, bg=c["sidebar_bg"])
        self._sidebar_title_text = title_text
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
        self._sidebar_version_label = version_label
        version_label.pack(side="bottom", pady=12)

        # 現在の対象（UWP版 / x64版）の表示と、Minecraft起動ボタン
        launch_button = tk.Button(
            self.sidebar, text=tr("▶ Minecraftを起動"),
            command=lambda: self.safe_call(self.on_launch_minecraft),
            bg=c["accent"], fg=c["accent_fg"],
            activebackground=c["accent"], activeforeground=c["accent_fg"],
            relief="flat", bd=0, cursor="hand2", pady=5,
            font=(UI_FONT, 9, "bold"),
        )
        self._sidebar_launch_button = launch_button
        launch_button.pack(side="bottom", fill="x", padx=10, pady=(0, 4))
        self.sidebar_edition_label = tk.Label(
            self.sidebar, text=self.edition_display_text(),
            bg=c["sidebar_bg"], fg=c["sub_fg"], font=(UI_FONT, 8),
        )
        self.sidebar_edition_label.pack(side="bottom", pady=(0, 3))
        self._responsive_compact = False

    def _on_window_resize(self, event):
        if event.widget is self.root:
            self._update_responsive_layout()

    def _update_responsive_layout(self):
        """Window sizing and compact navigation for small displays."""
        if not hasattr(self, "sidebar"):
            return
        compact = self.root.winfo_width() <= 820
        if getattr(self, "_responsive_compact", None) != compact:
            self._responsive_compact = compact
            self.sidebar.configure(width=58 if compact else 172)
            self._sidebar_title_frame.pack_configure(
                padx=5 if compact else 10,
                pady=(8, 6) if compact else (10, 8),
            )
            for button in self.nav_buttons.values():
                if compact:
                    button["text"].pack_forget()
                    button["icon"].pack_configure(padx=(7, 7))
                else:
                    button["icon"].pack_configure(padx=(7, 5))
                    button["text"].pack(side="left", fill="x", expand=True)

            if compact:
                self._sidebar_title_text.pack_forget()
                self._sidebar_icon_widget.pack_configure(side="top", padx=0)
                self._sidebar_launch_button.configure(text="▶", font=(UI_FONT, 12, "bold"))
                self._sidebar_launch_button.pack_configure(padx=7, pady=(0, 4))
                self._sidebar_version_label.pack_forget()
                self.sidebar_edition_label.pack_forget()
            else:
                self._sidebar_icon_widget.pack_configure(side="left", padx=(0, 8))
                self._sidebar_title_text.pack(side="left", fill="x", expand=True)
                self._sidebar_launch_button.configure(text=tr("▶ Minecraftを起動"), font=(UI_FONT, 9, "bold"))
                self._sidebar_launch_button.pack_configure(padx=10, pady=(0, 4))
                self._sidebar_version_label.pack(side="bottom", pady=12)
                self.sidebar_edition_label.pack(side="bottom", pady=(0, 3))

        if hasattr(self, "home_feature"):
            self._update_home_responsive_layout()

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
        self._initialize_tab(key)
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

    def _initialize_tab(self, key):
        if key in self._initialized_tabs:
            return
        builder = self._tab_builders.get(key)
        if builder is None:
            return

        builder()
        self._initialized_tabs.add(key)
        frame = next((item["frame"] for item in self.nav_items if item["key"] == key), None)
        if frame is not None:
            self.translate_widget_tree(frame)

        if key == "home":
            self.refresh_home(load_recent=False)
            self.root.after_idle(self.refresh_home_recent)
        elif key == "skin":
            self.refresh_skin_list()
        elif key in ("resource", "behavior"):
            self.refresh_pack_list(key)
        elif key == "world":
            self.refresh_world_list()

    def _transparent_thumbnail(self, size=44):
        if HAS_PILLOW:
            return ImageTk.PhotoImage(Image.new("RGBA", (size, size), (0, 0, 0, 0)))
        return tk.PhotoImage(width=size, height=size)

    def _load_square_thumbnail(self, image_path: Path, size=44):
        if HAS_PILLOW:
            try:
                with Image.open(image_path) as source:
                    image = source.convert("RGBA")
                width, height = image.size
                side = min(width, height)
                left = (width - side) // 2
                top = (height - side) // 2
                image = image.crop((left, top, left + side, top + side))
                resampling = getattr(Image, "Resampling", Image).LANCZOS
                image = image.resize((size, size), resampling)
                return ImageTk.PhotoImage(image)
            except Exception:
                pass

        try:
            image = tk.PhotoImage(file=str(image_path))
            factor = max(1, (max(image.width(), image.height()) + size - 1) // size)
            return image.subsample(factor, factor)
        except Exception:
            return self._transparent_thumbnail(size)

    def load_pack_icon_thumbnail(self, pack_dir: Path, size=44):
        icon_path = Path(pack_dir) / "pack_icon.png"
        if icon_path.is_file():
            return self._load_square_thumbnail(icon_path, size=size)
        return self._transparent_thumbnail(size)

    def make_tree_sortable(self, tree, columns, column_types=None):
        sort_types = getattr(self, "_tree_sort_types", None)
        if sort_types is None:
            sort_types = self._tree_sort_types = {}
        sort_types[str(tree)] = dict(column_types or {})
        for column in columns:
            tree.heading(
                column,
                command=lambda selected=column: self.sort_tree_by_column(tree, selected),
            )

    def sort_tree_by_column(self, tree, col):
        states = getattr(self, "_tree_sort_directions", None)
        if states is None:
            states = self._tree_sort_directions = {}
        key = (str(tree), col)
        reverse = states.get(key, False)
        states[key] = not reverse

        sort_type = getattr(self, "_tree_sort_types", {}).get(str(tree), {}).get(col)

        def sort_value(item):
            value = tree.set(item, col)
            if sort_type == "size":
                match = re.search(r"([\d.]+)\s*(B|KB|MB|GB|TB)?", str(value), re.IGNORECASE)
                if match:
                    units = {"B": 0, "KB": 1, "MB": 2, "GB": 3, "TB": 4}
                    return (0, float(match.group(1)) * (1024 ** units.get((match.group(2) or "B").upper(), 0)))
            elif sort_type == "version":
                return (0, parse_version_tuple(value))
            try:
                return (0, float(str(value).replace(",", "")))
            except ValueError:
                return (1, str(value).casefold())

        items = [(sort_value(item), item) for item in tree.get_children("")]
        for index, (_, item) in enumerate(sorted(items, reverse=reverse)):
            tree.move(item, "", index)

    @staticmethod
    def _hex_to_rgb(color):
        value = str(color).lstrip("#")
        return tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))

    def _contrast_text(self, color):
        red, green, blue = self._hex_to_rgb(color)
        luminance = (red * 299 + green * 587 + blue * 114) / 1000
        return "#000000" if luminance >= 150 else "#FFFFFF"

    def _shade(self, color, factor):
        red, green, blue = self._hex_to_rgb(color)
        values = [max(0, min(255, int(channel * factor))) for channel in (red, green, blue)]
        return "#{:02X}{:02X}{:02X}".format(*values)
