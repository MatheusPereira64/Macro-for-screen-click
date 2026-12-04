"""
Mascote animado do cabeçalho: uma criaturinha laranja em pixel art com uma
faísca de quatro pontas na cabeça. Anda pelo cabeçalho, pisca, dança de vez
em quando (com notinhas musicais), pula a cada movimento automático do mouse
e reage a cliques.
"""

import math
import random
import time
import tkinter as tk

PIXEL = 4
BODY = "#D97757"
BODY_DARK = "#B65C3F"
CHEEK = "#F0A58A"
EYE = "#2B2A27"
SPARK = "#F6C9A8"
SPARK_CORE = "#FFF4EA"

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
SPRITE_W = 14 * PIXEL
SPRITE_H = 10 * PIXEL
FPS_MS = 33


class Mascot:
    def __init__(self, canvas: tk.Canvas, ground_y: int, min_x: int = 16):
        self.canvas = canvas
        self.ground_y = ground_y
        self.min_x = min_x
        self.x = float(canvas.winfo_reqwidth() - 120)
        self.direction = -1
        self.speed = 0.9
        self.walking = True
        self.hop_start = None
        self.hop_height = 18
        self.blink_until = 0.0
        self.next_blink = time.time() + random.uniform(2, 5)
        self.next_pause = time.time() + random.uniform(4, 8)
        self.pause_until = 0.0
        self.spark_speed = 1.0
        self.bubble_text = None
        self.bubble_until = 0.0
        self.particles = []
        self.notes = []
        self.dance_start = 0.0
        self.dance_until = 0.0
        self.next_note = 0.0
        self._after_id = None
        self._t0 = time.time()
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
        self.spark_speed = 3.0 if working else 1.0
        self.speed = 1.4 if working else 0.9

    def poke(self):
        if random.random() < 0.5:
            self.dance(2.5, random.choice(["Dancinha! 🎶", "♪ la la la ♪", "Uhuul!"]))
        else:
            self.hop(random.choice(["Oi! 👋", "Bora clicar!", "hehe", "✨", "Tô de olho!"]))

    # --- animação ----------------------------------------------------
    def _burst(self):
        cx = self.x + SPRITE_W / 2
        cy = self.ground_y - SPRITE_H - 14
        for i in range(8):
            ang = i * math.pi / 4 + random.uniform(-0.2, 0.2)
            spd = random.uniform(1.5, 2.6)
            self.particles.append([cx, cy, math.cos(ang) * spd, math.sin(ang) * spd, 18])

    def _tick(self):
        try:
            self._update()
            self._draw()
        except tk.TclError:
            self._after_id = None
            return
        self._after_id = self.canvas.after(FPS_MS, self._tick)

    def _update(self):
        now = time.time()
        width = max(self.canvas.winfo_width(), self.canvas.winfo_reqwidth())
        max_x = width - SPRITE_W - 16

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
            self.notes.append([self.x + SPRITE_W / 2 + random.uniform(-22, 22),
                               self.ground_y - SPRITE_H - 6, random.choice("♪♫"), 45])
        for n in self.notes:
            n[1] -= 0.7
            n[0] += math.sin(n[3] / 5) * 0.4
            n[3] -= 1
        self.notes = [n for n in self.notes if n[3] > 0]
        if self.walking:
            self.x += self.direction * self.speed
            if self.x <= self.min_x:
                self.x, self.direction = self.min_x, 1
            elif self.x >= max_x:
                self.x, self.direction = max_x, -1

        for p in self.particles:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += 0.08
            p[4] -= 1
        self.particles = [p for p in self.particles if p[4] > 0]

    def _hop_offset(self):
        if self.hop_start is None:
            return 0
        t = (time.time() - self.hop_start) / 0.45
        if t >= 1:
            self.hop_start = None
            return 0
        return -self.hop_height * 4 * t * (1 - t)

    def _draw(self):
        c = self.canvas
        c.delete("mascot")
        c.delete("mascot_fx")
        now = time.time()
        elapsed = now - self._t0

        dancing = self.dancing
        sway = 0
        if dancing:
            # ~2 batidas por segundo: balança de lado, pula no ritmo e vira
            beat = (now - self.dance_start) * 2.2
            sway = math.sin(beat * math.pi) * 5
            bob = -abs(math.sin(beat * math.pi)) * 6
            flip = int(beat) % 2 == 0
        else:
            bob = math.sin(elapsed * 6) * 1.5 if self.walking else math.sin(elapsed * 2) * 1
            flip = self.direction < 0
        left = round(self.x + sway)
        top = round(self.ground_y - SPRITE_H + bob + self._hop_offset())

        def px(col, row, color, tag="mascot"):
            if flip:
                col = 13 - col
            x0 = left + col * PIXEL
            y0 = top + row * PIXEL
            c.create_rectangle(x0, y0, x0 + PIXEL, y0 + PIXEL, fill=color, outline="", tags=tag)

        # sombra no chão
        shadow_w = 22 + (self._hop_offset() / 3)
        cx = left + SPRITE_W / 2
        c.create_oval(cx - shadow_w, self.ground_y + 1, cx + shadow_w, self.ground_y + 5,
                      fill="#3A3936", outline="", tags="mascot_fx")

        for row, line in enumerate(BODY_ROWS):
            for col, ch in enumerate(line):
                if ch == "o":
                    px(col, row, BODY)
                elif ch == "d":
                    px(col, row, BODY_DARK)
                elif ch == "c":
                    px(col, row, CHEEK)

        frame = int(elapsed * 8) % 2 if self.walking else 0
        for col, row in LEGS[frame]:
            px(col, row, BODY_DARK)

        # bracinhos: balançam alternados na dança, ficam abaixados andando
        if dancing:
            up = int((now - self.dance_start) * 4.4) % 2 == 0
            left_arm, right_arm = (ARMS_UP, ARMS_DOWN) if up else (ARMS_DOWN, ARMS_UP)
        else:
            left_arm = right_arm = ARMS_DOWN
        for col, row in left_arm:
            px(col, row, BODY_DARK)
        for col, row in right_arm:
            px(13 - col, row, BODY_DARK)

        # na dança os olhos ficam felizes (fechadinhos)
        eyes = EYES_CLOSED if (now < self.blink_until or dancing) else EYES_OPEN
        for col, row in eyes:
            px(col, row, EYE)

        self._draw_spark(cx, top - 10, elapsed)

        for x, y, _, _, life in self.particles:
            r = 1.5 + life / 10
            c.create_oval(x - r, y - r, x + r, y + r, fill=SPARK, outline="", tags="mascot_fx")

        for x, y, note, life in self.notes:
            shade = "#F6C9A8" if life > 15 else "#8A6A58"
            c.create_text(x, y, text=note, fill=shade, font=("Segoe UI Symbol", 11, "bold"),
                          tags="mascot_fx")

        if self.bubble_text and now < self.bubble_until:
            self._draw_bubble(cx, top - 26)
        c.tag_raise("mascot")

    def _draw_spark(self, cx, cy, elapsed):
        angle = elapsed * self.spark_speed
        pulse = 1 + 0.18 * math.sin(elapsed * 4)
        outer, inner = 8 * pulse, 2.6 * pulse
        points = []
        for i in range(8):
            r = outer if i % 2 == 0 else inner
            a = angle + i * math.pi / 4
            points += [cx + math.cos(a) * r, cy + math.sin(a) * r]
        self.canvas.create_polygon(points, fill=SPARK, outline="", tags="mascot")
        self.canvas.create_oval(cx - 1.5, cy - 1.5, cx + 1.5, cy + 1.5,
                                fill=SPARK_CORE, outline="", tags="mascot")

    def _draw_bubble(self, cx, bottom):
        c = self.canvas
        text_id = c.create_text(cx, bottom - 10, text=self.bubble_text, fill="#2B2A27",
                                font=("Segoe UI", 9, "bold"), tags="mascot_fx")
        x0, y0, x1, y1 = c.bbox(text_id)
        width = max(self.canvas.winfo_width(), self.canvas.winfo_reqwidth())
        shift = 0
        if x0 - 8 < 4:
            shift = 4 - (x0 - 8)
        elif x1 + 8 > width - 4:
            shift = (width - 4) - (x1 + 8)
        c.move(text_id, shift, 0)
        x0, x1 = x0 + shift, x1 + shift
        bubble = c.create_rectangle(x0 - 8, y0 - 4, x1 + 8, y1 + 4, fill="#FFF8F0",
                                    outline="", tags="mascot_fx")
        tail = c.create_polygon(cx - 4, y1 + 4, cx + 4, y1 + 4, cx, y1 + 9,
                                fill="#FFF8F0", outline="", tags="mascot_fx")
        c.tag_raise(text_id, bubble)
        c.tag_lower(tail, text_id)
