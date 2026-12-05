"""
Backend de movimento do mouse.

No Windows usa SendInput: o movimento é tratado pelo sistema como entrada real
do usuário e reinicia o contador de inatividade (evita bloqueio de tela e
status "ausente"). pyautogui.moveTo usa SetCursorPos, que move o cursor mas
NÃO conta como atividade. Em outros sistemas cai para o pyautogui.
"""

import ctypes
import sys
from typing import Tuple

Bounds = Tuple[int, int, int, int]  # (left, top, width, height)


def is_elevated():
    """True/False se o app roda como administrador no Windows; None fora do Windows
    (ou se não for possível saber)."""
    if sys.platform != "win32":
        return None
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return None

if sys.platform == "win32":
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32", use_last_error=True)

    _INPUT_MOUSE = 0
    _MOUSEEVENTF_MOVE = 0x0001
    _MOUSEEVENTF_VIRTUALDESK = 0x4000
    _MOUSEEVENTF_ABSOLUTE = 0x8000
    _SM_XVIRTUALSCREEN, _SM_YVIRTUALSCREEN = 76, 77
    _SM_CXVIRTUALSCREEN, _SM_CYVIRTUALSCREEN = 78, 79

    class _MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]

    class _INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]

    def screen_bounds() -> Bounds:
        """Área de todos os monitores (desktop virtual), em pixels físicos."""
        return (
            _user32.GetSystemMetrics(_SM_XVIRTUALSCREEN),
            _user32.GetSystemMetrics(_SM_YVIRTUALSCREEN),
            _user32.GetSystemMetrics(_SM_CXVIRTUALSCREEN),
            _user32.GetSystemMetrics(_SM_CYVIRTUALSCREEN),
        )

    def get_position() -> Tuple[int, int]:
        point = wintypes.POINT()
        # Falha com a tela bloqueada, no prompt do UAC (área de trabalho segura)
        # etc. Antes o erro era ignorado e voltava (0, 0) — um canto do FAILSAFE.
        if not _user32.GetCursorPos(ctypes.byref(point)):
            raise ctypes.WinError(ctypes.get_last_error())
        return point.x, point.y

    def move_to(x: int, y: int) -> None:
        """Move o cursor para (x, y) via SendInput (conta como atividade)."""
        left, top, width, height = screen_bounds()
        nx = round((x - left) * 65535 / max(1, width - 1))
        ny = round((y - top) * 65535 / max(1, height - 1))
        event = _INPUT(type=_INPUT_MOUSE)
        event.u.mi = _MOUSEINPUT(
            dx=nx,
            dy=ny,
            mouseData=0,
            dwFlags=_MOUSEEVENTF_MOVE | _MOUSEEVENTF_ABSOLUTE | _MOUSEEVENTF_VIRTUALDESK,
            time=0,
            dwExtraInfo=0,
        )
        if _user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(_INPUT)) != 1:
            raise ctypes.WinError(ctypes.get_last_error())
        # A conversão para a escala 0..65535 do SendInput pode cair 1 px ao lado
        # (o arredondamento do Windows não é documentado). O SendInput acima já
        # conta como atividade; SetCursorPos só garante o pixel exato, para que
        # "voltar à posição original" nunca vá escorregando de 1 em 1 px.
        _user32.SetCursorPos(x, y)

else:  # pragma: no cover - fallback fora do Windows
    import pyautogui

    def screen_bounds() -> Bounds:
        width, height = pyautogui.size()
        return 0, 0, width, height

    def get_position() -> Tuple[int, int]:
        return tuple(pyautogui.position())

    def move_to(x: int, y: int) -> None:
        pyautogui.moveTo(x, y)
