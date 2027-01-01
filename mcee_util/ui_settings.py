"""SettingsMixin implementation."""

from .services import *
from .services import _SETTINGS_UI_STATE


class SettingsMixin:
    def create_choice_group(self, parent, options, variable, command=None, width=96, group_bg=None):
        """選択中だけアクセント色になる、角丸ボタンの選択グループを作ります。options は [(値, 表示名), ...]。"""
        c = self.colors
        group_bg = group_bg or c["card_bg"]
        idle = c["bg"] if group_bg == c["card_bg"] else c["card_bg"]
        group = tk.Frame(parent, bg=group_bg)
        buttons = {}

        def restyle():
            for value, button in buttons.items():
                try:
                    if variable.get() == value:
                        button.configure(fg_color=c["accent"], hover_color=c["accent"],
                                         text_color=self._contrast_text(c["accent"]), border_width=0)
                    else:
                        button.configure(fg_color=idle, hover_color=c["accent_soft"],
                                         text_color=c["fg"], border_width=1)
                except Exception:
                    pass

        def choose(value):
            variable.set(value)
            restyle()
            if command:
                command(value)
                restyle()

        for value, label_text in options:
            button = ctk.CTkButton(
                group, text=tr(label_text), width=width, height=30, corner_radius=6,
                bg_color=group_bg, fg_color=idle, hover_color=c["accent_soft"], text_color=c["fg"],
                border_width=1, border_color=c["border"], font=(UI_FONT, 10),
                command=lambda v=value: self.safe_call(lambda: choose(v)),
            )
            button.pack(side="left", padx=(0, 4))
            buttons[value] = button
        restyle()
        return group

    def create_switch(self, parent, variable, command):
        """スイッチ（オン/オフ）を作ります。variable は BooleanVar。"""
        c = self.colors
        return ctk.CTkSwitch(
            parent, text="", variable=variable, onvalue=True, offvalue=False,
            width=46, switch_width=40, switch_height=20,
            bg_color=c["card_bg"], fg_color=c["scrollbar"], progress_color=c["accent"],
            button_color="#FFFFFF", button_hover_color="#EEEEEE", command=command,
        )

    def create_settings_section(self, parent, title, description=""):
        """設定ページ内の角丸カードを作り、中身を入れるフレームを返します。"""
        c = self.colors
        card = ctk.CTkFrame(parent, fg_color=c["card_bg"], bg_color=c["bg"], border_color=c["border"],
                            border_width=1, corner_radius=6)
        card.pack(fill="x", pady=(0, 10), padx=(0, 4))
        inner = tk.Frame(card, bg=c["card_bg"])
        inner.pack(fill="x", padx=16, pady=(12, 8))
        tk.Label(inner, text=tr(title), bg=c["card_bg"], fg=c["fg"], font=(UI_FONT, 12, "bold"), anchor="w").pack(fill="x")
        if description:
            tk.Label(inner, text=tr(description), bg=c["card_bg"], fg=c["sub_fg"], font=(UI_FONT, 9),
                     anchor="w", justify="left", wraplength=640).pack(fill="x", pady=(2, 4))
        return inner

    def create_setting_row(self, section, title, description="", last=False):
        """左に題名と説明、右に操作部品を置く1行を作り、右側の操作部品用フレームを返します。"""
        c = self.colors
        row = tk.Frame(section, bg=c["card_bg"])
        row.pack(fill="x", pady=(8, 8))
        text_box = tk.Frame(row, bg=c["card_bg"])
        text_box.pack(side="left", fill="x", expand=True)
        tk.Label(text_box, text=tr(title), bg=c["card_bg"], fg=c["fg"], font=(UI_FONT, 10, "bold"),
                 anchor="w", justify="left").pack(fill="x")
        if description:
            tk.Label(text_box, text=tr(description), bg=c["card_bg"], fg=c["sub_fg"], font=(UI_FONT, 9),
                     anchor="w", justify="left", wraplength=420).pack(fill="x", pady=(2, 0))
        holder = tk.Frame(row, bg=c["card_bg"])
        holder.pack(side="right", padx=(16, 0))
        if not last:
            tk.Frame(section, bg=c["border"], height=1).pack(fill="x")
        return holder

    def create_readonly_entry(self, parent, text, width=340):
        c = self.colors
        var = tk.StringVar(value=str(text))
        entry = ctk.CTkEntry(
            parent, textvariable=var, width=width, height=30, corner_radius=6,
            bg_color=c["card_bg"], fg_color=c["bg"], border_color=c["border"], text_color=c["fg"],
            font=(UI_FONT, 9),
        )
        entry.configure(state="readonly")
        entry._readonly_var = var  # 参照保持
        return entry

    def build_settings_tab(self, parent):
        """設定を カテゴリ切替（一般 / Minecraft本体 / ダウンロード / アップデート / データ）で構築します。"""
        c = self.colors
        header_outer, header = self.create_surface(parent, padding=(14, 10), radius=6, border_width=1)
        header_outer.pack(fill="x", pady=(0, 8))
        ttk.Label(header, text=tr("設定"), style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(
            header, text=tr("表示、Minecraft本体、ダウンロード、更新、データ管理の設定を変更できます。"),
            style="CardSub.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        nav_holder = tk.Frame(parent, bg=c["bg"])
        nav_holder.pack(fill="x", pady=(0, 8))
        body = tk.Frame(parent, bg=c["bg"])
        body.pack(fill="both", expand=True)

        categories = [
            ("general", "一般", self.build_general_settings_tab),
            ("edition", "Minecraft本体", self.build_edition_settings_tab),
            ("download", "ダウンロード", self.build_download_settings_tab),
            ("update", "アップデート", self.build_update_settings_tab),
            ("advanced", "データ", self.build_advanced_settings_tab),
        ]
        pages = {}
        builders = {}
        for key, _label, builder in categories:
            page = ctk.CTkScrollableFrame(
                body, fg_color=c["bg"], bg_color=c["bg"], corner_radius=0,
                scrollbar_button_color=c["scrollbar"], scrollbar_button_hover_color=c["sub_fg"],
            )
            pages[key] = page
            builders[key] = builder
        self.settings_pages = pages
        self._settings_page_builders = builders
        self._settings_built_pages = set()

        start_key = _SETTINGS_UI_STATE.get("page", "general")
        if start_key not in pages:
            start_key = "general"
        self.settings_page_var = tk.StringVar(value=start_key)

        def show_page(key):
            if key not in self._settings_built_pages:
                builders[key](pages[key])
                self._settings_built_pages.add(key)
                self.translate_widget_tree(pages[key])
            for page in pages.values():
                page.pack_forget()
            pages[key].pack(fill="both", expand=True)
            _SETTINGS_UI_STATE["page"] = key

        self.create_choice_group(
            nav_holder, [(key, label) for key, label, _b in categories],
            self.settings_page_var, command=show_page, width=112, group_bg=c["bg"],
        ).pack(anchor="w")
        show_page(start_key)

    def build_general_settings_tab(self, parent):
        """言語、テーマ、確認ダイアログ。"""
        display = self.create_settings_section(parent, "表示", "アプリの表示言語と配色を変更します。")

        language_row = self.create_setting_row(display, "言語", "変更するとアプリ画面を再構築します。")
        self.language_var = tk.StringVar(value=self.config.get("language", LANGUAGE_SYSTEM))
        self.create_choice_group(
            language_row,
            [(LANGUAGE_SYSTEM, "システム"), (LANGUAGE_JAPANESE, "日本語"), (LANGUAGE_ENGLISH, "English")],
            self.language_var, command=lambda code: self.change_language(code), width=84,
        ).pack()

        theme_row = self.create_setting_row(display, "テーマ", "ライト / ダーク / Windowsの設定に合わせる", last=True)
        self.theme_var = tk.StringVar(value=self.config.get("theme", THEME_SYSTEM))
        self.create_choice_group(
            theme_row,
            [(THEME_LIGHT, "ライト"), (THEME_DARK, "ダーク"), (THEME_SYSTEM, "システム")],
            self.theme_var, command=lambda value: self.on_theme_changed(), width=84,
        ).pack()

        operation = self.create_settings_section(parent, "操作", "確認メッセージなど、アプリの操作方法を設定します。")
        confirm_row = self.create_setting_row(
            operation, "確認ダイアログを表示する",
            "削除、復元、インポート前に確認を表示します。", last=True,
        )
        self.confirm_dialogs_var = tk.BooleanVar(value=bool(self.config.get("confirm_dialogs", True)))
        self.create_switch(
            confirm_row, self.confirm_dialogs_var,
            lambda: self.safe_call(self.on_confirm_dialogs_changed),
        ).pack()

    def build_edition_settings_tab(self, parent):
        """使用する版の選択と、x64版のインストール・起動・スタートメニュー登録。"""
        c = self.colors
        if not X64_FEATURES_ENABLED:
            select = self.create_settings_section(
                parent, "UWP版 Minecraft Education",
                "スキン・パック・ワールド・バックアップなどの操作は UWP版を対象に動作します。",
            )
            self.edition_status_label = tk.Label(
                select, text="", bg=c["card_bg"], fg=c["sub_fg"], font=(UI_FONT, 9), anchor="w", justify="left", wraplength=640,
            )
            self.edition_status_label.pack(fill="x", pady=(4, 2))
            self.refresh_edition_panel()
            return
        select = self.create_settings_section(
            parent, "使用する版",
            "スキン・パック・ワールド・バックアップなどの操作は、選択した版の com.mojang に対して行われます。",
        )
        row = self.create_setting_row(select, "対象の版", "自動はUWP版を使用します。x64版を使う場合は選択してください。", last=True)
        self.edition_var = tk.StringVar(value=self.config.get("mcee_edition", EDITION_AUTO))
        self.create_choice_group(
            row, [(EDITION_AUTO, "自動"), (EDITION_UWP, "UWP版"), (EDITION_X64, "x64版")],
            self.edition_var, command=lambda value: self.on_edition_changed(value), width=84,
        ).pack()
        self.edition_status_label = tk.Label(
            select, text="", bg=c["card_bg"], fg=c["sub_fg"], font=(UI_FONT, 9), anchor="w", justify="left", wraplength=640,
        )
        self.edition_status_label.pack(fill="x", pady=(4, 2))

        x64 = self.create_settings_section(
            parent, "公式 Microsoft Store版（開発者モード展開・自動更新なし）",
            f"Microsoft 公式ストア（製品ID: {MCEE_STORE_PRODUCT_ID}）からパッケージを取得して展開し、"
            "AppxSignature.p7x を削除して開発者モードでローカル登録することで、自動アップデートが入らないようにします。",
        )

        # 開発者モード判定行
        dev_row = self.create_setting_row(
            x64, "Windows 開発者モード",
            "ストア管理から外してローカル登録するには、開発者モードが有効である必要があります。",
        )
        self.dev_mode_status_label = tk.Label(
            dev_row, text="", bg=c["card_bg"], fg=c["fg"], font=(UI_FONT, 9, "bold"), anchor="e",
        )
        self.dev_mode_status_label.pack(side="left", padx=(0, 8))
        self.dev_mode_settings_button = self.create_button(
            dev_row, "設定を開く", lambda: self.safe_call(open_developer_mode_settings), "normal", width=100,
        )
        self.dev_mode_settings_button.pack(side="left")

        # バージョン選択行（既定値: 26.32 固定）
        ver_row = self.create_setting_row(
            x64, "対象バージョン",
            "既定値は 26.32 固定です。ストアAPIが最新のみ返す場合はローカルの .appx / .appxbundle からも展開できます。",
        )
        default_ver = str(self.config.get("mcee_target_version", MCEE_DEFAULT_VERSION) or MCEE_DEFAULT_VERSION)
        self.mcee_target_version_var = tk.StringVar(value=default_ver)
        self._store_packages_cache = []
        ver_choices = [MCEE_DEFAULT_VERSION, MCEE_LATEST_VERSION_OPTION]
        if default_ver not in ver_choices:
            ver_choices.append(default_ver)
        self.mcee_version_combo = ctk.CTkComboBox(
            ver_row,
            variable=self.mcee_target_version_var,
            values=ver_choices,
            width=190,
            height=30,
            corner_radius=6,
            bg_color=c["card_bg"],
            fg_color=c["bg"],
            border_color=c["border"],
            text_color=c["fg"],
            button_color=c["accent"],
            dropdown_fg_color=c["card_bg"],
            dropdown_text_color=c["fg"],
            font=(UI_FONT, 9),
            command=lambda value: self.safe_call(lambda: self.on_mcee_version_changed(value)),
        )
        self.mcee_version_combo.pack(side="left", padx=(0, 6))
        self.mcee_fetch_versions_button = self.create_button(
            ver_row, "一覧を取得", lambda: self.safe_call(self.on_fetch_store_versions), "normal", width=96,
        )
        self.mcee_fetch_versions_button.pack(side="left")

        # 現在の AppX 登録状態表示
        self.x64_info_label = tk.Label(
            x64, text="", bg=c["card_bg"], fg=c["fg"], font=(UI_FONT, 9), anchor="w", justify="left", wraplength=640,
        )
        self.x64_info_label.pack(fill="x", pady=(8, 10))

        row1 = tk.Frame(x64, bg=c["card_bg"])
        row1.pack(fill="x")
        self.x64_install_button = self.create_button(
            row1, ".appx を選択してインストール", lambda: self.safe_call(self.on_install_x64), "accent", width=210)
        self.x64_install_button.pack(side="left", padx=(0, 6))
        self.x64_store_install_button = self.create_button(
            row1, "公式Storeから最新を取得", lambda: self.safe_call(self.on_install_from_store), "normal", width=170)
        self.x64_store_install_button.pack(side="left", padx=(0, 6))
        self.x64_launch_button = self.create_button(
            row1, "x64版を起動", lambda: self.safe_call(lambda: self.on_launch_minecraft(EDITION_X64)), "normal", width=110)
        self.x64_launch_button.pack(side="left", padx=(0, 6))
        self.x64_uninstall_button = self.create_button(
            row1, "アンインストール", lambda: self.safe_call(self.on_uninstall_x64), "danger", width=120)
        self.x64_uninstall_button.pack(side="left")

        row2 = tk.Frame(x64, bg=c["card_bg"])
        row2.pack(fill="x", pady=(8, 4))
        self.x64_start_register_button = self.create_button(
            row2, "スタートメニューに登録", lambda: self.safe_call(self.on_register_start_menu), "normal", width=170)
        self.x64_start_register_button.pack(side="left", padx=(0, 6))
        self.x64_start_unregister_button = self.create_button(
            row2, "登録を解除", lambda: self.safe_call(self.on_unregister_start_menu), "normal", width=110)
        self.x64_start_unregister_button.pack(side="left")
        self.x64_sync_button = self.create_button(
            row2, "UWP版からデータをコピー", lambda: self.safe_call(self.on_sync_uwp_to_x64), "normal", width=190)
        self.x64_sync_button.pack(side="left", padx=(6, 0))

        self.refresh_edition_panel()

    def on_edition_changed(self, value=None):
        """設定画面で版が選ばれたときの処理。失敗した場合は選択を元に戻します。"""
        if not X64_FEATURES_ENABLED:
            return
        value = value or self.edition_var.get()
        if not self.apply_edition_choice(value):
            self.edition_var.set(self.config.get("mcee_edition", EDITION_AUTO))

    def build_download_settings_tab(self, parent):
        """保存先、自動インポート、通信方法。"""
        c = self.colors
        dl_desc = (
            "x64版インストーラーのダウンロード保存先を設定します。"
            if X64_FEATURES_ENABLED
            else "ダウンロードファイルの保存先を設定します。"
        )
        storage = self.create_settings_section(parent, "保存", dl_desc)

        dir_row = self.create_setting_row(storage, "保存先", "相対パスはアプリのフォルダ基準になります。")
        self.download_dir_var = tk.StringVar(value=self.config.get("download_dir", "downloads"))
        entry = ctk.CTkEntry(
            dir_row, textvariable=self.download_dir_var, width=240, height=30, corner_radius=6,
            bg_color=c["card_bg"], fg_color=c["bg"], border_color=c["border"], text_color=c["fg"], font=(UI_FONT, 9),
        )
        entry.pack(side="left", padx=(0, 6))
        entry.bind("<FocusOut>", lambda e: self.safe_call(self.on_download_directory_saved))
        entry.bind("<Return>", lambda e: self.safe_call(self.on_download_directory_saved))

        def choose_download_dir():
            selected = filedialog.askdirectory(
                title=tr("ダウンロード保存先を選択"),
                initialdir=str(get_downloads_dir(self.config)),
            )
            if selected:
                self.download_dir_var.set(selected)
                self.on_download_directory_saved()
                self.show_toast("ダウンロード保存先を変更しました")

        self.create_button(dir_row, "参照", choose_download_dir, "normal", width=64).pack(side="left", padx=(0, 6))
        self.create_button(
            dir_row, "開く",
            lambda: self.safe_call(lambda: open_folder_in_explorer(get_downloads_dir(self.config))),
            "normal", width=64,
        ).pack(side="left")

    def build_update_settings_tab(self, parent):
        """バージョン情報と更新確認設定。"""
        info = self.create_settings_section(parent, "バージョン情報", "GitHub Releasesから新しいバージョンを確認します。")
        version_row = self.create_setting_row(info, f"{APP_NAME}  v{APP_VERSION}", f"Repository: {UPDATE_REPO}", last=True)
        self.create_button(
            version_row, "更新を確認",
            lambda: self.safe_call(lambda: self.on_check_for_updates(silent=False)),
            "accent", width=120,
        ).pack()

        settings = self.create_settings_section(parent, "更新確認", "更新を確認するタイミングと対象を設定します。")
        startup_row = self.create_setting_row(settings, "起動時に更新を確認する", "アプリ起動時にバックグラウンドで確認します。")
        self.check_updates_on_startup_var = tk.BooleanVar(value=bool(self.config.get("check_updates_on_startup", False)))
        self.create_switch(
            startup_row, self.check_updates_on_startup_var,
            lambda: self.safe_call(self.on_update_settings_saved),
        ).pack()
        pre_row = self.create_setting_row(settings, "プレリリースも対象にする", "正式版より先に試験版を受け取ります。", last=True)
        self.include_prerelease_updates_var = tk.BooleanVar(value=bool(self.config.get("include_prerelease_updates", False)))
        self.create_switch(
            pre_row, self.include_prerelease_updates_var,
            lambda: self.safe_call(self.on_update_settings_saved),
        ).pack()

    def build_advanced_settings_tab(self, parent):
        """Minecraftフォルダ、バックアップ、アプリデータ、アプリ情報。"""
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

        for index, (label_text, path_value) in enumerate(path_rows):
            holder = self.create_setting_row(paths, label_text, last=(index == len(path_rows) - 1))
            self.create_readonly_entry(holder, path_value, width=330).pack(side="left", padx=(0, 6))
            if isinstance(path_value, Path):
                self.create_button(
                    holder, "開く",
                    lambda p=path_value: self.safe_call(lambda: (ensure_dir(p), open_folder_in_explorer(p))),
                    "normal", width=64,
                ).pack(side="left")

        backup = self.create_settings_section(parent, "バックアップと復元", "パックとワールドをまとめて保護・復元します。")
        backup_row = self.create_setting_row(
            backup, "バックアップ", "復元すると、現在の対象フォルダはバックアップ内容で置き換えられます。", last=True,
        )
        self.create_button(backup_row, "バックアップ作成", lambda: self.safe_call(self.on_create_backup), "accent", width=130).pack(side="left", padx=(0, 6))
        self.create_button(backup_row, "バックアップ復元", lambda: self.safe_call(self.on_restore_backup), "normal", width=130).pack(side="left")

        app_data = self.create_settings_section(parent, "アプリデータ", "設定ファイルやダウンロード保存場所を開きます。")
        data_row = self.create_setting_row(app_data, "フォルダを開く", last=True)
        self.create_button(
            data_row, "config.json の保存場所",
            lambda: self.safe_call(self.on_open_config_folder), "normal", width=170,
        ).pack(side="left", padx=(0, 6))
        self.create_button(
            data_row, "ダウンロード保存先",
            lambda: self.safe_call(lambda: open_folder_in_explorer(get_downloads_dir(self.config))),
            "normal", width=150,
        ).pack(side="left")

        about = self.create_settings_section(parent, "アプリ情報")
        tk.Label(
            about, text=f"{APP_NAME}  v{APP_VERSION}\nMinecraft Education Edition 専用のランチャー & パック管理ツールです。",
            bg=self.colors["card_bg"], fg=self.colors["sub_fg"], font=(UI_FONT, 9), anchor="w", justify="left",
        ).pack(fill="x", pady=(0, 6))

    # x64版 Minecraft 本体の管理（版の選択 / インストール / 起動 / スタートメニュー）

    def edition_display_text(self):
        return tr("対象: x64版") if (X64_FEATURES_ENABLED and get_active_edition() == EDITION_X64) else tr("対象: UWP版")

    def refresh_edition_panel(self):
        """版の状態表示とボタンの有効/無効を更新します。"""
        try:
            if not X64_FEATURES_ENABLED:
                try:
                    current_dir = str(get_com_mojang_dir())
                except Exception as exc:
                    current_dir = f"取得できません ({exc})"
                if hasattr(self, "edition_status_label"):
                    self.edition_status_label.configure(text=tr(f"現在の対象: UWP版\ncom.mojang: {current_dir}"))
                return
            installed = is_x64_installed()
            try:
                current_dir = str(get_com_mojang_dir())
            except Exception as exc:
                current_dir = f"取得できません ({exc})"
            active = "x64版" if get_active_edition() == EDITION_X64 else "UWP版"
            self.edition_status_label.configure(text=tr(f"現在の対象: {active}\ncom.mojang: {current_dir}"))

            if installed:
                info = read_x64_install_info()
                lines = [f"展開済みフォルダ: {get_x64_install_dir()}"]
                if info.get("version"):
                    lines.append(f"展開バージョン: {info.get('version')}")
                if info.get("installed_at"):
                    lines.append(f"インストール日時: {info.get('installed_at')}")
                if info.get("source"):
                    src_text = "Microsoft 公式 Store" if info.get("source") == "microsoft_store" else str(info.get("source"))
                    lines.append(f"取得元: {src_text} ({info.get('product_id', MCEE_STORE_PRODUCT_ID)})")
                if info.get("zip_sha256"):
                    lines.append(f"パッケージSHA-256: {info.get('zip_sha256')}")
                lines.append("スタートメニュー: " + ("登録済み" if is_start_menu_registered() else "未登録"))
            else:
                lines = ["ローカル展開版の Minecraft Education Edition はまだインストールされていません。"]

            appx_info = get_installed_mcee_appx_info()
            if appx_info:
                is_dev = bool(appx_info.get("IsDevelopmentMode"))
                sig_kind = appx_info.get("SignatureKind") or "不明"
                mode_text = "開発者モード管理（自動更新なし）" if is_dev else f"Store管理（{sig_kind} / 自動更新あり）"
                lines.append(f"Windows登録状態: {mode_text}")
                lines.append(f"登録バージョン: {appx_info.get('Version', '')}")
                if appx_info.get("InstallLocation"):
                    lines.append(f"登録場所: {appx_info.get('InstallLocation')}")
            else:
                lines.append("Windows登録状態: 未登録")

            self.x64_info_label.configure(text=tr("\n".join(lines)))

            if hasattr(self, "dev_mode_status_label"):
                dev_on = is_developer_mode_enabled()
                self.dev_mode_status_label.configure(
                    text=tr("有効" if dev_on else "無効（要設定）"),
                    fg=self.colors["accent"] if dev_on else self.colors["danger"],
                )

            registered = is_start_menu_registered()
            self.set_buttons_enabled([self.x64_launch_button, self.x64_uninstall_button], installed)
            self.set_buttons_enabled([self.x64_sync_button], installed)
            self.set_buttons_enabled([self.x64_start_register_button], installed and not registered)
            self.set_buttons_enabled([self.x64_start_unregister_button], registered)
            self.x64_install_button.configure(
                text=tr(".appx を選択して再インストール" if installed else ".appx を選択してインストール")
            )
        except Exception:
            pass

    def on_launch_minecraft(self, edition=None):
        """Minecraft Education Edition を起動します。edition 未指定なら現在の対象版を起動します。"""
        edition = EDITION_UWP if not X64_FEATURES_ENABLED else (edition or get_active_edition())
        launch_minecraft(edition)
        self.show_toast(tr("x64版を起動しています..." if (X64_FEATURES_ENABLED and edition == EDITION_X64) else "UWP版を起動しています..."), "info")

    def on_register_start_menu(self):
        if not X64_FEATURES_ENABLED:
            return
        register_start_menu_shortcut()
        self.refresh_edition_panel()
        self.show_toast(tr("スタートメニューに登録しました"))

    def on_unregister_start_menu(self):
        if not X64_FEATURES_ENABLED:
            return
        unregister_start_menu_shortcut()
        self.refresh_edition_panel()
        self.show_toast(tr("スタートメニューの登録を解除しました"))

    def on_uninstall_x64(self):
        if not X64_FEATURES_ENABLED:
            return
        if not messagebox.askyesno(
            APP_NAME,
            tr(
                "このアプリ専用フォルダにインストールした Minecraft Education Edition (x64) 本体と"
                "スタートメニューのショートカットを削除します。\n"
                "このアプリ自体と、x64側の com.mojang のワールド・パック等は削除されません。\n\n"
                "続行しますか？"
            ),
        ):
            return

        def report_progress(percent):
            self.root.after(
                0,
                lambda value=percent: self.update_progress_popup(
                    value, f"x64版をアンインストール中: {value}%"
                ),
            )

        def work():
            return uninstall_x64(progress_callback=report_progress)

        def success(_result):
            apply_edition_from_config(self.config)
            self.show_info("x64版をアンインストールしました。")
            self.rebuild_application()

        def handle_error(error):
            if not isinstance(error, PermissionError) or not error.filename:
                self.show_error(str(error))
                return
            locked_path = Path(error.filename)
            try:
                processes = find_locking_processes(locked_path)
            except Exception as lookup_error:
                self.show_error(
                    f"{error}\n\nロック元プロセスを特定できませんでした。\n{lookup_error}"
                )
                return
            if not processes:
                self.show_error(str(error))
                return

            process_list = "\n".join(
                f"・{process['name']} (PID {process['pid']})"
                for process in processes[:8]
            )
            if len(processes) > 8:
                process_list += f"\nほか {len(processes) - 8} 件"
            if not messagebox.askyesno(
                APP_NAME,
                tr(
                    f"削除できないファイルを使用中のプロセスが見つかりました。\n\n"
                    f"対象ファイル: {locked_path}\n{process_list}\n\n"
                    "同意すると、これらのアプリに強制終了ではなく終了を要求し、"
                    "アンインストールを再試行します。アプリ側で未保存の作業が失われる可能性があります。\n\n"
                    "終了を要求しますか？"
                ),
                icon="warning",
                default="no",
            ):
                self.show_error(str(error))
                return

            def retry_work():
                shutdown_locking_processes(locked_path)
                return uninstall_x64(progress_callback=report_progress)

            self.run_background_task(
                "プロセスに終了を要求して削除を再試行中: 0%",
                retry_work, success, title="アンインストール", determinate=True,
            )

        self.run_background_task(
            "x64版をアンインストール中: 0%", work, success,
            title="アンインストール", determinate=True, on_error=handle_error,
        )

    def ask_copy_mode(self):
        """UWP版データのコピー方法を質問します。"overwrite" / "merge" / None(コピーしない)。"""
        result = {"mode": None}
        dialog = tk.Toplevel(self.root)
        dialog.title(tr("UWP版データのコピー方法"))
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.configure(bg=self.colors["card_bg"])
        apply_window_icon(dialog)

        body = ttk.Frame(dialog, style="Surface.TFrame", padding=14)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=tr("UWP版からx64版へ com.mojang をコピーします。"), style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(
            body,
            text=tr(
                "ワールド・パック・スキン等のコピー方法を選択してください。\n\n"
                "・上書き: 同名のファイルをUWP版の内容で置き換えます（x64側にだけあるファイルは残ります）\n"
                "・マージ: 同名のファイルは残し、足りないものだけ追加します\n"
                "・コピーしない: 何もコピーしません"
            ),
            style="CardSub.TLabel", justify="left", wraplength=460,
        ).pack(anchor="w", pady=(8, 12))

        buttons = ttk.Frame(body, style="Surface.TFrame")
        buttons.pack(fill="x")

        def choose(mode):
            result["mode"] = mode
            dialog.destroy()

        self.create_button(buttons, "コピーしない", lambda: choose(None), "normal", width=110).pack(side="right")
        self.create_button(buttons, "マージ", lambda: choose("merge"), "accent", width=90).pack(side="right", padx=(0, 6))
        self.create_button(buttons, "上書き", lambda: choose("overwrite"), "normal", width=90).pack(side="right", padx=(0, 6))
        dialog.protocol("WM_DELETE_WINDOW", lambda: choose(None))
        try:
            dialog.update_idletasks()
            x = self.root.winfo_rootx() + max((self.root.winfo_width() - dialog.winfo_width()) // 2, 0)
            y = self.root.winfo_rooty() + max((self.root.winfo_height() - dialog.winfo_height()) // 2, 0)
            dialog.geometry(f"+{x}+{y}")
            dialog.grab_set()
            self.root.wait_window(dialog)
        except Exception:
            return None
        return result["mode"]

    def on_sync_uwp_to_x64(self):
        """インストール済みx64版へ、UWP版の com.mojang を手動コピーします。"""
        if not X64_FEATURES_ENABLED:
            return
        if not is_windows_runtime():
            self.show_error("データのコピーは Windows 環境でのみ利用できます。")
            return
        if not is_x64_installed():
            self.show_error("先にx64版をインストールしてください。")
            return

        uwp_dir = get_uwp_com_mojang_dir()
        if not uwp_dir.is_dir() or not com_mojang_has_data(uwp_dir):
            self.show_error("UWP版の com.mojang にコピーできるデータがありません。")
            return

        x64_dir = get_x64_com_mojang_dir()
        if uwp_dir.resolve() == x64_dir.resolve():
            self.show_error("UWP版とx64版のデータフォルダが同じため、コピーできません。")
            return

        copy_mode = self.ask_copy_mode()
        if copy_mode is None:
            return

        self.x64_sync_button.configure(state="disabled")

        def report_progress(relative, copied, skipped):
            folder = "ルート" if relative == "." else relative
            status = f"同期中: {folder}（コピー {copied} / スキップ {skipped}）"
            self.root.after(0, lambda message=status: self.update_progress_popup(None, message))

        def work():
            try:
                return copy_com_mojang_data(
                    uwp_dir,
                    x64_dir,
                    overwrite=(copy_mode == "overwrite"),
                    progress_callback=report_progress,
                )
            except Exception:
                self.root.after(0, lambda: self.x64_sync_button.configure(state="normal"))
                raise

        def success(result):
            self.x64_sync_button.configure(state="normal")
            copied, skipped, failed = result
            lines = [
                "UWP版からx64版へのデータコピーが完了しました。",
                f"コピー: {copied} / スキップ: {skipped} / 失敗: {len(failed)}",
            ]
            lines.extend(f"失敗: {item}" for item in failed[:5])
            self.show_info("\n".join(lines))

        self.run_background_task("UWP版のデータをコピー中...", work, success)

    def on_mcee_version_changed(self, value=None):
        """対象バージョン選択を config.json に保存します。"""
        selected = str(value or self.mcee_target_version_var.get() or MCEE_DEFAULT_VERSION).strip()
        if not selected:
            selected = MCEE_DEFAULT_VERSION
        self.config["mcee_target_version"] = selected
        save_config(self.config)

    def on_fetch_store_versions(self):
        """Microsoft Store 公式APIから配布中パッケージ一覧を取得して候補を更新します。"""
        if not is_windows_runtime():
            self.show_error("この機能は Windows 環境でのみ利用できます。")
            return

        def work():
            return fetch_store_mcee_packages(MCEE_STORE_PRODUCT_ID)

        def success(packages):
            self._store_packages_cache = list(packages or [])
            values = [MCEE_DEFAULT_VERSION, MCEE_LATEST_VERSION_OPTION]
            for pkg in self._store_packages_cache:
                ver = pkg.get("version") or ""
                if ver and ver not in values:
                    values.append(ver)
            current = str(self.mcee_target_version_var.get() or MCEE_DEFAULT_VERSION).strip()
            if current and current not in values:
                values.append(current)
            self.mcee_version_combo.configure(values=values)
            summary = "\n".join(
                f"・{pkg.get('version')} ({pkg.get('package_moniker')})"
                for pkg in self._store_packages_cache[:10]
            ) or "（見つかりませんでした）"
            self.show_info(
                f"Microsoft 公式 Store（{MCEE_STORE_PRODUCT_ID}）から取得しました。\n\n"
                f"{summary}\n\n"
                f"※ 既定値は {MCEE_DEFAULT_VERSION} 固定です。"
            )

        self.run_background_task(
            "Microsoft 公式 Store からバージョン一覧を取得中...",
            work,
            success,
            title="バージョン一覧の取得",
        )

    def _ensure_developer_mode_or_prompt(self):
        """開発者モードが有効か判定し、無効なら設定画面を開く案内を出します。"""
        if is_developer_mode_enabled():
            return True
        open_settings = messagebox.askyesno(
            APP_NAME,
            tr(
                "Windows の「開発者モード」が無効です。\n\n"
                "公式ストアの管理から外して自動アップデートを防ぐため、"
                "展開した AppX を Add-AppxPackage -Register でローカル登録する必要があります。\n\n"
                "Windows の「開発者向け」設定を開きますか？"
            ),
            icon="warning",
        )
        if open_settings:
            try:
                open_developer_mode_settings()
            except Exception as exc:
                self.show_error(f"設定画面を開けませんでした。\n{exc}")
        return False

    def on_install_local_appx(self):
        """ローカルの .appx / .msix / .appxbundle / .msixbundle を展開・開発者モード登録します。"""
        if not X64_FEATURES_ENABLED:
            return
        if not is_windows_runtime():
            self.show_error("この機能は Windows 環境でのみ利用できます。")
            return
        if not self._ensure_developer_mode_or_prompt():
            return
        selected = filedialog.askopenfilename(
            title=tr("Minecraft Education Edition の .appx / .appxbundle / .msixbundle を選択"),
            filetypes=[
                ("AppX / MSIX Package", "*.appx *.msix *.appxbundle *.msixbundle *.zip"),
                ("All files", "*.*"),
            ],
        )
        if not selected:
            return
        pkg_path = Path(selected)
        operation_label = "再インストール" if is_x64_installed() else "インストール"
        sha = compute_sha256(pkg_path)
        size = pkg_path.stat().st_size
        self._x64_after_download(
            pkg_path,
            sha,
            size,
            operation_label=operation_label,
            delete_archive_after=False,
            source="local_appx",
            version_hint=str(self.config.get("mcee_target_version", MCEE_DEFAULT_VERSION)),
            package_moniker=pkg_path.name,
            update_id="",
        )

    def on_install_x64(self):
        """既定のインストール操作: ローカルの .appx / .appxbundle / .msixbundle を選択して展開・登録します。"""
        if not X64_FEATURES_ENABLED:
            return
        self.on_install_local_appx()

    def on_install_from_store(self):
        """公式 Store 確認 → 開発者モード判定 → ダウンロード → 展開 → ストア解除・ローカル登録。"""
        if not X64_FEATURES_ENABLED:
            return
        if not is_windows_runtime():
            self.show_error("インストールは Windows 環境でのみ利用できます。")
            return
        if not self._ensure_developer_mode_or_prompt():
            return
        if not messagebox.askyesno(APP_NAME, tr(MCEE_OFFICIAL_INSTALL_NOTICE), icon="info"):
            return
        reinstall = is_x64_installed()
        if reinstall and not messagebox.askyesno(
            APP_NAME,
            tr("既に展開済みです。\n公式 Store から再取得して置き換えますか？\n（ワールド・パック等のデータは削除されません）"),
        ):
            return

        target_version = str(
            (self.mcee_target_version_var.get() if hasattr(self, "mcee_target_version_var") else None)
            or self.config.get("mcee_target_version", MCEE_DEFAULT_VERSION)
            or MCEE_DEFAULT_VERSION
        ).strip()
        self.config["mcee_target_version"] = target_version
        save_config(self.config)

        operation_label = "再インストール" if reinstall else "インストール"

        def lookup_work():
            return fetch_store_mcee_packages(MCEE_STORE_PRODUCT_ID)

        def lookup_success(packages):
            self._store_packages_cache = list(packages or [])
            if not packages:
                self.show_error(f"Microsoft 公式 Store（{MCEE_STORE_PRODUCT_ID}）からパッケージ情報を取得できませんでした。")
                return

            matched = None
            if target_version == MCEE_LATEST_VERSION_OPTION:
                matched = packages[0]
            else:
                for pkg in packages:
                    if _version_matches_target(pkg.get("version", ""), target_version):
                        matched = pkg
                        break

            if matched is None:
                available = ", ".join(pkg.get("version", "") for pkg in packages if pkg.get("version")) or "不明"
                use_latest = messagebox.askyesnocancel(
                    APP_NAME,
                    tr(
                        f"指定バージョン（{target_version}）は Microsoft Store の公式更新APIから直接見つかりませんでした。\n"
                        f"現在 Store API で公開されているバージョン: {available}\n\n"
                        "・［はい］: Store の最新バージョンを取得して展開・登録する\n"
                        "・［いいえ］: 手元の 26.32 の .appx / .appxbundle ファイルを選択する\n"
                        "・［キャンセル］: 中止する"
                    ),
                )
                if use_latest is None:
                    return
                if use_latest is False:
                    self.on_install_local_appx()
                    return
                matched = packages[0]

            self._download_store_package(matched, operation_label)

        self.run_background_task(
            "Microsoft 公式 Store からパッケージ情報を取得中...",
            lookup_work,
            lookup_success,
            title=f"公式Store版の{operation_label}",
        )

    def _download_store_package(self, package_info: dict, operation_label: str = "インストール"):
        save_dir = get_downloads_dir(self.config)
        update_id = package_info.get("update_id", "")
        revision = int(package_info.get("revision_number", 1))
        moniker = package_info.get("package_moniker", "")
        version_hint = package_info.get("version", "")
        fallback_name = f"{moniker}.msixbundle" if moniker else X64_ZIP_FALLBACK_NAME

        def work():
            locations = resolve_store_package_download_urls(update_id, revision)
            if not locations:
                raise RuntimeError("Microsoft 公式 CDN のダウンロードURLを取得できませんでした。")
            download_url = locations[0]["url"]
            last_percent = [-1]

            def report_progress(downloaded, total):
                percent = int(downloaded * 100 / total) if total > 0 else None
                if percent is not None and percent == last_percent[0]:
                    return
                last_percent[0] = percent if percent is not None else -1
                detail = (
                    f"{operation_label}中: ダウンロード {percent}% "
                    f"({format_size(downloaded)} / {format_size(total)})"
                    if percent is not None
                    else f"{operation_label}中: ダウンロード中（サイズ不明、{format_size(downloaded)}）"
                )
                self.root.after(
                    0, lambda value=percent, text=detail: self.update_progress_popup(value, text)
                )

            pkg_path = download_url_to_file(
                download_url, save_dir, fallback_name=fallback_name,
                progress_callback=report_progress,
            )
            return pkg_path, compute_sha256(pkg_path), pkg_path.stat().st_size

        def success(payload):
            pkg_path, sha, size = payload
            self.root.after(
                50,
                lambda: self.safe_call(
                    lambda: self._x64_after_download(
                        pkg_path,
                        sha,
                        size,
                        operation_label=operation_label,
                        delete_archive_after=True,
                        source="microsoft_store",
                        version_hint=version_hint,
                        package_moniker=moniker,
                        update_id=update_id,
                    )
                ),
            )

        self.run_background_task(
            f"{operation_label}中: ダウンロード 0%", work, success,
            title=f"公式Store版の{operation_label}", determinate=True,
        )

    def _x64_after_download(
        self,
        zip_path,
        sha,
        size,
        operation_label="インストール",
        delete_archive_after=True,
        source="microsoft_store",
        version_hint="",
        package_moniker="",
        update_id="",
    ):
        expected = str(self.config.get("x64_expected_sha256", "") or "").strip().lower()
        if expected and expected != sha.lower():
            if delete_archive_after:
                try:
                    Path(zip_path).unlink()
                except Exception:
                    pass
            self.show_error(
                "ダウンロードしたパッケージのSHA-256が、設定で固定した値と一致しません。\n"
                f"改ざんの可能性があるため、{operation_label}を中止しました。\n\n"
                f"期待値: {expected}\n実際の値: {sha}"
            )
            return
        source_label = "Microsoft 公式 Store" if source == "microsoft_store" else "ローカルパッケージ"
        message = (
            "パッケージの準備が完了しました。\n\n"
            f"取得元: {source_label}\n"
            f"サイズ: {format_size(size)}\nSHA-256:\n{sha}\n\n"
            "展開して AppxSignature.p7x を削除し、開発者モードでローカル登録しますか？"
        )
        if not messagebox.askyesno(APP_NAME, tr(message), icon="info"):
            self.show_info(f"{operation_label}を中止しました。\nファイル: {zip_path}")
            return

        def work():
            last_percent = [-1]

            def report_progress(percent):
                if percent == last_percent[0]:
                    return
                last_percent[0] = percent
                self.root.after(
                    0,
                    lambda value=percent: self.update_progress_popup(
                        value, f"{operation_label}中: 展開 {value}%"
                    ),
                )

            return extract_mcee_appx_package(Path(zip_path), progress_callback=report_progress)

        def success(result):
            _exe, manifest_version = result
            self.root.after(
                50,
                lambda: self.safe_call(
                    lambda: self._x64_after_extract(
                        zip_path,
                        sha,
                        size,
                        operation_label=operation_label,
                        delete_archive_after=delete_archive_after,
                        source=source,
                        version_hint=manifest_version or version_hint,
                        package_moniker=package_moniker,
                        update_id=update_id,
                    )
                ),
            )

        self.run_background_task(
            f"{operation_label}中: 展開 0%", work, success,
            title=f"公式Store版の{operation_label}", determinate=True,
        )

    def _x64_after_extract(
        self,
        zip_path,
        sha,
        size,
        operation_label="インストール",
        delete_archive_after=True,
        source="microsoft_store",
        version_hint="",
        package_moniker="",
        update_id="",
    ):
        if delete_archive_after:
            try:
                Path(zip_path).unlink()
            except Exception:
                pass

        manifest_path = get_x64_install_dir() / X64_APPX_MANIFEST_NAME
        dev_registered = False
        register_error = None

        appx_info = get_installed_mcee_appx_info()
        if appx_info and not appx_info.get("IsDevelopmentMode"):
            remove_store = messagebox.askyesno(
                APP_NAME,
                tr(
                    f"現在、Microsoft Store 管理版の Minecraft Education Edition（{appx_info.get('Version', '')}）が登録されています。\n\n"
                    "自動アップデートを停止してローカル展開版へ切り替えるため、\n"
                    "公式Store版の登録を解除（-PreserveRoamableApplicationData）して\n"
                    "開発者モードで再登録します。\n\n"
                    "続行しますか？"
                ),
                icon="warning",
            )
            if not remove_store:
                self._x64_finish(
                    sha, size, None, operation_label,
                    source=source, version=version_hint,
                    package_moniker=package_moniker, update_id=update_id,
                    developer_mode_registered=False,
                    register_note="Store版の登録解除をキャンセルしたため、ローカル登録はスキップしました。",
                )
                return

        def register_work():
            if appx_info and not appx_info.get("IsDevelopmentMode") and appx_info.get("PackageFullName"):
                unregister_mcee_appx_package(appx_info["PackageFullName"])
            register_mcee_loose_package(manifest_path)
            return True

        def register_success(_ok):
            self._x64_finish(
                sha, size, None, operation_label,
                source=source, version=version_hint,
                package_moniker=package_moniker, update_id=update_id,
                developer_mode_registered=True,
                register_note="開発者モードでローカル登録しました（Store管理外・自動更新なし）。",
            )

        def register_error_cb(err):
            self._x64_finish(
                sha, size, None, operation_label,
                source=source, version=version_hint,
                package_moniker=package_moniker, update_id=update_id,
                developer_mode_registered=False,
                register_note=f"ローカル登録に失敗しました: {err}",
            )

        self.run_background_task(
            f"{operation_label}中: 開発者モードでローカル登録しています...",
            register_work,
            register_success,
            title=f"公式Store版の{operation_label}",
            on_error=register_error_cb,
        )

    def _x64_finish(
        self,
        sha,
        size,
        copy_result,
        operation_label="インストール",
        source="microsoft_store",
        version="",
        package_moniker="",
        update_id="",
        developer_mode_registered=False,
        register_note="",
    ):
        try:
            write_x64_install_info(
                sha,
                size,
                copy_result is not None,
                version=version,
                package_moniker=package_moniker,
                update_id=update_id,
                source=source,
                developer_mode_registered=developer_mode_registered,
            )
        except Exception:
            pass
        lines = [f"{operation_label}が完了しました。"]
        if version:
            lines.append(f"バージョン: {version}")
        if register_note:
            lines.append(register_note)
        try:
            register_start_menu_shortcut()
            lines.append("スタートメニューに登録しました。")
        except Exception as exc:
            lines.append(f"スタートメニューへの登録に失敗しました: {exc}")
        if copy_result is not None:
            copied, skipped, failed = copy_result
            lines.append(f"UWP版のデータをコピーしました（コピー {copied} / スキップ {skipped} / 失敗 {len(failed)}）")
            for item in failed[:5]:
                lines.append(f"  失敗: {item}")
        apply_edition_from_config(self.config)
        self.show_info("\n".join(lines))
        self.rebuild_application()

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

        self.run_background_task("アップデートを確認中...", work, success)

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

    def on_download_directory_saved(self):
        """x64版インストーラーのダウンロード先を保存します。"""
        if hasattr(self, "download_dir_var"):
            self.config["download_dir"] = self.download_dir_var.get().strip() or "downloads"
        save_config(self.config)

    def on_open_config_folder(self):
        """config.json が保存されているフォルダを開きます。"""
        open_folder_in_explorer(APP_DIR)
