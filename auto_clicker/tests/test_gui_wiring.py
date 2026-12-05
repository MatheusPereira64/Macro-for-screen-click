"""
Regressões da ligação entre threads e interface (macro_gui.py).
Pulados automaticamente se não houver Tkinter/display (ex.: CI sem tela).
"""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import tkinter as tk
    import macro_gui
except Exception as exc:  # sem tkinter, sem display (pyautogui) etc.
    macro_gui = None
    SKIP_REASON = f"interface indisponível: {exc}"
else:
    SKIP_REASON = ""


class FakeRoot:
    def __init__(self):
        self.scheduled = []
        self.reported = []

    def after(self, _ms, fn):
        self.scheduled.append(fn)
        return len(self.scheduled)

    def after_cancel(self, _id):
        pass

    def report_callback_exception(self, *exc_info):
        self.reported.append(exc_info[1])


@unittest.skipIf(macro_gui is None, SKIP_REASON)
class DispatcherTest(unittest.TestCase):
    def test_failing_callback_does_not_stop_the_queue(self):
        root = FakeRoot()
        ui = macro_gui.UiDispatcher(root)
        ran = []
        ui(lambda: 1 / 0)
        ui(ran.append, "second")
        root.scheduled.pop(0)()          # executa um ciclo de _poll
        self.assertEqual(ran, ["second"])
        self.assertIsInstance(root.reported[0], ZeroDivisionError)
        self.assertEqual(len(root.scheduled), 1)  # continua agendado


@unittest.skipIf(macro_gui is None, SKIP_REASON)
class MacroKeyboardFailureTest(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"sem display: {exc}")
        self.tmp = tempfile.TemporaryDirectory()
        env = {"XDG_CONFIG_HOME": self.tmp.name, "LOCALAPPDATA": self.tmp.name}
        self.env = mock.patch.dict(os.environ, env)
        self.env.start()
        with mock.patch.object(macro_gui.MacroGUI, "check_for_updates"):
            self.app = macro_gui.MacroGUI(self.root)

    def tearDown(self):
        self.app.on_close()
        self.env.stop()
        self.tmp.cleanup()

    def test_macro_stops_and_reports_when_keyboard_cannot_be_read(self):
        # Regressão: o erro era engolido e o macro ficava "Ativo" sem nunca clicar
        with mock.patch.object(macro_gui.keyboard, "is_pressed",
                               side_effect=ImportError("sem permissão")), \
                mock.patch.object(macro_gui, "hotkey_supported", return_value=True):
            self.app.start_macro()
            deadline = time.monotonic() + 3
            while self.app.click_macro.is_running and time.monotonic() < deadline:
                self.root.update()
                time.sleep(0.02)
            for _ in range(10):  # entrega o callback de erro pela fila
                self.root.update()
                time.sleep(0.05)
        self.assertFalse(self.app.click_macro.is_running)
        self.assertIn("sem permissão", self.app.notice.cget("text"))
        self.assertIn("Iniciar macro", self.app.macro_btn.cget("text"))

    def test_unsupported_hotkey_is_rejected_before_starting(self):
        with mock.patch.object(macro_gui, "hotkey_supported", return_value=False):
            self.app.start_macro()
        self.assertFalse(self.app.click_macro.is_running)
        self.assertTrue(self.app.hotkey_field.instate(["invalid"]))


if __name__ == "__main__":
    unittest.main()
