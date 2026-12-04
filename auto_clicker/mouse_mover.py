"""
Movimento Automático do Mouse
Descrição: Move o mouse automaticamente em um intervalo configurável
           (útil para evitar inatividade / tela de bloqueio / status "ausente").
"""

import random
import threading
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

MIN_INTERVAL_SECONDS = 0.5
MAX_INTERVAL_SECONDS = 86400  # 24h
MIN_DISTANCE_PX = 1
MAX_DISTANCE_PX = 500


@dataclass(frozen=True)
class MouseMoverConfig:
    interval_seconds: float = 30.0
    distance_px: int = 10
    return_to_origin: bool = True

    def validate(self) -> None:
        """Lança ValueError com mensagem amigável se a configuração for inválida."""
        if not (MIN_INTERVAL_SECONDS <= self.interval_seconds <= MAX_INTERVAL_SECONDS):
            raise ValueError(
                f"O intervalo deve estar entre {MIN_INTERVAL_SECONDS} e "
                f"{MAX_INTERVAL_SECONDS} segundos."
            )
        if not (MIN_DISTANCE_PX <= self.distance_px <= MAX_DISTANCE_PX):
            raise ValueError(
                f"A distância deve estar entre {MIN_DISTANCE_PX} e {MAX_DISTANCE_PX} pixels."
            )


class MouseMover:
    """
    Executa, em uma thread daemon, um pequeno movimento do mouse a cada
    `interval_seconds`. As funções de mouse são injetadas para permitir
    testes sem pyautogui/display.
    """

    def __init__(
        self,
        move_to: Callable[[int, int], None],
        get_position: Callable[[], Tuple[int, int]],
        get_screen_size: Callable[[], Tuple[int, int]],
        on_move: Optional[Callable[[int], None]] = None,
        on_error: Optional[Callable[[Exception], None]] = None,
        rng: Optional[random.Random] = None,
    ):
        self._move_to = move_to
        self._get_position = get_position
        self._get_screen_size = get_screen_size
        self._on_move = on_move
        self._on_error = on_error
        self._rng = rng or random.Random()

        # Um Event por execução: uma thread antiga que ainda esteja finalizando
        # nunca é "reativada" por um novo start().
        self._stop_event = threading.Event()
        self._stop_event.set()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.move_count = 0

    @property
    def is_running(self) -> bool:
        return (
            not self._stop_event.is_set()
            and self._thread is not None
            and self._thread.is_alive()
        )

    def start(self, config: MouseMoverConfig) -> None:
        config.validate()
        with self._lock:
            if self.is_running:
                return
            self._stop_event = threading.Event()
            self.move_count = 0
            self._thread = threading.Thread(
                target=self._run,
                args=(config, self._stop_event),
                daemon=True,
                name="MouseMover",
            )
            self._thread.start()

    def stop(self, timeout: Optional[float] = None) -> None:
        """
        Sinaliza a parada. Por padrão não bloqueia: chamar join() a partir da
        thread do Tkinter pode travar se a worker estiver usando root.after().
        Passe `timeout` apenas fora da thread da GUI (ex.: testes).
        """
        with self._lock:
            self._stop_event.set()
            thread = self._thread
        if (
            timeout is not None
            and thread is not None
            and thread is not threading.current_thread()
        ):
            thread.join(timeout)

    def _run(self, config: MouseMoverConfig, stop_event: threading.Event) -> None:
        # Event.wait permite parar imediatamente, sem esperar o intervalo inteiro
        while not stop_event.wait(config.interval_seconds):
            try:
                self.move_once(config)
            except Exception as exc:  # inclui pyautogui.FailSafeException
                stop_event.set()
                if self._on_error:
                    self._on_error(exc)
                return

    def move_once(self, config: MouseMoverConfig) -> Tuple[int, int]:
        """Executa um único movimento e retorna o ponto de destino."""
        x, y = self._get_position()
        target = self._compute_target(x, y, config.distance_px)
        self._move_to(*target)
        if config.return_to_origin:
            self._move_to(x, y)
        self.move_count += 1
        if self._on_move:
            self._on_move(self.move_count)
        return target

    def _compute_target(self, x: int, y: int, distance: int) -> Tuple[int, int]:
        width, height = self._get_screen_size()
        # Mantém 1px de margem para não acionar o FAILSAFE dos cantos do pyautogui
        max_x, max_y = max(1, width - 2), max(1, height - 2)

        dx = self._rng.choice((-1, 1)) * distance
        dy = self._rng.choice((-1, 1)) * distance

        # Se o movimento sairia da tela, inverte a direção naquele eixo
        if not (1 <= x + dx <= max_x):
            dx = -dx
        if not (1 <= y + dy <= max_y):
            dy = -dy

        target_x = min(max(x + dx, 1), max_x)
        target_y = min(max(y + dy, 1), max_y)

        # Garante que houve movimento de fato (ex.: tela minúscula/limites)
        if (target_x, target_y) == (x, y):
            target_x = 1 if x != 1 else max_x
        return target_x, target_y
