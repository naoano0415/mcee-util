# MCEE Util ModMenu API v3 ドキュメント

`include/edu_mod_api.h` は、**EducationDLL ModMenu API v1 / v2 と完全な ABI 互換性**を保ちつつ、MCEE Util v2.0 の Web UI（Fabric ModMenu 風 UI）上に自由度の高い設定画面を構築できるよう拡張した **ModMenu API v3** の仕様です。

---

## 目次

1. [安全対策（`DllMain`）](#1-安全対策dllmain)
2. [対応する 4 つの設定 UI 方式](#2-対応する-4-つの設定-ui-方式)
3. [エクスポート関数一覧](#3-エクスポート関数一覧)
4. [メタ情報構造体（`EduModInfo`）とフラグ](#4-メタ情報構造体edumodinfoとフラグ)
5. [宣言的 C/C++ コールバック一覧](#5-宣言的-cc-コールバック一覧)
6. [設定値の読み取り（`ConfigReader`）](#6-設定値の読み取りconfigreader)
7. [フル JSON スキーマ（`EduMod_GetMenuSchema`）](#7-フル-json-スキーマedumod_getmenuschema)
8. [プリセット・インポート / エクスポート・コマンドブリッジ](#8-プリセットインポート--エクスポートコマンドブリッジ)
9. [最小実装サンプル（C++）](#9-最小実装サンプルc)

---

## 1. 安全対策（`DllMain`）

MCEE Util は Mod のメタ情報取得や設定保存を **隔離サブプロセス**（`mcee_util.modmenu_host`）で実行します。
この際、以下の環境変数が `"1"` に設定されます。

- `EDUDLL_OPTION_HOST=1`
- `MCEE_MODMENU_HOST=1`
- `MCEE_MODMENU_API_VERSION=3`

ゲーム用のフックやバックグラウンドスレッドを設定ホスト上で誤って動かさないよう、`DllMain` の先頭で必ず `EduMod_IsOptionHost()` をチェックしてください。

```cpp
#include "edu_mod_api.h"

BOOL APIENTRY DllMain(HMODULE hModule, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hModule);
        if (EduMod_IsOptionHost()) {
            return TRUE; // 設定ホスト上ではゲーム用処理をスキップ
        }
        // ゲーム内でのみ行う初期化（フック登録・スレッド起動など）
    }
    return TRUE;
}
```

> **注意**: 隔離ホストプロセスで実行されるため、DLL ファイルが MCEE Util 本体プロセスにロックされたままになることはありません。また、万が一 DLL 側がクラッシュしても本体 UI への影響を防ぎます。

---

## 2. 対応する 4 つの設定 UI 方式

Mod の規模や要件に応じて、以下を組み合わせて利用できます。

1. **宣言的 C/C++ コールバック（`EduMod_RegisterConfig` + `EduMod_SaveConfig`）**
   - `edumod::ConfigBuilder` を使って、チェックボックス・スライダー・色選択・キーバインド・配列・折りたたみ等をシンプルに追加できます。
2. **フル JSON スキーマ（`EduMod_GetMenuSchema`）**
   - タブ、セクション、各種コントロール、条件表示（`visibleWhen`）、カスタム HTML を JSON で一括返却できます。
3. **双方向コマンドブリッジ（`EduMod_HandleCommand`）**
   - ボタンやカスタム UI から任意のコマンド名 + JSON ペイロードを受け取り、JSON レスポンスを返します。
4. **独自ネイティブウィンドウ（`EduMod_OpenConfigWindow`）**
   - Win32 / ImGui / WebView など、DLL 側で実装した独自ウィンドウを開くことも引き続き可能です。

---

## 3. エクスポート関数一覧

すべてのエクスポート関数は `EDUMOD_EXPORT`（`extern "C" __declspec(dllexport)`）かつ `WINAPI` 規約です。

| シンボル名 | API | 用途 |
| --- | --- | --- |
| `EduMod_GetInfo` | v1 | `EduModInfo` 構造体へ Mod メタ情報を返す |
| `EduMod_GetInfoEx` | v3 | 拡張メタ情報を UTF-16 JSON で返す |
| `EduMod_GetMenuSchema` | v3 | メニュー全体の JSON スキーマを返す |
| `EduMod_RegisterConfig` | v1-v3 | `EduModConfigHost` コールバックで設定項目を登録 |
| `EduMod_SaveConfig` | v1-v3 | `EduModConfigValues` から設定値を受け取り保存 |
| `EduMod_OnAction` | v1 | ボタン押下などのアクション処理 |
| `EduMod_ResetConfig` | v1 | 設定を初期値へリセット |
| `EduMod_OpenConfigWindow` | v1 | 独自ネイティブ設定ウィンドウを開く |
| `EduMod_HandleCommand` | v3 | コマンド + JSON ペイロードの双方向処理 |
| `EduMod_ValidateConfig` | v3 | 保存前の JSON バリデーション |
| `EduMod_GetPresets` | v3 | プリセット一覧（JSON）を返す |
| `EduMod_ApplyPreset` | v3 | 指定 ID のプリセットを適用 |
| `EduMod_ExportConfig` | v3 | 現在の設定を JSON 文字列としてエクスポート |
| `EduMod_ImportConfig` | v3 | JSON 文字列から設定をインポート |

---

## 4. メタ情報構造体（`EduModInfo`）とフラグ

```cpp
typedef struct EduModInfo {
    uint32_t structSize;    // sizeof(EduModInfo)
    uint32_t apiVersion;    // EDUMOD_API_VERSION (3)
    wchar_t id[64];         // 一意な Mod ID
    wchar_t name[128];      // 表示名
    wchar_t version[32];    // バージョン (例: L"1.2.0")
    wchar_t author[128];    // 作者名
    wchar_t description[512]; // 概要説明
    wchar_t homepage[256];  // Webサイト / リポジトリ URL
    wchar_t iconPath[512];  // アイコンパス（任意）
    uint32_t flags;         // EDUMOD_FLAG_* のビット OR
} EduModInfo;
```

### フラグ定数

| 定数 | 値 | 意味 |
| --- | --- | --- |
| `EDUMOD_FLAG_NONE` | `0` | なし |
| `EDUMOD_FLAG_HAS_CONFIG` | `1 << 0` | 設定 UI を持つ |
| `EDUMOD_FLAG_CUSTOM_DIALOG` | `1 << 1` | 独自ネイティブ UI を開ける |
| `EDUMOD_FLAG_JSON_SCHEMA` | `1 << 2` | `EduMod_GetMenuSchema` を提供 |
| `EDUMOD_FLAG_HAS_COMMANDS` | `1 << 3` | `EduMod_HandleCommand` を提供 |
| `EDUMOD_FLAG_HAS_PRESETS` | `1 << 4` | プリセット機能を提供 |
| `EDUMOD_FLAG_LIVE_RELOAD` | `1 << 5` | ライブ再読み込み対応 |

---

## 5. 宣言的 C/C++ コールバック一覧

`edumod::ConfigBuilder` ラッパー経由での呼び出しを推奨します（古いホストとの互換チェックが組み込まれています）。

### v1
- `Category(title)` — カテゴリ見出し
- `Bool(key, label, desc, value)` — 真偽値スイッチ
- `Int(key, label, desc, value, minVal, maxVal, step)` — 整数入力
- `Float(key, label, desc, value, minVal, maxVal, step)` — 小数入力
- `String(key, label, desc, value, maxLen)` — 1 行テキスト入力
- `Choice(key, label, desc, currentIndex, options)` — ドロップダウン選択
- `FilePath(key, label, desc, value, filter, isFolder)` — ファイル / フォルダ選択
- `Button(actionKey, label, desc, buttonText)` — アクション実行ボタン（`EduMod_OnAction`）

### v2
- `IntSlider(key, label, desc, value, minVal, maxVal, step)` — 整数スライダー
- `FloatSlider(key, label, desc, value, minVal, maxVal, step)` — 小数スライダー
- `Color(key, label, desc, colorRgbOrArgb, includeAlpha)` — カラーピッカー
- `Keybind(key, label, desc, vkCode)` — キー割り当て（Win32 VK コード）
- `Multiline(key, label, desc, value, maxLen, heightLines)` — 複数行テキスト
- `InfoText(title, text, style)` — 情報バナー（`NOTE=0`, `TIP=1`, `WARNING=2`, `ERROR=3`）
- `Separator()` — 区切り線

### v3
- `Toggle(key, label, desc, value, onText, offText)` — ON/OFF ラベル付きスイッチ
- `Segmented(key, label, desc, currentIndex, options)` — セグメントボタン選択
- `Password(key, label, desc, value, maxLen)` — マスク付きテキスト入力
- `StringList(key, label, desc, jsonArray, placeholder)` — 文字列リスト編集
- `KeyValueMap(key, label, desc, jsonObject)` — キー/値マップ編集（JSON）
- `JsonEditor(key, label, desc, jsonText, heightLines)` — JSON エディタ
- `ImagePicker(key, label, desc, value)` — 画像ファイル選択
- `ProgressBar(label, statusText, percent)` — 読み取り専用プログレスバー（0〜100）
- `Badge(label, badgeText, style)` — 読み取り専用バッジ（`NEUTRAL=0`, `ACCENT=1`, `SUCCESS=2`, `WARNING=3`, `DANGER=4`）
- `CollapsibleStart(id, title, defaultOpen)` / `CollapsibleEnd()` — 折りたたみセクション
- `CustomHtml(key, htmlContent, heightPx)` — サンドボックス付きカスタム HTML（`iframe sandbox="allow-scripts"`）
- `Meta(key, metaJson)` — 単位（`unit`）、`placeholder`、`tooltip`、`tab`、`regex` 等の追加メタ情報
- `VisibleWhen(key, expression)` — 条件付き表示（例: `L"enabled == true && mode != 0"`）

---

## 6. 設定値の読み取り（`ConfigReader`）

`EduMod_SaveConfig` 内では `edumod::ConfigReader` を使うと安全に取得できます。

```cpp
edumod::ConfigReader r(values);
bool enabled = r.Bool(L"enabled", true);
int fov = r.Int(L"fov", 90);
double speed = r.Float(L"speed", 1.0);
int mode = r.Choice(L"mode", 0);
std::wstring name = r.String(L"name", L"");
uint32_t color = r.Color(L"tint", 0xFFFFFFu);
int key = r.Keybind(L"toggle_key", VK_F6);
std::wstring allJson = r.RawJson(); // v3: 全設定値を JSON 文字列で取得
```

---

## 7. フル JSON スキーマ（`EduMod_GetMenuSchema`）

複数タブや条件表示を含む設定 UI を JSON だけで定義できます。

```cpp
EDUMOD_EXPORT int WINAPI EduMod_GetMenuSchema(wchar_t* outJson, int cap) {
    const wchar_t* schema = LR"({
        "tabs": [
            {
                "id": "general",
                "title": "基本設定",
                "controls": [
                    {
                        "type": "toggle",
                        "key": "enabled",
                        "label": "機能を有効化",
                        "description": "Mod のメイン機能を切り替えます。",
                        "value": true
                    },
                    {
                        "type": "intSlider",
                        "key": "fov",
                        "label": "視野角 (FOV)",
                        "value": 90,
                        "min": 60,
                        "max": 120,
                        "step": 1,
                        "meta": { "unit": "°" },
                        "visibleWhen": "enabled == true"
                    },
                    {
                        "type": "segmented",
                        "key": "mode",
                        "label": "動作モード",
                        "value": 0,
                        "options": ["通常", "軽量", "詳細"]
                    },
                    {
                        "type": "color",
                        "key": "accentColor",
                        "label": "HUD カラー",
                        "value": 5025616
                    }
                ]
            },
            {
                "id": "advanced",
                "title": "詳細",
                "controls": [
                    {
                        "type": "collapsibleStart",
                        "id": "net",
                        "title": "ネットワーク設定",
                        "defaultOpen": false
                    },
                    {
                        "type": "string",
                        "key": "endpoint",
                        "label": "API エンドポイント",
                        "value": "",
                        "meta": { "placeholder": "https://example.com" }
                    },
                    { "type": "collapsibleEnd" }
                ]
            }
        ]
    })";
    edumod::CopyWideBuf(outJson, cap, schema);
    return 1;
}
```

### 主な `type` 値
`category`, `separator`, `infoText`, `progressBar`, `badge`, `customHtml`, `collapsibleStart`, `collapsibleEnd`, `bool`, `toggle`, `int`, `float`, `intSlider`, `floatSlider`, `string`, `password`, `multiline`, `jsonEditor`, `choice`, `segmented`, `color`, `filepath`, `imagePicker`, `keybind`, `button`, `stringList`, `keyValueMap`

---

## 8. プリセット・インポート / エクスポート・コマンドブリッジ

- **プリセット**
  - `EduMod_GetPresets` で `[{"id":"default","name":"標準"}, ...]` 形式の JSON を返すと、UI 上部にプリセットボタンが表示されます。
  - ボタン押下で `EduMod_ApplyPreset(presetId, ...)` が呼ばれます。
- **インポート / エクスポート**
  - `EduMod_ExportConfig` / `EduMod_ImportConfig` を実装すると、設定画面フッターに「エクスポート（クリップボードへ JSON コピー）」「インポート（JSON 貼り付け）」ボタンが表示されます。
- **コマンドブリッジ**
  - `EduMod_HandleCommand(command, payloadJson, outResponseJson, cap)` で、カスタムボタン等からの要求に対してリアルタイムに JSON レスポンスを返せます。

---

## 9. 最小実装サンプル（C++）

```cpp
#include "edu_mod_api.h"

static bool g_enabled = true;
static int g_strength = 50;

BOOL APIENTRY DllMain(HMODULE hModule, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hModule);
        if (EduMod_IsOptionHost()) return TRUE;
        // ゲーム内初期化処理
    }
    return TRUE;
}

EDUMOD_EXPORT int WINAPI EduMod_GetInfo(EduModInfo* outInfo) {
    if (!outInfo || outInfo->structSize < sizeof(EduModInfo)) return 0;
    outInfo->apiVersion = EDUMOD_API_VERSION;
    edumod::CopyWide(outInfo->id, L"example.samplemod");
    edumod::CopyWide(outInfo->name, L"Sample Mod");
    edumod::CopyWide(outInfo->version, L"1.0.0");
    edumod::CopyWide(outInfo->author, L"YourName");
    edumod::CopyWide(outInfo->description, L"ModMenu API v3 のサンプル Mod です。");
    edumod::CopyWide(outInfo->homepage, L"https://github.com/example/samplemod");
    outInfo->flags = EDUMOD_FLAG_HAS_CONFIG;
    return 1;
}

EDUMOD_EXPORT int WINAPI EduMod_RegisterConfig(const EduModConfigHost* host, void* ctx) {
    edumod::ConfigBuilder b(host, ctx);
    b.Category(L"一般");
    b.Toggle(L"enabled", L"有効化", L"Mod をオン/オフします。", g_enabled);
    b.IntSlider(L"strength", L"強さ", L"効果の強さ", g_strength, 0, 100, 1);
    b.Meta(L"strength", LR"({"unit":"%"})");
    b.VisibleWhen(L"strength", L"enabled == true");
    return 1;
}

EDUMOD_EXPORT int WINAPI EduMod_SaveConfig(const EduModConfigValues* values, wchar_t*, int) {
    edumod::ConfigReader r(values);
    g_enabled = r.Bool(L"enabled", g_enabled);
    g_strength = r.Int(L"strength", g_strength);
    // ここで .ini / .json 等に永続化してください
    return 1;
}
```

### 配布時チェックリスト
- [ ] `DllMain` で `EduMod_IsOptionHost()` をチェックしている
- [ ] 64-bit (`x64`) DLL としてビルドされている
- [ ] `EduMod_GetInfo` で `name` / `version` / `author` / `description` を設定している
- [ ] 設定がある場合は `EDUMOD_FLAG_HAS_CONFIG` を立てている
- [ ] 永続化先は `mods/` 配下など書き込み可能な場所を使用している
