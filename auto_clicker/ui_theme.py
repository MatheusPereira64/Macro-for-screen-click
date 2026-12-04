"""
Tema visual e componentes do Macro Clicker (Tkinter puro, sem dependências).
"""

import tkinter as tk
from tkinter import ttk

FONT = "Segoe UI"

# Paleta quente: papel claro, cartões brancos e destaque terracota
BG = "#F4F1EA"
CARD = "#FFFFFF"
BORDER = "#E4DDD0"
TEXT = "#2B2A27"
MUTED = "#8B867D"
HEADER_BG = "#2B2A27"
HEADER_TEXT = "#F4F1EA"
HEADER_MUTED = "#A8A196"
FIELD_BG = "#FBFAF7"
FIELD_DISABLED = "#F0EDE6"
DANGER_TEXT = "#B5462F"

# (normal, hover, pressionado, texto)
VARIANTS = {
    "primary": ("#D97757", "#C96A4B", "#B65C3F", "#FFFFFF"),
    "success": ("#3E8E63", "#357C56", "#2C6A49", "#FFFFFF"),
    "danger": ("#C94F3D", "#B44535", "#9E3B2D", "#FFFFFF"),
    "secondary": ("#EFE9DD", "#E5DDCD", "#D9CFBC", TEXT),
    "ghost_dark": ("#3A3936", "#4A4844", "#55534E", HEADER_TEXT),
}
DISABLED = ("#ECE8E0", "#A9A398")

# Etiquetas de status: (fundo, texto)
PILL_IDLE = ("#EFEBE3", MUTED)
PILL_ACTIVE = ("#E2F1E8", "#2F7A52")


class FlatButton(tk.Label):
    """
    Botão plano com estados visíveis: hover, pressionado (afunda 1px),
    foco por teclado (Tab + Enter/Espaço) e desabilitado.
    """

    def __init__(self, parent, text, command=None, variant="primary",
                 font_size=10, bold=True, padx=14, pady=7, **kwargs):
        self._variant = variant
        self._command = command
        self._enabled = True
        self._hover = False
        self._pressed = False
        self._pady = pady
        normal, _, _, fg = VARIANTS[variant]
        super().__init__(
            parent,
            text=text,
            bg=normal,
            fg=fg,
            font=(FONT, font_size, "bold" if bold else "normal"),
            padx=padx,
            pady=pady,
            cursor="hand2",
            takefocus=1,
            highlightthickness=2,
            highlightbackground=parent.cget("bg"),
            highlightcolor=VARIANTS["primary"][2],
            **kwargs,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<KeyPress-Return>", lambda e: self.invoke())
        self.bind("<KeyPress-space>", lambda e: self.invoke())

    # --- API pública -------------------------------------------------
    def invoke(self):
        if self._enabled and self._command:
            self._command()

    def set_enabled(self, enabled: bool):
        self._enabled = enabled
        self.config(cursor="hand2" if enabled else "arrow",
                    takefocus=1 if enabled else 0)
        self._refresh()

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_variant(self, variant: str):
        self._variant = variant
        self._refresh()

    def set_text(self, text: str):
        self.config(text=text)

    # --- estados -----------------------------------------------------
    def _refresh(self):
        if not self._enabled:
            bg, fg = DISABLED
            self.config(bg=bg, fg=fg)
            return
        normal, hover, pressed, fg = VARIANTS[self._variant]
        if self._pressed and self._hover:
            bg = pressed
        elif self._hover:
            bg = hover
        else:
            bg = normal
        self.config(bg=bg, fg=fg)

    def _on_enter(self, _event):
        self._hover = True
        self._refresh()

    def _on_leave(self, _event):
        self._hover = False
        self._refresh()

    def _on_press(self, _event):
        if not self._enabled:
            return
        self._pressed = True
        self.focus_set()
        self._refresh()

    def _on_release(self, event):
        was_pressed = self._pressed
        self._pressed = False
        inside = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        self._hover = inside
        self._refresh()
        if was_pressed and inside:
            self.invoke()


def card(parent, title, status_var=None):
    """
    Cartão com borda de 1px e título. Retorna (conteúdo, etiqueta_status);
    a etiqueta de status (opcional) fica alinhada à direita do título.
    """
    outer = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
    outer.pack(fill=tk.X, pady=(0, 8))
    inner = tk.Frame(outer, bg=CARD, padx=16, pady=10)
    inner.pack(fill=tk.BOTH, expand=True)
    header = tk.Frame(inner, bg=CARD)
    header.pack(fill=tk.X, pady=(0, 6))
    dot = tk.Canvas(header, width=8, height=8, bg=CARD, highlightthickness=0)
    dot.create_oval(0, 0, 8, 8, fill=VARIANTS["primary"][0], outline="")
    dot.pack(side=tk.LEFT, padx=(0, 8))
    tk.Label(header, text=title, bg=CARD, fg=TEXT, font=(FONT, 10, "bold")).pack(side=tk.LEFT)
    status = None
    if status_var is not None:
        status = pill(header, status_var)
        status.pack(side=tk.RIGHT)
    body = tk.Frame(inner, bg=CARD)
    body.pack(fill=tk.X)
    return body, status


def field_label(parent, text, hint=None):
    frame = tk.Frame(parent, bg=CARD)
    tk.Label(frame, text=text, bg=CARD, fg=TEXT, font=(FONT, 9)).pack(side=tk.LEFT)
    if hint:
        tk.Label(frame, text=hint, bg=CARD, fg=MUTED, font=(FONT, 8)).pack(side=tk.LEFT, padx=(6, 0))
    return frame


def entry(parent, variable, width=10):
    return tk.Entry(
        parent,
        textvariable=variable,
        width=width,
        font=(FONT, 10),
        relief=tk.FLAT,
        bg=FIELD_BG,
        fg=TEXT,
        insertbackground=TEXT,
        disabledbackground=FIELD_DISABLED,
        disabledforeground=MUTED,
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=VARIANTS["primary"][0],
    )


def pill(parent, textvariable):
    return tk.Label(
        parent,
        textvariable=textvariable,
        bg=PILL_IDLE[0],
        fg=PILL_IDLE[1],
        font=(FONT, 9, "bold"),
        padx=10,
        pady=3,
    )


def set_pill(label, active: bool):
    bg, fg = PILL_ACTIVE if active else PILL_IDLE
    label.config(bg=bg, fg=fg)


def apply_ttk_style(root):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        return
    style.configure(
        "TCombobox",
        fieldbackground=FIELD_BG,
        background=CARD,
        foreground=TEXT,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        arrowcolor=TEXT,
        padding=4,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", FIELD_BG)],
        bordercolor=[("focus", VARIANTS["primary"][0])],
        selectbackground=[("readonly", FIELD_BG)],
        selectforeground=[("readonly", TEXT)],
    )
    style.configure("Horizontal.TProgressbar", background=VARIANTS["primary"][0],
                    troughcolor=BG, bordercolor=BORDER)
