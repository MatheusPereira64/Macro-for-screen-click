"""
Compatibilidade com Windows — testes por SIMULAÇÃO.

Estes testes rodam em qualquer sistema: o ramo Windows de mouse_backend.py é
carregado com um user32 falso, e a semântica de arquivos do Windows (arquivo
em uso, acesso negado) é simulada com exceções. Eles verificam a lógica do
app, mas NÃO substituem os testes manuais em um Windows real (veja o README).
"""
import ctypes
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import settings as app_settings  # noqa: E402
import updater  # noqa: E402

try:
    from ctypes import wintypes  # disponível também fora do Windows
    HAVE_WINTYPES = hasattr(wintypes, "POINT")
except ImportError:  # pragma: no cover
    HAVE_WINTYPES = False

SM = {"x": 76, "y": 77, "cx": 78, "cy": 79}
ABSOLUTE_FLAGS = 0x0001 | 0x8000 | 0x4000  # MOVE | ABSOLUTE | VIRTUALDESK


class FakeUser32:
    """user32 simulado. `mapping` converte a coordenada normalizada (0..65535) de
    volta em pixel, como o Windows faria (o arredondamento real não é documentado)."""

    def __init__(self, bounds=(-1920, 0, 3840, 1080), cursor=(100, 200), mapping="floor"):
        self.left, self.top, self.width, self.height = bounds
        self.cursor = cursor
        self.cursor_ok = True
        self.send_result = 1
        self.mapping = mapping
        self.inputs, self.set_cursor_calls = [], []

    def GetSystemMetrics(self, index):
        return {SM["x"]: self.left, SM["y"]: self.top,
                SM["cx"]: self.width, SM["cy"]: self.height}[index]

    def GetCursorPos(self, ref):
        if not self.cursor_ok:
            return 0
        ref._obj.x, ref._obj.y = self.cursor
        return 1

    def _to_pixel(self, n, size, origin):
        if self.mapping == "floor":
            return origin + (n * size) // 65536
        return origin + int(n * size / 65536 + 0.5)

    def SendInput(self, count, ref, size):
        mi = ref._obj.u.mi
        self.inputs.append((mi.dx, mi.dy, mi.dwFlags))
        if self.send_result == 1:
            self.cursor = (self._to_pixel(mi.dx, self.width, self.left),
                           self._to_pixel(mi.dy, self.height, self.top))
        return self.send_result

    def SetCursorPos(self, x, y):
        self.set_cursor_calls.append((x, y))
        self.cursor = (x, y)
        return 1


class WinError(OSError):
    def __init__(self, code=None):
        super().__init__(13, "Acesso negado")
        self.winerror = code


@unittest.skipUnless(HAVE_WINTYPES, "ctypes.wintypes indisponível")
class WindowsMouseBackendTest(unittest.TestCase):
    """Ramo `sys.platform == "win32"` de mouse_backend.py com user32 simulado."""

    def setUp(self):
        self.user32 = FakeUser32()
        patches = [
            mock.patch.object(sys, "platform", "win32"),
            mock.patch.object(ctypes, "WinDLL", create=True, return_value=self.user32),
            mock.patch.object(ctypes, "WinError", create=True, side_effect=WinError),
            mock.patch.object(ctypes, "get_last_error", create=True, return_value=5),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        spec = importlib.util.spec_from_file_location(
            "mouse_backend_win_sim", os.path.join(HERE, "mouse_backend.py"))
        self.backend = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.backend)

    def test_screen_bounds_is_the_virtual_desktop(self):
        self.assertEqual(self.backend.screen_bounds(), (-1920, 0, 3840, 1080))

    def test_get_position(self):
        self.user32.cursor = (-1500, 300)
        self.assertEqual(self.backend.get_position(), (-1500, 300))

    def test_get_position_failure_raises_instead_of_returning_corner(self):
        # Regressão: com a tela bloqueada/UAC o erro era ignorado e voltava (0, 0)
        self.user32.cursor_ok = False
        with self.assertRaises(OSError):
            self.backend.get_position()

    def test_move_to_uses_absolute_virtual_desktop_coordinates(self):
        for x, y in [(-1920, 0), (1919, 1079), (-1, 540), (0, 0)]:
            self.backend.move_to(x, y)
            dx, dy, flags = self.user32.inputs[-1]
            self.assertEqual(flags, ABSOLUTE_FLAGS)
            self.assertTrue(0 <= dx <= 65535 and 0 <= dy <= 65535, (x, y, dx, dy))
        self.assertEqual(self.user32.inputs[0][:2], (0, 0))          # canto sup. esq. do desktop
        self.assertEqual(self.user32.inputs[1][:2], (65535, 65535))  # canto inf. dir.

    def test_move_to_lands_on_exact_pixel(self):
        self.backend.move_to(-1234, 567)
        self.assertEqual(self.user32.set_cursor_calls[-1], (-1234, 567))
        self.assertEqual(self.user32.cursor, (-1234, 567))

    def test_send_input_failure_raises(self):
        self.user32.send_result = 0
        with self.assertRaises(OSError):
            self.backend.move_to(10, 10)
        self.assertEqual(self.user32.set_cursor_calls, [])

    def test_auto_move_never_drifts_under_off_by_one_rounding(self):
        # Simula o Windows arredondando a coordenada normalizada para baixo
        # (modelo em que a conversão antiga errava 1 px em alguns pixels)
        from mouse_mover import MouseMover, MouseMoverConfig
        for mapping in ("floor", "round"):
            self.user32.mapping = mapping
            mover = MouseMover(move_to=self.backend.move_to, get_position=self.backend.get_position,
                               get_screen_bounds=self.backend.screen_bounds, sleep=lambda s: None)
            for start in [(-1919, 1), (-7, 333), (955, 540), (1918, 1078)]:
                self.user32.cursor = start
                for _ in range(25):
                    mover.move_once(MouseMoverConfig(distance_px=37, return_to_origin=True))
                self.assertEqual(self.user32.cursor, start, (mapping, start))

    def test_is_elevated(self):
        shell32 = mock.Mock()
        with mock.patch.object(ctypes, "windll", create=True, new=mock.Mock(shell32=shell32)):
            shell32.IsUserAnAdmin.return_value = 1
            self.assertTrue(self.backend.is_elevated())
            shell32.IsUserAnAdmin.return_value = 0
            self.assertFalse(self.backend.is_elevated())
            shell32.IsUserAnAdmin.side_effect = OSError("sem shell32")
            self.assertIsNone(self.backend.is_elevated())

    def test_is_elevated_is_none_outside_windows(self):
        with mock.patch.object(sys, "platform", "linux"):
            self.assertIsNone(self.backend.is_elevated())


class WindowsFileSemanticsTest(unittest.TestCase):
    """os.replace/os.remove se comportando como no Windows (arquivo em uso)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        sleep = mock.patch.object(app_settings.time, "sleep")
        self.sleeps = sleep.start()
        self.addCleanup(sleep.stop)

    def _flaky_replace(self, failures, exc=None):
        real = os.replace
        state = {"left": failures, "calls": 0}

        def replace(src, dst):
            state["calls"] += 1
            if state["left"]:
                state["left"] -= 1
                raise exc or PermissionError(13, "O arquivo está sendo usado por outro processo")
            return real(src, dst)
        return replace, state

    def test_save_retries_while_file_is_briefly_in_use(self):
        path = self.dir / "profiles.json"
        replace, state = self._flaky_replace(failures=2)
        with mock.patch.object(app_settings.os, "replace", side_effect=replace):
            self.assertTrue(app_settings.write_json_atomic(path, {"ok": 1}))
        self.assertEqual(state["calls"], 3)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"ok": 1})
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["profiles.json"])

    def test_save_gives_up_without_damaging_the_file(self):
        path = self.dir / "profiles.json"
        path.write_text('{"old": true}', encoding="utf-8")
        replace, state = self._flaky_replace(failures=99)
        with mock.patch.object(app_settings.os, "replace", side_effect=replace):
            self.assertFalse(app_settings.write_json_atomic(path, {"new": 1}))
        self.assertEqual(state["calls"], app_settings.REPLACE_ATTEMPTS)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"old": True})
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["profiles.json"])
        self.assertLess(sum(c.args[0] for c in self.sleeps.call_args_list), 1.0)  # espera curta

    def test_other_errors_are_not_retried(self):
        replace, state = self._flaky_replace(failures=99, exc=FileNotFoundError(2, "sumiu"))
        with mock.patch.object(app_settings.os, "replace", side_effect=replace):
            self.assertFalse(app_settings.write_json_atomic(self.dir / "p.json", {}))
        self.assertEqual(state["calls"], 1)

    def test_update_never_deletes_or_overwrites_the_running_exe_in_place(self):
        # No Windows um .exe em execução não pode ser apagado nem sobrescrito,
        # mas pode ser renomeado: a instalação precisa usar só renomeações
        current = self.dir / "MacroClicker.exe"
        current.write_bytes(b"OLD")
        new = self.dir / "download.tmp"
        new.write_bytes(b"NEW")
        real_remove = os.remove

        def remove(p):
            if Path(p) == current:
                raise PermissionError(13, "Acesso negado: o programa está em execução")
            return real_remove(p)
        with mock.patch.object(updater.os, "remove", side_effect=remove):
            backup = updater.install_update(str(new), str(current), "MacroClicker_backup_1.1.5.exe")
        self.assertEqual(current.read_bytes(), b"NEW")
        self.assertEqual(Path(backup).read_bytes(), b"OLD")

    def test_update_in_protected_folder_fails_cleanly(self):
        # Ex.: C:\\Program Files sem privilégio de administrador
        current = self.dir / "MacroClicker.exe"
        current.write_bytes(b"OLD")
        new = self.dir / "download.tmp"
        new.write_bytes(b"NEW")
        with mock.patch.object(updater.os, "replace", side_effect=PermissionError(13, "Acesso negado")):
            with self.assertRaises(PermissionError):
                updater.install_update(str(new), str(current), "MacroClicker_backup_1.1.5.exe")
        self.assertEqual(current.read_bytes(), b"OLD")


try:
    import tkinter as tk
    import macro_gui
    import profiles as P
except Exception as exc:  # sem tkinter, sem display (pyautogui) etc.
    macro_gui = None
    GUI_SKIP = f"interface indisponível: {exc}"
else:
    GUI_SKIP = ""


@unittest.skipIf(macro_gui is None, GUI_SKIP)
class WindowsErrorFeedbackTest(unittest.TestCase):
    """Mensagens e registro de erro para falhas típicas do Windows (interface real)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": self.tmp.name,
                                           "LOCALAPPDATA": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self.tmp.cleanup)
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"sem display: {exc}")
        with mock.patch.object(macro_gui.MacroGUI, "check_for_updates"):
            self.app = macro_gui.MacroGUI(self.root)
        self.closed = False

    def tearDown(self):
        if not self.closed:
            self.app.click_macro.stop(timeout=1)
            self.app.mouse_mover.stop(timeout=1)
            self.app.on_close()

    def pump(self, seconds=0.1):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.005)

    def error_log(self):
        path = app_settings.settings_dir() / macro_gui.ERROR_LOG_FILE
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def test_describe_os_error(self):
        in_use = PermissionError(13, "x")
        in_use.winerror = 32
        self.assertIn("em uso", macro_gui.describe_os_error(in_use))
        self.assertIn("acesso negado", macro_gui.describe_os_error(PermissionError(13, "x")))
        denied = OSError(13, "x")
        denied.winerror = 5
        self.assertIn("acesso negado", macro_gui.describe_os_error(denied))
        self.assertEqual(macro_gui.describe_os_error(OSError(2, "Não encontrado")), "Não encontrado")

    def test_capture_survives_unreadable_cursor_and_never_applies_it(self):
        # Ex.: aviso do UAC na tela: GetCursorPos falha durante a captura
        app = self.app
        app.x_var.set("960")
        app.y_var.set("540")
        app.save_profile()
        self.root.focus_force()
        with mock.patch.object(macro_gui.mouse_backend, "get_position",
                               side_effect=OSError(5, "Acesso negado")):
            app.start_position_capture()
            self.pump(0.15)
            self.assertIsNotNone(app._capture)                       # continua capturando
            self.assertIn("Não foi possível ler a posição", app.notice.cget("text"))
            self.root.event_generate("<KeyPress-space>", keysym="space", when="now")
            self.pump(0.05)
        self.assertIsNone(app._capture)
        self.assertEqual((app.x_var.get(), app.y_var.get()), ("960", "540"))
        self.assertIn("Captura cancelada", app.notice.cget("text"))

    def test_blocked_mouse_stops_movement_with_clear_message_and_log(self):
        app = self.app
        app.move_interval_var.set("0,5")
        failing = mock.patch.object(app.mouse_mover, "_move_to",
                                    side_effect=OSError(5, "Acesso negado"))
        failing.start()
        self.addCleanup(failing.stop)
        app.start_auto_move()
        deadline = time.monotonic() + 5
        while app.mouse_mover.is_running and time.monotonic() < deadline:
            self.pump(0.05)
        self.pump(0.2)
        self.assertFalse(app.mouse_mover.is_running)
        self.assertIn("bloqueou o controle do mouse", app.notice.cget("text"))
        self.assertFalse(app.store.any_locked)
        self.assertIn("Movimento parado por erro do sistema", self.error_log())

    def test_unexpected_error_is_logged_and_shown(self):
        import io
        with mock.patch("sys.stderr", new=io.StringIO()):  # o traceback também vai ao console
            self.app.ui(lambda: 1 / 0)
            self.pump(0.2)
        log = self.error_log()
        self.assertIn("ZeroDivisionError", log)
        self.assertIn("Traceback", log)
        self.assertIn("Erro inesperado", self.app.notice.cget("text"))
        self.assertIn(macro_gui.ERROR_LOG_FILE, self.app.notice.cget("text"))

    def test_admin_hint_only_when_not_elevated_and_only_once(self):
        app = self.app
        with mock.patch.object(macro_gui.keyboard, "is_pressed", return_value=False), \
                mock.patch.object(macro_gui, "hotkey_supported", return_value=True), \
                mock.patch.object(macro_gui.mouse_backend, "screen_bounds",
                                  return_value=(0, 0, 1920, 1080)):
            for elevated, expect_hint in ((None, False), (True, False), (False, True), (False, False)):
                with mock.patch.object(macro_gui.mouse_backend, "is_elevated", return_value=elevated):
                    app.start_macro()
                    shown = "administrador" in app.notice.cget("text")
                    app.stop_macro()
                self.assertEqual(shown, expect_hint, elevated)

    def test_close_asks_before_losing_edits_when_save_fails(self):
        app = self.app
        app.x_var.set("123")
        with mock.patch.object(macro_gui.profiles, "save", return_value=False), \
                mock.patch.object(macro_gui.messagebox, "askyesno", return_value=False) as ask:
            app.on_close()
        ask.assert_called_once()
        self.assertTrue(self.root.winfo_exists())          # continua aberto
        self.assertEqual(app.x_var.get(), "123")           # edição preservada
        with mock.patch.object(macro_gui.messagebox, "askyesno") as ask:
            app.on_close()                                 # agora grava normalmente
        ask.assert_not_called()
        self.closed = True
        self.assertEqual(P.load().store.active_settings.x, 123)

    def test_failed_update_dialog_shows_actionable_message_and_logs(self):
        dialog = mock.Mock()
        error = PermissionError(13, "Acesso negado")
        with mock.patch.object(macro_gui.messagebox, "showerror") as showerror:
            self.app._on_update_finished(dialog, "9.9.9", error)
        dialog.destroy.assert_called_once()
        message = showerror.call_args[0][1]
        self.assertIn("Arquivos de Programas", message)
        self.assertIn(updater.REPO_URL, message)
        self.assertIn("Falha na atualização", self.error_log())

    def test_update_errors_are_actionable(self):
        describe = macro_gui.MacroGUI._describe_update_error
        in_use = PermissionError(13, "x")
        in_use.winerror = 32
        self.assertIn("em uso", describe(in_use))
        self.assertIn("Arquivos de Programas", describe(PermissionError(13, "Acesso negado")))
        self.assertIn("antivírus", describe(ValueError("O arquivo baixado não é um executável válido.")))


if __name__ == "__main__":
    unittest.main()
