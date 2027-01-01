"""PacksMixin implementation."""

from .services import *


class PacksMixin:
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
        ttk.Label(
            title_area, text="PNGを複数追加し、Ctrl / Shift で選んだスキンに同じマントを設定できます。",
            style="CardSub.TLabel",
        ).pack(anchor="w")

        actions = ttk.Frame(toolbar, style="Toolbar.TFrame")
        actions.pack(side="right")
        self.create_button(actions, "＋ スキン追加", lambda: self.safe_call(self.on_add_skin), "accent", width=112).pack(side="left", padx=(0, 4))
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
        search_entry = ttk.Entry(search_frame, textvariable=self.skin_search_var, font=(UI_FONT, 10))
        search_entry.pack(side="left", fill="x", expand=True)
        search_entry.bind("<Escape>", lambda event: self.skin_search_var.set(""))
        self.create_button(search_frame, "クリア", lambda: self.skin_search_var.set(""), "normal", width=62).pack(side="left", padx=(6, 0))
        self.skin_count_label = ttk.Label(search_frame, text="", style="CardSub.TLabel")
        self.skin_count_label.pack(side="right", padx=(8, 0))

        bulk_outer, bulk_frame = self.create_surface(parent, padding=(8, 5), radius=6, border_width=1)
        bulk_outer.pack(fill="x", padx=0, pady=(0, 6))
        self.skin_selection_label = ttk.Label(bulk_frame, text=tr("スキンを選択してください"), style="CardSub.TLabel")
        self.skin_selection_label.pack(side="left", fill="x", expand=True)
        self.skin_cape_button = self.create_button(
            bulk_frame, "選択したスキンにマントを設定",
            lambda: self.safe_call(self.on_set_cape_for_selected_skins), "accent", width=190,
        )
        self.skin_cape_button.pack(side="left", padx=(4, 0))
        self.skin_clear_cape_button = self.create_button(
            bulk_frame, "マントを解除",
            lambda: self.safe_call(self.on_clear_cape_for_selected_skins), "normal", width=100,
        )
        self.skin_clear_cape_button.pack(side="left", padx=(4, 0))
        self.skin_clear_selection_button = self.create_button(
            bulk_frame, "選択解除", self.skin_tree_clear_selection,
            "normal", width=76,
        )
        self.skin_clear_selection_button.pack(side="left", padx=(4, 0))

        list_outer, list_frame = self.create_surface(parent, padding=(2, 2), radius=6, border_width=0)
        list_outer.pack(fill="both", expand=True)

        columns = ("name", "model", "texture", "cape")
        self.skin_tree = ttk.Treeview(list_frame, columns=columns, show="tree headings", selectmode="extended", height=10)
        self.skin_tree.heading("#0", text="")
        self.skin_tree.heading("name", text=tr('スキン名'))
        self.skin_tree.heading("model", text=tr('腕幅'))
        self.skin_tree.heading("texture", text=tr('テクスチャファイル'))
        self.skin_tree.heading("cape", text=tr('マント'))
        self.skin_tree.column("#0", width=64, anchor="center", stretch=False)
        self.skin_tree.column("name", width=220, anchor="w")
        self.skin_tree.column("model", width=90, anchor="center")
        self.skin_tree.column("texture", width=280, anchor="w")
        self.skin_tree.column("cape", width=180, anchor="w")
        self.make_tree_sortable(self.skin_tree, columns)
        self.skin_tree.pack(side="left", fill="both", expand=True)
        self.skin_tree.bind("<<TreeviewSelect>>", lambda e: self.on_skin_selection_changed())
        self.skin_tree.bind("<Double-1>", lambda e: self.safe_call(self.on_edit_skin))
        self.skin_tree.bind("<Button-3>", self.show_skin_context_menu)
        self.skin_tree.bind("<Button-2>", self.show_skin_context_menu)

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.skin_tree.yview)
        self.skin_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.on_skin_selection_changed()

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
            cape = skin.get("cape", "")
            geometry = skin.get("geometry", "geometry.humanoid.custom")
            model_label = "Alex/細腕" if geometry == "geometry.humanoid.customSlim" else "Steve/標準"
            if q and q not in name.lower() and q not in texture.lower() and q not in model_label.lower():
                continue
            thumb = self._load_skin_face_thumbnail(pack_dir / texture, size=44) if texture else None
            iid = f"skin_{idx}"
            if thumb is not None:
                self._skin_thumb_images[iid] = thumb
            self.skin_tree.insert("", "end", iid=iid, image=thumb if thumb is not None else "", values=(name, model_label, texture, cape))
            shown_count += 1
        if hasattr(self, "skin_count_label"):
            self.skin_count_label.configure(text=tr(f"{shown_count} / {total_count} 件"))
        if shown_count == 0:
            message = tr("検索条件に一致するスキンはありません" if q else "まだスキンがありません。［＋ 追加］から登録できます")
            self.skin_tree.insert("", "end", iid="__empty_skin", values=(message, ""), tags=("empty",))
        self.on_skin_selection_changed()

    def skin_tree_clear_selection(self):
        if hasattr(self, "skin_tree"):
            self.skin_tree.selection_remove(self.skin_tree.selection())

    def _selected_skin_textures(self):
        """Return texture filenames from selected non-placeholder skin rows."""
        selected = []
        for iid in self.skin_tree.selection():
            if iid.startswith("__empty_"):
                continue
            values = self.skin_tree.item(iid, "values")
            if len(values) > 2 and values[2]:
                selected.append(str(values[2]))
        return selected

    def on_skin_selection_changed(self):
        selected = self._selected_skin_textures()
        self.skin_selection_label.configure(
            text=tr(f"{len(selected)} 件選択中。Ctrl / Shift で複数選択できます。")
            if selected else tr("スキンを選択してください（Ctrl / Shift で複数選択）")
        )
        self.set_buttons_enabled([self.skin_delete_button, self.skin_cape_button, self.skin_clear_cape_button], bool(selected))
        self.set_buttons_enabled([self.skin_edit_button], len(selected) == 1)

    def on_set_cape_for_selected_skins(self):
        textures = self._selected_skin_textures()
        if not textures:
            return
        path = filedialog.askopenfilename(
            title=tr(f"選択した {len(textures)} 件のスキンに設定するマント画像"),
            filetypes=[("PNG画像", "*.png")],
        )
        if not path:
            return
        updated = set_cape_for_skins(textures, path)
        self.refresh_skin_list()
        self.show_info(f"{updated} 件のスキンにマントを設定しました。")

    def on_clear_cape_for_selected_skins(self):
        textures = self._selected_skin_textures()
        if not textures:
            return
        if not self.ask_yes_no(f"選択した {len(textures)} 件のスキンからマント設定を解除しますか？"):
            return
        updated = set_cape_for_skins(textures)
        self.refresh_skin_list()
        self.show_info(f"{updated} 件のスキンからマント設定を解除しました。")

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

    def _ask_skin_name_and_geometry(self, default_name, current_geometry="geometry.humanoid.custom", current_cape=None):
        """スキン表示名・腕幅・任意のマントを取得します。"""
        result = {"ok": False, "name": None, "geometry": None, "cape": None}
        dialog = tk.Toplevel(self.root)
        dialog.title(tr("スキン情報"))
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.configure(bg=self.colors["card_bg"])

        name_var = tk.StringVar(value=default_name)
        geometry_var = tk.StringVar(
            value=current_geometry if current_geometry in ("geometry.humanoid.custom", "geometry.humanoid.customSlim") else "geometry.humanoid.custom"
        )
        cape_path = {"value": str(current_cape) if current_cape else None}
        cape_label_var = tk.StringVar(value=Path(current_cape).name if current_cape else tr("未設定"))

        body = ttk.Frame(dialog, style="Surface.TFrame", padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=tr('スキン名'), style="CardSub.TLabel").pack(anchor="w")
        name_entry = ttk.Entry(body, textvariable=name_var, font=(UI_FONT, 9), width=32)
        name_entry.pack(fill="x", pady=(2, 10))
        ttk.Label(body, text=tr('腕幅'), style="CardSub.TLabel").pack(anchor="w")
        ttk.Radiobutton(body, text=tr('Steve / 標準腕'), variable=geometry_var, value="geometry.humanoid.custom").pack(anchor="w", pady=(2, 0))
        ttk.Radiobutton(body, text=tr('Alex / 細腕'), variable=geometry_var, value="geometry.humanoid.customSlim").pack(anchor="w", pady=(2, 8))
        ttk.Label(body, text=tr('マント（任意のPNG）'), style="CardSub.TLabel").pack(anchor="w")
        cape_row = ttk.Frame(body, style="Surface.TFrame")
        cape_row.pack(fill="x", pady=(2, 8))
        ttk.Label(cape_row, textvariable=cape_label_var, style="CardSub.TLabel").pack(side="left", fill="x", expand=True)

        def choose_cape():
            path = filedialog.askopenfilename(
                parent=dialog,
                title=tr("マント画像を選択してください"),
                filetypes=[("PNG画像", "*.png")],
            )
            if path:
                cape_path["value"] = path
                cape_label_var.set(Path(path).name)

        def clear_cape():
            cape_path["value"] = ""
            cape_label_var.set(tr("未設定"))

        self.create_button(cape_row, "選択", choose_cape, "normal", width=58).pack(side="left", padx=(4, 0))
        self.create_button(cape_row, "解除", clear_cape, "normal", width=58).pack(side="left", padx=(4, 0))

        buttons = ttk.Frame(body, style="Surface.TFrame")
        buttons.pack(fill="x")

        def on_ok():
            result["ok"] = True
            result["name"] = (name_var.get() or default_name).strip() or default_name
            result["geometry"] = geometry_var.get()
            result["cape"] = cape_path["value"]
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
            return None, None, None
        if not result["ok"]:
            return None, None, None
        return result["name"], result["geometry"], result["cape"]

    def on_add_skin(self):
        """PNGスキンを1つまたは複数選択してパックへ追加します。"""
        file_paths = filedialog.askopenfilenames(
            title=tr("追加するPNGスキンを選択してください（複数選択できます）"),
            filetypes=[("PNG画像", "*.png")],
        )
        if not file_paths:
            return
        png_paths = [Path(file_path) for file_path in file_paths]
        if any(path.suffix.lower() != ".png" for path in png_paths):
            self.show_error("PNG形式のファイルを選択してください。")
            return
        if len(png_paths) > 1:
            entries = add_skins_to_pack(png_paths)
            self.refresh_skin_list()
            self.show_info(
                f"{len(entries)} 件のスキンを追加しました。\n"
                "ファイル名をスキン名に設定し、Steve / 標準腕モデルを使用しています。\n"
                "追加後に複数選択して、マントをまとめて設定できます。"
            )
            return

        png_path = png_paths[0]
        name, geometry, cape = self._ask_skin_name_and_geometry(png_path.stem)
        if name is None:
            return
        entry = add_skin_to_pack(png_path, display_name=name, geometry=geometry, cape_path=cape)
        self.refresh_skin_list()
        self.show_info(f"スキンを追加しました。\n\n名前: {entry.get('localization_name')}\n腕幅: {'Alex/細腕' if geometry == 'geometry.humanoid.customSlim' else 'Steve/標準'}")

    def on_edit_skin(self):
        """選択したスキンの表示名と腕幅モデルを変更します。"""
        selection = self.skin_tree.selection()
        if not selection:
            self.show_error("編集するスキンを選択してください。")
            return
        if len(self._selected_skin_textures()) != 1:
            self.show_info("名前や腕幅を編集するときは、スキンを1件だけ選択してください。複数選択ではマントを一括設定できます。")
            return
        values = self.skin_tree.item(selection[0], "values")
        if len(values) < 3:
            self.show_error("選択したスキン情報を取得できませんでした。")
            return
        current_name, _, texture = values[0], values[1], values[2]
        data = load_skins_json()
        current_geometry = "geometry.humanoid.custom"
        current_cape = None
        for s in data.get("skins", []):
            if s.get("texture") == texture:
                current_geometry = s.get("geometry", current_geometry)
                current_cape = s.get("cape")
                break
        name, geometry, cape = self._ask_skin_name_and_geometry(
            current_name, current_geometry,
            str(get_custom_skin_pack_dir() / current_cape) if current_cape else None,
        )
        if name is None:
            return
        if edit_skin_metadata(texture, name, geometry, cape_texture=cape):
            self.refresh_skin_list()
            self.show_info("スキン情報を更新しました。")
        else:
            self.show_error("skins.json 内の対象スキンを見つけられませんでした。")

    def on_remove_skin(self):
        """選択中のスキンをまとめて削除します。"""
        selected = self._selected_skin_textures()
        if not selected:
            self.show_error("削除するスキンを一覧から選択してください。")
            return

        if len(selected) == 1:
            values = self.skin_tree.item(self.skin_tree.selection()[0], "values")
            description = f"スキン「{values[0]}」を削除します。よろしいですか？"
        else:
            description = f"選択した {len(selected)} 件のスキンをまとめて削除します。よろしいですか？"
        if not self.ask_yes_no(description):
            return

        removed = remove_skins_from_pack(selected)
        self.refresh_skin_list()
        if removed:
            self.show_info(f"{removed} 件のスキンを削除しました。")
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
        iid = self.skin_tree.identify_row(event.y)
        if not iid:
            return
        if iid not in self.skin_tree.selection():
            self.skin_tree.selection_set(iid)
            self.skin_tree.focus(iid)
        self.on_skin_selection_changed()
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label=tr("名前/腕幅を変更（1件）"), command=lambda: self.safe_call(self.on_edit_skin))
        menu.add_command(label=tr("選択したスキンにマントを設定"), command=lambda: self.safe_call(self.on_set_cape_for_selected_skins))
        menu.add_command(label=tr("選択したスキンのマントを解除"), command=lambda: self.safe_call(self.on_clear_cape_for_selected_skins))
        menu.add_command(label=tr("PNGファイルを開く"), command=lambda: self.safe_call(self.on_open_selected_skin_file))
        menu.add_separator()
        menu.add_command(label=tr("削除"), command=lambda: self.safe_call(self.on_remove_skin))
        menu.add_separator()
        menu.add_command(label=tr("スキンパック保存先を開く"), command=lambda: self.safe_call(self.on_open_skin_folder))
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

        def report_progress(phase, archive_path):
            last_percent = [-1]

            def callback(percent):
                if percent == last_percent[0]:
                    return
                last_percent[0] = percent
                self.root.after(
                    0,
                    lambda value=percent, name=archive_path.name: self.update_progress_popup(
                        value, f"{phase}: {name} ({value}%)"
                    ),
                )

            return callback

        def preview_work():
            previews = []
            for index, archive_path in enumerate(archive_paths, start=1):
                callback = report_progress(f"内容を確認中 {index}/{len(archive_paths)}", archive_path)
                previews.append((archive_path, preview_mcpack_or_mcaddon(
                    archive_path, progress_callback=callback,
                )))
            return previews

        def preview_success(all_previews):
            lines = [f"選択ファイル数: {len(archive_paths)}", "", "含まれるパック:"]
            for archive_path, preview in all_previews:
                lines.extend(["", f"ファイル: {archive_path.name}"])
                for item in preview:
                    module_type = item.get("module_type")
                    kind_label = "リソース" if module_type == "resources" else "ビヘイビア" if module_type == "data" else f"不明({module_type})"
                    source = item.get("source_archive", archive_path.name)
                    lines.append(f"- [{kind_label}] {item.get('name')}  v{item.get('version')}  ({source})")
            lines.extend(["", "この内容をまとめてインストールしますか？"])
            if not self.ask_yes_no("\n".join(lines)):
                return

            def start_install():
                def install_work():
                    installed = []
                    skipped = []
                    errors = []
                    for index, (archive_path, _preview) in enumerate(all_previews, start=1):
                        callback = report_progress(
                            f"展開・インストール中 {index}/{len(all_previews)}", archive_path,
                        )
                        try:
                            results = install_mcpack_or_mcaddon(
                                archive_path, progress_callback=callback,
                            )
                            for result in results:
                                result = dict(result)
                                result["source_archive"] = archive_path.name
                                (installed if result.get("installed") else skipped).append(result)
                        except Exception as error:
                            errors.append((archive_path.name, str(error)))
                    return installed, skipped, errors

                def install_success(result):
                    installed, skipped, errors = result
                    self.refresh_pack_list("resource")
                    self.refresh_pack_list("behavior")
                    msg_lines = ["読み込みが完了しました。", ""]
                    if installed:
                        msg_lines.append("インストール済み:")
                        for item in installed:
                            kind = "リソース" if item.get("module_type") == "resources" else "ビヘイビア" if item.get("module_type") == "data" else "不明"
                            msg_lines.append(f"- [{kind}] {item.get('name')} ({item.get('source_archive')})")
                    if skipped:
                        msg_lines.extend(["", "スキップ:"])
                        msg_lines.extend(
                            f"- {item.get('name')} (type={item.get('module_type')}, {item.get('source_archive')})"
                            for item in skipped
                        )
                    if errors:
                        msg_lines.extend(["", "エラー:"])
                        msg_lines.extend(f"- {filename}: {detail}" for filename, detail in errors)
                    self.show_info("\n".join(msg_lines))

                self.run_background_task(
                    "展開・インストール中...", install_work, install_success,
                    title="パックのインストール", determinate=True,
                )

            self.root.after(50, start_install)

        self.run_background_task(
            "パックの内容を確認中...", preview_work, preview_success,
            title="パックのインストール", determinate=True,
        )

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
