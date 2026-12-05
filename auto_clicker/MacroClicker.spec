# -*- mode: python ; coding: utf-8 -*-

import os

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable,
    VarFileInfo, VarStruct, VSVersionInfo,
)

block_cipher = None

# Informações de versão do Windows (Propriedades > Detalhes do .exe), geradas
# a partir do VERSION.txt. Um .exe sem esses metadados chama mais a atenção da
# análise automática de antivírus (ex.: Defender "Sabsik ... !ml").
with open(os.path.join(SPECPATH, 'VERSION.txt'), encoding='utf-8') as f:
    APP_VERSION = f.read().strip()
_ver = (tuple(int(p) for p in APP_VERSION.split('.')) + (0, 0, 0, 0))[:4]
VERSION_INFO = VSVersionInfo(
    ffi=FixedFileInfo(filevers=_ver, prodvers=_ver, mask=0x3F, flags=0x0,
                      OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
    kids=[
        StringFileInfo([StringTable('041604B0', [
            StringStruct('CompanyName', 'MatheusPereira64'),
            StringStruct('FileDescription', 'Macro Clicker - clique automático e anti-ausência'),
            StringStruct('FileVersion', APP_VERSION),
            StringStruct('InternalName', 'MacroClicker'),
            StringStruct('LegalCopyright', 'MatheusPereira64'),
            StringStruct('OriginalFilename', 'MacroClicker.exe'),
            StringStruct('ProductName', 'Macro Clicker'),
            StringStruct('ProductVersion', APP_VERSION),
        ])]),
        VarFileInfo([VarStruct('Translation', [0x0416, 1200])]),
    ],
)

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
    upx=False,  # sem UPX: UPX aumenta alertas falsos de antivírus
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # Sem console (janela gráfica apenas)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='Imgs/icon_macro_clicker.ico',
    version=VERSION_INFO,
)
