"""
Interface Gráfica do Macro Clicker.

Organização:
  - click_macro.py  -> loop de cliques (thread própria)
  - mouse_mover.py  -> movimento automático anti-ausência (thread própria)
  - settings.py     -> modelo de configurações + validação dos campos
  - profiles.py     -> perfis nomeados (criar/renomear/duplicar/excluir) e persistência
  - hotkeys.py      -> gravação/formatação da tecla de ativação
  - updater.py      -> verificação/instalação de atualizações
  - ui_theme.py     -> tema visual e componentes; mascot.py -> mascote

Regra de ouro: threads de fundo nunca tocam em widgets. Elas enviam funções
para a thread da interface através de `self.ui(...)` (fila + root.after).
"""

import os
import queue
import sys
import tempfile
import threading
import time
import traceback
import shutil
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk

import keyboard
import pyautogui

import desktop_folder
import hotkeys
import mouse_backend
import profiles
import settings as app_settings
import ui_theme as theme
import updater
from click_macro import ClickConfig, ClickMacro
from mascot import Mascot
from mouse_mover import (MAX_DISTANCE_PX, MIN_DISTANCE_PX, MIN_INTERVAL_SECONDS, MouseMover,
                         MouseMoverConfig)

# Configurações de segurança
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0

APP_NAME = "Macro Clicker"
CAPTURE_POLL_MS = 30
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def resource_path(*parts) -> str:
    """Caminho de um arquivo empacotado (funciona no .py e no .exe do PyInstaller)."""
    return str(BASE_DIR.joinpath(*parts))


def read_version() -> str:
    try:
        with open(resource_path("VERSION.txt"), encoding="utf-8") as f:
            return f.read().strip() or "1.0.0"
    except OSError:
        return "1.0.0"


def key_is_pressed(name: str) -> bool:
    """keyboard.is_pressed sem exceções (ex.: Linux sem root, tecla inválida)."""
    try:
        return keyboard.is_pressed(name)
    except Exception:
        return False


def hotkey_supported(hotkey: str) -> bool:
    """True se a biblioteca `keyboard` reconhece o atalho neste sistema."""
    try:
        keyboard.parse_hotkey(hotkey)
        return True
    except ValueError:
        return False
    except Exception:
        return True  # não dá para verificar aqui (ex.: Linux sem root); aceita


# Erros do Windows mais comuns (winerror)
_WIN_ACCESS_DENIED = 5
_WIN_SHARING_VIOLATIONS = (32, 33)
ERROR_LOG_FILE = "error.log"
ERROR_LOG_MAX_BYTES = 256 * 1024

MOUSE_BLOCKED_HINT = ("o Windows bloqueou o controle do mouse (tela bloqueada, aviso do "
                      "UAC ou programa de administrador em primeiro plano)")


def describe_os_error(exc) -> str:
    """Texto curto e compreensível para erros do sistema (principalmente Windows)."""
    winerror = getattr(exc, "winerror", None)
    if winerror in _WIN_SHARING_VIOLATIONS:
        return "o arquivo está em uso por outro programa (antivírus ou outra janela do app?)"
    if isinstance(exc, PermissionError) or winerror == _WIN_ACCESS_DENIED:
        return "acesso negado pelo Windows"
    if isinstance(exc, OSError):
        return exc.strerror or str(exc)
    return str(exc)


def log_error(context, exc_info=None):
    """
    Acrescenta o erro (com traceback) ao error.log da pasta de configurações.
    O .exe não tem console: sem isto, erros inesperados seriam invisíveis.
    Retorna o caminho do log, ou None se não foi possível gravar.
    """
    try:
        folder = app_settings.settings_dir()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / ERROR_LOG_FILE
        if path.exists() and path.stat().st_size > ERROR_LOG_MAX_BYTES:
            path.replace(path.with_name(ERROR_LOG_FILE + ".1"))
        details = "".join(traceback.format_exception(*exc_info)) if exc_info else ""
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {context} "
                    f"(v{read_version()}, {sys.platform})\n{details}\n")
        return path
    except Exception:
        return None


class UiDispatcher:
    """Executa na thread do Tkinter funções enviadas por outras threads."""

    def __init__(self, root, interval_ms=40):
        self._root = root
        self._queue = queue.SimpleQueue()
        self._interval = interval_ms
        self._after_id = None
        self._poll()

    def __call__(self, fn, *args):
        self._queue.put((fn, args))

    def stop(self):
        if self._after_id is not None:
            try:
                self._root.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def _poll(self):
        while True:
            try:
                fn, args = self._queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn(*args)
            except tk.TclError:
                pass  # widget já destruído (ex.: janela fechando)
            except Exception:
                # Um erro em um callback não pode interromper a fila: sem isto,
                # todas as mensagens seguintes das threads seriam perdidas
                self._root.report_callback_exception(*sys.exc_info())
        self._after_id = self._root.after(self._interval, self._poll)


class HotkeyField(ttk.Entry):
    """
    Campo que "grava" a tecla de ativação: clique (ou Tab) e pressione a tecla
    ou combinação desejada. Esc cancela. Evita erros de digitação no nome.
    """

    PROMPT = "Pressione…"

    def __init__(self, parent, hotkey, on_change):
        self._display = tk.StringVar(value=hotkeys.display(hotkey))
        super().__init__(parent, textvariable=self._display, width=7, font=theme.font("field"),
                         state="readonly", cursor="hand2", takefocus=1)
        self.hotkey = hotkey
        self._on_change = on_change
        self._recording = False
        self.bind("<FocusIn>", lambda e: self._set_recording(True))
        self.bind("<FocusOut>", lambda e: self._set_recording(False))
        self.bind("<KeyPress>", self._on_key)
        for seq in ("<Button-1>", "<B1-Motion>", "<Double-Button-1>", "<Triple-Button-1>"):
            self.bind(seq, self._on_click)

    def set(self, hotkey):
        self.hotkey = hotkey
        if not self._recording:
            self._display.set(hotkeys.display(hotkey))

    def _on_click(self, _event):
        if not self.instate(["disabled"]):
            self.focus_set()
        return "break"  # sem seleção de texto

    def _set_recording(self, recording):
        if self.instate(["disabled"]):
            recording = False
        self._recording = recording
        self.configure(style="Recording.TEntry" if recording else "TEntry")
        self._display.set(self.PROMPT if recording else hotkeys.display(self.hotkey))

    def _on_key(self, event):
        if not self._recording or event.keysym in ("Tab", "ISO_Left_Tab"):
            return None  # deixa o Tab navegar normalmente
        if event.keysym == "Escape":
            self.winfo_toplevel().focus_set()
            return "break"
        hotkey = hotkeys.hotkey_from_event(event.keysym, event.char, event.state)
        if hotkey is None:
            return "break"  # só modificador (Ctrl/Alt/Shift): espera a tecla principal
        if self._on_change(hotkey):
            self.hotkey = hotkey
        self.winfo_toplevel().focus_set()
        return "break"


class NameDialog(tk.Toplevel):
    """Pede um nome (criar/renomear/duplicar perfil) com validação na hora."""

    def __init__(self, parent, title, prompt, initial, validate, ok_text="Salvar"):
        super().__init__(parent, bg=theme.CARD, padx=theme.px(22), pady=theme.px(18))
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        self._validate = validate
        tk.Label(self, text=prompt, bg=theme.CARD, fg=theme.TEXT,
                 font=theme.font("heading")).pack(anchor=tk.W)
        self._var = tk.StringVar(value=initial)
        self._entry = theme.entry(self, self._var, width=32)
        self._entry.pack(fill=tk.X, pady=(theme.px(8), theme.px(2)))
        self._error = tk.Label(self, text="", bg=theme.CARD, fg=theme.DANGER_TEXT,
                               font=theme.font("hint"), anchor=tk.W, justify=tk.LEFT,
                               wraplength=theme.px(300))
        self._error.pack(fill=tk.X)
        self._var.trace_add("write", lambda *_: self._clear_error())
        buttons = tk.Frame(self, bg=theme.CARD)
        buttons.pack(anchor=tk.E, pady=(theme.px(12), 0))
        theme.FlatButton(buttons, "Cancelar", command=self._cancel, variant="secondary",
                         size="button_sm", padx=12, pady=4).pack(side=tk.LEFT, padx=(0, theme.px(6)))
        theme.FlatButton(buttons, ok_text, command=self._ok, variant="primary",
                         size="button_sm", padx=14, pady=4).pack(side=tk.LEFT)
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self._cancel())
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + theme.px(120)
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self._entry.focus_set()
        self._entry.select_range(0, tk.END)
        try:
            self.grab_set()
        except tk.TclError:
            pass  # sem grab (ex.: janela ainda não visível): segue funcionando

    def _clear_error(self):
        self._error.config(text="")
        theme.set_invalid(self._entry, False)

    def _ok(self):
        error = self._validate(self._var.get())
        if error:
            self._error.config(text=error)
            theme.set_invalid(self._entry, True)
            return
        self.result = profiles.clean_name(self._var.get())
        self.destroy()

    def _cancel(self):
        self.result = None
        self.destroy()

    @classmethod
    def ask(cls, parent, title, prompt, initial, validate, ok_text="Salvar"):
        dialog = cls(parent, title, prompt, initial, validate, ok_text)
        parent.wait_window(dialog)
        return dialog.result


class UpdateDialog(tk.Toplevel):
    """Janela de progresso do download (no tema do app)."""

    def __init__(self, parent, version, on_cancel):
        super().__init__(parent, bg=theme.CARD, padx=theme.px(22), pady=theme.px(18))
        self.title("Atualizando")
        self.resizable(False, False)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", on_cancel)
        tk.Label(self, text=f"Baixando a versão {version}", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.font("heading")).pack(anchor=tk.W)
        self._status = tk.Label(self, text="Conectando…", bg=theme.CARD, fg=theme.MUTED,
                                font=theme.font("body"))
        self._status.pack(anchor=tk.W, pady=(theme.px(2), theme.px(10)))
        self._bar = ttk.Progressbar(self, style="Accent.Horizontal.TProgressbar",
                                    length=theme.px(320), mode="indeterminate", maximum=100)
        self._bar.pack(fill=tk.X)
        self._bar.start(12)
        self._cancel_btn = theme.FlatButton(self, "Cancelar", command=on_cancel,
                                            variant="secondary", size="button_sm", padx=12, pady=4)
        self._cancel_btn.pack(anchor=tk.E, pady=(theme.px(14), 0))
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + theme.px(140)
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.grab_set()

    def set_progress(self, done, total):
        mb = 1024 * 1024
        if total:
            if str(self._bar.cget("mode")) != "determinate":
                self._bar.stop()
                self._bar.configure(mode="determinate")
            self._bar["value"] = done * 100 / total
            self._status.config(text=f"{done / mb:.1f} de {total / mb:.1f} MB".replace(".", ","))
        else:
            self._status.config(text=f"{done / mb:.1f} MB baixados".replace(".", ","))

    def set_status(self, text):
        self._status.config(text=text)
        self._cancel_btn.set_enabled(False)


class MacroGUI:
    def __init__(self, root):
        self.root = root
        theme.init(root)
        root.title(APP_NAME)
        root.configure(bg=theme.BG)
        self._set_window_icon()

        self.ui = UiDispatcher(root)
        self.current_version = read_version()
        self._profiles_path = profiles.profiles_path()
        self._load_result = profiles.load(self._profiles_path, app_settings.settings_path())
        self.store = self._load_result.store
        self._skip_save = not self._load_result.safe_to_save  # nunca sobrescreve arquivo ilegível
        # Motivo exibido de forma permanente (etiqueta, dica e título) enquanto não salva
        self._save_disabled_reason = None if self._load_result.safe_to_save else (
            "o arquivo de perfis não pôde ser lido ou copiado com segurança; o original foi "
            "preservado sem alterações")
        self._disk_out_of_date = False  # última gravação em disco falhou
        self._profile_refresh_pending = False
        self._loading_profile = False
        self._capture = None            # estado da captura de posição em andamento
        self._available_version = None  # versão nova encontrada no GitHub
        self._checking_updates = False
        self._testing = False
        self._admin_hint_shown = False
        self.mascot = None
        # O .exe não tem console: erros inesperados vão para o error.log + aviso na tela
        root.report_callback_exception = self._report_callback_exception

        s = self.store.active_settings
        self.profile_var = tk.StringVar(value=self.store.active)
        self.x_var = tk.StringVar(value=str(s.x))
        self.y_var = tk.StringVar(value=str(s.y))
        self.num_clicks_var = tk.StringVar(value=str(s.clicks))
        self.button_var = tk.StringVar(value=app_settings.BUTTON_LABELS[s.button])
        self.click_interval_var = tk.StringVar(value=app_settings.format_number(s.click_interval))
        self.move_interval_var = tk.StringVar(value=app_settings.format_number(s.move_interval))
        self.move_distance_var = tk.StringVar(value=str(s.move_distance))
        self.move_return_var = tk.BooleanVar(value=s.move_return)
        self._move_interval_label = ""

        self.click_macro = ClickMacro(
            click=self._perform_click,
            # Função real (sem engolir exceções): se o teclado não puder ser lido,
            # o macro para e mostra o erro em vez de ficar "Ativo" sem clicar
            is_pressed=lambda key: keyboard.is_pressed(key),
            get_screen_bounds=mouse_backend.screen_bounds,
            on_click=lambda count: self.ui(self._on_macro_click, count),
            on_error=lambda exc: self.ui(self._on_macro_error, exc),
        )
        self.mouse_mover = MouseMover(
            move_to=self._auto_move_to,
            get_position=mouse_backend.get_position,
            get_screen_bounds=mouse_backend.screen_bounds,
            on_move=lambda count: self.ui(self._on_auto_move, count),
            on_error=lambda exc: self.ui(self._on_auto_move_error, exc),
        )

        self.setup_ui()
        self._refresh_lock_state()
        self._announce_profile_load()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.bind("<Escape>", lambda e: self._finish_capture(cancelled=True))
        root.bind("<KeyPress-space>", lambda e: self._finish_capture(cancelled=False))

        # Verifica atualizações em segundo plano, sem interromper o usuário
        root.after(2500, self.check_for_updates)

    def _report_callback_exception(self, exc_type, exc, tb):
        path = log_error("Erro inesperado na interface", (exc_type, exc, tb))
        if sys.stderr is not None:  # no .exe (sem console) não existe stderr
            traceback.print_exception(exc_type, exc, tb)
        where = f" Detalhes em {path}." if path else ""
        try:
            self.notice.show(f"Erro inesperado: {exc}.{where}", "error", duration_ms=None)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Montagem da interface
    # ------------------------------------------------------------------
    def _set_window_icon(self):
        try:
            self._icon = tk.PhotoImage(file=resource_path("Imgs", "icon_macro_clicker.png"))
            self.root.iconphoto(True, self._icon)
        except tk.TclError:
            pass  # sem ícone: segue normalmente

    def setup_ui(self):
        px = theme.px
        self.setup_header()

        main = tk.Frame(self.root, bg=theme.BG, padx=px(16), pady=px(14))
        main.pack(fill=tk.BOTH, expand=True)
        self.setup_profile_bar(main)
        self.setup_click_card(main)
        self.setup_auto_move_ui(main)

        # Rodapé: avisos (não-modais) + ações secundárias
        self.notice = theme.Notice(main, "Emergência: leve o mouse a um canto da tela para parar tudo")
        self.notice.pack(fill=tk.X, padx=px(2), pady=(px(2), px(6)))
        footer = tk.Frame(main, bg=theme.BG)
        footer.pack()
        self.update_link = theme.LinkButton(footer, "Verificar atualizações", self._on_update_link)
        self.update_link.pack(side=tk.LEFT)
        tk.Label(footer, text="·", bg=theme.BG, fg=theme.MUTED, font=theme.font("link")).pack(
            side=tk.LEFT, padx=px(6))
        theme.LinkButton(footer, "Desinstalar", self.uninstall_app).pack(side=tk.LEFT)

        # Tamanho pelo conteúdo, centralizado; a largura pode crescer
        self.root.update_idletasks()
        width, height = self.root.winfo_reqwidth(), self.root.winfo_reqheight()
        x = max(0, (self.root.winfo_screenwidth() - width) // 2)
        y = max(0, (self.root.winfo_screenheight() - height) // 2 - px(30))
        self.root.geometry(f"+{x}+{y}")
        self.root.minsize(width, height)
        self.root.resizable(True, False)

    def setup_header(self):
        """Cabeçalho com título, versão e o mascote animado."""
        px = theme.px
        height, ground_y = px(104), px(94)
        header = tk.Canvas(self.root, height=height, width=px(480), bg=theme.HEADER_BG,
                           highlightthickness=0)
        header.pack(fill=tk.X)
        self.header_canvas = header
        header.create_text(px(20), px(28), text=APP_NAME, anchor=tk.W, fill=theme.HEADER_TEXT,
                           font=theme.font("title"))
        header.create_text(px(21), px(52), text=f"v{self.current_version}  ·  clique automático e anti-ausência",
                           anchor=tk.W, fill=theme.HEADER_MUTED, font=theme.font("subtitle"))
        ground = header.create_line(0, ground_y, px(480), ground_y, fill=theme.HEADER_LINE,
                                    width=px(2))
        header.bind("<Configure>", lambda e: header.coords(ground, 0, ground_y, e.width, ground_y))

        self.mascot = Mascot(header, ground_y=ground_y - px(2), min_x=px(16), scale=theme.SCALE,
                             font_family=theme.FONT)
        self.mascot.start()
        self.root.after(600, lambda: self.mascot.dance(3, "Oi! Bora trabalhar? ✨"))

    def setup_profile_bar(self, parent):
        """Seletor de perfis: escolha, "+ Novo", menu "Gerenciar" e estado (Salvo/Não salvo/Em uso)."""
        px = theme.px
        outer = tk.Frame(parent, bg=theme.BORDER, padx=1, pady=1)
        outer.pack(fill=tk.X, pady=(0, px(10)))
        bar = tk.Frame(outer, bg=theme.CARD, padx=px(16), pady=px(10))
        bar.pack(fill=tk.X)
        tk.Label(bar, text="Perfil", bg=theme.CARD, fg=theme.TEXT,
                 font=theme.font("heading")).pack(side=tk.LEFT)
        # Largura fixa (a do estado mais longo): trocar o texto não mexe no layout
        pill_box = tk.Frame(bar, bg=theme.CARD)
        pill_box.pack(side=tk.RIGHT, fill=tk.Y, padx=(px(8), 0))
        self.profile_pill = theme.Pill(pill_box, "Salvo")
        widths = []
        for text in ("Salvo", "Não salvo", "Em uso", "Sem salvar"):
            self.profile_pill.set(text)
            widths.append(self.profile_pill.winfo_reqwidth())
        pill_box.configure(width=max(widths), height=self.profile_pill.winfo_reqheight())
        pill_box.pack_propagate(False)
        self.profile_pill.pack(fill=tk.BOTH, expand=True)
        self.profile_pill_tip = theme.Tooltip(self.profile_pill, "")
        self.profile_combo = theme.combobox(bar, self.profile_var, self.store.names, width=8)
        self.profile_combo.configure(style="Profile.TCombobox", height=12)
        self.profile_combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(px(10), px(6)))
        self.profile_combo.bind("<<ComboboxSelected>>", self._on_profile_selected)
        theme.Tooltip(self.profile_combo, "Perfil ativo. Cada perfil guarda posição, tecla, "
                                          "cliques, intervalo, botão e movimento automático.")
        self.profile_new_btn = theme.FlatButton(bar, "+ Novo", command=self.new_profile,
                                                variant="secondary", size="button_sm", padx=8, pady=4)
        self.profile_new_btn.pack(side=tk.LEFT, padx=(0, px(4)))
        theme.Tooltip(self.profile_new_btn, "Cria um perfil com as configurações padrão.")
        self.profile_menu_btn = theme.FlatButton(bar, "Gerenciar", command=self._open_profile_menu,
                                                 variant="secondary", size="button_sm", padx=8, pady=4)
        self.profile_menu_btn.pack(side=tk.LEFT)
        theme.Tooltip(self.profile_menu_btn, "Salvar ou descartar alterações, renomear, duplicar "
                                             "ou excluir o perfil ativo.")
        self.profile_menu = tk.Menu(self.root, tearoff=0, bg=theme.CARD, fg=theme.TEXT,
                                    activebackground=theme.ACCENT, activeforeground="#FFFFFF",
                                    disabledforeground=theme.DISABLED[1], font=theme.font("body"),
                                    relief=tk.FLAT, bd=1)
        self._profile_controls = (self.profile_combo, self.profile_new_btn, self.profile_menu_btn)

    def setup_click_card(self, parent):
        px = theme.px
        body, self.status_label = theme.card(parent, "Macro de clique", with_status=True)
        body.columnconfigure((0, 1, 2, 3), weight=1, uniform="click")
        gap = px(5)

        # Linha 1: posição + captura
        theme.field_label(body, "Posição X").grid(row=0, column=0, sticky=tk.W)
        theme.field_label(body, "Posição Y").grid(row=0, column=1, sticky=tk.W, padx=(gap, 0))
        self.x_entry = theme.entry(body, self.x_var, width=6)
        self.x_entry.grid(row=1, column=0, sticky=tk.EW, padx=(0, gap), pady=(px(3), px(10)))
        self.y_entry = theme.entry(body, self.y_var, width=6)
        self.y_entry.grid(row=1, column=1, sticky=tk.EW, padx=gap, pady=(px(3), px(10)))
        for entry, axis in ((self.x_entry, "horizontal"), (self.y_entry, "vertical")):
            theme.Tooltip(entry, f"Posição {axis} do clique, em pixels. Monitores à esquerda ou "
                                 "acima do principal usam valores negativos.")
        self.capture_btn = theme.FlatButton(body, "◎  Capturar", command=self.start_position_capture,
                                            variant="secondary", pady=4, padx=8)
        self.capture_btn.grid(row=1, column=2, columnspan=2, sticky=tk.NSEW, padx=(gap, 0),
                              pady=(px(3), px(10)))
        theme.Tooltip(self.capture_btn, "Posicione o mouse sobre o alvo e pressione ESPAÇO "
                                        "para capturar (ESC cancela).")

        # Linha 2: tecla, cliques, intervalo, botão do mouse
        theme.field_label(body, "Tecla").grid(row=2, column=0, sticky=tk.W)
        theme.field_label(body, "Cliques").grid(row=2, column=1, sticky=tk.W, padx=(gap, 0))
        theme.field_label(body, "Intervalo (s)").grid(row=2, column=2, sticky=tk.W, padx=(gap, 0))
        theme.field_label(body, "Botão").grid(row=2, column=3, sticky=tk.W, padx=(gap, 0))
        self.hotkey_field = HotkeyField(body, self.store.active_settings.hotkey,
                                        self._on_hotkey_recorded)
        self.hotkey_field.grid(row=3, column=0, sticky=tk.EW, padx=(0, gap), pady=(px(3), 0))
        theme.Tooltip(self.hotkey_field, "Clique aqui e pressione a tecla (ou combinação, "
                                         "ex.: Ctrl + F6) que vai disparar os cliques.")
        self.clicks_spin = theme.spinbox(body, self.num_clicks_var, app_settings.MIN_CLICKS,
                                         app_settings.MAX_CLICKS, width=4)
        self.clicks_spin.grid(row=3, column=1, sticky=tk.EW, padx=gap, pady=(px(3), 0))
        theme.Tooltip(self.clicks_spin, "Cliques por disparo enquanto a tecla estiver pressionada "
                                        f"({app_settings.MIN_CLICKS} a {app_settings.MAX_CLICKS}).")
        self.click_interval_entry = theme.entry(body, self.click_interval_var, width=5)
        self.click_interval_entry.grid(row=3, column=2, sticky=tk.EW, padx=gap, pady=(px(3), 0))
        theme.Tooltip(self.click_interval_entry,
                      "Pausa entre os disparos enquanto a tecla estiver pressionada "
                      f"({app_settings.format_number(app_settings.MIN_CLICK_INTERVAL)} a "
                      f"{app_settings.format_number(app_settings.MAX_CLICK_INTERVAL)} s). "
                      "Varia aleatoriamente ±50% para parecer humano.")
        self.button_combo = theme.combobox(body, self.button_var,
                                           list(app_settings.BUTTON_LABELS.values()), width=6)
        self.button_combo.grid(row=3, column=3, sticky=tk.EW, padx=(gap, 0), pady=(px(3), 0))
        theme.Tooltip(self.button_combo, "Botão do mouse usado nos cliques.")

        # Linha 3: ações
        self.test_btn = theme.FlatButton(body, "Testar clique", command=self.test_click,
                                         variant="secondary", size="button_sm", padx=6)
        self.test_btn.grid(row=4, column=0, sticky=tk.NSEW, padx=(0, gap), pady=(px(14), 0))
        theme.Tooltip(self.test_btn, "Faz um clique agora na posição configurada.")
        self.macro_btn = theme.FlatButton(body, "▶  Iniciar macro", command=self.toggle_macro,
                                          variant="success", size="button_lg")
        self.macro_btn.grid(row=4, column=1, columnspan=3, sticky=tk.EW, padx=(gap, 0),
                            pady=(px(14), 0))
        theme.Tooltip(self.macro_btn, "Liga/desliga o macro. Ligado, segure a tecla configurada "
                                      "para clicar na posição.")

        self._click_inputs = (self.x_entry, self.y_entry, self.capture_btn, self.hotkey_field,
                              self.clicks_spin, self.click_interval_entry, self.button_combo)
        self._field_widgets = {"x": self.x_entry, "y": self.y_entry, "clicks": self.clicks_spin,
                               "click_interval": self.click_interval_entry,
                               "hotkey": self.hotkey_field}
        for var, widget in ((self.x_var, self.x_entry), (self.y_var, self.y_entry),
                            (self.num_clicks_var, self.clicks_spin),
                            (self.click_interval_var, self.click_interval_entry)):
            var.trace_add("write", lambda *_, w=widget: theme.set_invalid(w, False))
        for var in (self.x_var, self.y_var, self.num_clicks_var, self.click_interval_var,
                    self.button_var):
            var.trace_add("write", lambda *_: self._schedule_profile_refresh())

    def setup_auto_move_ui(self, parent):
        """Seção de movimento automático do mouse em intervalo configurável."""
        px = theme.px
        body, self.move_status_label = theme.card(parent, "Movimento automático", with_status=True)
        self.move_status_label.set("Desativado")
        body.columnconfigure((0, 1), weight=1, uniform="move")
        gap = px(5)

        theme.field_label(body, "Intervalo (s)",
                          f"mín. {app_settings.format_number(MIN_INTERVAL_SECONDS)}").grid(
            row=0, column=0, sticky=tk.W)
        theme.field_label(body, "Distância (px)", f"{MIN_DISTANCE_PX} a {MAX_DISTANCE_PX}").grid(row=0, column=1, sticky=tk.W,
                                                                  padx=(gap, 0))
        self.move_interval_entry = theme.entry(body, self.move_interval_var)
        self.move_interval_entry.grid(row=1, column=0, sticky=tk.EW, padx=(0, gap), pady=(px(3), px(8)))
        theme.Tooltip(self.move_interval_entry, "Tempo entre um movimento e o próximo.")
        self.move_distance_entry = theme.spinbox(body, self.move_distance_var, MIN_DISTANCE_PX,
                                                   MAX_DISTANCE_PX)
        self.move_distance_entry.grid(row=1, column=1, sticky=tk.EW, padx=(gap, 0), pady=(px(3), px(8)))
        theme.Tooltip(self.move_distance_entry, "Quantos pixels o cursor anda, em direção aleatória.")

        self.move_return_check = theme.checkbox(body, "Voltar à posição original após mover",
                                                self.move_return_var)
        self.move_return_check.grid(row=2, column=0, columnspan=2, sticky=tk.W)
        theme.Tooltip(self.move_return_check, "Depois de cada movimento, o cursor volta ao ponto "
                                              "onde estava.")

        self.auto_move_btn = theme.FlatButton(body, "▶  Ativar movimento", command=self.toggle_auto_move,
                                              variant="primary")
        self.auto_move_btn.grid(row=3, column=0, columnspan=2, sticky=tk.EW, pady=(px(12), 0))
        theme.Tooltip(self.auto_move_btn, "Liga/desliga o movimento automático (evita bloqueio "
                                          "de tela e status \"ausente\").")

        self._move_inputs = (self.move_interval_entry, self.move_distance_entry, self.move_return_check)
        self._field_widgets.update(interval=self.move_interval_entry, distance=self.move_distance_entry)
        for var, widget in ((self.move_interval_var, self.move_interval_entry),
                            (self.move_distance_var, self.move_distance_entry)):
            var.trace_add("write", lambda *_, w=widget: theme.set_invalid(w, False))
        for var in (self.move_interval_var, self.move_distance_var, self.move_return_var):
            var.trace_add("write", lambda *_: self._schedule_profile_refresh())

    # ------------------------------------------------------------------
    # Utilidades de interface
    # ------------------------------------------------------------------
    def _show_errors(self, errors):
        """Destaca os campos inválidos e explica o primeiro problema."""
        for name, widget in self._field_widgets.items():
            theme.set_invalid(widget, name in errors)
        first = next(iter(errors))
        self.notice.show(errors[first], "error", duration_ms=7000)
        if first != "hotkey":
            self._field_widgets[first].focus_set()
        if self.mascot:
            self.mascot.hop("Hmm, confere aí?")

    def _refresh_title(self):
        active = [name for name, on in (("macro", self.click_macro.is_running),
                                        ("movimento", self.mouse_mover.is_running)) if on]
        title = f"{APP_NAME} — {self.store.active}"
        if active:
            title += f" · {' + '.join(active)} ativo"
        if self._skip_save:
            title += " · perfis não são salvos"
        self.root.title(title)

    def _refresh_mascot_mood(self):
        if self.mascot:
            self.mascot.set_working(self.click_macro.is_running or self.mouse_mover.is_running)

    def _button_value(self):
        labels = {v: k for k, v in app_settings.BUTTON_LABELS.items()}
        return labels.get(self.button_var.get(), "left")

    # ------------------------------------------------------------------
    # Perfis: leitura/gravação dos campos
    # ------------------------------------------------------------------
    def _read_profile_fields(self):
        """
        (Settings, erros) a partir dos campos. Valida só o formato (sem checar
        se a posição está na tela: um perfil pode ser de outro monitor).
        Campos inválidos mantêm o valor salvo do perfil ativo.
        """
        s = self.store.active_settings
        click, errors = app_settings.validate_click(
            self.x_var.get(), self.y_var.get(), self.num_clicks_var.get(),
            self.hotkey_field.hotkey, None, interval_text=self.click_interval_var.get())
        move, move_errors = app_settings.validate_move(self.move_interval_var.get(),
                                                       self.move_distance_var.get())
        errors.update(move_errors)
        for attr, key, source in (("x", "x", click), ("y", "y", click),
                                  ("clicks", "clicks", click),
                                  ("click_interval", "click_interval", click),
                                  ("move_interval", "interval", move),
                                  ("move_distance", "distance", move)):
            if key in source and key not in errors:
                setattr(s, attr, source[key])
        if "hotkey" not in errors:
            s.hotkey = self.hotkey_field.hotkey
        s.button = self._button_value()
        s.move_return = bool(self.move_return_var.get())
        return s, errors

    def _collect_settings(self):
        """Preferências atuais; campos inválidos mantêm o último valor salvo."""
        return self._read_profile_fields()[0]

    def _is_dirty(self):
        current, errors = self._read_profile_fields()
        return bool(errors) or current != self.store.active_settings

    def _commit_profile(self, strict, context=None):
        """
        Grava os campos no perfil ativo e salva em disco.
        strict=True: recusa (e destaca) campos inválidos — usado antes de trocar,
        criar ou duplicar perfis, para nada se perder. strict=False: guarda o que
        for válido (fechamento, captura, gravação de tecla, início do macro).
        """
        if self._skip_save:
            return True
        if self.store.is_locked(self.store.active):
            return True  # em uso: os campos estão bloqueados, não há o que gravar
        settings, errors = self._read_profile_fields()
        if strict and errors:
            self._show_errors(errors)
            if context:
                first = errors[next(iter(errors))]
                self.notice.show(f"Corrija os campos antes de {context}: {first}", "error",
                                 duration_ms=7000)
            return False
        self.store.update(self.store.active, settings)
        return self._persist_profiles()

    def _persist_profiles(self):
        if self._skip_save:
            self._refresh_profile_state()
            return False
        ok = profiles.save(self.store, self._profiles_path)
        self._disk_out_of_date = not ok
        if not ok:
            self.notice.show("Não foi possível salvar os perfis (sem permissão ou disco cheio).",
                             "error", duration_ms=None)
        self._refresh_profile_state()
        return ok

    def save_settings(self):
        return self._commit_profile(strict=False)

    def _load_profile_into_fields(self):
        """Mostra nos campos as configurações do perfil ativo."""
        s = self.store.active_settings
        self._loading_profile = True
        try:
            self.x_var.set(str(s.x))
            self.y_var.set(str(s.y))
            self.num_clicks_var.set(str(s.clicks))
            self.click_interval_var.set(app_settings.format_number(s.click_interval))
            self.button_var.set(app_settings.BUTTON_LABELS[s.button])
            self.move_interval_var.set(app_settings.format_number(s.move_interval))
            self.move_distance_var.set(str(s.move_distance))
            self.move_return_var.set(s.move_return)
            self.hotkey_field.set(s.hotkey)
            for widget in self._field_widgets.values():
                theme.set_invalid(widget, False)
        finally:
            self._loading_profile = False
        self._refresh_profile_list()
        self._refresh_profile_state()
        self._refresh_title()

    def _refresh_profile_list(self):
        self.profile_combo.configure(values=self.store.names)
        self.profile_var.set(self.store.active)

    def _schedule_profile_refresh(self):
        if not self._profile_refresh_pending and not self._loading_profile:
            self._profile_refresh_pending = True
            self.root.after_idle(self._refresh_profile_state)

    def _refresh_profile_state(self):
        """Etiqueta do perfil: Sem salvar (gravação desativada), Em uso, Não salvo ou Salvo.
        "Sem salvar" tem prioridade: precisa ficar visível o tempo todo, inclusive
        com o macro rodando (o travamento já aparece nos controles desabilitados)."""
        self._profile_refresh_pending = False
        if self._skip_save:
            self.profile_pill.set("Sem salvar", "busy")
            reason = self._save_disabled_reason or "a gravação de perfis foi desativada"
            self.profile_pill_tip.text = (f"Os perfis NÃO estão sendo salvos nesta sessão: {reason}. "
                                          "Nada será gravado até o app ser aberto de novo.")
            return
        self.profile_pill_tip.text = ("Salvo: tudo gravado. Não salvo: há alterações ainda não "
                                      "gravadas. Em uso: macro ou movimento rodando.")
        if self.store.is_locked(self.store.active):
            self.profile_pill.set("Em uso", "active")
        elif self._is_dirty() or self._disk_out_of_date:
            self.profile_pill.set("Não salvo", "busy")
        else:
            self.profile_pill.set("Salvo", "idle")

    def _refresh_lock_state(self):
        """
        Enquanto o macro ou o movimento estiver rodando, o perfil ativo fica
        travado: campos, troca de perfil e o menu "Gerenciar" ficam bloqueados.
        Os botões de iniciar/parar e "Testar clique" continuam disponíveis.
        """
        running = self.click_macro.is_running or self.mouse_mover.is_running
        if running:
            self.store.lock(self.store.active)
        else:
            self.store.unlock_all()
        for widget in self._click_inputs + self._move_inputs + self._profile_controls:
            theme.set_enabled(widget, not running)
        self._refresh_profile_state()
        self._refresh_title()
        self._refresh_mascot_mood()

    def _announce_profile_load(self):
        result = self._load_result
        if result.warnings:
            self.root.after(900, lambda: self.notice.show(" ".join(result.warnings), "warning",
                                                          duration_ms=12000))
        elif result.source == "legacy":
            self.root.after(900, lambda: self.notice.show(
                f"Suas configurações anteriores foram importadas no perfil “{self.store.active}”.",
                "info", duration_ms=8000))
        # Migração/correção: grava já no formato novo (o arquivo antigo não é alterado)
        if result.source == "legacy" or (result.source == "profiles" and result.warnings):
            self._persist_profiles()

    def _profile_locked_notice(self):
        self.notice.show("Perfil em uso: pare o macro e o movimento para trocar ou editar perfis.",
                         "warning")

    # ------------------------------------------------------------------
    # Perfis: operações (criar, trocar, renomear, duplicar, excluir, salvar)
    # ------------------------------------------------------------------
    def _ask_name(self, title, prompt, initial, ignore=None, ok_text="Salvar"):
        def validate(text):
            try:
                self.store.check_name(text, ignore=ignore)
                return None
            except profiles.ProfileError as exc:
                return str(exc)
        return NameDialog.ask(self.root, title, prompt, initial, validate, ok_text)

    def _open_profile_menu(self):
        if self.store.any_locked:
            self._profile_locked_notice()
            return
        menu = self.profile_menu
        menu.delete(0, tk.END)
        dirty = self._is_dirty()
        if self._skip_save:
            menu.add_command(label="Salvar alterações (desativado nesta sessão)", state=tk.DISABLED)
        else:
            menu.add_command(label="Salvar alterações", command=self.save_profile,
                             state=tk.NORMAL if dirty or self._disk_out_of_date else tk.DISABLED)
        menu.add_command(label="Descartar alterações", command=self.discard_profile_changes,
                         state=tk.NORMAL if dirty else tk.DISABLED)
        menu.add_separator()
        menu.add_command(label="Renomear…", command=self.rename_profile)
        menu.add_command(label="Duplicar…", command=self.duplicate_profile)
        menu.add_separator()
        menu.add_command(label="Excluir…", command=self.delete_profile,
                         state=tk.NORMAL if len(self.store) > 1 else tk.DISABLED)
        btn = self.profile_menu_btn
        try:
            menu.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() + btn.winfo_height())
        finally:
            menu.grab_release()

    def _on_profile_selected(self, _event=None):
        target = self.profile_var.get()
        if target != self.store.active:
            self.switch_profile(target)

    def switch_profile(self, name):
        """Troca o perfil ativo, guardando antes as alterações do atual."""
        if self.store.any_locked:
            self.profile_var.set(self.store.active)
            self._profile_locked_notice()
            return False
        if self._capture is not None:
            self._finish_capture(cancelled=True)
        if not self._commit_profile(strict=True, context="trocar de perfil"):
            self.profile_var.set(self.store.active)
            return False
        try:
            self.store.set_active(name)
        except profiles.ProfileError as exc:
            self.profile_var.set(self.store.active)
            self.notice.show(str(exc), "error")
            return False
        self._persist_profiles()
        self._load_profile_into_fields()
        self.notice.show(f"Perfil “{self.store.active}” carregado.", "success")
        if self.mascot:
            self.mascot.say(self.store.active[:24], 1.5)
        return True

    def new_profile(self, name=None):
        """Cria um perfil com as configurações padrão e o torna ativo."""
        if self.store.any_locked:
            self._profile_locked_notice()
            return None
        if len(self.store) >= profiles.MAX_PROFILES:
            self.notice.show(f"Limite de {profiles.MAX_PROFILES} perfis atingido.", "error")
            return None
        if not self._commit_profile(strict=True, context="criar um perfil"):
            return None
        if name is None:
            name = self._ask_name("Novo perfil", "Nome do novo perfil",
                                  self.store.unique_name("Novo perfil"), ok_text="Criar")
            if name is None:
                return None
        return self._activate_new(lambda: self.store.create(name), "criado com as configurações padrão")

    def duplicate_profile(self, name=None):
        """Copia o perfil ativo (com as alterações atuais) e ativa a cópia."""
        if self.store.any_locked:
            self._profile_locked_notice()
            return None
        if len(self.store) >= profiles.MAX_PROFILES:
            self.notice.show(f"Limite de {profiles.MAX_PROFILES} perfis atingido.", "error")
            return None
        if not self._commit_profile(strict=True, context="duplicar o perfil"):
            return None
        source = self.store.active
        if name is None:
            name = self._ask_name("Duplicar perfil", f"Nome da cópia de “{source}”",
                                  self.store.copy_name(source), ok_text="Duplicar")
            if name is None:
                return None
        return self._activate_new(lambda: self.store.duplicate(source, name),
                                  f"criado como cópia de “{source}”")

    def _activate_new(self, create, description):
        try:
            created = create()
        except profiles.ProfileError as exc:
            self.notice.show(str(exc), "error")
            return None
        self.store.set_active(created)
        self._persist_profiles()
        self._load_profile_into_fields()
        self.notice.show(f"Perfil “{created}” {description}.", "success")
        if self.mascot:
            self.mascot.hop("Perfil novo!")
        return created

    def rename_profile(self, new_name=None):
        if self.store.any_locked:
            self._profile_locked_notice()
            return None
        old = self.store.active
        if new_name is None:
            new_name = self._ask_name("Renomear perfil", f"Novo nome para “{old}”", old, ignore=old)
            if new_name is None:
                return None
        try:
            new = self.store.rename(old, new_name)
        except profiles.ProfileError as exc:
            self.notice.show(str(exc), "error")
            return None
        self._persist_profiles()
        self._refresh_profile_list()
        self._refresh_title()
        self.notice.show(f"Perfil renomeado para “{new}”.", "success")
        return new

    def delete_profile(self, confirm=True):
        if self.store.any_locked:
            self._profile_locked_notice()
            return False
        name = self.store.active
        if len(self.store) <= 1:
            self.notice.show("Não é possível excluir o único perfil.", "error")
            return False
        if confirm and not messagebox.askyesno(
                "Excluir perfil",
                f"Excluir o perfil “{name}”?\n\nEsta ação não pode ser desfeita.",
                icon="warning", parent=self.root):
            return False
        if self._capture is not None:
            self._finish_capture(cancelled=True)
        try:
            self.store.delete(name)
        except profiles.ProfileError as exc:
            self.notice.show(str(exc), "error")
            return False
        self._persist_profiles()
        self._load_profile_into_fields()
        self.notice.show(f"Perfil “{name}” excluído. Ativo: “{self.store.active}”.", "success")
        return True

    def save_profile(self):
        if self.store.any_locked:
            self._profile_locked_notice()
            return False
        if self._skip_save:
            self.notice.show("Os perfis não estão sendo salvos nesta sessão (o arquivo de perfis "
                             "foi preservado). Veja o aviso exibido ao abrir o app.", "warning")
            return False
        if self._commit_profile(strict=True, context="salvar"):
            self.notice.show(f"Perfil “{self.store.active}” salvo.", "success")
            return True
        return False

    def discard_profile_changes(self):
        if self.store.any_locked:
            self._profile_locked_notice()
            return
        if self._capture is not None:
            self._finish_capture(cancelled=True)
        self._load_profile_into_fields()
        self.notice.show(f"Alterações descartadas: valores salvos de “{self.store.active}”.", "info")

    # ------------------------------------------------------------------
    # Captura de posição (na thread da interface: sem condições de corrida)
    # ------------------------------------------------------------------
    def start_position_capture(self):
        if self._capture is not None:
            self._finish_capture(cancelled=True)
            return
        if self.click_macro.is_running or self.mouse_mover.is_running:
            return  # perfil em uso: campos bloqueados
        self._capture = {"previous": (self.x_var.get(), self.y_var.get()), "armed": False}
        self.capture_btn.configure_action("■  Cancelar", "primary")
        self.notice.show("Leve o mouse até o alvo e pressione ESPAÇO  ·  ESC cancela", "info",
                         duration_ms=None)
        self.root.focus_set()  # Espaço não deve acionar nenhum botão focado
        if self.mascot:
            self.mascot.say("Mira e aperta ESPAÇO!", 2.5)
        self._capture_tick()

    def _capture_tick(self):
        if self._capture is None:
            return
        try:
            x, y = mouse_backend.get_position()
        except OSError:
            # Ex.: aviso do UAC/tela bloqueada: mantém a última posição e segue tentando
            if not self._capture.get("warned"):
                self._capture["warned"] = True
                self.notice.show(f"Não foi possível ler a posição do mouse: {MOUSE_BLOCKED_HINT}.",
                                 "warning", duration_ms=None)
        else:
            self.x_var.set(str(x))
            self.y_var.set(str(y))
        space, esc = key_is_pressed("space"), key_is_pressed("esc")
        if not (space or esc):
            # só aceita depois de soltar: quem iniciou com Espaço não captura na hora
            self._capture["armed"] = True
        elif self._capture["armed"]:
            self._finish_capture(cancelled=esc)
            return
        self._capture["after"] = self.root.after(CAPTURE_POLL_MS, self._capture_tick)

    def _finish_capture(self, cancelled):
        capture = self._capture
        if capture is None:
            return
        cancelled = cancelled or self.store.any_locked  # perfil travado: nunca aplica captura
        self._capture = None
        if capture.get("after"):
            self.root.after_cancel(capture["after"])
        self.capture_btn.configure_action("◎  Capturar", "secondary")
        if cancelled:
            self.x_var.set(capture["previous"][0])
            self.y_var.set(capture["previous"][1])
            self.notice.show("Captura cancelada — posição anterior mantida.", "info")
            return
        try:
            x, y = mouse_backend.get_position()
        except OSError:
            self.x_var.set(capture["previous"][0])
            self.y_var.set(capture["previous"][1])
            self.notice.show(f"Captura cancelada: {MOUSE_BLOCKED_HINT}. Posição anterior mantida.",
                             "warning")
            return
        self.x_var.set(str(x))
        self.y_var.set(str(y))
        self.notice.show(f"Posição capturada: ({x}, {y})", "success")
        self.save_settings()
        if self.mascot:
            self.mascot.hop("Peguei!")

    # ------------------------------------------------------------------
    # Tecla de ativação
    # ------------------------------------------------------------------
    def _on_hotkey_recorded(self, hotkey):
        if not hotkey_supported(hotkey):
            self.notice.show(f"A tecla “{hotkeys.display(hotkey)}” não é suportada. Tente outra.",
                             "error")
            return False
        theme.set_invalid(self.hotkey_field, False)
        self.hotkey_field.set(hotkey)
        self.notice.show(f"Tecla de ativação: {hotkeys.display(hotkey)}", "success")
        self.save_settings()
        return True

    # ------------------------------------------------------------------
    # Macro de clique
    # ------------------------------------------------------------------
    def _read_click_config(self):
        values, errors = app_settings.validate_click(
            self.x_var.get(), self.y_var.get(), self.num_clicks_var.get(),
            self.hotkey_field.hotkey, mouse_backend.screen_bounds(),
            interval_text=self.click_interval_var.get(),
        )
        if not errors and not hotkey_supported(self.hotkey_field.hotkey):
            errors["hotkey"] = (f"A tecla “{hotkeys.display(self.hotkey_field.hotkey)}” não é "
                                "suportada. Clique no campo e escolha outra.")
        if errors:
            self._show_errors(errors)
            return None
        return ClickConfig(x=values["x"], y=values["y"], hotkey=self.hotkey_field.hotkey,
                           clicks=values["clicks"], button=self._button_value(),
                           interval=values["click_interval"])

    @staticmethod
    def _perform_click(x, y, clicks, button):
        pyautogui.click(x, y, clicks=clicks, button=button)

    def test_click(self):
        """Clica uma vez na posição configurada (em segundo plano, sem travar a janela)."""
        if self._testing:
            return
        config = self._read_click_config()
        if config is None:
            return
        self._testing = True
        self.test_btn.set_enabled(False)

        def worker():
            try:
                x, y = self.click_macro.target_for(config)
                pyautogui.moveTo(x, y, duration=0.25)
                self._perform_click(x, y, config.clicks, config.button)
                self.ui(self._on_test_done, (x, y), None)
            except Exception as exc:
                self.ui(self._on_test_done, None, exc)

        threading.Thread(target=worker, daemon=True, name="TestClick").start()

    def _on_test_done(self, position, exc):
        self._testing = False
        self.test_btn.set_enabled(True)
        if exc is None:
            self.notice.show(f"Clique de teste em {position} (com variação de ±3 px).", "success")
        elif isinstance(exc, pyautogui.FailSafeException):
            self.notice.show("Teste interrompido pelo FAILSAFE (mouse no canto da tela).", "warning")
        else:
            self.notice.show(f"Erro ao testar o clique: {exc}", "error", duration_ms=None)

    def toggle_macro(self):
        if self.click_macro.is_running:
            self.stop_macro()
        else:
            self.start_macro()

    def start_macro(self):
        if self.click_macro.is_running:
            return
        if self._capture is not None:  # captura não confirmada: não grava nem aplica
            self._finish_capture(cancelled=True)
        config = self._read_click_config()
        if config is None:
            return
        self.save_settings()  # grava o perfil antes de travá-lo
        self.click_macro.start(config)

        key = hotkeys.display(config.hotkey)
        self._macro_key_label = key
        self.status_label.set(f"Ativo · segure {key}", "active")
        self.macro_btn.configure_action("■  Parar macro", "danger")
        self._refresh_lock_state()
        message = f"Macro ativo: segure {key} para clicar em ({config.x}, {config.y})."
        if mouse_backend.is_elevated() is False and not self._admin_hint_shown:
            # Sem privilégio de administrador, o Windows não entrega as teclas
            # enquanto um jogo executado como administrador está em foco
            self._admin_hint_shown = True
            message += (" Se o jogo roda como administrador, abra o Macro Clicker "
                        "como administrador também.")
        self.notice.show(message, "success", duration_ms=9000)
        if self.mascot:
            self.mascot.hop("Pronto pra clicar!")

    def stop_macro(self):
        was_running = self.click_macro.is_running
        self.click_macro.stop()
        self._reset_macro_ui()
        if was_running:  # troca o aviso "Macro ativo..." que ficaria desatualizado
            count = self.click_macro.click_count
            self.notice.show(f"Macro parado ({count} {'clique' if count == 1 else 'cliques'}).",
                             "info")

    def _reset_macro_ui(self):
        self.status_label.set("Parado", "idle")
        self.macro_btn.configure_action("▶  Iniciar macro", "success")
        self._refresh_lock_state()

    def _on_macro_click(self, count):
        if self.click_macro.is_running:
            label = "clique" if count == 1 else "cliques"
            self.status_label.set(f"Ativo · {self._macro_key_label} · {count} {label}", "active")

    def _on_macro_error(self, exc):
        self._reset_macro_ui()
        if self.mascot:
            self.mascot.hop("Ops!")
        if isinstance(exc, pyautogui.FailSafeException):
            self.notice.show("Macro parado pelo FAILSAFE (mouse no canto da tela).", "warning",
                             duration_ms=None)
        elif isinstance(exc, OSError):
            log_error("Macro parado por erro do sistema", (type(exc), exc, exc.__traceback__))
            self.notice.show(f"Macro parado: {describe_os_error(exc)}.", "error", duration_ms=None)
        else:
            self.notice.show(f"Macro parado por um erro: {exc}", "error", duration_ms=None)

    # ------------------------------------------------------------------
    # Movimento automático
    # ------------------------------------------------------------------
    @staticmethod
    def _auto_move_to(x, y):
        # Mantém o FAILSAFE: mouse no canto da tela interrompe o movimento
        pyautogui.failSafeCheck()
        mouse_backend.move_to(x, y)

    def toggle_auto_move(self):
        if self.mouse_mover.is_running:
            self.stop_auto_move()
        else:
            self.start_auto_move()

    def start_auto_move(self):
        values, errors = app_settings.validate_move(self.move_interval_var.get(),
                                                    self.move_distance_var.get())
        if errors:
            self._show_errors(errors)
            return
        config = MouseMoverConfig(interval_seconds=values["interval"],
                                  distance_px=values["distance"],
                                  return_to_origin=bool(self.move_return_var.get()))
        capture_cancelled = self._capture is not None
        if capture_cancelled:  # captura não confirmada: não grava nem aplica
            self._finish_capture(cancelled=True)
        self.save_settings()  # grava o perfil antes de travá-lo
        self.mouse_mover.start(config)

        self.auto_move_btn.configure_action("■  Desativar movimento", "danger")
        self._move_interval_label = app_settings.format_number(config.interval_seconds)
        self.move_status_label.set(f"Ativo · a cada {self._move_interval_label} s", "active")
        self._refresh_lock_state()
        if not capture_cancelled:  # o aviso "Captura cancelada" é mais importante
            self.notice.show(f"Movimento ativo: {config.distance_px} px a cada "
                             f"{self._move_interval_label} s.", "success", duration_ms=6000)
        if self.mascot:
            self.mascot.dance(2.5, f"Vou mexer a cada {self._move_interval_label}s!")

    def stop_auto_move(self):
        was_running = self.mouse_mover.is_running
        self.mouse_mover.stop()
        self._reset_auto_move_ui()
        if was_running:
            count = self.mouse_mover.move_count
            self.notice.show(f"Movimento desativado ({count} "
                             f"{'movimento' if count == 1 else 'movimentos'}).", "info")

    def _reset_auto_move_ui(self):
        self.auto_move_btn.configure_action("▶  Ativar movimento", "primary")
        self.move_status_label.set("Desativado", "idle")
        self._refresh_lock_state()

    def _on_auto_move(self, count):
        if self.mouse_mover.is_running:
            label = "movimento" if count == 1 else "movimentos"
            self.move_status_label.set(f"Ativo · {self._move_interval_label} s · {count} {label}",
                                       "active")
            if self.mascot:
                self.mascot.hop("mexi!" if count % 5 == 1 else None)

    def _on_auto_move_error(self, exc):
        self._reset_auto_move_ui()
        if self.mascot:
            self.mascot.hop("Ops!")
        if isinstance(exc, pyautogui.FailSafeException):
            self.notice.show("Movimento parado pelo FAILSAFE (mouse no canto da tela).", "warning",
                             duration_ms=None)
        elif isinstance(exc, OSError):
            # SendInput/GetCursorPos falham com a tela bloqueada, no UAC etc.
            log_error("Movimento parado por erro do sistema", (type(exc), exc, exc.__traceback__))
            self.notice.show(f"Movimento parado: {MOUSE_BLOCKED_HINT}.", "error", duration_ms=None)
        else:
            self.notice.show(f"Movimento parado por um erro: {exc}", "error", duration_ms=None)

    # ------------------------------------------------------------------
    # Atualizações
    # ------------------------------------------------------------------
    def _on_update_link(self):
        if self._available_version:
            self.offer_update(self._available_version)
        else:
            self.check_for_updates(manual=True)

    def check_for_updates_manual(self):
        self.check_for_updates(manual=True)

    def check_for_updates(self, manual=False):
        """Consulta a versão publicada em segundo plano (silenciosa se automática)."""
        if self._checking_updates:
            return
        self._checking_updates = True
        if manual:
            self.notice.show("Verificando atualizações…", "info", duration_ms=None)

        def worker():
            try:
                latest, error = updater.fetch_latest_version(), None
            except Exception as exc:
                latest, error = None, exc
            self.ui(self._on_update_checked, latest, error, manual)

        threading.Thread(target=worker, daemon=True, name="UpdateCheck").start()

    def _on_update_checked(self, latest, error, manual):
        self._checking_updates = False
        if error is not None:
            if manual:
                self.notice.show("Não foi possível verificar atualizações. Confira sua conexão.",
                                 "error")
            return
        if updater.compare_versions(self.current_version, latest) < 0:
            self._available_version = latest
            self.update_link.set_style(f"↑ Atualizar para v{latest}", fg=theme.ACCENT_DARK,
                                       hover_fg=theme.ACCENT)
            if manual:
                self.notice.reset()
                self.offer_update(latest)
            else:
                self.notice.show(f"Nova versão v{latest} disponível — veja o link no rodapé.",
                                 "info", duration_ms=8000)
                if self.mascot:
                    self.mascot.say("Tem versão nova!", 2.5)
        elif manual:
            self.notice.show(f"Você já está na versão mais recente (v{self.current_version}).",
                             "success")

    def offer_update(self, version):
        if not getattr(sys, "frozen", False):
            # Rodando pelo código-fonte: não há .exe para substituir
            if messagebox.askyesno(
                "Atualização disponível",
                f"A versão {version} está disponível (você usa a {self.current_version}).\n\n"
                "Você está executando pelo código-fonte. Abrir a página do projeto para baixar?",
                parent=self.root,
            ):
                webbrowser.open(updater.REPO_URL)
            return
        if messagebox.askyesno(
            "Atualização disponível",
            f"A versão {version} está disponível (você usa a {self.current_version}).\n\n"
            "Baixar e instalar agora?",
            parent=self.root,
        ):
            self.download_and_update(version)

    def download_and_update(self, version):
        cancel = threading.Event()
        dialog = UpdateDialog(self.root, version, on_cancel=cancel.set)
        temp_file = os.path.join(tempfile.gettempdir(), f"MacroClicker_{version}_update.exe")
        last_percent = [-1]

        def progress(done, total):
            percent = int(done * 100 / total) if total else done // (256 * 1024)
            if percent != last_percent[0]:
                last_percent[0] = percent
                self.ui(dialog.set_progress, done, total)

        def worker():
            try:
                updater.download(updater.DOWNLOAD_URL, temp_file, progress, cancel.is_set)
                self.ui(dialog.set_status, "Instalando…")
                updater.install_update(temp_file, sys.executable,
                                       f"MacroClicker_backup_{self.current_version}.exe")
                error = None
            except Exception as exc:
                error = exc
            self.ui(self._on_update_finished, dialog, version, error)

        threading.Thread(target=worker, daemon=True, name="UpdateDownload").start()

    def _on_update_finished(self, dialog, version, error):
        dialog.grab_release()
        dialog.destroy()
        if isinstance(error, updater.UpdateCancelled):
            self.notice.show("Atualização cancelada.", "info")
            return
        if error is not None:
            log_error("Falha na atualização", (type(error), error, error.__traceback__))
            messagebox.showerror(
                "Erro na atualização",
                f"Não foi possível instalar a atualização:\n\n{self._describe_update_error(error)}\n\n"
                f"Você pode baixar manualmente em:\n{updater.REPO_URL}",
                parent=self.root,
            )
            return
        if messagebox.askyesno("Atualização concluída",
                               f"Versão {version} instalada!\n\nReiniciar o aplicativo agora?",
                               parent=self.root):
            try:
                os.startfile(sys.executable)  # type: ignore[attr-defined]  (só Windows)
            except (AttributeError, OSError):
                pass
            self.on_close()
        else:
            self.notice.show("Atualização instalada: reinicie o aplicativo para usá-la.", "success",
                             duration_ms=None)

    @staticmethod
    def _describe_update_error(error):
        winerror = getattr(error, "winerror", None)
        if winerror in _WIN_SHARING_VIOLATIONS:
            return ("O arquivo do programa está em uso por outro processo (outra janela do "
                    "Macro Clicker ou o antivírus). Feche-os e tente de novo.")
        if isinstance(error, PermissionError) or winerror == _WIN_ACCESS_DENIED:
            return ("Sem permissão para substituir o programa nesta pasta (por exemplo, "
                    "\"Arquivos de Programas\"). Mova o MacroClicker.exe para uma pasta sua, "
                    "como Documentos, ou execute-o como administrador.")
        if isinstance(error, ValueError):
            return (f"{error} O download pode ter sido bloqueado pelo antivírus ou pela "
                    "conexão (página de erro em vez do arquivo).")
        if isinstance(error, OSError):
            return describe_os_error(error)
        return str(error)

    # ------------------------------------------------------------------
    # Desinstalação e encerramento
    # ------------------------------------------------------------------
    def uninstall_app(self):
        if not messagebox.askyesno(
            "Desinstalar Macro Clicker",
            "Deseja desinstalar o Macro Clicker?\n\n"
            "Isso irá:\n"
            "• Apagar as configurações salvas\n"
            "• Remover o atalho da área de trabalho (se existir)\n\n"
            "O arquivo do programa precisa ser apagado manualmente depois.",
            icon="warning",
            parent=self.root,
        ):
            return

        self.stop_macro()
        self.stop_auto_move()
        exe_path = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
        removed, errors = [], []

        # Área de Trabalho real (inclusive no OneDrive) e o local antigo ~/Desktop
        for shortcut in desktop_folder.shortcut_locations():
            if shortcut.exists():
                try:
                    shortcut.unlink()
                    removed.append(f"Atalho da área de trabalho ({shortcut.parent})")
                except OSError as e:
                    errors.append(f"Atalho ({shortcut}): {describe_os_error(e)}")

        config_dir = app_settings.settings_dir()
        if config_dir.exists():
            try:
                shutil.rmtree(config_dir)
                removed.append("Configurações salvas")
            except OSError as e:
                errors.append(f"Configurações: {e}")
        self._skip_save = True  # não recriar as configurações ao fechar
        self._save_disabled_reason = "o Macro Clicker foi desinstalado"
        self._refresh_profile_state()
        self._refresh_title()

        lines = ["Desinstalação concluída!", ""]
        if removed:
            lines += ["Itens removidos:"] + [f"• {item}" for item in removed] + [""]
        else:
            lines += ["Nenhum arquivo adicional foi encontrado.", ""]
        lines += ["Para concluir, apague o arquivo:", f"• {os.path.basename(exe_path)}",
                  f"• em: {os.path.dirname(exe_path)}"]
        if errors:
            lines += ["", "Avisos:"] + [f"• {e}" for e in errors]
        messagebox.showinfo("Desinstalação", "\n".join(lines), parent=self.root)

        if messagebox.askyesno("Fechar aplicativo", "Deseja fechar o Macro Clicker agora?",
                               parent=self.root):
            self.on_close()

    def on_close(self):
        """Encerra threads de forma limpa e salva as preferências antes de fechar."""
        if self._capture is not None:
            self._finish_capture(cancelled=True)
        self.click_macro.stop()
        self.mouse_mover.stop()
        self.store.unlock_all()  # parado: as últimas alterações podem ser gravadas
        if not self.save_settings() and not messagebox.askyesno(
                "Não foi possível salvar",
                "As alterações dos perfis não puderam ser gravadas (arquivo em uso ou sem "
                "permissão).\n\nFechar mesmo assim e perder as alterações não salvas?",
                icon="warning", parent=self.root):
            # Continua aberto. As threads do macro e do movimento já foram paradas acima,
            # então a interface precisa voltar ao estado "parado" (botões, etiquetas,
            # campos e perfis destravados) em vez de continuar mostrando "Ativo".
            self._reset_macro_ui()
            self._reset_auto_move_ui()
            self.notice.show("Não foi possível salvar. Macro e movimento foram parados; as "
                             "alterações continuam na tela — tente Gerenciar → Salvar alterações.",
                             "warning", duration_ms=None)
            return
        if self.mascot:
            self.mascot.stop()
        self.ui.stop()
        # Cancela timers pendentes (avisos, verificação de atualização, animações):
        # nenhum callback roda depois que a janela deixa de existir
        # (cancelamento direto no Tcl: cada widget continua removendo os próprios
        # comandos no destroy; root.after_cancel apagaria comandos de outros widgets)
        try:
            for after_id in self.root.tk.splitlist(self.root.tk.call("after", "info")):
                self.root.tk.call("after", "cancel", after_id)
        except tk.TclError:
            pass
        self.root.destroy()


def main():
    root = tk.Tk()
    MacroGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
