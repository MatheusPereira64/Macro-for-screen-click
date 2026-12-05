"""
Tema visual e componentes do Macro Clicker (Tkinter puro, sem dependências).

Chame `init(root)` uma única vez, antes de criar qualquer widget: ele escolhe a
fonte disponível no sistema, calcula a escala de DPI e configura o ttk.
"""

import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

# --- Paleta -----------------------------------------------------------------
# Papel claro, cartões brancos e destaque terracota
BG = "#F4F1EA"
CARD = "#FFFFFF"
BORDER = "#E4DDD0"
BORDER_STRONG = "#D3CABA"
TEXT = "#2B2A27"
MUTED = "#8B867D"
HEADER_BG = "#2B2A27"
HEADER_TEXT = "#F4F1EA"
HEADER_MUTED = "#A8A196"
HEADER_LINE = "#3A3936"
FIELD_BG = "#FBFAF7"
FIELD_DISABLED = "#F0EDE6"
ACCENT = "#D97757"
ACCENT_DARK = "#B65C3F"
ACCENT_SOFT = "#FBEDE6"
DANGER = "#C94F3D"
DANGER_TEXT = "#B5462F"
SUCCESS_TEXT = "#2F7A52"
WARN_TEXT = "#9A6A12"

# (normal, hover, pressionado, texto)
VARIANTS = {
    "primary": (ACCENT, "#C96A4B", ACCENT_DARK, "#FFFFFF"),
    "success": ("#3E8E63", "#357C56", "#2C6A49", "#FFFFFF"),
    "danger": (DANGER, "#B44535", "#9E3B2D", "#FFFFFF"),
    "secondary": ("#EFE9DD", "#E5DDCD", "#D9CFBC", TEXT),
}
DISABLED = ("#ECE8E0", "#A9A398")

# Etiquetas de status: (fundo, texto)
PILL_STATES = {
    "idle": ("#EFEBE3", MUTED),
    "active": ("#E2F1E8", SUCCESS_TEXT),
    "busy": (ACCENT_SOFT, ACCENT_DARK),
}

# Avisos da barra inferior: (ícone, cor do texto)
NOTICE_KINDS = {
    "idle": ("⚠", DANGER_TEXT),
    "info": ("›", TEXT),
    "success": ("✓", SUCCESS_TEXT),
    "warning": ("⚠", WARN_TEXT),
    "error": ("✕", DANGER_TEXT),
}

# --- Fontes e escala ------------------------------------------------------------
_FAMILY_CANDIDATES = {
    "win32": ("Segoe UI", "Tahoma", "Arial"),
    "darwin": ("SF Pro Text", "Helvetica Neue", "Helvetica"),
    "other": ("Inter", "Cantarell", "Ubuntu", "Noto Sans", "DejaVu Sans", "Liberation Sans"),
}
# nome: (tamanho em pontos, negrito, sublinhado)
_FONT_SPECS = {
    "title": (16, True, False),
    "subtitle": (9, False, False),
    "heading": (10, True, False),
    "body": (9, False, False),
    "hint": (8, False, False),
    "field": (10, False, False),
    "button": (10, True, False),
    "button_lg": (11, True, False),
    "button_sm": (9, False, False),
    "pill": (8, True, False),
    "link": (8, False, False),
    "link_hover": (8, False, True),
    "bubble": (9, True, False),
    "note": (11, True, False),
}

FONT = "TkDefaultFont"  # família efetiva, definida em init()
SCALE = 1.0
_fonts = {}
_fonts_root = None


def init(root):
    """Configura fontes, escala de DPI e estilos ttk. Idempotente."""
    global FONT, SCALE, _fonts_root
    if root is not _fonts_root:  # fontes pertencem ao interpretador Tk que as criou
        _fonts.clear()
        _fonts_root = root
    try:
        SCALE = min(3.0, max(1.0, root.winfo_fpixels("1i") / 96.0))
    except tk.TclError:
        SCALE = 1.0
    FONT = _pick_family(root)
    for name, (size, bold, underline) in _FONT_SPECS.items():
        options = dict(family=FONT, size=size, weight="bold" if bold else "normal",
                       underline=underline)
        if name in _fonts:
            _fonts[name].configure(**options)
        else:
            _fonts[name] = tkfont.Font(root, **options)
    _apply_ttk_style(root)


def font(name):
    """Fonte nomeada (objeto compartilhado: não é recriado a cada uso)."""
    return _fonts[name]


def px(value):
    """Converte pixels de design (96 DPI) para pixels reais da tela."""
    return int(round(value * SCALE))


def _pick_family(root):
    key = sys.platform if sys.platform in ("win32", "darwin") else "other"
    try:
        available = {f.lower() for f in tkfont.families(root)}
    except tk.TclError:
        available = set()
    for family in _FAMILY_CANDIDATES[key]:
        if family.lower() in available:
            return family
    return tkfont.nametofont("TkDefaultFont", root).actual("family")


# --- Componentes --------------------------------------------------------------
class FlatButton(tk.Label):
    """
    Botão plano com estados visíveis: hover, pressionado, foco por teclado
    (Tab + Enter/Espaço) e desabilitado.
    """

    def __init__(self, parent, text, command=None, variant="primary", size="button",
                 padx=14, pady=7, **kwargs):
        self._variant = variant
        self._command = command
        self._enabled = True
        self._hover = False
        self._pressed = False
        normal, _, _, fg = VARIANTS[variant]
        super().__init__(
            parent,
            text=text,
            bg=normal,
            fg=fg,
            font=font(size),
            padx=px(padx),
            pady=px(pady),
            cursor="hand2",
            takefocus=1,
            highlightthickness=px(2),
            highlightbackground=parent.cget("bg"),
            highlightcolor=ACCENT_DARK,
            **kwargs,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<KeyPress-Return>", self._on_key)
        self.bind("<KeyPress-space>", self._on_key)

    # --- API pública -------------------------------------------------
    def invoke(self):
        if self._enabled and self._command:
            self._command()

    def set_enabled(self, enabled: bool):
        if enabled == self._enabled:
            return
        self._enabled = enabled
        self.config(cursor="hand2" if enabled else "arrow", takefocus=1 if enabled else 0)
        self._refresh()

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_variant(self, variant: str):
        self._variant = variant
        self._refresh()

    def set_text(self, text: str):
        self.config(text=text)

    def configure_action(self, text: str, variant: str):
        """Troca texto e cor de uma vez (ex.: botões liga/desliga)."""
        self.config(text=text)
        self.set_variant(variant)

    # --- estados -----------------------------------------------------
    def _refresh(self):
        if not self._enabled:
            bg, fg = DISABLED
        else:
            normal, hover, pressed, fg = VARIANTS[self._variant]
            if self._pressed and self._hover:
                bg = pressed
            elif self._hover:
                bg = hover
            else:
                bg = normal
        self.config(bg=bg, fg=fg)

    def _on_key(self, _event):
        self.invoke()
        return "break"  # não repassa Espaço/Enter para atalhos da janela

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


class LinkButton(tk.Label):
    """Ação discreta em forma de link (rodapé)."""

    def __init__(self, parent, text, command, fg=MUTED, hover_fg=TEXT):
        super().__init__(parent, text=text, bg=parent.cget("bg"), fg=fg, font=font("link"),
                         cursor="hand2", takefocus=1, highlightthickness=1,
                         highlightbackground=parent.cget("bg"), highlightcolor=ACCENT)
        self._command = command
        self._colors = (fg, hover_fg)
        self.bind("<Enter>", lambda e: self.config(fg=self._colors[1], font=font("link_hover")))
        self.bind("<Leave>", lambda e: self.config(fg=self._colors[0], font=font("link")))
        self.bind("<ButtonRelease-1>", lambda e: self._command())
        self.bind("<KeyPress-Return>", lambda e: self._command())

    def set_style(self, text, fg=MUTED, hover_fg=TEXT):
        self._colors = (fg, hover_fg)
        self.config(text=text, fg=fg)


class Pill(tk.Label):
    """Etiqueta de status com estados de cor (idle / active / busy)."""

    def __init__(self, parent, text="", state="idle"):
        super().__init__(parent, font=font("pill"), padx=px(9), pady=px(2))
        self.set(text, state)

    def set(self, text, state="idle"):
        bg, fg = PILL_STATES[state]
        self.config(text=f"●  {text}", bg=bg, fg=fg)


class Notice(tk.Label):
    """
    Linha de avisos não-modal. Mostra mensagens temporárias e volta sozinha
    ao texto padrão (substitui as caixas de diálogo para eventos rotineiros).
    """

    def __init__(self, parent, idle_text):
        super().__init__(parent, bg=parent.cget("bg"), font=font("body"), anchor=tk.W,
                         justify=tk.LEFT)
        self._idle_text = idle_text
        self._after_id = None
        self.bind("<Configure>", lambda e: self.config(wraplength=max(100, e.width - px(4))))
        self.reset()

    def show(self, text, kind="info", duration_ms=4500):
        """duration_ms=None mantém a mensagem até a próxima chamada."""
        self._cancel_timer()
        icon, color = NOTICE_KINDS[kind]
        self.config(text=f"{icon}  {text}", fg=color)
        if duration_ms:
            self._after_id = self.after(duration_ms, self.reset)

    def reset(self):
        self._cancel_timer()
        icon, color = NOTICE_KINDS["idle"]
        self.config(text=f"{icon}  {self._idle_text}", fg=color)

    def _cancel_timer(self):
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None


class Tooltip:
    """Dica que aparece ao manter o mouse (ou o foco) sobre um widget."""

    DELAY_MS = 550

    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self._after_id = None
        self._tip = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")
        widget.bind("<Destroy>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._cancel()
        self._after_id = self.widget.after(self.DELAY_MS, self._show)

    def _cancel(self):
        if self._after_id is not None:
            self.widget.after_cancel(self._after_id)
            self._after_id = None

    def _show(self):
        self._after_id = None
        if self._tip is not None or not self.widget.winfo_viewable():
            return
        self._tip = tip = tk.Toplevel(self.widget)
        tip.wm_overrideredirect(True)
        try:
            tip.wm_attributes("-topmost", True)
        except tk.TclError:
            pass
        tk.Label(tip, text=self.text, bg=TEXT, fg=HEADER_TEXT, font=font("hint"),
                 padx=px(8), pady=px(4), justify=tk.LEFT, wraplength=px(240)).pack()
        # Alinha à direita do widget quando não cabe, e nunca sai da tela
        tip.update_idletasks()
        w = self.widget
        x = w.winfo_rootx() + px(4)
        if x + tip.winfo_reqwidth() > w.winfo_toplevel().winfo_rootx() + w.winfo_toplevel().winfo_width():
            x = w.winfo_rootx() + w.winfo_width() - tip.winfo_reqwidth() - px(4)
        x = max(0, min(x, w.winfo_screenwidth() - tip.winfo_reqwidth() - px(4)))
        y = w.winfo_rooty() + w.winfo_height() + px(6)
        tip.wm_geometry(f"+{x}+{y}")

    def _hide(self, _event=None):
        self._cancel()
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None


def card(parent, title, with_status=False):
    """
    Cartão com borda de 1px e título. Retorna (conteúdo, pill_ou_None);
    a etiqueta de status fica alinhada à direita do título.
    """
    outer = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
    outer.pack(fill=tk.X, pady=(0, px(10)))
    inner = tk.Frame(outer, bg=CARD, padx=px(16), pady=px(12))
    inner.pack(fill=tk.BOTH, expand=True)
    header = tk.Frame(inner, bg=CARD)
    header.pack(fill=tk.X, pady=(0, px(10)))
    size = px(8)
    dot = tk.Canvas(header, width=size, height=size, bg=CARD, highlightthickness=0)
    dot.create_oval(0, 0, size, size, fill=ACCENT, outline="")
    dot.pack(side=tk.LEFT, padx=(0, px(8)))
    tk.Label(header, text=title, bg=CARD, fg=TEXT, font=font("heading")).pack(side=tk.LEFT)
    status = None
    if with_status:
        status = Pill(header, "Parado")
        status.pack(side=tk.RIGHT)
    body = tk.Frame(inner, bg=CARD)
    body.pack(fill=tk.X)
    return body, status


def field_label(parent, text, hint=None):
    frame = tk.Frame(parent, bg=CARD)
    tk.Label(frame, text=text, bg=CARD, fg=TEXT, font=font("body")).pack(side=tk.LEFT)
    if hint:
        tk.Label(frame, text=hint, bg=CARD, fg=MUTED, font=font("hint")).pack(
            side=tk.LEFT, padx=(px(6), 0))
    return frame


def entry(parent, variable, width=8, **kwargs):
    return ttk.Entry(parent, textvariable=variable, width=width, font=font("field"), **kwargs)


def spinbox(parent, variable, from_, to, width=6):
    return ttk.Spinbox(parent, textvariable=variable, from_=from_, to=to, increment=1,
                       width=width, font=font("field"))


def combobox(parent, variable, values, width=10):
    return ttk.Combobox(parent, textvariable=variable, values=values, state="readonly",
                        width=width, font=font("field"))


def checkbox(parent, text, variable):
    return ttk.Checkbutton(parent, text=text, variable=variable, takefocus=1, cursor="hand2")


def set_invalid(widget, invalid: bool):
    """Destaca (borda vermelha) ou limpa um campo ttk inválido."""
    widget.state(["invalid"] if invalid else ["!invalid"])


def set_enabled(widget, enabled: bool):
    """Habilita/desabilita widgets ttk ou FlatButton de forma uniforme."""
    if not enabled:
        try:
            if widget.focus_get() is widget:  # não deixa o foco preso num campo bloqueado
                widget.winfo_toplevel().focus_set()
        except (KeyError, tk.TclError):
            pass
    if isinstance(widget, FlatButton):
        widget.set_enabled(enabled)
    else:
        widget.state(["!disabled"] if enabled else ["disabled"])


def _apply_ttk_style(root):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        return
    pad = (px(8), px(5))
    field_common = dict(
        fieldbackground=FIELD_BG,
        background=FIELD_BG,
        foreground=TEXT,
        bordercolor=BORDER_STRONG,
        lightcolor=FIELD_BG,
        darkcolor=FIELD_BG,
        insertcolor=TEXT,
        selectbackground=ACCENT_SOFT,
        selectforeground=TEXT,
        arrowcolor=TEXT,
        arrowsize=px(12),
        padding=pad,
    )
    # Borda: vermelho se inválido, terracota com foco; fundo acinzentado se desabilitado
    field_map = dict(
        # "disabled" vem primeiro: campo bloqueado nunca parece focado/com erro
        bordercolor=[("disabled", BORDER), ("invalid", DANGER), ("focus", ACCENT), ("hover", MUTED)],
        lightcolor=[("disabled", FIELD_DISABLED), ("invalid", "#F6DCD6"), ("focus", ACCENT_SOFT)],
        darkcolor=[("disabled", FIELD_DISABLED), ("invalid", "#F6DCD6"), ("focus", ACCENT_SOFT)],
        fieldbackground=[("disabled", FIELD_DISABLED), ("readonly", FIELD_BG)],
        foreground=[("disabled", MUTED)],
        arrowcolor=[("disabled", MUTED)],
        background=[("disabled", FIELD_DISABLED), ("active", "#F2EEE6")],
    )
    for name in ("TEntry", "TSpinbox", "TCombobox"):
        style.configure(name, **field_common)
        style.map(name, **field_map)
    style.map("TCombobox", selectbackground=[("readonly", FIELD_BG)],
              selectforeground=[("readonly", TEXT)])
    # Seletor de perfis: lista suspensa mais larga que o campo (nomes longos aparecem inteiros)
    style.configure("Profile.TCombobox", postoffset=(0, 0, px(190), 0))
    # Campo da tecla de ativação enquanto espera o usuário pressionar a tecla
    style.map("Recording.TEntry",
              fieldbackground=[("readonly", ACCENT_SOFT)],
              foreground=[("readonly", ACCENT_DARK)],
              bordercolor=[("focus", ACCENT)],
              lightcolor=[("focus", ACCENT)],
              darkcolor=[("focus", ACCENT)])

    # Lista suspensa do combobox com as mesmas cores
    root.option_add("*TCombobox*Listbox.background", CARD)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")
    root.option_add("*TCombobox*Listbox.font", font("field"))
    root.option_add("*TCombobox*Listbox.borderWidth", 0)

    style.configure("TCheckbutton", background=CARD, foreground=TEXT, font=font("body"),
                    indicatorbackground=FIELD_BG, indicatorforeground=TEXT,
                    indicatorrelief=tk.FLAT, bordercolor=BORDER_STRONG, upperbordercolor=BORDER_STRONG,
                    lowerbordercolor=BORDER_STRONG, focuscolor=ACCENT, padding=(0, px(2)))
    style.map("TCheckbutton",
              background=[("active", CARD)],
              foreground=[("disabled", MUTED)],
              indicatorbackground=[("disabled", FIELD_DISABLED), ("pressed", ACCENT_SOFT)],
              indicatorforeground=[("disabled", MUTED)])

    style.configure("Accent.Horizontal.TProgressbar", background=ACCENT, troughcolor=BG,
                    bordercolor=BORDER, lightcolor=ACCENT, darkcolor=ACCENT_DARK,
                    thickness=px(8))
