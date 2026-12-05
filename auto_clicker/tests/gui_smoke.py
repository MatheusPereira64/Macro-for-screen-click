"""
Teste de fumaça da interface real (mouse, janela e fluxos completos).

NÃO faz parte de `unittest discover` (o nome não começa com test_): ele move
o mouse de verdade e clica na tela. Rode numa sessão em que isso seja seguro:

    python tests/gui_smoke.py

Usa uma pasta de configurações temporária, um servidor HTTP local (com um .exe
falso) no lugar do GitHub, e responde "Sim" automaticamente aos diálogos.
Sai com código 0 se tudo passar.
"""

import http.server
import os
import sys
import tempfile
import threading
import time
from functools import partial

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

TMP = tempfile.mkdtemp(prefix="macroclicker-smoke-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "config")
os.environ["LOCALAPPDATA"] = os.path.join(TMP, "config")

import tkinter as tk  # noqa: E402
from tkinter import messagebox  # noqa: E402
from unittest import mock  # noqa: E402

import pyautogui  # noqa: E402

import macro_gui  # noqa: E402
import mouse_backend  # noqa: E402
import settings as app_settings  # noqa: E402
import updater  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""), flush=True)


def pump(root, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(0.01)


def wait_until(root, predicate, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        root.update()
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def start_update_server():
    folder = os.path.join(TMP, "server")
    os.makedirs(folder)
    with open(os.path.join(folder, "VERSION.txt"), "w") as f:
        f.write("99.0.0\n")
    with open(os.path.join(folder, "MacroClicker.exe"), "wb") as f:
        f.write(b"MZ" + b"\0" * (updater.MIN_EXE_BYTES + 1024))
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = partial(QuietHandler, directory=folder)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    updater.VERSION_URL, updater.DOWNLOAD_URL = base + "VERSION.txt", base + "MacroClicker.exe"
    return server


def new_app():
    root = tk.Tk()
    with mock.patch.object(macro_gui.MacroGUI, "check_for_updates"):
        app = macro_gui.MacroGUI(root)
    pump(root, 0.3)
    return root, app


def main():
    server = start_update_server()
    dialogs = []
    messagebox.askyesno = lambda title, msg, **k: (dialogs.append(title),
                                                   title != "Atualização concluída")[1]
    messagebox.showinfo = lambda title, msg, **k: dialogs.append(title)
    messagebox.showerror = lambda title, msg, **k: dialogs.append("ERRO: " + msg)

    root, app = new_app()
    check("janela abre com a versão do VERSION.txt", macro_gui.read_version() in
          str(app.header_canvas.itemcget(2, "text")), macro_gui.read_version())
    check("ícone da janela carregado", hasattr(app, "_icon"))

    # --- limite de cliques (1 a 100) -----------------------------------------
    for text, accepted in (("0", False), ("1", True), ("100", True), ("101", False)):
        _, errors = app_settings.validate_click("10", "10", text, "f6")
        app.num_clicks_var.set(text)
        app._read_click_config()
        check(f"cliques = {text} {'aceito' if accepted else 'rejeitado'}",
              ("clicks" not in errors) == accepted
              and app.clicks_spin.instate(["invalid"]) == (not accepted))
    app.num_clicks_var.set("1")

    # --- validação inline ------------------------------------------------------
    app.x_var.set("abc")
    app._read_click_config()
    invalid = app.x_entry.instate(["invalid"])
    app.x_var.set("100")
    check("campo inválido fica vermelho e limpa ao editar",
          invalid and not app.x_entry.instate(["invalid"]))

    # --- clique de teste acerta um botão real ---------------------------------
    target = tk.Toplevel(root)
    target.geometry("160x80+900+300")
    hits = []
    tk.Button(target, text="ALVO", command=lambda: hits.append(1)).pack(fill="both", expand=True)
    pump(root, 0.4)
    app.x_var.set(str(target.winfo_rootx() + 80))
    app.y_var.set(str(target.winfo_rooty() + 40))
    app.test_click()
    check("Testar clique clica de verdade no alvo", wait_until(root, lambda: hits, 3))
    target.destroy()

    # --- captura de posição -----------------------------------------------------
    pyautogui.moveTo(640, 420)
    app.x_var.set("1")
    app.y_var.set("2")
    # Sem gerenciador de janelas (ex.: Xvfb) a janela não recebe foco sozinha;
    # as teclas simuladas abaixo exigem foco, como no uso real com a janela ativa
    root.focus_force()
    app.start_position_capture()
    pump(root, 0.2)
    root.event_generate("<KeyPress-space>", keysym="space", when="now")
    check("captura (ESPAÇO) grava a posição do mouse e encerra o modo captura",
          app._capture is None and (app.x_var.get(), app.y_var.get()) == ("640", "420"))
    app.start_position_capture()
    pyautogui.moveTo(300, 200)
    pump(root, 0.3)
    live = (app.x_var.get(), app.y_var.get()) == ("300", "200")
    root.event_generate("<Escape>", when="now")
    check("captura acompanha o mouse ao vivo e ESC restaura a posição anterior",
          live and app._capture is None and (app.x_var.get(), app.y_var.get()) == ("640", "420"))

    # --- gravação da tecla de ativação ----------------------------------------
    app.hotkey_field.focus_force()
    pump(root, 0.2)
    app.hotkey_field.event_generate("<KeyPress>", keysym="F8", state=0x4, when="now")
    pump(root, 0.1)
    check("tecla gravada: Ctrl + F8", app.hotkey_field.hotkey == "ctrl+f8",
          app.hotkey_field.hotkey)

    # --- macro ativo / parado (teclado simulado: nunca pressionado) ------------
    with mock.patch.object(macro_gui.keyboard, "is_pressed", return_value=False), \
            mock.patch.object(macro_gui, "hotkey_supported", return_value=True):
        app.start_macro()
        pump(root, 0.3)
        running_ok = (app.click_macro.is_running and app.x_entry.instate(["disabled"])
                      and "macro" in root.title())
        app.stop_macro()
        pump(root, 0.2)
        check("macro inicia (campos bloqueados, título) e para",
              running_ok and not app.click_macro.is_running
              and not app.x_entry.instate(["disabled"])
              and root.title() == f"{macro_gui.APP_NAME} — {app.store.active}")
        app.start_macro()
        app._on_macro_error(pyautogui.FailSafeException())
        check("FAILSAFE restaura a interface", "Iniciar macro" in app.macro_btn.cget("text")
              and "FAILSAFE" in app.notice.cget("text"))
        app.click_macro.stop(timeout=1)

    # --- movimento automático ---------------------------------------------------
    pyautogui.moveTo(700, 500)
    origin = mouse_backend.get_position()
    app.move_interval_var.set("0,5")
    app.move_distance_var.set("40")
    app.start_auto_move()
    moved = wait_until(root, lambda: app.mouse_mover.move_count >= 1, 3)
    app.mouse_mover.stop(timeout=2)  # espera o deslizamento terminar
    app.stop_auto_move()
    check("movimento automático move e volta à origem",
          moved and mouse_backend.get_position() == origin, str(mouse_backend.get_position()))

    # --- perfis: cada perfil guarda a sua posição (captura real) ---------------------
    first = app.store.active
    app.new_profile("Fumaça B")
    root.focus_force()
    pyautogui.moveTo(222, 333)
    app.start_position_capture()
    pump(root, 0.2)
    root.event_generate("<KeyPress-space>", keysym="space", when="now")
    b_pos = (app.x_var.get(), app.y_var.get())
    app.switch_profile(first)
    a_pos = (app.x_var.get(), app.y_var.get())
    app.switch_profile("Fumaça B")
    check("perfis guardam posições independentes (captura + troca de perfil)",
          b_pos == ("222", "333") and a_pos == ("640", "420")
          and (app.x_var.get(), app.y_var.get()) == ("222", "333"), f"A={a_pos} B={b_pos}")
    with mock.patch.object(macro_gui.keyboard, "is_pressed", return_value=False), \
            mock.patch.object(macro_gui, "hotkey_supported", return_value=True):
        app.start_macro()
        pump(root, 0.2)
        blocked = (not app.switch_profile(first) and app.store.active == "Fumaça B"
                   and app.profile_combo.instate(["disabled"]) and "Em uso" in app.profile_pill.cget("text"))
        app.stop_macro()
    check("perfil em uso fica travado enquanto o macro roda", blocked)
    app.switch_profile(first)

    # --- persistência -------------------------------------------------------------
    app.num_clicks_var.set("100")
    app.button_var.set("Direito")
    app.on_close()
    root, app = new_app()
    check("configurações restauradas ao reabrir",
          (app.num_clicks_var.get(), app.button_var.get(), app.hotkey_field.hotkey)
          == ("100", "Direito", "ctrl+f8"))
    check("perfis restaurados ao reabrir",
          app.store.names == [first, "Fumaça B"] and app.store.get("Fumaça B").x == 222,
          str(app.store.names))

    # --- atualização (simula o .exe) ------------------------------------------------
    fake_exe = os.path.join(TMP, "app", "MacroClicker.exe")
    os.makedirs(os.path.dirname(fake_exe))
    with open(fake_exe, "wb") as f:
        f.write(b"OLD")
    app.check_for_updates()
    found = wait_until(root, lambda: app._available_version == "99.0.0", 5)
    check("nova versão aparece no rodapé", found and "99.0.0" in app.update_link.cget("text"))
    with mock.patch.object(sys, "frozen", True, create=True), \
            mock.patch.object(sys, "executable", fake_exe):
        app._on_update_link()
        done = wait_until(root, lambda: "instalada" in app.notice.cget("text"), 10)
    backups = [n for n in os.listdir(os.path.dirname(fake_exe)) if "backup" in n]
    check("atualização baixa, instala e guarda backup",
          done and os.path.getsize(fake_exe) > updater.MIN_EXE_BYTES and len(backups) == 1,
          f"backups={backups}")

    # --- desinstalação --------------------------------------------------------------
    config_dir = app_settings.settings_dir()
    app.save_settings()
    existed = config_dir.exists()
    app.uninstall_app()  # responde "Sim" e fecha
    check("desinstalar apaga as configurações (e não as recria ao fechar)",
          existed and not config_dir.exists())

    server.shutdown()
    errors = [d for d in dialogs if d.startswith("ERRO")]
    check("nenhum diálogo de erro inesperado", not errors, "; ".join(errors))
    print(f"\n{sum(results)}/{len(results)} verificações passaram")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
