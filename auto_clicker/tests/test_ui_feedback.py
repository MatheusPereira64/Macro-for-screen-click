"""
Acabamento da interface: avisos de iniciar/parar, dicas (tooltips) em todos os
controles interativos e legibilidade. Pulados sem Tkinter/display.
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import tkinter as tk
    from tkinter import ttk
    import macro_gui
    import ui_theme as theme
except Exception as exc:  # sem tkinter, sem display (pyautogui) etc.
    macro_gui = None
    SKIP_REASON = f"interface indisponível: {exc}"
else:
    SKIP_REASON = ""


@unittest.skipIf(macro_gui is None, SKIP_REASON)
class UiFeedbackTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": self.tmp.name,
                                           "LOCALAPPDATA": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"sem display: {exc}")
        with mock.patch.object(macro_gui.MacroGUI, "check_for_updates"):
            self.app = macro_gui.MacroGUI(self.root)
        self.root.update()
        for p in (mock.patch.object(macro_gui.keyboard, "is_pressed", return_value=False),
                  mock.patch.object(macro_gui, "hotkey_supported", return_value=True),
                  mock.patch.object(macro_gui.mouse_backend, "screen_bounds",
                                    return_value=(0, 0, 1920, 1080))):
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self.app.click_macro.stop(timeout=1)
        self.app.mouse_mover.stop(timeout=1)
        self.app.on_close()

    def notice(self):
        return self.app.notice.cget("text")

    def test_stopping_the_macro_replaces_the_active_message(self):
        app = self.app
        app.start_macro()
        self.assertIn("Macro ativo", self.notice())
        app.click_macro.click_count = 12
        app.stop_macro()
        self.assertIn("Macro parado (12 cliques).", self.notice())
        self.assertNotIn("ativo", self.notice())
        app.start_macro()
        app.click_macro.click_count = 1
        app.stop_macro()
        self.assertIn("(1 clique)", self.notice())              # singular

    def test_stopping_movement_replaces_the_active_message(self):
        app = self.app
        app.move_interval_var.set("3600")
        app.start_auto_move()
        self.assertIn("Movimento ativo: 10 px a cada 3600 s.", self.notice())
        app.mouse_mover.move_count = 3
        app.stop_auto_move()
        self.assertIn("Movimento desativado (3 movimentos).", self.notice())

    def test_no_stop_message_when_nothing_was_running(self):
        app = self.app
        app.notice.show("mensagem anterior", "info")
        app.stop_macro()
        app.stop_auto_move()
        self.assertIn("mensagem anterior", self.notice())

    def test_movement_message_fits_on_one_line_in_the_worst_case(self):
        app = self.app
        height = self.root.winfo_height()
        app.move_interval_var.set("86400")
        app.move_distance_var.set("500")
        app.start_auto_move()
        self.root.update()
        available = app.notice.winfo_width() - theme.px(4)
        self.assertLessEqual(theme.font("body").measure(self.notice()), available)
        self.assertEqual(self.root.winfo_height(), height)      # a janela não "pula"

    def test_every_interactive_control_has_a_tooltip(self):
        app = self.app
        controls = {
            "perfil": app.profile_combo, "+ Novo": app.profile_new_btn,
            "Gerenciar": app.profile_menu_btn, "etiqueta do perfil": app.profile_pill,
            "Posição X": app.x_entry, "Posição Y": app.y_entry, "Capturar": app.capture_btn,
            "Tecla": app.hotkey_field, "Cliques": app.clicks_spin,
            "Intervalo (clique)": app.click_interval_entry, "Botão": app.button_combo,
            "Testar clique": app.test_btn, "Iniciar macro": app.macro_btn,
            "Intervalo (movimento)": app.move_interval_entry,
            "Distância": app.move_distance_entry, "Voltar à posição": app.move_return_check,
            "Ativar movimento": app.auto_move_btn,
        }
        missing = [name for name, widget in controls.items()
                   if "_schedule" not in (widget.bind("<Enter>") or "")]
        self.assertEqual(missing, [])

    def test_readability_notice_font_and_neutral_checkbox_mark(self):
        self.assertEqual(str(self.app.notice.cget("font")), str(theme.font("body")))
        self.assertEqual(ttk.Style(self.root).lookup("TCheckbutton", "indicatorforeground"),
                         theme.TEXT)


if __name__ == "__main__":
    unittest.main()
