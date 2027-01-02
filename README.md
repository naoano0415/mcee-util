<div align="center">

<img src="docs/assets/icon.png" alt="MCEE Util" width="96" height="96" />

# MCEE Util

**The modern all-in-one launcher, content manager & DLL mod platform for Minecraft Education Edition on Windows.**

[![Latest Release](https://img.shields.io/github/v/release/naoano0415/mcee-util?style=for-the-badge&color=3b82f6&label=Release)](https://github.com/naoano0415/mcee-util/releases/latest)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011%20(x64)-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/naoano0415/mcee-util/releases)
[![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white)](pyproject.toml)
[![ModMenu API](https://img.shields.io/badge/ModMenu%20API-v1%20%7C%20v2%20%7C%20v3-10b981?style=for-the-badge)](docs/MODMENU_API_V3.md)
[![License](https://img.shields.io/badge/License-MIT-f59e0b?style=for-the-badge)](LICENSE)

[Features](#features) · [Quick Start](#quick-start) · [ModMenu API v3](#modmenu-api-v3) · [CLI Modes](#cli-modes) · [Development](#development--build)

</div>

---

**MCEE Util v2.0** brings a sleek **WebView2-powered desktop interface** to **Minecraft Education Edition (UWP & x64)** — combining a fast launcher, full pack & world management, and a **Fabric ModMenu–inspired DLL mod manager** with isolated **ModMenu API v3** hosting.

## Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>Launcher & Home</h3>
      <ul>
        <li>Auto-detect, switch between, and launch <strong>UWP</strong> and <strong>x64</strong> editions</li>
        <li>Dynamic hero carousel showcasing your recent worlds</li>
        <li>At-a-glance quick stats for installed content</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>DLL Mod Manager <em>(New in v2.0)</em></h3>
      <ul>
        <li><strong>Fabric ModMenu–inspired</strong> two-column UI with icon tiles, search, filters, and sorting (<code>A–Z</code> / <code>Z–A</code> / enabled)</li>
        <li>Tabbed <strong>Overview</strong> &amp; <strong>Settings</strong> panels with quick <em>Open Mods Folder</em> and <em>+ Add DLL</em> actions</li>
        <li>Catalog discovery, one-click &amp; direct URL downloads, and update notifications</li>
        <li>Launch directly with enabled mods &amp; create Desktop / Start Menu / Taskbar shortcuts</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>Packs &amp; Skins</h3>
      <ul>
        <li>Manage <strong>skin</strong>, <strong>resource</strong>, and <strong>behavior</strong> packs in one place</li>
        <li>Search, sort, toggle, delete, and open pack folders instantly</li>
        <li>File-association import for <code>.mcpack</code> and <code>.mcaddon</code> files</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>Worlds &amp; Settings</h3>
      <ul>
        <li>Browse worlds with thumbnails, import, and export</li>
        <li>Light &amp; Dark themes with bilingual UI (<strong>English / Japanese</strong>)</li>
        <li>Built-in auto-updater powered by <code>updater.exe</code></li>
      </ul>
    </td>
  </tr>
</table>

---

## ModMenu API v3

Build rich, native settings UIs inside MCEE Util directly from your UWP Minecraft Education DLL mods.  
**ModMenu API v3** preserves full ABI compatibility with EducationDLL **v1 / v2** while adding JSON schemas, presets, command bridges, and custom HTML blocks — all executed inside an **isolated subprocess host** to prevent DLL locks and isolate crashes.

| Resource | Path |
| --- | --- |
| C / C++ Header | [`include/edu_mod_api.h`](include/edu_mod_api.h) |
| Full Specification & Reference | [`docs/MODMENU_API_V3.md`](docs/MODMENU_API_V3.md) |

---

## Quick Start

1. Download **`MCEE-Util-v2.0.0-win-x64.zip`** from [Releases](https://github.com/naoano0415/mcee-util/releases/latest).
2. Extract the entire archive into any folder.
3. Run **`MCEE-Util.exe`**.

> [!IMPORTANT]
> Keep `updater.exe`, `mcee_play.exe`, `mods_manifest.json`, `locales/`, `dll/`, and `_internal/` in the same folder as `MCEE-Util.exe` for updates and mod features to work properly.

---

## CLI Modes

`MCEE-Util.exe` (and `python main.py`) supports headless and power-user flags:

| Flag | Description |
| --- | --- |
| `--launch-mods` | Directly launch UWP Minecraft Education with all enabled DLL mods |
| `--silent` | Suppress interactive dialogs when combined with `--launch-mods` |
| `--aumid <id>` | Override the target UWP `AppUserModelId` with `--launch-mods` |
| `--modmenu-host` | Run the isolated ModMenu API v3 DLL host (JSON over stdin/stdout) |
| `--tk` | Launch the legacy Tkinter / CustomTkinter UI (also via `MCEE_UI=tk`) |

---

## Development & Build

### Prerequisites
- **Windows 10 / 11 (x64)**
- **Python 3.14.0** (official CPython with Tcl/Tk 8.6)
- **[uv](https://docs.astral.sh/uv/)** (recommended) or `pip`
- Core packages: `pywebview`, `customtkinter`, `pillow`, `tkinterdnd2`, `pyinstaller`

> [!NOTE]
> PyInstaller `6.21.0` currently requires a filesystem-based Tcl/Tk 8.6 installation (e.g., official CPython **3.14.0**). Newer Python builds on Windows bundle Tcl/Tk 9.0 inside `//zipfs:`, which causes `_tcl_data` collection to fail.

### Run Locally

```powershell
uv sync --frozen
uv run python main.py
```

### Build Release Binaries

```powershell
uv run python -m PyInstaller --noconfirm --clean updater.spec
uv run python -m PyInstaller --noconfirm --clean MCEE-Util.spec
```

Package `dist/MCEE-Util/` together with `dist/updater.exe`, `mcee_play.exe`, `mods_manifest.json`, `dll/`, and `locales/`.  
Automated builds and releases are also available via the manual GitHub Actions workflow in [`.github/workflows/build-release.yml`](.github/workflows/build-release.yml).

---

## Project Structure

```text
.
├── main.py                      # Application entry point & CLI dispatch
├── MCEE-Util.spec               # PyInstaller spec for MCEE-Util.exe (v2.0)
├── updater.spec                 # PyInstaller spec for updater.exe
├── updater.py                   # Self-updater
├── build_release.py             # Release packaging helper
├── mods_manifest.json           # Local mod catalog definition
├── .github/workflows/           # Manual CI build & release workflow
├── include/
│   └── edu_mod_api.h            # ModMenu API v3 C/C++ header
├── docs/
│   └── MODMENU_API_V3.md        # ModMenu API v3 documentation
├── locales/                     # Localization files (en / ja)
├── dll/                         # Bundled runtime DLLs
└── mcee_util/
    ├── api.py                   # WebView JS API bridge
    ├── mods.py                  # DLL mod loader & catalog manager
    ├── modmenu_host.py          # Isolated ModMenu API subprocess host
    ├── services.py              # Config, paths, themes, i18n & launch logic
    ├── web_app.py               # pywebview window bootstrapper
    └── web/                     # HTML / CSS / JS frontend
```

---

## License

Distributed under the [**MIT License**](LICENSE).

## Disclaimer

MCEE Util is an unofficial community utility for Minecraft Education Edition and is **not affiliated with, endorsed by, or associated with Mojang Studios or Microsoft**. Use DLL mods at your own risk.
