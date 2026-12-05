"""
Localiza a pasta Área de Trabalho do usuário.

No Windows a Área de Trabalho nem sempre é %USERPROFILE%\\Desktop: com o
OneDrive ("Backup de pastas" / Known Folder Move) ela fica em
%USERPROFILE%\\OneDrive\\Desktop, e políticas de empresa podem redirecioná-la.

Ordem de busca (cada etapa só vale se a pasta existir):
  1. SHGetKnownFolderPath(FOLDERID_Desktop) — API oficial do Windows; já
     considera o OneDrive e redirecionamentos;
  2. registro: HKCU\\...\\Explorer\\User Shell Folders, valor "Desktop"
     (onde o Explorer guarda o local; variáveis como %USERPROFILE% expandidas);
  3. %USERPROFILE%\\Desktop e depois %OneDrive%\\Desktop;
  4. ~/Desktop (também o padrão fora do Windows).
Qualquer falha numa etapa apenas passa para a próxima.
"""

import ctypes
import os
import sys
import uuid
from pathlib import Path
from typing import Callable, List, Optional

FOLDERID_DESKTOP = "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}"
SHELL_FOLDERS_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
SHORTCUT_NAME = "MacroClicker.lnk"


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_string(cls, text: str) -> "GUID":
        u = uuid.UUID(text)
        return cls(u.time_low, u.time_mid, u.time_hi_version,
                   (ctypes.c_ubyte * 8)(*u.bytes[8:]))


def _known_folder_desktop() -> Optional[str]:
    """Caminho via SHGetKnownFolderPath (Shell32), ou None."""
    shell32 = ctypes.windll.shell32
    ole32 = ctypes.windll.ole32
    folder_id = GUID.from_string(FOLDERID_DESKTOP)
    result = ctypes.c_wchar_p()
    hresult = shell32.SHGetKnownFolderPath(ctypes.byref(folder_id), 0, None, ctypes.byref(result))
    try:
        return result.value if hresult == 0 else None
    finally:
        # A memória é do Windows: precisa ser liberada mesmo em caso de erro
        ole32.CoTaskMemFree(result)


def _registry_desktop() -> Optional[str]:
    """Valor "Desktop" de User Shell Folders, com variáveis expandidas, ou None."""
    import winreg  # só existe no Windows

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SHELL_FOLDERS_KEY) as key:
        value, kind = winreg.QueryValueEx(key, "Desktop")
    if not isinstance(value, str) or not value:
        return None
    if kind == winreg.REG_EXPAND_SZ:
        value = winreg.ExpandEnvironmentStrings(value)
    return value


def _environment_desktops() -> List[str]:
    found = []
    for var in ("USERPROFILE", "OneDrive"):
        base = os.environ.get(var)
        if base:
            found.append(os.path.join(base, "Desktop"))
    return found


def _existing_dir(candidate) -> Optional[Path]:
    if not candidate:
        return None
    path = Path(candidate)
    return path if path.is_dir() else None


def desktop_dir() -> Path:
    """Pasta Área de Trabalho atual do usuário (veja a ordem de busca no topo)."""
    if sys.platform == "win32":
        finders: List[Callable[[], Optional[str]]] = [_known_folder_desktop, _registry_desktop]
        for finder in finders:
            try:
                found = _existing_dir(finder())
            except Exception:  # API ausente, chave inexistente, acesso negado...
                found = None
            if found is not None:
                return found
        for candidate in _environment_desktops():
            found = _existing_dir(candidate)
            if found is not None:
                return found
    return Path.home() / "Desktop"


def shortcut_locations() -> List[Path]:
    """
    Onde procurar o atalho para removê-lo: a Área de Trabalho real e também
    ~/Desktop (local usado pelas versões anteriores), sem repetições.
    """
    locations = []
    for folder in (desktop_dir(), Path.home() / "Desktop"):
        path = folder / SHORTCUT_NAME
        if path not in locations:
            locations.append(path)
    return locations
