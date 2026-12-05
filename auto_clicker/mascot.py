"""
Mascote animado do cabeçalho: uma criaturinha laranja em pixel art com uma
faísca de quatro pontas na cabeça. Anda pelo cabeçalho, pisca, dança de vez
em quando (com notinhas musicais), pula a cada movimento automático do mouse
e reage a cliques.

Desempenho: cada pose do sprite é pré-renderizada uma única vez em um
PhotoImage (cache) e os itens do canvas são persistentes — a cada quadro só
coordenadas são atualizadas, em vez de apagar e recriar ~130 retângulos.
Com a janela minimizada a animação desacelera para quase zero.
"""

import math
import random
import time
import tkinter as tk
import tkinter.font as tkfont

BODY = "#D97757"
BODY_DARK = "#B65C3F"
CHEEK = "#F0A58A"
EYE = "#2B2A27"
SPARK = "#F6C9A8"
SPARK_CORE = "#FFF4EA"
SHADOW = "#3A3936"
BUBBLE_BG = "#FFF8F0"
BUBBLE_TEXT = "#2B2A27"
NOTE_FRESH, NOTE_FADING = "#F6C9A8", "#8A6A58"

# Corpo 14x9 (cada caractere = 1 pixel). o=corpo, d=sombra, c=bochecha
BODY_ROWS = [
    "...oooooooo...",
    ".oooooooooooo.",
    "oooooooooooooo",
    "oooooooooooooo",
    "oooooooooooooo",
    "occoooooooocco",
    "oooooooooooooo",
    ".dddddddddddd.",
    "..dddddddddd..",
]
# Olhos (coluna, linha) relativos ao corpo, olhando para a direita
EYES_OPEN = [(4, 2), (4, 3), (9, 2), (9, 3)]
EYES_CLOSED = [(4, 3), (5, 3), (9, 3), (10, 3)]
# Bracinhos (coluna -1 = lado esquerdo; espelhados para o direito)
ARMS_UP = [(-1, 1), (-1, 2)]
ARMS_DOWN = [(-1, 4), (-1, 5)]
# Pernas: dois quadros de caminhada
LEGS = [
    [(2, 9), (5, 9), (8, 9), (11, 9)],
    [(3, 9), (6, 9), (7, 9), (10, 9)],
]
GRID_COLS, GRID_ROWS = 16, 10  # 14 colunas do corpo + 1 de cada lado para os braços
FPS_MS = 33
HIDDEN_FPS_MS = 400  # janela minimizada: só verifica se voltou a aparecer

# Poses dos braços: ambos abaixados / esquerdo levantado / direito levantado
ARMS_REST, ARMS_LEFT_UP, ARMS_RIGHT_UP = 0, 1, 2


def sprite_grid(flip: bool, legs: int, eyes_closed: bool, arms: int):
    """Matriz GRID_ROWS x GRID_COLS de cores (None = transparente) para uma pose."""
    grid = [[None] * GRID_COLS for _ in range(GRID_ROWS)]

    def put(col, row, color):
        grid[row][col + 1] = color  # +1: a coluna -1 (braço) vira índice 0

    colors = {"o": BODY, "d": BODY_DARK, "c": CHEEK}
    for row, line in enumerate(BODY_ROWS):
        for col, ch in enumerate(line):
            if ch in colors:
                put(col, row, colors[ch])
    for col, row in LEGS[legs]:
        put(col, row, BODY_DARK)
    left_arm = ARMS_UP if arms == ARMS_LEFT_UP else ARMS_DOWN
    right_arm = ARMS_UP if arms == ARMS_RIGHT_UP else ARMS_DOWN
    for col, row in left_arm:
        put(col, row, BODY_DARK)
    for col, row in right_arm:
        put(13 - col, row, BODY_DARK)
    for col, row in (EYES_CLOSED if eyes_closed else EYES_OPEN):
        put(col, row, EYE)
    if flip:
        grid = [list(reversed(r)) for r in grid]
    return grid


class Mascot:
    def __init__(self, canvas: tk.Canvas, ground_y: int, min_x: int = 16,
                 scale: float = 1.0, font_family: str = "TkDefaultFont"):
        self.canvas = canvas
        self.ground_y = ground_y
        self.scale = scale
        self.pixel = max(2, int(round(4 * scale)))
        self.sprite_w = 14 * self.pixel
        self.sprite_h = 10 * self.pixel
        self.min_x = min_x
        self.x = float(canvas.winfo_reqwidth() - 120 * scale)
        self.direction = -1
        self.speed = 0.9 * scale
        self.walking = True
        self.hop_start = None
        self.hop_height = 18 * scale
        self.blink_until = 0.0
        self.next_blink = time.time() + random.uniform(2, 5)
        self.next_pause = time.time() + random.uniform(4, 8)
        self.pause_until = 0.0
        self.spark_speed = 1.0
        self.working = False
        self.bubble_text = None
        self.bubble_until = 0.0
        self.particles = []  # [x, y, vx, vy, vida, item]
        self.notes = []      # [x, y, vida, item]
        self.dance_start = 0.0
        self.dance_until = 0.0
        self.next_note = 0.0
        self._after_id = None
        self._t0 = time.time()
        self._sprites = {}
        self._sprite_key = None
        self._bubble_shown_text = None
        self._bubble_size = (0, 0)

        self._bubble_font = tkfont.Font(canvas, family=font_family, size=9, weight="bold")
        self._note_font = tkfont.Font(canvas, family=font_family, size=11, weight="bold")
        self._create_items()

        canvas.tag_bind("mascot", "<Button-1>", lambda e: self.poke())
        canvas.tag_bind("mascot", "<Enter>", lambda e: canvas.config(cursor="hand2"))
        canvas.tag_bind("mascot", "<Leave>", lambda e: canvas.config(cursor=""))

    # --- reações públicas -------------------------------------------
    def start(self):
        if self._after_id is None:
            self._tick()

    def stop(self):
        if self._after_id is not None:
            try:
                self.canvas.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def hop(self, text=None):
        self.hop_start = time.time()
        self._burst()
        if text:
            self.say(text)

    def dance(self, seconds=3.0, text=None):
        now = time.time()
        if now >= self.dance_until:
            self.dance_start = now
        self.dance_until = now + seconds
        if text:
            self.say(text, min(seconds, 2.5))

    @property
    def dancing(self) -> bool:
        return time.time() < self.dance_until

    def say(self, text, seconds=1.8):
        self.bubble_text = text
        self.bubble_until = time.time() + seconds

    def set_working(self, working: bool):
        self.working = working
        self.spark_speed = 3.0 if working else 1.0
        self.speed = (1.4 if working else 0.9) * self.scale

    def poke(self):
        if random.random() < 0.5:
            self.dance(2.5, random.choice(["Dancinha! ♪", "♪ la la la ♫", "Uhuul!"]))
        else:
            self.hop(random.choice(["Oi! o/", "Bora clicar!", "hehe", "✨", "Tô de olho!"]))

    # --- itens persistentes do canvas ----------------------------------
    def _create_items(self):
        c = self.canvas
        self._shadow = c.create_oval(0, 0, 0, 0, fill=SHADOW, outline="", tags="mascot_fx")
        self._sprite = c.create_image(0, 0, anchor=tk.NW, tags="mascot")
        self._spark = c.create_polygon(0, 0, 0, 0, 0, 0, fill=SPARK, outline="", tags="mascot")
        self._spark_core = c.create_oval(0, 0, 0, 0, fill=SPARK_CORE, outline="", tags="mascot")
        self._bubble_box = c.create_rectangle(0, 0, 0, 0, fill=BUBBLE_BG, outline="",
                                              state=tk.HIDDEN, tags="mascot_fx")
        self._bubble_tail = c.create_polygon(0, 0, 0, 0, 0, 0, fill=BUBBLE_BG, outline="",
                                             state=tk.HIDDEN, tags="mascot_fx")
        self._bubble_label = c.create_text(0, 0, text="", fill=BUBBLE_TEXT, font=self._bubble_font,
                                           state=tk.HIDDEN, tags="mascot_fx")

    def _sprite_image(self, key):
        """PhotoImage da pose (criado uma vez e reaproveitado)."""
        image = self._sprites.get(key)
        if image is None:
            grid = sprite_grid(*key)
            base = tk.PhotoImage(master=self.canvas, width=GRID_COLS, height=GRID_ROWS)
            for row, colors in enumerate(grid):
                for col, color in enumerate(colors):
                    if color:
                        base.put(color, to=(col, row))
            image = base.zoom(self.pixel, self.pixel)
            self._sprites[key] = image
        return image

    # --- animação ----------------------------------------------------
    def _burst(self):
        cx = self.x + self.sprite_w / 2
        cy = self.ground_y - self.sprite_h - 14 * self.scale
        for i in range(8):
            ang = i * math.pi / 4 + random.uniform(-0.2, 0.2)
            spd = random.uniform(1.5, 2.6) * self.scale
            item = self.canvas.create_oval(0, 0, 0, 0, fill=SPARK, outline="", tags="mascot_fx")
            self.particles.append([cx, cy, math.cos(ang) * spd, math.sin(ang) * spd, 18, item])

    def _tick(self):
        try:
            if self.canvas.winfo_viewable():
                self._update()
                self._draw()
                delay = FPS_MS
            else:
                delay = HIDDEN_FPS_MS
        except tk.TclError:
            self._after_id = None
            return
        self._after_id = self.canvas.after(delay, self._tick)

    def _update(self):
        now = time.time()
        width = max(self.canvas.winfo_width(), self.canvas.winfo_reqwidth())
        max_x = width - self.sprite_w - 16 * self.scale

        if now >= self.next_blink:
            self.blink_until = now + 0.14
            self.next_blink = now + random.uniform(2.5, 6)

        if now >= self.next_pause and now >= self.pause_until and not self.dancing:
            # às vezes só para; às vezes para e dança
            if random.random() < 0.5:
                self.dance(random.uniform(2.0, 3.5))
                self.pause_until = self.dance_until
            else:
                self.pause_until = now + random.uniform(1.0, 2.5)
            self.next_pause = self.pause_until + random.uniform(4, 8)

        self.walking = now >= self.pause_until and not self.dancing

        if self.dancing and now >= self.next_note:
            self.next_note = now + 0.45
            x = self.x + self.sprite_w / 2 + random.uniform(-22, 22) * self.scale
            y = self.ground_y - self.sprite_h - 6 * self.scale
            item = self.canvas.create_text(x, y, text=random.choice("♪♫"), fill=NOTE_FRESH,
                                           font=self._note_font, tags="mascot_fx")
            self.notes.append([x, y, 45, item])
        alive = []
        for n in self.notes:
            n[1] -= 0.7 * self.scale
            n[0] += math.sin(n[2] / 5) * 0.4 * self.scale
            n[2] -= 1
            if n[2] > 0:
                alive.append(n)
            else:
                self.canvas.delete(n[3])
        self.notes = alive

        if self.walking:
            self.x += self.direction * self.speed
            if self.x <= self.min_x:
                self.x, self.direction = self.min_x, 1
            elif self.x >= max_x:
                self.x, self.direction = max_x, -1

        alive = []
        for p in self.particles:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += 0.08 * self.scale
            p[4] -= 1
            if p[4] > 0:
                alive.append(p)
            else:
                self.canvas.delete(p[5])
        self.particles = alive

    def _hop_offset(self, now):
        if self.hop_start is None:
            return 0
        t = (now - self.hop_start) / 0.45
        if t >= 1:
            self.hop_start = None
            return 0
        return -self.hop_height * 4 * t * (1 - t)

    def _draw(self):
        c = self.canvas
        now = time.time()
        elapsed = now - self._t0
        dancing = self.dancing
        sway = 0
        if dancing:
            # ~2 batidas por segundo: balança de lado, pula no ritmo e vira
            beat = (now - self.dance_start) * 2.2
            sway = math.sin(beat * math.pi) * 5 * self.scale
            bob = -abs(math.sin(beat * math.pi)) * 6 * self.scale
            flip = int(beat) % 2 == 0
            left_up = int((now - self.dance_start) * 4.4) % 2 == 0
            arms = ARMS_LEFT_UP if left_up else ARMS_RIGHT_UP
        else:
            amplitude = 1.5 if self.walking else 1
            bob = math.sin(elapsed * (6 if self.walking else 2)) * amplitude * self.scale
            flip = self.direction < 0
            arms = ARMS_REST

        hop = self._hop_offset(now)
        left = round(self.x + sway)
        top = round(self.ground_y - self.sprite_h + bob + hop)
        legs = int(elapsed * 8) % 2 if self.walking else 0
        # na dança os olhos ficam felizes (fechadinhos)
        eyes_closed = now < self.blink_until or dancing

        key = (flip, legs, eyes_closed, arms)
        if key != self._sprite_key:
            c.itemconfigure(self._sprite, image=self._sprite_image(key))
            self._sprite_key = key
        c.coords(self._sprite, left - self.pixel, top)

        cx = left + self.sprite_w / 2
        shadow_w = (22 * self.scale) + hop / 3
        c.coords(self._shadow, cx - shadow_w, self.ground_y + 1, cx + shadow_w,
                 self.ground_y + 1 + 4 * self.scale)

        self._draw_spark(cx, top - 10 * self.scale, elapsed)

        for x, y, _, _, life, item in self.particles:
            r = (1.5 + life / 10) * self.scale
            c.coords(item, x - r, y - r, x + r, y + r)
        for x, y, life, item in self.notes:
            c.coords(item, x, y)
            if life == 15:
                c.itemconfigure(item, fill=NOTE_FADING)

        self._draw_bubble(cx, top - 26 * self.scale, now)
        c.tag_raise("mascot")

    def _draw_spark(self, cx, cy, elapsed):
        angle = elapsed * self.spark_speed
        pulse = (1 + 0.18 * math.sin(elapsed * 4)) * self.scale
        outer, inner = 8 * pulse, 2.6 * pulse
        points = []
        for i in range(8):
            r = outer if i % 2 == 0 else inner
            a = angle + i * math.pi / 4
            points += [cx + math.cos(a) * r, cy + math.sin(a) * r]
        self.canvas.coords(self._spark, *points)
        core = 1.5 * self.scale
        self.canvas.coords(self._spark_core, cx - core, cy - core, cx + core, cy + core)

    def _draw_bubble(self, cx, bottom, now):
        c = self.canvas
        items = (self._bubble_box, self._bubble_tail, self._bubble_label)
        visible = bool(self.bubble_text) and now < self.bubble_until
        if not visible:
            if self._bubble_shown_text is not None:
                for item in items:
                    c.itemconfigure(item, state=tk.HIDDEN)
                self._bubble_shown_text = None
            return
        if self._bubble_shown_text != self.bubble_text:
            for item in items:
                c.itemconfigure(item, state=tk.NORMAL)
            c.itemconfigure(self._bubble_label, text=self.bubble_text)
            x0, y0, x1, y1 = c.bbox(self._bubble_label) or (0, 0, 0, 0)
            self._bubble_size = (x1 - x0, y1 - y0)
            self._bubble_shown_text = self.bubble_text

        s = self.scale
        text_w, text_h = self._bubble_size
        width = max(c.winfo_width(), c.winfo_reqwidth())
        pad_x, pad_y = 8 * s, 4 * s
        center_y = bottom - 10 * s
        half = text_w / 2 + pad_x
        # mantém o balão inteiro dentro do cabeçalho
        center_x = min(max(cx, half + 4 * s), width - half - 4 * s)
        x0, x1 = center_x - half, center_x + half
        y0, y1 = center_y - text_h / 2 - pad_y, center_y + text_h / 2 + pad_y
        c.coords(self._bubble_label, center_x, center_y)
        c.coords(self._bubble_box, x0, y0, x1, y1)
        c.coords(self._bubble_tail, cx - 4 * s, y1, cx + 4 * s, y1, cx, y1 + 5 * s)
        c.tag_raise(self._bubble_box)
        c.tag_raise(self._bubble_tail)
        c.tag_raise(self._bubble_label)
