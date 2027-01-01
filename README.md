# MCEE Util v2.0

Windows 向けの **Minecraft Education Edition（UWP版 / x64版）** 用オールインワン管理ユーティリティです。  
ランチャー、スキン・リソースパック・ビヘイビアパック・ワールド管理に加え、v2.0 では **WebView ベースのモダン UI** と **UWP版 DLL Mod ローダー & Fabric ModMenu 風 Mod 管理 UI（ModMenu API v3）** を搭載しました。

---

## 主な機能

- **ホーム / ランチャー**
  - UWP版 / x64版 Minecraft Education の検出・切り替え・起動
  - 最近のワールドをスライド表示するヒーローカードとクイック統計
- **スキン / リソースパック / ビヘイビアパック管理**
  - 一覧表示・検索・ソート・有効/無効・削除・フォルダ表示
  - `.mcpack` / `.mcaddon` の関連付けインポート対応
- **ワールド管理**
  - ワールド一覧・インポート・エクスポート・サムネイル表示
- **Mod 管理（v2.0 新機能）**
  - **Fabric ModMenu 風の 2 カラム UI**（アイコンタイル付きリスト、検索・絞り込み・ソート `A-Z / Z-A / 有効順`、概要タブ／設定タブ切替、下部 `Mods フォルダを開く` / `+ DLL追加` バー）
  - **ModMenu API v1 / v2 / v3** 対応の隔離ホスト実行（DLL ロック回避・クラッシュ分離）
  - Mod カタログ検索・ワンクリックダウンロード・直接 URL ダウンロード・更新通知
  - スタートメニュー / デスクトップ / タスクバー固定用ショートカット登録
  - Mod 入り起動（`launch_minecraft_with_mods`）
- **設定**
  - ライト / ダークテーマ切替、言語切替（日本語 / 英語）、エディション設定、更新確認（`updater.exe` 連携）

---

## ModMenu API v3（Mod 開発者向け）

UWP版 Minecraft Education 向け DLL Mod から、MCEE Util 上の設定画面を定義できます。  
EducationDLL ModMenu API v1 / v2 と ABI 互換性を保ちつつ、JSON スキーマ・プリセット・コマンドブリッジ・カスタム HTML ブロックなどを拡張しています。

- ヘッダーファイル: [`include/edu_mod_api.h`](include/edu_mod_api.h)
- 完全ドキュメント: [`docs/MODMENU_API_V3.md`](docs/MODMENU_API_V3.md)

---

## インストール & 使い方（配布版）

1. [Releases](https://github.com/naoano0415/mcee-util/releases) から `MCEE-Util-v2.0.0-win-x64.zip` をダウンロードします。
2. 任意のフォルダにすべて展開します。
3. `MCEE-Util.exe` を起動します。

> **注意**: 配布 ZIP 内の `updater.exe`、`mcee_play.exe`、`locales/`、`_internal/` は `MCEE-Util.exe` と同じフォルダに置いたまま使用してください。

---

## 開発・ビルド方法

### 動作要件
- Windows 10 / 11 (x64)
- Python 3.14+（または `.venv`）
- 主要依存パッケージ: `pywebview`, `customtkinter`, `pillow`, `tkinterdnd2`, `pyinstaller`

### ローカル起動

```powershell
python main.py
```

### v2.0 リリースビルド（`MCEE-Util.spec`）

```powershell
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean MCEE-Util.spec
```

ビルド成果物に以下を同梱して配布フォルダ / ZIP を作成します。

- `dist/updater.exe`
- `mcee_play.exe`
- `locales/`（`MCEE-Util.spec` でもバンドル済み）

---

## ディレクトリ構成

```text
.
├── main.py                 # エントリポイント
├── MCEE-Util.spec          # PyInstaller ビルド設定 (v2.0)
├── build_release.py        # リリース補助スクリプト
├── updater.py              # アップデーター
├── mods_manifest.json      # ローカル Mod カタログ定義
├── include/
│   └── edu_mod_api.h       # ModMenu API v3 C/C++ ヘッダー
├── docs/
│   └── MODMENU_API_V3.md   # ModMenu API v3 リファレンス
├── locales/                # 多言語リソース (ja / en)
└── mcee_util/
    ├── api.py              # WebView JS API ブリッジ
    ├── mods.py             # DLL Mod ローダー & カタログ管理
    ├── modmenu_host.py     # ModMenu API 隔離サブプロセスホスト
    ├── services.py         # 設定・パス・テーマ・翻訳・起動ロジック
    ├── web_app.py          # pywebview ウィンドウ構築
    └── web/                # HTML / CSS / JS フロントエンド
```

---

## ライセンス

このプロジェクトは [MIT License](LICENSE) の下で公開されています。

## 免責事項

本ツールは Minecraft Education Edition の非公式コミュニティユーティリティです。  
Mojang Studios / Microsoft とは一切関係ありません。Mod の導入・使用は自己責任で行ってください。
