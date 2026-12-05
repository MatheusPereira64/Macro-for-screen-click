"""
Conversão entre teclas do Tkinter e nomes de atalho da biblioteca `keyboard`.

Permite "gravar" a tecla de ativação (o usuário só pressiona a tecla) em vez
de digitar o nome à mão — o que evitava erros como "F 6" ou "espaço".
Funções puras: testáveis sem display.
"""

import re
import sys
from typing import Optional

# Estado (event.state) dos modificadores no Tk
_SHIFT_MASK = 0x0001
_CTRL_MASK = 0x0004
_ALT_MASK = {"win32": 0x20000, "darwin": 0x0010}.get(sys.platform, 0x0008)

MODIFIER_KEYSYMS = frozenset({
    "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
    "Meta_L", "Meta_R", "Super_L", "Super_R", "Win_L", "Win_R",
    "Caps_Lock", "Num_Lock", "ISO_Level3_Shift", "Mode_switch", "Option_L", "Option_R",
})

_KEYSYM_NAMES = {
    "space": "space",
    "Return": "enter",
    "KP_Enter": "enter",
    "Tab": "tab",
    "BackSpace": "backspace",
    "Escape": "esc",
    "Insert": "insert",
    "Delete": "delete",
    "Home": "home",
    "End": "end",
    "Prior": "page up",
    "Next": "page down",
    "Up": "up",
    "Down": "down",
    "Left": "left",
    "Right": "right",
    "Pause": "pause",
    "Print": "print screen",
    "Scroll_Lock": "scroll lock",
    "Menu": "menu",
    "App": "menu",
}

_MODIFIER_ORDER = ("ctrl", "alt", "shift")
_DISPLAY_NAMES = {
    "ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "esc": "Esc", "space": "Espaço",
    "enter": "Enter", "tab": "Tab", "backspace": "Backspace", "delete": "Delete",
    "insert": "Insert", "home": "Home", "end": "End", "page up": "Page Up",
    "page down": "Page Down", "up": "↑", "down": "↓", "left": "←", "right": "→",
    "pause": "Pause", "print screen": "Print Screen", "scroll lock": "Scroll Lock",
    "menu": "Menu",
}


def keysym_to_key(keysym: str, char: str = "") -> Optional[str]:
    """Nome da tecla (formato `keyboard`) ou None se for modificador/desconhecida."""
    if not keysym or keysym in MODIFIER_KEYSYMS:
        return None
    if keysym in _KEYSYM_NAMES:
        return _KEYSYM_NAMES[keysym]
    match = re.fullmatch(r"F(\d{1,2})", keysym)
    if match and 1 <= int(match.group(1)) <= 24:
        return f"f{int(match.group(1))}"
    match = re.fullmatch(r"KP_(\d)", keysym)
    if match:
        return match.group(1)
    if len(keysym) == 1 and keysym.isprintable() and not keysym.isspace():
        return keysym.lower()
    if char and len(char) == 1 and char.isprintable() and not char.isspace():
        return char.lower()
    return None


def hotkey_from_event(keysym: str, char: str = "", state: int = 0) -> Optional[str]:
    """
    Monta o atalho a partir de um evento <KeyPress> (ex.: "ctrl+shift+f6").
    Retorna None enquanto só modificadores estiverem pressionados.
    """
    key = keysym_to_key(keysym, char)
    if key is None:
        return None
    mods = []
    if state & _CTRL_MASK:
        mods.append("ctrl")
    if state & _ALT_MASK:
        mods.append("alt")
    # Shift só conta para teclas nomeadas/letras: em "!" ele já está embutido
    shifted_symbol = len(keysym) > 1 and keysym not in _KEYSYM_NAMES and not keysym.startswith(("F", "KP_"))
    if state & _SHIFT_MASK and not shifted_symbol:
        mods.append("shift")
    return "+".join(mods + [key])


def normalize(hotkey: str) -> str:
    """Padroniza texto livre ("Ctrl + F6" -> "ctrl+f6")."""
    parts = [p.strip().lower() for p in re.split(r"\s*\+\s*", (hotkey or "").strip()) if p.strip()]
    mods = [m for m in _MODIFIER_ORDER if m in parts]
    keys = [p for p in parts if p not in _MODIFIER_ORDER]
    return "+".join(mods + keys)


def is_plausible(hotkey: str) -> bool:
    """Validação estrutural (sem consultar o sistema): 1 tecla + modificadores."""
    parts = normalize(hotkey).split("+") if hotkey else []
    keys = [p for p in parts if p not in _MODIFIER_ORDER]
    return len(keys) == 1 and "," not in hotkey and all(parts)


def display(hotkey: str) -> str:
    """Texto amigável: "ctrl+page up" -> "Ctrl + Page Up"; "f6" -> "F6"."""
    if not hotkey:
        return ""
    labels = []
    for part in normalize(hotkey).split("+"):
        if part in _DISPLAY_NAMES:
            labels.append(_DISPLAY_NAMES[part])
        elif re.fullmatch(r"f\d{1,2}", part) or len(part) == 1:
            labels.append(part.upper())
        else:
            labels.append(part.title())
    return " + ".join(labels)
