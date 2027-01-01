"""World management UI mixin."""

from .services import *


class WorldMixin:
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
        self.create_button(
            actions, "更新",
            lambda: self.safe_call(lambda: self.refresh_world_list(recalculate_sizes=True)),
            "normal", width=62,
        ).pack(side="left", padx=(0, 4))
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

    def refresh_world_list(self, recalculate_sizes=False):
        """ワールド一覧を更新します。"""
        if not hasattr(self, "world_state") or self.world_state.get("tree") is None:
            return
        tree = self.world_state["tree"]
        for item in tree.get_children():
            tree.delete(item)
        if not hasattr(self, "_world_icon_images"):
            self._world_icon_images = {}
        self._world_icon_images = {}
        if not hasattr(self, "_world_size_cache"):
            self._world_size_cache = {}
            self._world_size_pending = set()
        q = (self.world_state["search_var"].get() or "").lower().strip()
        ensure_dir(get_minecraft_worlds_dir())
        worlds = list_worlds_in_dir(get_minecraft_worlds_dir(), calculate_size=False)
        if recalculate_sizes:
            for info in worlds:
                self._world_size_cache.pop(str(info["folder"]), None)
        shown_count = 0
        worlds_to_measure = []
        for info in worlds:
            world_key = str(info["folder"])
            size = self._world_size_cache.get(world_key)
            info["size"] = size or "計算中..."
            haystack = " ".join([info["name"], info["folder_name"], info["modified"], info["size"]]).lower()
            if q and q not in haystack:
                continue
            thumb = self.load_world_icon_thumbnail(info.get("icon"), size=44)
            iid = world_key
            self._world_icon_images[iid] = thumb
            tree.insert("", "end", iid=iid, image=thumb, values=(info["name"], info["folder_name"], info["modified"], info["size"]))
            shown_count += 1
            if size is None and world_key not in self._world_size_pending:
                worlds_to_measure.append((world_key, info["folder"]))
        if self.world_state.get("count_label"):
            self.world_state["count_label"].configure(text=tr(f"{shown_count} / {len(worlds)} 件"))
        if shown_count == 0:
            message = tr("検索条件に一致するワールドはありません" if q else "ワールドはありません。［＋ インポート］から追加できます")
            tree.insert("", "end", iid="__empty_world", values=(message, "", "", ""), tags=("empty",))
        self.update_context_buttons(tree, self.world_state.get("action_buttons"))
        self.update_world_details()
        for world_key, _ in worlds_to_measure:
            self._world_size_pending.add(world_key)
        if worlds_to_measure:
            self._measure_world_sizes(worlds_to_measure)
        if hasattr(self, "home_recent_body"):
            self.refresh_home_recent()

    def _measure_world_sizes(self, worlds):
        def worker():
            sizes = [
                (world_key, format_size(folder_size_bytes(folder)))
                for world_key, folder in worlds
            ]

            def finish():
                for world_key, size in sizes:
                    self._world_size_cache[world_key] = size
                    self._world_size_pending.discard(world_key)
                try:
                    if self.world_state["tree"].winfo_exists():
                        self.refresh_world_list()
                except (KeyError, tk.TclError):
                    return

            try:
                self.root.after(0, finish)
            except tk.TclError:
                pass

        threading.Thread(target=worker, daemon=True).start()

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

        archive_path = Path(file_path)

        def report_progress(percent):
            self.root.after(
                0,
                lambda value=percent: self.update_progress_popup(
                    value, f"ワールドを展開・インポート中: {value}%"
                ),
            )

        def work():
            return import_mcworld(archive_path, progress_callback=report_progress)

        def success(destination):
            self.refresh_world_list(recalculate_sizes=True)
            self.show_info(f"ワールドをインポートしました。\n{destination}")

        self.run_background_task(
            "ワールドを展開・インポート中...", work, success,
            title="ワールドのインポート", determinate=True,
        )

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
        self.refresh_world_list(recalculate_sizes=True)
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
