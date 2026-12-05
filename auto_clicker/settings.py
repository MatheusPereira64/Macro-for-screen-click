"""
Configurações persistentes e validação dos campos do Macro Clicker.

As preferências (um conjunto de configurações por perfil; veja profiles.py) ficam em:
  - Windows: %LOCALAPPDATA%\\MacroClicker\\settings.json
  - Outros:  $XDG_CONFIG_HOME/macroclicker/settings.json (~/.config/...)
Desde os perfis, o app grava profiles.json nessa mesma pasta; o settings.json
(formato antigo, um único conjunto) só é lido para migração e não é alterado.
Funções puras (sem Tkinter), testáveis isoladamente.
"""

import json
import os
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import click_macro
import hotkeys
from mouse_mover import (MAX_DISTANCE_PX, MAX_INTERVAL_SECONDS, MIN_DISTANCE_PX,
                         MIN_INTERVAL_SECONDS)

MIN_CLICK_INTERVAL = click_macro.MIN_INTERVAL_SECONDS
MAX_CLICK_INTERVAL = click_macro.MAX_INTERVAL_SECONDS

APP_DIR_NAME = "MacroClicker"
SETTINGS_FILE = "settings.json"

MIN_CLICKS, MAX_CLICKS = 1, 100
BUTTONS = ("left", "right", "middle")
BUTTON_LABELS = {"left": "Esquerdo", "right": "Direito", "middle": "Meio"}

Bounds = Tuple[int, int, int, int]  # (left, top, width, height)


@dataclass
class Settings:
    x: int = 960
    y: int = 540
    hotkey: str = "f6"
    clicks: int = 1
    button: str = "left"
    click_interval: float = click_macro.BASE_DELAY
    move_interval: float = 30.0
    move_distance: int = 10
    move_return: bool = True


def settings_dir() -> Path:
    if sys.platform == "win32":
        base = os.getenv("LOCALAPPDATA") or os.path.join(Path.home(), "AppData", "Local")
        return Path(base) / APP_DIR_NAME
    base = os.getenv("XDG_CONFIG_HOME") or os.path.join(Path.home(), ".config")
    return Path(base) / APP_DIR_NAME.lower()


def settings_path() -> Path:
    return settings_dir() / SETTINGS_FILE


def load(path: Optional[Path] = None) -> Settings:
    """Carrega as preferências; valores ausentes ou inválidos usam o padrão."""
    path = Path(path) if path else settings_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Settings()
    return from_dict(raw)


def from_dict(raw, problems: Optional[List[str]] = None) -> Settings:
    """
    Converte um dicionário (JSON) em Settings, campo a campo: cada valor
    ausente, de tipo errado ou fora da faixa volta ao padrão. Os nomes dos
    campos corrigidos são adicionados a `problems` (se fornecida).
    Campos desconhecidos são ignorados.
    """
    defaults = Settings()
    if not isinstance(raw, dict):
        if problems is not None:
            problems.append("*")
        return defaults
    fixed = []

    values = {}
    for f in fields(Settings):
        default = getattr(defaults, f.name)
        if f.name not in raw:
            values[f.name] = default
            continue
        value = raw[f.name]
        try:
            if isinstance(default, bool):
                if not isinstance(value, bool):
                    raise TypeError
            elif isinstance(default, int):
                if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
                    raise TypeError
                value = int(value)
            elif isinstance(default, float):
                if isinstance(value, bool):
                    raise TypeError
                value = float(value)
                if value != value or value in (float("inf"), float("-inf")):
                    raise ValueError
            else:
                if not isinstance(value, str):
                    raise TypeError
        except (TypeError, ValueError, OverflowError):
            value = default
            fixed.append(f.name)
        values[f.name] = value

    s = Settings(**values)
    checks = (
        ("button", s.button in BUTTONS),
        ("hotkey", hotkeys.is_plausible(s.hotkey)),
        ("clicks", MIN_CLICKS <= s.clicks <= MAX_CLICKS),
        ("click_interval", MIN_CLICK_INTERVAL <= s.click_interval <= MAX_CLICK_INTERVAL),
        ("move_interval", MIN_INTERVAL_SECONDS <= s.move_interval <= MAX_INTERVAL_SECONDS),
        ("move_distance", MIN_DISTANCE_PX <= s.move_distance <= MAX_DISTANCE_PX),
    )
    for name, ok in checks:
        if not ok:
            setattr(s, name, getattr(defaults, name))
            fixed.append(name)
    s.hotkey = hotkeys.normalize(s.hotkey)
    if problems is not None:
        problems.extend(dict.fromkeys(fixed))
    return s


def save(settings: Settings, path: Optional[Path] = None) -> bool:
    """Grava de forma atômica (arquivo temporário + replace). Retorna sucesso."""
    return write_json_atomic(Path(path) if path else settings_path(), asdict(settings))


# No Windows, os.replace falha com PermissionError enquanto outro processo
# (antivírus, indexador, backup) está com o arquivo aberto por um instante.
REPLACE_ATTEMPTS = 6
REPLACE_RETRY_DELAY = 0.05  # s; espera cresce a cada tentativa (~0,75 s no total)


def _replace_with_retry(src, dst) -> None:
    for attempt in range(1, REPLACE_ATTEMPTS + 1):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == REPLACE_ATTEMPTS:
                raise
            time.sleep(REPLACE_RETRY_DELAY * attempt)


def write_json_atomic(path: Path, data) -> bool:
    """Grava JSON via arquivo temporário + os.replace: nunca deixa arquivo pela metade."""
    path = Path(path)
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.stem}-", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        _replace_with_retry(tmp, path)
        return True
    except OSError:
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        return False


# --- Validação -------------------------------------------------------------------
def parse_int(text) -> int:
    text = str(text).strip()
    if not text or not text.lstrip("+-").isdigit():
        raise ValueError(text)
    return int(text)


def parse_float(text) -> float:
    value = float(str(text).strip().replace(",", "."))
    if value != value or value in (float("inf"), float("-inf")):  # NaN / infinito
        raise ValueError(text)
    return value


def format_number(value: float) -> str:
    """30.0 -> "30"; 0.5 -> "0,5" (formato brasileiro)."""
    return f"{value:g}".replace(".", ",")


def validate_click(x_text, y_text, clicks_text, hotkey,
                   bounds: Optional[Bounds] = None,
                   interval_text=None) -> Tuple[Dict[str, int], Dict[str, str]]:
    """
    Valida os campos do macro de clique.
    Retorna (valores, erros) — `erros` mapeia nome do campo -> mensagem.
    Coordenadas negativas são aceitas (monitor à esquerda/acima do principal)
    desde que estejam dentro da área de trabalho virtual. `bounds=None` valida
    só o formato (útil para salvar perfis feitos em outra configuração de tela).
    `interval_text` (opcional) valida também o intervalo entre disparos (segundos).
    """
    values, errors = {}, {}
    for name, text in (("x", x_text), ("y", y_text)):
        try:
            values[name] = parse_int(text)
        except ValueError:
            errors[name] = f"Coordenada {name.upper()} precisa ser um número inteiro."

    if bounds and not errors:
        left, top, width, height = bounds
        if not (left <= values["x"] < left + width and top <= values["y"] < top + height):
            errors["x"] = errors["y"] = (
                f"A posição ({values['x']}, {values['y']}) está fora da tela."
            )

    try:
        values["clicks"] = parse_int(clicks_text)
        if not MIN_CLICKS <= values["clicks"] <= MAX_CLICKS:
            raise ValueError
    except ValueError:
        errors["clicks"] = f"Cliques: use um número de {MIN_CLICKS} a {MAX_CLICKS}."

    if not hotkeys.is_plausible(hotkey):
        errors["hotkey"] = "Defina a tecla de ativação (clique no campo e pressione a tecla)."

    if interval_text is not None:
        try:
            values["click_interval"] = parse_float(interval_text)
            if not MIN_CLICK_INTERVAL <= values["click_interval"] <= MAX_CLICK_INTERVAL:
                raise ValueError
        except ValueError:
            errors["click_interval"] = (
                f"Intervalo entre disparos: use de {format_number(MIN_CLICK_INTERVAL)} a "
                f"{format_number(MAX_CLICK_INTERVAL)} segundos."
            )
    return values, errors


def validate_move(interval_text, distance_text) -> Tuple[Dict[str, float], Dict[str, str]]:
    values, errors = {}, {}
    try:
        values["interval"] = parse_float(interval_text)
        if not MIN_INTERVAL_SECONDS <= values["interval"] <= MAX_INTERVAL_SECONDS:
            raise ValueError
    except ValueError:
        errors["interval"] = (
            f"Intervalo: use de {format_number(MIN_INTERVAL_SECONDS)} a "
            f"{MAX_INTERVAL_SECONDS} segundos."
        )
    try:
        values["distance"] = parse_int(distance_text)
        if not MIN_DISTANCE_PX <= values["distance"] <= MAX_DISTANCE_PX:
            raise ValueError
    except ValueError:
        errors["distance"] = f"Distância: use de {MIN_DISTANCE_PX} a {MAX_DISTANCE_PX} pixels."
    return values, errors
