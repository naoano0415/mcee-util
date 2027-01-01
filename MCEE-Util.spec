# -*- mode: python ; coding: utf-8 -*-


from PyInstaller.utils.hooks import collect_all

wv_datas, wv_binaries, wv_hiddenimports = collect_all('webview')

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=wv_binaries,
    datas=[('app.ico', '.'), ('mods_manifest.json', '.'), ('mcee_util/web', 'mcee_util/web'), ('locales', 'locales')] + wv_datas,
    hiddenimports=['clr', 'pythonnet'] + wv_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'pandas', 'numpy', 'scipy', 'PyQt5', 'PyQt6', 'PySide6'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MCEE-Util',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['app.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='MCEE-Util',
)
