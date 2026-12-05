# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['macro_gui.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('README.md', '.'),
        ('Imgs/icon_macro_clicker.png', 'Imgs'),
        ('VERSION.txt', '.'),
    ],
    hiddenimports=[
        'keyboard',
        'pyautogui',
        'tkinter',
        'threading',
        'time',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='MacroClicker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # sem UPX: o .exe publicado (1.1.5) não usa, e UPX aumenta alertas falsos de antivírus
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # Sem console (janela gráfica apenas)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='Imgs/icon_macro_clicker.ico',
)
