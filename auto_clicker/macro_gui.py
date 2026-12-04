"""
Interface Gráfica para Macro Clicker
Autor: Assistente IA
Descrição: GUI simples para configurar e controlar o macro de clique
"""

import tkinter as tk
from tkinter import ttk, messagebox
import pyautogui
import keyboard
import threading
import time
import os
import sys
import random
import urllib.request
import urllib.error
import json
import webbrowser
import shutil
import tempfile
from pathlib import Path

import mouse_backend
import ui_theme as theme
from mascot import Mascot
from mouse_mover import MouseMover, MouseMoverConfig

# Configurações de segurança
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0


class MacroGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Macro Clicker")
        self.root.configure(bg=theme.BG)
        self.root.minsize(440, 560)
        theme.apply_ttk_style(self.root)

        # Configurar ícone da janela
        self.set_window_icon()

        # Variáveis de controle
        self.is_running = False
        self.macro_thread = None
        self.capturing_position = False
        self.mascot = None

        # Variáveis do Tkinter
        self.x_var = tk.StringVar(value="960")
        self.y_var = tk.StringVar(value="540")
        self.hotkey_var = tk.StringVar(value="f6")
        self.num_clicks_var = tk.StringVar(value="1")
        self.click_type_var = tk.StringVar(value="left")
        self.status_var = tk.StringVar(value="⏹ Parado")

        # Movimento automático do mouse
        self.move_interval_var = tk.StringVar(value="30")
        self.move_distance_var = tk.StringVar(value="10")
        self.move_return_var = tk.BooleanVar(value=True)
        self.move_status_var = tk.StringVar(value="⏹ Desativado")
        self._move_interval_label = ""
        self.mouse_mover = MouseMover(
            move_to=self._auto_move_to,
            get_position=mouse_backend.get_position,
            get_screen_bounds=mouse_backend.screen_bounds,
            on_move=lambda count: self.root.after(0, self._on_auto_move, count),
            on_error=lambda exc: self.root.after(0, self._on_auto_move_error, exc),
        )
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Versão atual
        self.current_version = self.get_current_version()

        self.setup_ui()

        # Verifica atualizações em background após 2 segundos
        self.root.after(2000, self.check_for_updates)

    @staticmethod
    def _auto_move_to(x, y):
        # Mantém o FAILSAFE: mouse no canto da tela interrompe o movimento
        pyautogui.failSafeCheck()
        mouse_backend.move_to(x, y)

    def get_current_version(self):
        """Obtém a versão atual do aplicativo"""
        try:
            version_file = os.path.join(os.path.dirname(__file__), "VERSION.txt")
            if os.path.exists(version_file):
                with open(version_file, 'r', encoding='utf-8') as f:
                    return f.read().strip()
            return "1.0.0"  # Versão padrão
        except:
            return "1.0.0"

    def set_window_icon(self):
        """Configura o ícone da janela"""
        try:
            # Caminho do ícone
            icon_path = os.path.join(os.path.dirname(__file__), "Imgs", "icon_macro_clicker.png")

            if os.path.exists(icon_path):
                # Tkinter aceita PNG diretamente no Windows
                self.root.iconphoto(False, tk.PhotoImage(file=icon_path))
        except Exception as e:
            # Se não conseguir carregar o ícone, continua sem ele
            pass

    def setup_ui(self):
        self.setup_header()

        # Container principal
        main_frame = tk.Frame(self.root, bg=theme.BG, padx=18, pady=14)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Seção: Posição do clique
        pos, _ = theme.card(main_frame, "Posição do clique")
        pos.columnconfigure((0, 1), weight=1, uniform="pos")
        for col, (label, var) in enumerate((("Coordenada X", self.x_var), ("Coordenada Y", self.y_var))):
            theme.field_label(pos, label).grid(row=0, column=col, sticky=tk.W, padx=(0 if col == 0 else 6, 0))
            theme.entry(pos, var).grid(row=1, column=col, sticky=tk.EW, ipady=4,
                                       padx=(0, 6) if col == 0 else (6, 0), pady=(2, 8))
        self.capture_btn = theme.FlatButton(pos, "🎯  Capturar posição atual",
                                            command=self.start_position_capture, variant="secondary")
        self.capture_btn.grid(row=2, column=0, columnspan=2, sticky=tk.EW)

        # Seção: Configurações
        cfg, _ = theme.card(main_frame, "Configurações")
        cfg.columnconfigure(1, weight=1)
        rows = (
            ("Tecla de ativação", "ex.: f6, f1, space", theme.entry(cfg, self.hotkey_var)),
            ("Número de cliques", None, theme.entry(cfg, self.num_clicks_var)),
            ("Tipo de clique", None, ttk.Combobox(cfg, textvariable=self.click_type_var,
                                                  values=["left", "right", "middle"],
                                                  state="readonly", width=12)),
        )
        for row, (label, hint, widget) in enumerate(rows):
            theme.field_label(cfg, label, hint).grid(row=row, column=0, sticky=tk.W, pady=3)
            widget.grid(row=row, column=1, sticky=tk.EW, padx=(12, 0), pady=3,
                        ipady=3 if isinstance(widget, tk.Entry) else 0)

        # Seção: Controle do macro
        ctrl, self.status_label = theme.card(main_frame, "Controle do macro", self.status_var)
        ctrl.columnconfigure((0, 1), weight=1, uniform="ctrl")
        self.start_btn = theme.FlatButton(ctrl, "▶  Iniciar", command=self.start_macro,
                                          variant="success", font_size=11)
        self.start_btn.grid(row=1, column=0, sticky=tk.EW, padx=(0, 5))
        self.stop_btn = theme.FlatButton(ctrl, "⏹  Parar", command=self.stop_macro,
                                         variant="danger", font_size=11)
        self.stop_btn.grid(row=1, column=1, sticky=tk.EW, padx=(5, 0))
        self.stop_btn.set_enabled(False)
        self.test_btn = theme.FlatButton(ctrl, "🧪  Testar clique", command=self.test_click,
                                         variant="secondary", bold=False, font_size=9, pady=5)
        self.test_btn.grid(row=2, column=0, columnspan=2, sticky=tk.EW, pady=(8, 0))

        # Seção: Movimento automático do mouse
        self.setup_auto_move_ui(main_frame)

        # Rodapé: aviso + ações secundárias
        tk.Label(
            main_frame,
            text="⚠  Emergência: leve o mouse a um canto da tela para parar tudo",
            font=(theme.FONT, 8),
            fg=theme.DANGER_TEXT,
            bg=theme.BG,
        ).pack(pady=(0, 6))
        footer = tk.Frame(main_frame, bg=theme.BG)
        footer.pack()
        theme.FlatButton(footer, "↻  Verificar atualizações", command=self.check_for_updates_manual,
                         variant="secondary", font_size=8, bold=False, padx=10, pady=3).pack(side=tk.LEFT, padx=(0, 6))
        theme.FlatButton(footer, "Desinstalar", command=self.uninstall_app, variant="secondary",
                         font_size=8, bold=False, padx=10, pady=3).pack(side=tk.LEFT)

        # Ajusta a altura ao conteúdo e centraliza; a largura pode crescer (layout responsivo)
        self.root.update_idletasks()
        width, height = 470, self.root.winfo_reqheight()
        x = max(0, (self.root.winfo_screenwidth() - width) // 2)
        y = max(0, (self.root.winfo_screenheight() - height) // 2 - 30)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def setup_header(self):
        """Cabeçalho com título, ações e o mascote animado"""
        header = tk.Canvas(self.root, height=112, bg=theme.HEADER_BG, highlightthickness=0, width=470)
        header.pack(fill=tk.X)
        self.header_canvas = header

        header.create_text(20, 26, text="Macro Clicker", anchor=tk.W, fill=theme.HEADER_TEXT,
                           font=(theme.FONT, 17, "bold"))
        header.create_text(21, 50, text=f"v{self.current_version}  ·  clique automático e anti-ausência",
                           anchor=tk.W, fill=theme.HEADER_MUTED, font=(theme.FONT, 9))
        ground = header.create_line(0, 100, 470, 100, fill="#3A3936", width=2)
        header.bind("<Configure>", lambda e: header.coords(ground, 0, 100, e.width, 100))

        self.mascot = Mascot(header, ground_y=98)
        self.mascot.start()
        self.root.after(600, lambda: self.mascot.dance(3, "Oi! Bora trabalhar? ✨"))

    def setup_auto_move_ui(self, parent):
        """Seção de movimento automático do mouse em intervalo configurável"""
        move, self.move_status_label = theme.card(parent, "Movimento automático", self.move_status_var)
        move.columnconfigure((0, 1), weight=1, uniform="move")

        theme.field_label(move, "Intervalo (s)", "mín. 0,5").grid(row=0, column=0, sticky=tk.W)
        theme.field_label(move, "Distância (px)", "1 a 500").grid(row=0, column=1, sticky=tk.W, padx=(6, 0))
        self.move_interval_entry = theme.entry(move, self.move_interval_var)
        self.move_interval_entry.grid(row=1, column=0, sticky=tk.EW, ipady=4, padx=(0, 6), pady=(2, 6))
        self.move_distance_entry = theme.entry(move, self.move_distance_var)
        self.move_distance_entry.grid(row=1, column=1, sticky=tk.EW, ipady=4, padx=(6, 0), pady=(2, 6))

        self.move_return_check = tk.Checkbutton(
            move,
            text="Voltar à posição original após mover",
            variable=self.move_return_var,
            bg=theme.CARD,
            activebackground=theme.CARD,
            fg=theme.TEXT,
            font=(theme.FONT, 9),
            selectcolor=theme.FIELD_BG,
            cursor="hand2",
            anchor=tk.W,
        )
        self.move_return_check.grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=(0, 6))

        self.auto_move_btn = theme.FlatButton(move, "▶  Ativar movimento", command=self.toggle_auto_move,
                                              variant="primary")
        self.auto_move_btn.grid(row=4, column=0, columnspan=2, sticky=tk.EW)

    def toggle_auto_move(self):
        """Liga/desliga o movimento automático do mouse"""
        if self.mouse_mover.is_running:
            self.stop_auto_move()
        else:
            self.start_auto_move()

    def start_auto_move(self):
        try:
            config = MouseMoverConfig(
                interval_seconds=float(self.move_interval_var.get().strip().replace(",", ".")),
                distance_px=int(self.move_distance_var.get().strip()),
                return_to_origin=self.move_return_var.get(),
            )
            self.mouse_mover.start(config)
        except ValueError as e:
            msg = str(e)
            if "could not convert" in msg or "invalid literal" in msg:
                msg = "Informe valores numéricos válidos para intervalo e distância!"
            messagebox.showerror("Erro", msg)
            return

        self._set_auto_move_inputs_state(tk.DISABLED)
        self.auto_move_btn.set_text("⏹  Desativar movimento")
        self.auto_move_btn.set_variant("danger")
        self._move_interval_label = f"{config.interval_seconds:g}".replace(".", ",")
        self.move_status_var.set(f"▶ Ativo · a cada {self._move_interval_label}s")
        theme.set_pill(self.move_status_label, True)
        if self.mascot:
            self.mascot.dance(2.5, f"Vou mexer a cada {self._move_interval_label}s!")

    def stop_auto_move(self):
        self.mouse_mover.stop()
        self._reset_auto_move_ui("⏹ Desativado")

    def _reset_auto_move_ui(self, status):
        self._set_auto_move_inputs_state(tk.NORMAL)
        self.auto_move_btn.set_text("▶  Ativar movimento")
        self.auto_move_btn.set_variant("primary")
        self.move_status_var.set(status)
        theme.set_pill(self.move_status_label, False)

    def _set_auto_move_inputs_state(self, state):
        for widget in (self.move_interval_entry, self.move_distance_entry, self.move_return_check):
            widget.config(state=state)

    def _on_auto_move(self, count):
        if self.mouse_mover.is_running:
            self.move_status_var.set(
                f"▶ Ativo · a cada {self._move_interval_label}s · {count} "
                f"{'movimento' if count == 1 else 'movimentos'}"
            )
            if self.mascot:
                self.mascot.hop("mexi! 🖱️" if count % 5 == 1 else None)

    def _on_auto_move_error(self, exc):
        self._reset_auto_move_ui("⏹ Desativado")
        if self.mascot:
            self.mascot.hop("Ops! 😮")
        if isinstance(exc, pyautogui.FailSafeException):
            messagebox.showwarning(
                "Movimento Interrompido",
                "Movimento automático parado pelo FAILSAFE (mouse no canto da tela)."
            )
        else:
            messagebox.showerror("Erro", f"Erro no movimento automático: {exc}")

    def on_close(self):
        """Encerra threads de forma limpa antes de fechar"""
        self.is_running = False
        self.mouse_mover.stop()
        if self.mascot:
            self.mascot.stop()
        self.root.destroy()

    def check_for_updates_manual(self):
        """Verifica atualizações manualmente (chamado pelo botão)"""
        self.check_for_updates(show_no_update=True)
    
    def check_for_updates(self, show_no_update=False):
        """Verifica se há atualizações disponíveis no GitHub (branch main)"""
        def check_thread():
            try:
                # URL da API do GitHub para obter informações da branch main
                repo = "MatheusPereira64/Macro-for-screen-click"
                branch = "main"
                
                # Primeiro, busca o último commit da branch main
                commits_url = f"https://api.github.com/repos/{repo}/commits/{branch}"
                req_commits = urllib.request.Request(commits_url)
                req_commits.add_header('User-Agent', 'MacroClicker-Updater/1.0')
                req_commits.add_header('Accept', 'application/vnd.github.v3+json')
                
                # Busca o VERSION.txt da branch main para comparar
                version_url = f"https://raw.githubusercontent.com/{repo}/{branch}/auto_clicker/VERSION.txt"
                req_version = urllib.request.Request(version_url)
                req_version.add_header('User-Agent', 'MacroClicker-Updater/1.0')
                
                import ssl
                context = ssl.create_default_context()
                
                # Busca a versão mais recente da branch main
                with urllib.request.urlopen(req_version, timeout=10, context=context) as response:
                    if response.status != 200:
                        raise Exception(f"Erro HTTP {response.status} ao buscar versão")
                    
                    latest_version = response.read().decode('utf-8').strip()
                
                # Busca informações do último commit
                with urllib.request.urlopen(req_commits, timeout=10, context=context) as response:
                    if response.status != 200:
                        raise Exception(f"Erro HTTP {response.status} ao buscar commits")
                    
                    commit_data = json.loads(response.read().decode('utf-8'))
                    commit_sha = commit_data.get('sha', '')[:7]  # Primeiros 7 caracteres
                    commit_date = commit_data.get('commit', {}).get('author', {}).get('date', '')
                
                # URL direta para download do executável da branch main
                download_url = f"https://github.com/{repo}/raw/{branch}/executables/MacroClicker.exe"
                
                # URL da página do repositório para mais informações
                repo_url = f"https://github.com/{repo}"
                
                # Compara versões
                if self.compare_versions(self.current_version, latest_version) < 0:
                    # Há atualização disponível
                    update_message = (
                        f"Versão disponível: {latest_version}\n"
                        f"Versão atual: {self.current_version}\n\n"
                        f"Último commit: {commit_sha}\n"
                        f"Data: {commit_date[:10] if commit_date else 'N/A'}\n\n"
                        f"Deseja baixar a atualização?"
                    )
                    
                    self.root.after(0, lambda: self.show_update_available(
                        latest_version,
                        download_url,
                        update_message
                    ))
                elif show_no_update:
                    self.root.after(0, lambda: messagebox.showinfo(
                        "Atualizações",
                        f"Você está usando a versão mais recente!\n\nVersão atual: {self.current_version}\n\nÚltimo commit: {commit_sha}"
                    ))
                        
            except urllib.error.HTTPError as e:
                if show_no_update:
                    if e.code == 404:
                        # Arquivo não encontrado - pode ser que ainda não exista na branch main
                        self.root.after(0, lambda: messagebox.showinfo(
                            "Atualizações",
                            f"Você está usando a versão mais recente!\n\nVersão atual: {self.current_version}"
                        ))
                    else:
                        error_msg = f"Erro HTTP {e.code} ao verificar atualizações.\nTente novamente mais tarde."
                        self.root.after(0, lambda: messagebox.showerror("Erro", error_msg))
            except urllib.error.URLError as e:
                if show_no_update:
                    error_msg = f"Não foi possível verificar atualizações.\n\nErro: {str(e)}\n\nVerifique sua conexão com a internet."
                    self.root.after(0, lambda: messagebox.showerror("Erro", error_msg))
            except Exception as e:
                if show_no_update:
                    error_msg = f"Erro ao verificar atualizações:\n{str(e)}\n\nTipo: {type(e).__name__}"
                    self.root.after(0, lambda: messagebox.showerror("Erro", error_msg))
        
        thread = threading.Thread(target=check_thread, daemon=True)
        thread.start()
    
    def compare_versions(self, v1, v2):
        """Compara duas versões (retorna -1 se v1 < v2, 0 se iguais, 1 se v1 > v2)"""
        try:
            v1_parts = [int(x) for x in v1.split('.')]
            v2_parts = [int(x) for x in v2.split('.')]
            
            # Preenche com zeros se necessário
            max_len = max(len(v1_parts), len(v2_parts))
            v1_parts += [0] * (max_len - len(v1_parts))
            v2_parts += [0] * (max_len - len(v2_parts))
            
            for i in range(max_len):
                if v1_parts[i] < v2_parts[i]:
                    return -1
                elif v1_parts[i] > v2_parts[i]:
                    return 1
            return 0
        except:
            return 0
    
    def show_update_available(self, new_version, download_url, release_notes):
        """Mostra diálogo de atualização disponível"""
        msg = f"🆕 Uma nova versão está disponível!\n\n"
        msg += release_notes
        msg += "\n\nDeseja atualizar automaticamente?"
        
        resultado = messagebox.askyesno("Atualização Disponível", msg)
        
        if resultado:
            self.download_and_update(download_url, new_version)
    
    def download_and_update(self, download_url, new_version):
        """Baixa e instala a atualização automaticamente"""
        def download_thread():
            try:
                # Mostra progresso
                progress_window = tk.Toplevel(self.root)
                progress_window.title("Atualizando...")
                progress_window.geometry("400x150")
                progress_window.transient(self.root)
                progress_window.grab_set()
                
                # Centraliza a janela
                progress_window.update_idletasks()
                x = (progress_window.winfo_screenwidth() // 2) - (400 // 2)
                y = (progress_window.winfo_screenheight() // 2) - (150 // 2)
                progress_window.geometry(f"400x150+{x}+{y}")
                
                status_label = tk.Label(
                    progress_window,
                    text="Baixando atualização...",
                    font=("Arial", 10)
                )
                status_label.pack(pady=20)
                
                progress_bar = ttk.Progressbar(
                    progress_window,
                    mode='indeterminate',
                    length=300
                )
                progress_bar.pack(pady=10)
                progress_bar.start()
                
                # Atualiza status
                def update_status(text):
                    status_label.config(text=text)
                    progress_window.update()
                
                update_status("Conectando ao servidor...")
                
                # Baixa o arquivo
                import ssl
                context = ssl.create_default_context()
                req = urllib.request.Request(download_url)
                req.add_header('User-Agent', 'MacroClicker-Updater/1.0')
                
                with urllib.request.urlopen(req, timeout=30, context=context) as response:
                    if response.status != 200:
                        raise Exception(f"Erro HTTP {response.status}")
                    
                    update_status("Baixando arquivo...")
                    
                    # Salva em arquivo temporário
                    temp_dir = tempfile.gettempdir()
                    temp_file = os.path.join(temp_dir, f"MacroClicker_{new_version}_update.exe")
                    
                    total_size = int(response.headers.get('Content-Length', 0))
                    downloaded = 0
                    
                    with open(temp_file, 'wb') as f:
                        while True:
                            chunk = response.read(8192)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            
                            if total_size > 0:
                                percent = (downloaded / total_size) * 100
                                update_status(f"Baixando... {percent:.1f}%")
                    
                    update_status("Instalando atualização...")
                    
                    # Encontra o executável atual
                    if getattr(sys, 'frozen', False):
                        # Executando como .exe
                        current_exe = sys.executable
                        exe_dir = os.path.dirname(current_exe)
                        backup_exe = os.path.join(exe_dir, f"MacroClicker_backup_{self.current_version}.exe")
                        new_exe = current_exe
                    else:
                        # Executando como script Python
                        script_dir = os.path.dirname(os.path.abspath(__file__))
                        project_root = os.path.dirname(script_dir)
                        new_exe = os.path.join(project_root, "executables", "MacroClicker.exe")
                        backup_exe = os.path.join(project_root, "executables", f"MacroClicker_backup_{self.current_version}.exe")
                    
                    # Cria backup do executável atual (se existir)
                    if os.path.exists(new_exe):
                        try:
                            shutil.copy2(new_exe, backup_exe)
                            update_status("Backup criado...")
                        except:
                            pass  # Se não conseguir fazer backup, continua
                    
                    # Substitui o executável
                    shutil.copy2(temp_file, new_exe)
                    
                    # Remove arquivo temporário
                    try:
                        os.remove(temp_file)
                    except:
                        pass
                    
                    progress_bar.stop()
                    progress_window.destroy()
                    
                    # Mostra sucesso
                    restart = messagebox.askyesno(
                        "Atualização Concluída!",
                        f"✅ Atualização instalada com sucesso!\n\n"
                        f"Versão {new_version} instalada.\n\n"
                        f"Deseja reiniciar o aplicativo agora?"
                    )
                    
                    if restart:
                        # Reinicia o aplicativo
                        if getattr(sys, 'frozen', False):
                            # Se for .exe, executa o novo executável
                            os.startfile(new_exe)
                        else:
                            # Se for script, executa novamente
                            os.execv(sys.executable, [sys.executable] + sys.argv)
                        self.root.quit()
                    else:
                        messagebox.showinfo(
                            "Atualização Concluída",
                            "A atualização foi instalada.\n\n"
                            "Reinicie o aplicativo manualmente para usar a nova versão."
                        )
                        
            except urllib.error.URLError as e:
                if 'progress_window' in locals():
                    progress_window.destroy()
                messagebox.showerror(
                    "Erro no Download",
                    f"Não foi possível baixar a atualização.\n\n"
                    f"Erro: {str(e)}\n\n"
                    f"Verifique sua conexão com a internet e tente novamente."
                )
            except Exception as e:
                if 'progress_window' in locals():
                    progress_window.destroy()
                messagebox.showerror(
                    "Erro na Atualização",
                    f"Ocorreu um erro ao instalar a atualização:\n\n"
                    f"{str(e)}\n\n"
                    f"Tipo: {type(e).__name__}\n\n"
                    f"Você pode tentar baixar manualmente do repositório."
                )
        
        # Inicia download em thread separada
        thread = threading.Thread(target=download_thread, daemon=False)
        thread.start()
        
    def start_position_capture(self):
        """Inicia a captura da posição do mouse"""
        if self.capturing_position:
            return
            
        self.capturing_position = True
        messagebox.showinfo(
            "Captura de Posição",
            "Mova o mouse até a posição desejada e pressione ESPAÇO para capturar.\n"
            "Pressione ESC para cancelar."
        )
        
        def capture_loop():
            try:
                while self.capturing_position:
                    x, y = pyautogui.position()
                    self.root.after(0, lambda: self.x_var.set(str(x)))
                    self.root.after(0, lambda: self.y_var.set(str(y)))
                    
                    if keyboard.is_pressed('space'):
                        x, y = pyautogui.position()
                        self.root.after(0, lambda: self.x_var.set(str(x)))
                        self.root.after(0, lambda: self.y_var.set(str(y)))
                        self.root.after(0, lambda: messagebox.showinfo("Sucesso", f"Posição capturada: ({x}, {y})"))
                        self.capturing_position = False
                        break
                    
                    if keyboard.is_pressed('esc'):
                        self.root.after(0, lambda: messagebox.showinfo("Cancelado", "Captura cancelada."))
                        self.capturing_position = False
                        break
                    
                    time.sleep(0.05)
            except:
                self.capturing_position = False
        
        thread = threading.Thread(target=capture_loop, daemon=True)
        thread.start()
    
    def validate_inputs(self):
        """Valida as entradas do usuário"""
        try:
            x = int(self.x_var.get())
            y = int(self.y_var.get())
            num_clicks = int(self.num_clicks_var.get())
            
            if num_clicks < 1:
                messagebox.showerror("Erro", "O número de cliques deve ser maior que 0!")
                return False
            
            if x < 0 or y < 0:
                messagebox.showerror("Erro", "As coordenadas devem ser valores positivos!")
                return False
            
            return True
        except ValueError:
            messagebox.showerror("Erro", "Por favor, insira valores numéricos válidos!")
            return False
    
    def test_click(self):
        """Testa um clique na posição configurada"""
        if not self.validate_inputs():
            return
        
        try:
            x = int(self.x_var.get())
            y = int(self.y_var.get())
            num_clicks = int(self.num_clicks_var.get())
            click_type = self.click_type_var.get()
            
            # Adiciona variação aleatória para o teste também
            offset_x = random.randint(-3, 3)
            offset_y = random.randint(-3, 3)
            target_x = x + offset_x
            target_y = y + offset_y
            
            pyautogui.moveTo(target_x, target_y, duration=0.3)
            pyautogui.click(target_x, target_y, clicks=num_clicks, button=click_type)
            
            messagebox.showinfo("Teste", f"Clique testado em ({target_x}, {target_y})!\n(Original: {x}, {y})")
        except Exception as e:
            messagebox.showerror("Erro", f"Erro ao testar: {str(e)}")
    
    def start_macro(self):
        """Inicia o macro"""
        if not self.validate_inputs():
            return
        
        if self.is_running:
            return
        
        self.is_running = True
        self.status_var.set(f"▶ Rodando · segure {self.hotkey_var.get().upper()} para clicar")
        theme.set_pill(self.status_label, True)
        
        self.start_btn.set_enabled(False)
        self.stop_btn.set_enabled(True)
        if self.mascot:
            self.mascot.set_working(True)
            self.mascot.hop("Pronto pra clicar!")
        
        # Inicia thread do macro
        self.macro_thread = threading.Thread(target=self.macro_loop, daemon=True)
        self.macro_thread.start()
    
    def stop_macro(self):
        """Para o macro"""
        self.is_running = False
        self.status_var.set("⏹ Parado")
        theme.set_pill(self.status_label, False)
        
        self.start_btn.set_enabled(True)
        self.stop_btn.set_enabled(False)
        if self.mascot:
            self.mascot.set_working(False)
    
    def macro_loop(self):
        """Loop principal do macro"""
        try:
            x = int(self.x_var.get())
            y = int(self.y_var.get())
            num_clicks = int(self.num_clicks_var.get())
            click_type = self.click_type_var.get()
            hotkey = self.hotkey_var.get().lower()
            
            while self.is_running:
                try:
                    if keyboard.is_pressed(hotkey):
                        # Adiciona variação aleatória nas coordenadas para evitar detecção
                        # Variação de -3 a +3 pixels em X e Y
                        offset_x = random.randint(-3, 3)
                        offset_y = random.randint(-3, 3)
                        target_x = x + offset_x
                        target_y = y + offset_y
                        
                        pyautogui.moveTo(target_x, target_y, duration=0)
                        pyautogui.click(target_x, target_y, clicks=num_clicks, button=click_type)
                        
                        # Variação aleatória no timing para evitar detecção de taxa fixa
                        # Delay base de 0.08s com variação de ±0.04s (0.04 a 0.12 segundos)
                        base_delay = 0.08
                        random_variation = random.uniform(-0.04, 0.04)
                        delay = max(0.04, base_delay + random_variation)  # Mínimo de 0.04s
                        time.sleep(delay)
                    
                    time.sleep(0.01)
                except Exception as e:
                    self.root.after(0, lambda: messagebox.showerror("Erro", f"Erro no macro: {str(e)}"))
                    break
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Erro", f"Erro ao iniciar macro: {str(e)}"))
        finally:
            if self.is_running:
                self.root.after(0, self.stop_macro)
    
    def uninstall_app(self):
        """Opção de desinstalação do aplicativo"""
        resultado = messagebox.askyesno(
            "Desinstalar Macro Clicker",
            "Deseja desinstalar o Macro Clicker?\n\n"
            "Isso irá:\n"
            "• Limpar arquivos de configuração\n"
            "• Remover atalhos (se existirem)\n\n"
            "Você precisará deletar manualmente o arquivo .exe",
            icon="warning"
        )
        
        if not resultado:
            return
        
        try:
            # Caminho do executável atual
            if getattr(sys, 'frozen', False):
                # Executável compilado
                exe_path = sys.executable
            else:
                # Script Python
                exe_path = os.path.abspath(__file__)
            
            exe_dir = os.path.dirname(exe_path)
            exe_name = os.path.basename(exe_path)
            
            # Limpar arquivos temporários/cache
            temp_files = []
            appdata_local = os.path.join(os.getenv('LOCALAPPDATA', ''), 'MacroClicker')
            
            if os.path.exists(appdata_local):
                temp_files.append(appdata_local)
            
            # Tentar remover atalho da área de trabalho
            desktop = os.path.join(os.path.expanduser('~'), 'Desktop')
            shortcut = os.path.join(desktop, 'MacroClicker.lnk')
            
            removed_items = []
            errors = []
            
            # Remover atalho se existir
            if os.path.exists(shortcut):
                try:
                    os.remove(shortcut)
                    removed_items.append("Atalho da área de trabalho")
                except Exception as e:
                    errors.append(f"Atalho: {str(e)}")
            
            # Remover pasta de dados do app se existir
            for temp_path in temp_files:
                if os.path.exists(temp_path):
                    try:
                        import shutil
                        shutil.rmtree(temp_path)
                        removed_items.append(f"Arquivos de configuração ({os.path.basename(temp_path)})")
                    except Exception as e:
                        errors.append(f"Configuração: {str(e)}")
            
            # Mensagem final
            mensagem = "Desinstalação concluída!\n\n"
            
            if removed_items:
                mensagem += "Itens removidos:\n"
                for item in removed_items:
                    mensagem += f"• {item}\n"
                mensagem += "\n"
            else:
                mensagem += "Nenhum arquivo adicional foi encontrado.\n\n"
            
            mensagem += "Para concluir a desinstalação:\n"
            mensagem += f"• Delete o arquivo: {exe_name}\n"
            mensagem += f"• Localização: {os.path.dirname(exe_path)}"
            
            if errors:
                mensagem += f"\n\nAvisos:\n"
                for error in errors:
                    mensagem += f"• {error}\n"
            
            messagebox.showinfo("Desinstalação", mensagem)
            
            # Pergunta se quer fechar o aplicativo
            fechar = messagebox.askyesno(
                "Fechar Aplicativo",
                "Deseja fechar o Macro Clicker agora?\n\n"
                "Você pode deletar o arquivo .exe após fechar."
            )
            
            if fechar:
                self.root.quit()
                self.root.destroy()
                
        except Exception as e:
            messagebox.showerror(
                "Erro na Desinstalação",
                f"Ocorreu um erro durante a desinstalação:\n\n{str(e)}\n\n"
                "Você pode deletar manualmente o arquivo .exe."
            )


def main():
    root = tk.Tk()
    app = MacroGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
