# Copilot instructions for MCEE-Util

## Project snapshot
This repository is a Windows desktop utility for Minecraft Education Edition, built with Python + Tkinter and CustomTkinter. The app is not a web app or library; the main runtime entry point is `main.py`, and the GUI is assembled from feature-specific mixins under `mcee_util/`.

## Build, test, and validation commands
- Launch the app locally:
  - `python main.py`
- Validate Python syntax for the app modules:
  - `python -m compileall main.py mcee_util`
- Build the packaged Windows release:
  - `python build_release.py`
  - `build_release.bat` is the convenience wrapper if you are on Windows and want the same flow without invoking Python directly.
- There is no dedicated lint configuration or pytest suite checked into this repo right now.
  - `python -m pytest -q` currently fails because `pytest` is not installed in this project environment.
  - If tests are added later, prefer a targeted invocation such as `python -m pytest tests/test_feature.py -q` instead of the full suite.

## High-level architecture
- `main.py` is the entry point. It detects whether the app was launched with an associated `.mcpack/.mcaddon/.mcworld` file and either runs the lightweight import flow or opens the main UI.
- `mcee_util/app.py` is the composition root. `MCEEUtilApp` inherits from feature mixins (`AppBaseMixin`, `HomeMixin`, `PacksMixin`, `WorldMixin`, `DownloadsMixin`, `SettingsMixin`) to build the full window.
- `mcee_util/services.py` contains the cross-cutting logic: config persistence, localization, theme resolution, Windows path and edition detection, file operations, install/launch helpers, and other app-wide behaviors.
- `mcee_util/ui_*.py` modules each contribute a distinct tab or feature area rather than a full app shell. For example:
  - `ui_base.py`: sidebar/nav, app initialization, theme, shared helper methods
  - `ui_home.py`: launcher/home screen and edition switching
  - `ui_packs.py`: resource/behavior pack management
  - `ui_world.py`: world listing/import/export flows
  - `ui_downloads.py`: downloads and external pack retrieval
  - `ui_settings.py`: app preferences and configuration panels
- The project is intentionally Windows-focused: paths, install locations, and edition detection assume Minecraft Education Edition is installed in the Windows `%LOCALAPPDATA%`/`com.mojang` locations.

## Key conventions in this repo
- Treat `config.json` as the app's persisted settings file. It is read and merged with defaults in `services.py`; do not replace that behavior when adding new settings.
- User-facing strings should normally go through `tr(...)` and the `TranslationManager` in `services.py`, with translations stored in `locales/*.json`. This is how the app keeps Japanese/English strings aligned without hardcoding displays in every widget.
- Feature additions usually follow the existing mixin pattern: add the logic to the relevant `mcee_util/ui_*.py` file and wire it into the app class in `mcee_util/app.py` rather than creating a separate top-level UI framework.
- The app is intentionally resilient: many actions are wrapped in `safe_call(...)` or `try/except` blocks so one failing feature does not crash the entire UI. Preserve that behavior for user-triggered actions.
- Build packaging is explicit and path-sensitive. `build_release.py` checks for `dist/updater.exe`, `mcee_play.exe`, `app.ico`, and the localized assets before packaging; keep those requirements in mind when changing release-related files.
- The app distinguishes among `UWP`, `x64`, and `auto` Minecraft editions. Prefer the existing edition helpers and directory functions instead of duplicating path logic manually.

## Working style notes
- This repo favors a single-window Tkinter/CustomTkinter GUI with helper methods on the app instance (`self.*`) instead of a complex component framework.
- Most screens are assembled by calling helper methods like `create_card`, `create_surface`, and `create_setting_row` from the mixins; keep new UI consistent with that pattern.
- Avoid broad refactors that move behavior out of the pattern established by `services.py` + mixin UI classes unless the change is tied to a clear feature or bug fix.
