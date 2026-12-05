"""
Verificação e instalação de atualizações (sem Tkinter).

A interface chama estas funções em threads de fundo e recebe o progresso por
callbacks; nenhum widget é tocado aqui.
"""

import os
import re
import shutil
import ssl
import urllib.request
from typing import Callable, Optional

REPO = "MatheusPereira64/Macro-for-screen-click"
BRANCH = "main"
REPO_URL = f"https://github.com/{REPO}"
VERSION_URL = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/auto_clicker/VERSION.txt"
DOWNLOAD_URL = f"https://github.com/{REPO}/raw/{BRANCH}/executables/MacroClicker.exe"
USER_AGENT = "MacroClicker-Updater/1.1"

CHUNK_SIZE = 64 * 1024
MIN_EXE_BYTES = 512 * 1024  # um .exe do PyInstaller tem vários MB


class UpdateCancelled(Exception):
    pass


def parse_version(text: str):
    """"v1.2.3 " -> (1, 2, 3). Partes não numéricas viram 0."""
    parts = re.findall(r"\d+", (text or "").strip().lstrip("vV").split("-")[0])
    return tuple(int(p) for p in parts) or (0,)


def compare_versions(v1: str, v2: str) -> int:
    """-1 se v1 < v2, 0 se iguais, 1 se v1 > v2."""
    a, b = list(parse_version(v1)), list(parse_version(v2))
    size = max(len(a), len(b))
    a += [0] * (size - len(a))
    b += [0] * (size - len(b))
    return (a > b) - (a < b)


def _open(url: str, timeout: float):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=timeout, context=ssl.create_default_context())


def fetch_latest_version(timeout: float = 10) -> str:
    """Lê VERSION.txt da branch principal (uma única requisição, sem API)."""
    with _open(VERSION_URL, timeout) as response:
        text = response.read(64).decode("utf-8", "replace").strip()
    if not re.match(r"^v?\d+(\.\d+)*", text):
        raise ValueError(f"Resposta inesperada do servidor: {text[:20]!r}")
    return text


def download(url: str, dest: str,
             progress: Optional[Callable[[int, int], None]] = None,
             cancelled: Optional[Callable[[], bool]] = None,
             timeout: float = 30) -> str:
    """
    Baixa `url` para `dest`. `progress(baixado, total)` (total=0 se desconhecido).
    Valida que o arquivo é um executável Windows antes de devolver.
    """
    try:
        with _open(url, timeout) as response, open(dest, "wb") as f:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            while True:
                if cancelled and cancelled():
                    raise UpdateCancelled()
                chunk = response.read(CHUNK_SIZE)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
        validate_executable(dest)
        return dest
    except BaseException:
        _silent_remove(dest)
        raise


def validate_executable(path: str) -> None:
    """Evita substituir o app por uma página de erro HTML ou arquivo truncado."""
    with open(path, "rb") as f:
        header = f.read(2)
    if header != b"MZ" or os.path.getsize(path) < MIN_EXE_BYTES:
        raise ValueError("O arquivo baixado não é um executável válido.")


def install_update(new_file: str, current_exe: str, backup_name: str) -> str:
    """
    Troca `current_exe` por `new_file`, mantendo um backup ao lado.

    No Windows não é possível sobrescrever um .exe em execução, mas é possível
    renomeá-lo: por isso o atual vira backup e o novo ocupa o nome original.
    Em caso de falha o executável original é restaurado. Retorna o caminho do backup.
    """
    folder = os.path.dirname(os.path.abspath(current_exe))
    backup = os.path.join(folder, backup_name)
    # backups antigos não servem mais para nada
    for name in os.listdir(folder):
        if name.startswith("MacroClicker_backup_") and name.lower().endswith(".exe"):
            _silent_remove(os.path.join(folder, name))

    had_current = os.path.exists(current_exe)
    if had_current:
        os.replace(current_exe, backup)
    try:
        shutil.move(new_file, current_exe)
    except BaseException:
        if had_current:
            os.replace(backup, current_exe)
        raise
    return backup if had_current else ""


def _silent_remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass
