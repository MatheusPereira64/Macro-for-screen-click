"""
Macro de clique: enquanto a tecla de ativação estiver pressionada, clica na
posição configurada com pequenas variações aleatórias de posição e tempo.

As funções de mouse/teclado são injetadas (como em mouse_mover.py), então a
lógica é testável sem pyautogui, keyboard ou display.
"""

import random
import threading
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

Bounds = Tuple[int, int, int, int]  # (left, top, width, height)

JITTER_PX = 3          # variação de posição: ±3 px em X e Y
# Pausa entre rajadas enquanto a tecla segue pressionada (configurável por perfil).
# A pausa real varia ±50% em torno do intervalo: com o padrão de 0,08 s fica entre
# 0,04 e 0,12 s, exatamente o comportamento das versões anteriores.
BASE_DELAY = 0.08
DELAY_JITTER_RATIO = 0.5
MIN_INTERVAL_SECONDS = 0.02
MAX_INTERVAL_SECONDS = 60.0
DELAY_VARIATION = BASE_DELAY * DELAY_JITTER_RATIO  # 0,04 s (compatibilidade)
MIN_DELAY = BASE_DELAY - DELAY_VARIATION           # 0,04 s (compatibilidade)
POLL_SECONDS = 0.01    # frequência de leitura da tecla


@dataclass(frozen=True)
class ClickConfig:
    x: int
    y: int
    hotkey: str
    clicks: int = 1
    button: str = "left"
    jitter_px: int = JITTER_PX
    interval: float = BASE_DELAY


class ClickMacro:
    def __init__(
        self,
        click: Callable[[int, int, int, str], None],
        is_pressed: Callable[[str], bool],
        get_screen_bounds: Optional[Callable[[], Bounds]] = None,
        on_click: Optional[Callable[[int], None]] = None,
        on_error: Optional[Callable[[Exception], None]] = None,
        rng: Optional[random.Random] = None,
    ):
        self._click = click
        self._is_pressed = is_pressed
        self._get_screen_bounds = get_screen_bounds
        self._on_click = on_click
        self._on_error = on_error
        self._rng = rng or random.Random()
        # Um Event por execução: parar e reiniciar rápido nunca deixa duas
        # threads clicando ao mesmo tempo (a antiga vê o seu Event já setado).
        self._stop_event = threading.Event()
        self._stop_event.set()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.click_count = 0

    @property
    def is_running(self) -> bool:
        return (
            not self._stop_event.is_set()
            and self._thread is not None
            and self._thread.is_alive()
        )

    def start(self, config: ClickConfig) -> None:
        with self._lock:
            if self.is_running:
                return
            self._stop_event = threading.Event()
            self.click_count = 0
            self._thread = threading.Thread(
                target=self._run, args=(config, self._stop_event), daemon=True, name="ClickMacro"
            )
            self._thread.start()

    def stop(self, timeout: Optional[float] = None) -> None:
        """Não bloqueia por padrão (seguro para chamar da thread do Tkinter)."""
        with self._lock:
            self._stop_event.set()
            thread = self._thread
        if timeout is not None and thread is not None and thread is not threading.current_thread():
            thread.join(timeout)

    def target_for(self, config: ClickConfig) -> Tuple[int, int]:
        """Posição com variação aleatória, mantida dentro da tela (longe das bordas)."""
        j = max(0, config.jitter_px)
        x = config.x + self._rng.randint(-j, j)
        y = config.y + self._rng.randint(-j, j)
        if self._get_screen_bounds is not None:
            left, top, width, height = self._get_screen_bounds()
            # 1px de margem: a variação nunca empurra o cursor para um canto do FAILSAFE
            x = min(max(x, left + 1), max(left + 1, left + width - 2))
            y = min(max(y, top + 1), max(top + 1, top + height - 2))
        return x, y

    def fire_once(self, config: ClickConfig) -> Tuple[int, int]:
        x, y = self.target_for(config)
        self._click(x, y, config.clicks, config.button)
        self.click_count += 1
        if self._on_click:
            self._on_click(self.click_count)
        return x, y

    def next_delay(self, interval: float = BASE_DELAY) -> float:
        """Pausa aleatória em [intervalo × 0,5, intervalo × 1,5]."""
        variation = interval * DELAY_JITTER_RATIO
        return max(interval - variation, interval + self._rng.uniform(-variation, variation))

    def _run(self, config: ClickConfig, stop_event: threading.Event) -> None:
        try:
            while not stop_event.is_set():
                if self._is_pressed(config.hotkey):
                    self.fire_once(config)
                    # Event.wait: a parada é imediata, mesmo no meio da pausa
                    if stop_event.wait(self.next_delay(config.interval)):
                        break
                stop_event.wait(POLL_SECONDS)
        except Exception as exc:  # inclui pyautogui.FailSafeException
            stop_event.set()
            if self._on_error:
                self._on_error(exc)
