# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('resources', 'resources')],
    hiddenimports=['qfluentwidgets', 'qfluentwidgets.common', 'qfluentwidgets.common.config', 'qfluentwidgets.common.icon', 'qfluentwidgets.components', 'qfluentwidgets.components.widgets', 'qfluentwidgets.window', 'qfluentwidgets._rc', 'pytdx', 'pytdx.hq', 'pytdx.params', 'pyqtgraph', 'numpy', 'pandas', 'pandas._libs', 'PyQt5', 'PyQt5.sip'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ChanSignal',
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
    icon=['resources\\icons\\chansignal.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ChanSignal',
)
