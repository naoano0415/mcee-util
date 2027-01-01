"""HomeMixin implementation."""

import subprocess

from .services import *


class HomeMixin:
    def build_home_tab(self, parent):
        """モダンなゲームランチャー風ホームと最近のワールドスライドショーを作ります。"""
        c = self.colors
        self.home_world_images = {}
        self.home_worlds = []
        self.home_world_index = 0
        self._home_transition_after_id = None
        container = tk.Frame(parent, bg=c["bg"])
        container.pack(fill="both", expand=True, padx=14, pady=12)

        masthead = tk.Frame(container, bg=c["bg"])
        masthead.pack(fill="x", pady=(0, 12))
        title_area = tk.Frame(masthead, bg=c["bg"])
        title_area.pack(side="left", fill="x", expand=True)
        tk.Label(
            title_area, text="MINECRAFT EDUCATION", bg=c["bg"], fg=c["accent"],
            font=(UI_FONT, 9, "bold"), anchor="w",
        ).pack(anchor="w")
        tk.Label(
            title_area, text="Minecraft Education Edition", bg=c["bg"], fg=c["fg"],
            font=(UI_FONT, 22, "bold"), anchor="w",
        ).pack(anchor="w", pady=(1, 0))
        self.home_status_label = tk.Label(
            title_area, text="", bg=c["bg"], fg=c["sub_fg"],
            font=(UI_FONT, 9), anchor="w",
        )
        self.home_status_label.pack(anchor="w", pady=(3, 0))
        self.home_path_label = tk.Label(
            title_area, text="", bg=c["bg"], fg=c["sub_fg"],
            font=(UI_FONT, 8), anchor="w",
        )
        self.home_path_label.pack(anchor="w", pady=(1, 0))

        self.home_edition_buttons = {}
        if X64_FEATURES_ENABLED:
            switch_row = tk.Frame(masthead, bg=c["bg"])
            switch_row.pack(side="right", anchor="n", padx=(8, 0), pady=(8, 0))
            for value, label_text in ((EDITION_AUTO, "自動"), (EDITION_UWP, "UWP版"), (EDITION_X64, "x64版")):
                button = ctk.CTkButton(
                    switch_row, text=tr(label_text), width=72, height=28, corner_radius=6,
                    bg_color=c["bg"], fg_color=c["card_bg"], hover_color=c["accent_soft"],
                    text_color=c["fg"], border_width=1, border_color=c["border"], font=(UI_FONT, 10),
                    command=lambda v=value: self.safe_call(lambda: self.on_home_edition_selected(v)),
                )
                button.pack(side="left", padx=3)
                self.home_edition_buttons[value] = button

        feature = ctk.CTkFrame(
            container, fg_color=c["card_bg"], bg_color=c["bg"],
            corner_radius=12, border_width=1, border_color=c["border"],
        )
        feature.pack(fill="both", expand=True)
        self.home_feature = feature
        feature.grid_columnconfigure(0, weight=3, uniform="home_feature")
        feature.grid_columnconfigure(1, weight=2, uniform="home_feature")
        feature.grid_rowconfigure(0, weight=1)

        artwork = tk.Frame(feature, bg="#17252B", highlightthickness=0)
        self.home_artwork = artwork
        artwork.grid(row=0, column=0, sticky="nsew", padx=(1, 0), pady=1)
        self.home_world_image_label = tk.Label(
            artwork, text="", bg="#17252B", fg="#FFFFFF",
            font=(UI_FONT, 13), justify="center",
        )
        self.home_world_transition_label = tk.Label(
            artwork, text="", bg="#17252B", fg="#FFFFFF",
            font=(UI_FONT, 13), justify="center",
        )
        self.home_world_image_label.place(x=0, y=0, relwidth=1, relheight=1)
        self.home_world_transition_label.place_forget()

        details = tk.Frame(feature, bg=c["card_bg"])
        self.home_details = details
        details.grid(row=0, column=1, sticky="nsew", padx=24, pady=24)
        tk.Label(
            details, text=tr("最近のワールド"), bg=c["card_bg"], fg=c["accent"],
            font=(UI_FONT, 9, "bold"), anchor="w",
        ).pack(anchor="w")
        self.home_world_name_label = tk.Label(
            details, text="", bg=c["card_bg"], fg=c["fg"],
            font=(UI_FONT, 22, "bold"), anchor="w", justify="left",
            wraplength=320,
        )
        self.home_world_name_label.pack(fill="x", anchor="w", pady=(8, 5))
        self.home_world_modified_label = tk.Label(
            details, text="", bg=c["card_bg"], fg=c["sub_fg"],
            font=(UI_FONT, 9), anchor="w",
        )
        self.home_world_modified_label.pack(anchor="w")
        self.home_world_tag = tk.Label(
            details, text=tr("最近プレイ"), bg=c["accent_soft"], fg=c["accent"],
            font=(UI_FONT, 8, "bold"), padx=9, pady=4,
        )
        self.home_world_tag.pack(anchor="w", pady=(10, 0))

        slide_controls = tk.Frame(details, bg=c["card_bg"])
        self.home_slide_controls = slide_controls
        slide_controls.pack(fill="x", pady=(20, 0))
        self.create_button(
            slide_controls, "前へ", lambda: self.show_home_world(-1),
            "normal", width=70,
        ).pack(side="left")
        self.home_world_position_label = tk.Label(
            slide_controls, text="", bg=c["card_bg"], fg=c["sub_fg"],
            font=(UI_FONT, 9), anchor="center",
        )
        self.home_world_position_label.pack(side="left", fill="x", expand=True)
        self.create_button(
            slide_controls, "次へ", lambda: self.show_home_world(1),
            "normal", width=70,
        ).pack(side="right")

        actions = tk.Frame(details, bg=c["card_bg"])
        self.home_actions = actions
        actions.pack(side="bottom", fill="x", pady=(18, 0))
        self.home_launch_button = ctk.CTkButton(
            actions, text="▶  " + tr("プレイ"), height=50, corner_radius=8,
            fg_color="#3C8527", hover_color="#2F6A1F", text_color="#FFFFFF",
            font=(UI_FONT, 16, "bold"),
            command=lambda: self.safe_call(self.on_home_launch),
        )
        self.home_launch_button.pack(fill="x", pady=(0, 7))
        action_row = tk.Frame(actions, bg=c["card_bg"])
        action_row.pack(fill="x")
        self.create_button(
            action_row, "フォルダ", lambda: self.open_home_world_folder(),
            "normal", width=76,
        ).pack(side="left", padx=(0, 4))
        self.create_button(
            action_row, "突破", lambda: self.safe_call(self.on_open_mcee_play),
            "normal", width=76,
        ).pack(side="left")
        self.create_button(
            action_row, "すべて表示", lambda: self.show_tab("world"),
            "normal", width=100,
        ).pack(side="right")

        self.home_recent_body = feature
        self._update_home_responsive_layout()

    def _update_home_responsive_layout(self):
        """Stack the featured world and controls when the window is especially narrow."""
        feature = getattr(self, "home_feature", None)
        if feature is None:
            return
        narrow = self.root.winfo_width() <= 700
        stacked = narrow and self.root.winfo_height() >= 500
        layout = (narrow, stacked)
        if getattr(self, "_home_layout_state", None) == layout:
            return
        self._home_layout_state = layout
        if stacked:
            feature.grid_columnconfigure(0, weight=1, uniform="home_feature")
            feature.grid_columnconfigure(1, weight=0, uniform="home_feature")
            feature.grid_rowconfigure(0, weight=3)
            feature.grid_rowconfigure(1, weight=2)
            self.home_artwork.configure(height=140)
            self.home_artwork.grid_propagate(False)
            self.home_details.grid_configure(
                row=1, column=0, sticky="nsew", padx=14, pady=12,
            )
            self.home_world_name_label.configure(font=(UI_FONT, 16, "bold"), wraplength=420)
        else:
            feature.grid_columnconfigure(0, weight=3, uniform="home_feature")
            feature.grid_columnconfigure(1, weight=2, uniform="home_feature")
            feature.grid_rowconfigure(0, weight=1)
            feature.grid_rowconfigure(1, weight=0)
            self.home_artwork.configure(height=0)
            self.home_artwork.grid_propagate(True)
            self.home_details.grid_configure(
                row=0, column=1, sticky="nsew",
                padx=10 if narrow else 24, pady=10 if narrow else 24,
            )
            self.home_world_name_label.configure(
                font=(UI_FONT, 14 if narrow else 22, "bold"),
                wraplength=200 if narrow else 320,
            )
        self.home_slide_controls.pack_configure(pady=(10, 0) if narrow else (20, 0))
        self.home_actions.pack_configure(pady=(10, 0) if narrow else (18, 0))

    def on_open_mcee_play(self):
        """起動フォルダにあるmcee_play.exeを別プロセスで開きます。"""
        executable = APP_DIR / "mcee_play.exe"
        if not executable.is_file():
            raise FileNotFoundError(f"mcee_play.exe が見つかりません。\n{executable}")
        subprocess.Popen([str(executable)], cwd=str(APP_DIR), close_fds=True)

    def refresh_home(self, load_recent=True):
        """ホーム画面の状態（版・起動ボタン・最近のワールド）を更新します。"""
        if not hasattr(self, "home_status_label"):
            return
        c = self.colors
        active = get_active_edition()
        setting = self.config.get("mcee_edition", EDITION_AUTO)

        status = "x64版  ·  インストール済み" if (X64_FEATURES_ENABLED and active == EDITION_X64) else "UWP版（Microsoft Store版）"
        self.home_status_label.configure(text=tr(status))
        try:
            self.home_path_label.configure(text=tr("データの保存先: ") + str(get_com_mojang_dir()))
        except Exception:
            self.home_path_label.configure(text="")

        for value, button in self.home_edition_buttons.items():
            selected = (value == setting) or (
                setting not in (EDITION_AUTO, EDITION_UWP, EDITION_X64) and value == EDITION_AUTO
            )
            if selected:
                button.configure(
                    fg_color=c["accent"], hover_color=c["accent"],
                    text_color=self._contrast_text(c["accent"]), border_width=0,
                )
            else:
                button.configure(
                    fg_color=c["card_bg"], hover_color=c["accent_soft"],
                    text_color=c["fg"], border_width=1,
                )

        if load_recent:
            self.refresh_home_recent()

    def refresh_home_recent(self):
        """最近のワールドをスライドショーに読み込みます。"""
        body = getattr(self, "home_recent_body", None)
        if body is None:
            return
        try:
            worlds = list_recent_worlds(5)
        except Exception:
            worlds = []

        previous_folder = None
        if self.home_worlds and self.home_world_index < len(self.home_worlds):
            previous_folder = self.home_worlds[self.home_world_index].get("folder")
        self.home_worlds = worlds
        self.home_world_images = {}
        if previous_folder is not None:
            self.home_world_index = next(
                (i for i, world in enumerate(worlds) if world.get("folder") == previous_folder),
                0,
            )
        else:
            self.home_world_index = 0
        self.show_home_world(0, reschedule=True)

    def show_home_world(self, offset=0, reschedule=False):
        """指定方向へスライドを切り替え、一定時間後の自動切り替えを予約します。"""
        if not hasattr(self, "home_world_name_label"):
            return
        self._cancel_home_world_transition()
        worlds = self.home_worlds
        if worlds:
            self.home_world_index = (self.home_world_index + offset) % len(worlds)
            world = worlds[self.home_world_index]
            self.home_world_name_label.configure(text=world.get("name") or tr("ワールド"))
            self.home_world_modified_label.configure(text=tr("最終更新: ") + world.get("modified", ""))
            image = self._load_home_world_image(world.get("icon"))
            self._set_home_world_image(image, animate=bool(offset and image is not None))
            self.home_world_position_label.configure(
                text=f"{self.home_world_index + 1:02d}  /  {len(worlds):02d}"
            )
        else:
            self.home_world_name_label.configure(text=tr("冒険を始めよう"))
            self.home_world_modified_label.configure(text=tr("ワールドがまだありません。［ワールド］から読み込めます。"))
            self.home_world_position_label.configure(text="")
            self.home_world_images["current"] = None
            self.home_world_image_label.configure(
                image="", text=tr("最近プレイしたワールドが\nここに表示されます。"),
            )
            self.home_world_transition_label.place_forget()

        if reschedule:
            self._schedule_home_slideshow()

    def _cancel_home_world_transition(self):
        after_id = getattr(self, "_home_transition_after_id", None)
        if after_id is not None:
            try:
                self.root.after_cancel(after_id)
            except tk.TclError:
                pass
            self._home_transition_after_id = None
        current = getattr(self, "home_world_image_label", None)
        incoming = getattr(self, "home_world_transition_label", None)
        if current is not None:
            current.place_configure(x=0, y=0, relwidth=1, relheight=1)
        if incoming is not None:
            incoming.place_forget()
            incoming.configure(image="", text="")
        old_image = self.home_world_images.pop("transition_old", None)
        if old_image is not None:
            self.home_world_images["current"] = old_image

    def _set_home_world_image(self, image, animate=False):
        current = self.home_world_image_label
        incoming = self.home_world_transition_label
        previous_image = self.home_world_images.get("current")
        self.home_world_images["current"] = image
        if image is None:
            current.configure(image="", text="WORLD")
            incoming.place_forget()
            return
        if not animate or current.cget("image") == "":
            current.configure(image=image, text="")
            incoming.place_forget()
            return

        self.home_world_images["transition_old"] = previous_image
        incoming.configure(image=image, text="")
        incoming.place(x=0, y=0, relwidth=1, relheight=1)
        incoming.lift()
        current.lift()
        width = max(1, self.home_artwork.winfo_width())
        direction = 1 if self.home_world_index % 2 else -1
        incoming.place_configure(x=direction * width)
        incoming.lift()
        steps = 10

        def animate_step(step=0):
            progress = min(1.0, step / steps)
            current.place_configure(x=int(-direction * width * progress))
            incoming.place_configure(x=int(direction * width * (1.0 - progress)))
            if step >= steps:
                current.configure(image="", text="")
                current.place_forget()
                self.home_world_image_label, self.home_world_transition_label = incoming, current
                self.home_world_images.pop("transition_old", None)
                self._home_transition_after_id = None
                return
            self._home_transition_after_id = self.root.after(
                16, lambda: animate_step(step + 1),
            )

        animate_step()

    def _load_home_world_image(self, icon_path):
        """ワールド画像を横長のスライド表示向けに切り抜きます。"""
        if not icon_path:
            return None
        if not HAS_PILLOW:
            return self.load_world_icon_thumbnail(icon_path, size=360)
        try:
            with Image.open(icon_path) as source:
                image = source.convert("RGB")
            target_width, target_height = 480, 360
            source_ratio = image.width / image.height
            target_ratio = target_width / target_height
            if source_ratio > target_ratio:
                crop_width = int(image.height * target_ratio)
                left = (image.width - crop_width) // 2
                image = image.crop((left, 0, left + crop_width, image.height))
            else:
                crop_height = int(image.width / target_ratio)
                top = (image.height - crop_height) // 2
                image = image.crop((0, top, image.width, top + crop_height))
            resampling = getattr(Image, "Resampling", Image).LANCZOS
            image = image.resize((target_width, target_height), resampling)
            return ImageTk.PhotoImage(image)
        except Exception:
            return None

    def open_home_world_folder(self):
        """現在表示中のワールドフォルダをエクスプローラーで開きます。"""
        if not self.home_worlds:
            return
        open_folder_in_explorer(self.home_worlds[self.home_world_index]["folder"])

    def _schedule_home_slideshow(self):
        """ホーム表示中だけ一定間隔でスライドを進めます。"""
        if getattr(self, "_home_slideshow_after_id", None):
            try:
                self.root.after_cancel(self._home_slideshow_after_id)
            except Exception:
                pass

        def advance():
            self._home_slideshow_after_id = None
            try:
                if self.tab_home.winfo_ismapped() and len(self.home_worlds) > 1:
                    self.show_home_world(1)
                if self.tab_home.winfo_exists():
                    self._schedule_home_slideshow()
            except tk.TclError:
                pass

        self._home_slideshow_after_id = self.root.after(6500, advance)

    def on_home_launch(self):
        """ホームの起動ボタン。連打による多重起動を避けるため、数秒だけ無効化します。"""
        self.on_launch_minecraft()
        try:
            self.home_launch_button.configure(state="disabled", text=tr("起動中..."))
            self.root.after(4000, self._reset_home_launch_button)
        except Exception:
            pass

    def _reset_home_launch_button(self):
        try:
            if self.home_launch_button.winfo_exists():
                self.home_launch_button.configure(state="normal", text="▶  " + tr("プレイ"))
        except Exception:
            pass

    def on_home_edition_selected(self, value):
        """ホームの版切り替え。x64版が未インストールの場合はインストールを案内します。"""
        if not X64_FEATURES_ENABLED:
            return
        if value == EDITION_X64 and not is_x64_installed():
            if messagebox.askyesno(APP_NAME, tr("x64版はまだインストールされていません。\nインストールしますか？")):
                self.on_install_x64()
            return
        if value == self.config.get("mcee_edition", EDITION_AUTO):
            return
        self.apply_edition_choice(value)

    def apply_edition_choice(self, value):
        """使用する版を保存し、UI全体を再構築して反映します。成功すると True。"""
        if not X64_FEATURES_ENABLED:
            return False
        if value == EDITION_X64 and not is_x64_installed():
            self.show_error("x64版がインストールされていません。\n先に［インストール］を実行してください。")
            return False
        self.config["mcee_edition"] = value
        save_config(self.config)
        apply_edition_from_config(self.config)
        try:
            ensure_all_dirs()
        except Exception:
            pass
        self.rebuild_application()
        return True
