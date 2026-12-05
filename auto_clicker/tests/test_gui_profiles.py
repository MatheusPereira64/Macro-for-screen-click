"""
Perfis na interface real (macro_gui.py). Pulados sem Tkinter/display.
Cada teste usa uma pasta de configurações temporária.
"""
import json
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
    import profiles as P
except Exception as exc:  # sem tkinter, sem display (pyautogui) etc.
    macro_gui = None
    SKIP_REASON = f"interface indisponível: {exc}"
else:
    SKIP_REASON = ""


@unittest.skipIf(macro_gui is None, SKIP_REASON)
class GuiProfilesTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        env = {"XDG_CONFIG_HOME": self.tmp.name, "LOCALAPPDATA": self.tmp.name}
        self.env = mock.patch.dict(os.environ, env)
        self.env.start()
        self.config_dir = P.profiles_path().parent
        self.root = self.app = None

    def tearDown(self):
        self.close()
        self.env.stop()
        self.tmp.cleanup()

    def open(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"sem display: {exc}")
        with mock.patch.object(macro_gui.MacroGUI, "check_for_updates"):
            self.app = macro_gui.MacroGUI(self.root)
        self.pump()
        return self.app

    def close(self):
        if self.app is not None:
            self.app.click_macro.stop(timeout=1)
            self.app.mouse_mover.stop(timeout=1)
            self.app.on_close()
            self.app = self.root = None

    def pump(self, seconds=0.05):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.005)

    def saved(self):
        return json.loads(P.profiles_path().read_text(encoding="utf-8"))

    def fields(self):
        a = self.app
        return (a.x_var.get(), a.y_var.get(), a.hotkey_field.hotkey, a.num_clicks_var.get(),
                a.click_interval_var.get(), a.button_var.get(), a.move_interval_var.get(),
                a.move_distance_var.get(), bool(a.move_return_var.get()))


class SwitchingTest(GuiProfilesTestBase):
    def test_switch_loads_fields_and_keeps_edits_of_previous_profile(self):
        app = self.open()
        app.new_profile("Jogo")                      # ativo: Jogo (valores padrão)
        app.x_var.set("111")
        app.click_interval_var.set("0,5")
        app.button_var.set("Direito")
        self.assertTrue(app.switch_profile(P.DEFAULT_PROFILE_NAME))
        self.assertEqual(app.x_var.get(), "960")
        self.assertEqual(app.profile_var.get(), P.DEFAULT_PROFILE_NAME)
        self.assertTrue(app.switch_profile("Jogo"))
        self.assertEqual((app.x_var.get(), app.click_interval_var.get(), app.button_var.get()),
                         ("111", "0,5", "Direito"))
        saved = {p["name"]: p for p in self.saved()["profiles"]}
        self.assertEqual((saved["Jogo"]["x"], saved["Jogo"]["click_interval"]), (111, 0.5))

    def test_invalid_fields_block_switching(self):
        app = self.open()
        app.new_profile("Jogo")
        app.num_clicks_var.set("0")
        self.assertFalse(app.switch_profile(P.DEFAULT_PROFILE_NAME))
        self.assertEqual(app.store.active, "Jogo")
        self.assertEqual(app.profile_var.get(), "Jogo")
        self.assertTrue(app.clicks_spin.instate(["invalid"]))
        self.assertIn("trocar de perfil", app.notice.cget("text"))

    def test_selector_event_switches(self):
        app = self.open()
        app.new_profile("Jogo")
        app.profile_var.set(P.DEFAULT_PROFILE_NAME)
        app._on_profile_selected()
        self.assertEqual(app.store.active, P.DEFAULT_PROFILE_NAME)
        self.assertIn(P.DEFAULT_PROFILE_NAME, self.root.title())


class ManagementTest(GuiProfilesTestBase):
    def test_new_profile_uses_defaults_and_becomes_active(self):
        app = self.open()
        app.x_var.set("5")
        self.assertEqual(app.new_profile("Novo"), "Novo")
        self.assertEqual(app.store.active, "Novo")
        self.assertEqual(app.x_var.get(), "960")
        self.assertEqual(list(app.profile_combo.cget("values")), [P.DEFAULT_PROFILE_NAME, "Novo"])
        self.assertEqual(app.store.get(P.DEFAULT_PROFILE_NAME).x, 5)  # edição anterior guardada

    def test_duplicate_copies_current_edits(self):
        app = self.open()
        app.x_var.set("321")
        app._on_hotkey_recorded("ctrl+f8")
        # simula o usuário confirmando o nome sugerido no diálogo
        with mock.patch.object(app, "_ask_name", side_effect=lambda t, p, initial, **k: initial):
            self.assertEqual(app.duplicate_profile(), "Padrão (cópia)")
        self.assertEqual(app.store.active, "Padrão (cópia)")
        self.assertEqual((app.x_var.get(), app.hotkey_field.hotkey), ("321", "ctrl+f8"))

    def test_duplicate_name_rejected(self):
        app = self.open()
        self.assertIsNone(app.new_profile(P.DEFAULT_PROFILE_NAME.upper()))
        self.assertEqual(len(app.store), 1)
        self.assertIn("Já existe", app.notice.cget("text"))

    def test_rename_updates_selector_title_and_file(self):
        app = self.open()
        self.assertEqual(app.rename_profile("Farm"), "Farm")
        self.assertEqual(app.profile_var.get(), "Farm")
        self.assertIn("Farm", self.root.title())
        self.assertEqual(self.saved()["active"], "Farm")

    def test_delete_requires_confirmation_and_keeps_one_profile(self):
        app = self.open()
        self.assertFalse(app.delete_profile(confirm=False))      # único perfil
        app.new_profile("Descartável")
        with mock.patch.object(macro_gui.messagebox, "askyesno", return_value=False):
            self.assertFalse(app.delete_profile())                # usuário cancelou
        self.assertIn("Descartável", app.store)
        with mock.patch.object(macro_gui.messagebox, "askyesno", return_value=True):
            self.assertTrue(app.delete_profile())
        self.assertEqual(app.store.names, [P.DEFAULT_PROFILE_NAME])
        self.assertEqual(app.profile_var.get(), P.DEFAULT_PROFILE_NAME)
        self.assertEqual([p["name"] for p in self.saved()["profiles"]], [P.DEFAULT_PROFILE_NAME])

    def test_dirty_state_save_and_discard(self):
        app = self.open()
        self.pump()
        self.assertIn("Salvo", app.profile_pill.cget("text"))
        app.y_var.set("77")
        self.pump()
        self.assertIn("Não salvo", app.profile_pill.cget("text"))
        app.discard_profile_changes()
        self.assertEqual(app.y_var.get(), "540")
        self.assertIn("Salvo", app.profile_pill.cget("text"))
        app.y_var.set("78")
        self.assertTrue(app.save_profile())
        self.assertEqual(self.saved()["profiles"][0]["y"], 78)
        self.assertNotIn("Não", app.profile_pill.cget("text"))


class NameDialogTest(GuiProfilesTestBase):
    def test_cancelled_dialog_creates_nothing(self):
        app = self.open()
        with mock.patch.object(macro_gui.NameDialog, "ask", return_value=None):
            self.assertIsNone(app.new_profile())
            self.assertIsNone(app.rename_profile())
        self.assertEqual(app.store.names, [P.DEFAULT_PROFILE_NAME])

    def test_dialog_validates_inline_and_returns_clean_name(self):
        self.open()
        validate = lambda text: None if text.strip() != "x" else "nome proibido"  # noqa: E731
        dialog = macro_gui.NameDialog(self.root, "T", "Nome", "x", validate)
        dialog._ok()                                   # inválido: fica aberto com erro
        self.assertTrue(dialog.winfo_exists())
        self.assertEqual(dialog._error.cget("text"), "nome proibido")
        self.assertTrue(dialog._entry.instate(["invalid"]))
        dialog._var.set("  Meu   perfil ")
        self.assertEqual(dialog._error.cget("text"), "")  # editar limpa o erro
        dialog._ok()
        self.assertEqual(dialog.result, "Meu perfil")


class LockingTest(GuiProfilesTestBase):
    def assert_locked(self, app):
        names_before, active_before = app.store.names, app.store.active
        self.assertIn("Em uso", app.profile_pill.cget("text"))
        for widget in (app.profile_combo, app.x_entry, app.click_interval_entry,
                       app.move_interval_entry):
            self.assertTrue(widget.instate(["disabled"]), widget)
        self.assertFalse(app.profile_new_btn.enabled)
        self.assertFalse(app.profile_menu_btn.enabled)
        with mock.patch.object(macro_gui.messagebox, "askyesno", return_value=True):
            self.assertFalse(app.switch_profile("Outro"))
            self.assertIsNone(app.rename_profile("Renomeado"))
            self.assertFalse(app.delete_profile())
            self.assertIsNone(app.new_profile("Mais um"))
            self.assertIsNone(app.duplicate_profile("Cópia"))
            self.assertFalse(app.save_profile())
        self.assertEqual((app.store.names, app.store.active), (names_before, active_before))
        self.assertIn("em uso", app.notice.cget("text").lower())

    def test_profile_is_locked_while_macro_runs(self):
        app = self.open()
        app.new_profile("Outro")
        app.switch_profile(P.DEFAULT_PROFILE_NAME)
        with mock.patch.object(macro_gui.keyboard, "is_pressed", return_value=False), \
                mock.patch.object(macro_gui, "hotkey_supported", return_value=True):
            app.start_macro()
            self.assertTrue(app.click_macro.is_running)
            self.assert_locked(app)
            app.stop_macro()
        self.assertFalse(app.store.any_locked)
        self.assertTrue(app.profile_new_btn.enabled)
        self.assertTrue(app.switch_profile("Outro"))

    def test_profile_is_locked_while_auto_move_runs(self):
        app = self.open()
        app.new_profile("Outro")
        app.switch_profile(P.DEFAULT_PROFILE_NAME)
        app.move_interval_var.set("3600")
        app.start_auto_move()
        self.assertTrue(app.mouse_mover.is_running)
        self.assert_locked(app)
        app.stop_auto_move()
        self.assertFalse(app.store.any_locked)
        self.assertFalse(app.x_entry.instate(["disabled"]))

    def _start_capture_and_move_mouse(self, pos):
        """Perfil salvo em (960, 540); captura ativa acompanhando o mouse até (777, 888)."""
        app = self.open()
        app.x_var.set("960")
        app.y_var.set("540")
        app.save_profile()
        self.root.focus_force()
        app.start_position_capture()
        self.pump(0.1)
        pos[:] = [777, 888]
        self.pump(0.1)
        self.assertEqual((app.x_var.get(), app.y_var.get()), ("777", "888"))  # captura ao vivo
        return app

    def _assert_capture_never_applied(self, app, pos, notice):
        self.assertIsNone(app._capture)              # captura encerrada antes de travar
        self.assertTrue(app.store.any_locked)
        self.assertIn(notice, app.notice.cget("text"))
        pos[:] = [333, 444]
        self.pump(0.1)
        self.root.event_generate("<KeyPress-space>", keysym="space", when="now")
        self.pump(0.1)
        self.assertEqual((app.x_var.get(), app.y_var.get()), ("960", "540"))
        saved = self.saved()["profiles"][0]
        self.assertEqual((saved["x"], saved["y"]), (960, 540))

    def test_starting_movement_during_capture_never_saves_or_applies_it(self):
        # Regressão: a posição "ao vivo" era gravada ao iniciar o movimento e a captura
        # continuava depois do perfil travar (ESPAÇO aplicava a posição no perfil travado)
        pos = [100, 200]
        with mock.patch.object(macro_gui.mouse_backend, "get_position",
                               side_effect=lambda: tuple(pos)):
            app = self._start_capture_and_move_mouse(pos)
            app.move_interval_var.set("3600")
            app.start_auto_move()
            self.assertTrue(app.mouse_mover.is_running)
            self._assert_capture_never_applied(app, pos, "Captura cancelada")
            app.stop_auto_move()
            self.close()                                  # fechar grava os campos: continuam os confirmados
            saved = json.loads(P.profiles_path().read_text(encoding="utf-8"))["profiles"][0]
            self.assertEqual((saved["x"], saved["y"]), (960, 540))

            # Rede de segurança: mesmo que algum caminho trave o perfil com uma captura
            # ativa, ESPAÇO nunca aplica a posição no perfil travado
            app = self.open()
            self.root.focus_force()
            app.start_position_capture()
            self.pump(0.1)
            app.store.lock(app.store.active)
            pos[:] = [555, 666]
            self.pump(0.1)
            app._finish_capture(cancelled=False)
            self.assertEqual((app.x_var.get(), app.y_var.get()), ("960", "540"))
            app.store.unlock_all()

    def test_starting_macro_during_capture_never_saves_or_applies_it(self):
        # A posição ao vivo é onde o usuário clicou "Iniciar macro", não um alvo confirmado
        pos = [100, 200]
        with mock.patch.object(macro_gui.mouse_backend, "get_position",
                               side_effect=lambda: tuple(pos)), \
                mock.patch.object(macro_gui.keyboard, "is_pressed", return_value=False), \
                mock.patch.object(macro_gui, "hotkey_supported", return_value=True), \
                mock.patch.object(macro_gui.mouse_backend, "screen_bounds",
                                  return_value=(0, 0, 1920, 1080)):
            app = self._start_capture_and_move_mouse(pos)
            app.start_macro()
            self.assertTrue(app.click_macro.is_running)
            # o aviso do macro mostra o alvo confirmado, não a posição ao vivo
            self._assert_capture_never_applied(app, pos, "clicar em (960, 540)")
            app.stop_macro()

    def test_macro_error_unlocks_profile(self):
        app = self.open()
        with mock.patch.object(macro_gui.keyboard, "is_pressed", return_value=False), \
                mock.patch.object(macro_gui, "hotkey_supported", return_value=True):
            app.start_macro()
            app.click_macro.stop(timeout=1)
            app._on_macro_error(RuntimeError("falhou"))
        self.assertFalse(app.store.any_locked)
        self.assertTrue(app.profile_menu_btn.enabled)


class PersistenceAndCompatibilityTest(GuiProfilesTestBase):
    def test_profiles_survive_restart(self):
        app = self.open()
        app.x_var.set("10")
        app.new_profile("Trabalho")
        app.x_var.set("20")
        app.click_interval_var.set("2")
        app.move_return_var.set(False)
        self.close()                                  # fecha com edição não salva: é gravada
        app = self.open()
        self.assertEqual(app.store.names, [P.DEFAULT_PROFILE_NAME, "Trabalho"])
        self.assertEqual(app.store.active, "Trabalho")
        self.assertEqual((app.x_var.get(), app.click_interval_var.get(),
                          bool(app.move_return_var.get())), ("20", "2", False))
        self.assertEqual(app.store.get(P.DEFAULT_PROFILE_NAME).x, 10)

    def test_legacy_settings_json_is_imported(self):
        self.config_dir.mkdir(parents=True)
        legacy = self.config_dir / "settings.json"
        legacy.write_text(json.dumps({"x": 1234, "y": 56, "hotkey": "ctrl+f9", "clicks": 7,
                                      "button": "middle", "move_interval": 45.0,
                                      "move_distance": 25, "move_return": False}),
                          encoding="utf-8")
        before = legacy.read_bytes()
        app = self.open()
        self.assertEqual(self.fields(), ("1234", "56", "ctrl+f9", "7", "0,08", "Meio", "45",
                                         "25", False))
        self.assertEqual(app.store.names, [P.DEFAULT_PROFILE_NAME])
        self.assertTrue(P.profiles_path().exists())   # migração gravada no formato novo
        self.assertEqual(legacy.read_bytes(), before)  # arquivo antigo intocado
        self.pump(1.1)
        self.assertIn("importadas", app.notice.cget("text"))

    def test_corrupted_profiles_file_is_preserved_and_reported(self):
        self.config_dir.mkdir(parents=True)
        P.profiles_path().write_text("{corrompido", encoding="utf-8")
        app = self.open()
        self.assertEqual(app.store.names, [P.DEFAULT_PROFILE_NAME])
        corrupt = list(self.config_dir.glob("profiles.corrupt-*.json"))
        self.assertEqual(len(corrupt), 1)
        self.assertEqual(corrupt[0].read_text(encoding="utf-8"), "{corrompido")
        self.pump(1.1)
        self.assertIn("corrompido", app.notice.cget("text"))

    def test_click_interval_reaches_the_macro(self):
        app = self.open()
        app.click_interval_var.set("0,25")
        with mock.patch.object(app.click_macro, "start") as start, \
                mock.patch.object(macro_gui, "hotkey_supported", return_value=True):
            app.start_macro()
        self.assertEqual(start.call_args[0][0].interval, 0.25)

    def test_invalid_click_interval_blocks_start(self):
        app = self.open()
        app.click_interval_var.set("0")
        with mock.patch.object(app.click_macro, "start") as start, \
                mock.patch.object(macro_gui, "hotkey_supported", return_value=True):
            app.start_macro()
        start.assert_not_called()
        self.assertTrue(app.click_interval_entry.instate(["invalid"]))


if __name__ == "__main__":
    unittest.main()
