"""
Regressões da rodada de confiabilidade:
  1. profiles.json corrompido que não pode ser movido para a cópia de recuperação
     -> o original é preservado e a sessão não salva perfis;
  2. "continuar aberto" após falha ao salvar no fechamento -> interface volta ao
     estado parado (as threads já foram paradas);
  3. desinstalação remove o atalho da Área de Trabalho do OneDrive e o antigo;
  4. profiles.json parcialmente inválido sem cópia .bak -> original preservado,
     sessão sem salvar;
  5. gravação desativada fica visível o tempo todo (etiqueta, título, dica, menu).
Os testes de interface são pulados sem Tkinter/display.
"""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import profiles as P  # noqa: E402

CORRUPTED = '{"format": 2, "profiles": [{"name": "Meu jogo", "x": 1'   # JSON truncado
# JSON válido, mas com uma entrada inválida (seria descartada) e um valor fora da faixa
PARTIAL = json.dumps({"format": 2, "active": "Jogo", "profiles": [
    {"name": "Jogo", "x": 10}, "entrada quebrada", {"name": "Trabalho", "clicks": 999}]})


class CorruptedFileCannotBeMovedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.path = self.dir / "profiles.json"
        self.legacy = self.dir / "settings.json"
        self.path.write_text(CORRUPTED, encoding="utf-8")
        self.original = self.path.read_bytes()

    def load_with_rename_blocked(self):
        # Ex.: arquivo aberto por outro programa no Windows -> rename falha
        with mock.patch.object(Path, "replace", side_effect=PermissionError(13, "em uso")):
            return P.load(self.path, self.legacy)

    def test_saving_is_disabled_and_original_kept(self):
        result = self.load_with_rename_blocked()
        self.assertFalse(result.safe_to_save)
        self.assertIsNone(result.backup_path)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["profiles.json"])
        self.assertTrue(any("não serão salvos" in w for w in result.warnings))
        self.assertEqual(result.store.names, [P.DEFAULT_PROFILE_NAME])

    def test_legacy_settings_still_shown_but_not_saved(self):
        self.legacy.write_text(json.dumps({"x": 77}), encoding="utf-8")
        result = self.load_with_rename_blocked()
        self.assertEqual((result.source, result.store.active_settings.x), ("legacy", 77))
        self.assertFalse(result.safe_to_save)

    def test_successful_move_keeps_saving_enabled(self):
        result = P.load(self.path, self.legacy)       # comportamento anterior preservado
        self.assertTrue(result.safe_to_save)
        self.assertIsNotNone(result.backup_path)
        self.assertEqual(result.backup_path.read_bytes(), self.original)


class PartiallyInvalidFileWithoutBackupTest(unittest.TestCase):
    def test_backup_failure_disables_saving_and_keeps_original(self):
        import shutil
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "profiles.json"
        path.write_text(PARTIAL, encoding="utf-8")
        with mock.patch.object(shutil, "copy2", side_effect=PermissionError(13, "em uso")):
            result = P.load(path, Path(tmp.name) / "settings.json")
        self.assertFalse(result.safe_to_save)
        self.assertIsNone(result.backup_path)
        self.assertEqual(result.source, "profiles")
        self.assertEqual(result.store.names, ["Jogo", "Trabalho"])   # dados corrigidos na tela
        self.assertTrue(any("profiles.json.bak" in w for w in result.warnings))
        self.assertEqual(path.read_text(encoding="utf-8"), PARTIAL)
        self.assertEqual([p.name for p in Path(tmp.name).iterdir()], ["profiles.json"])

    def test_successful_backup_keeps_saving_enabled(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "profiles.json"
        path.write_text(PARTIAL, encoding="utf-8")
        result = P.load(path, Path(tmp.name) / "settings.json")      # comportamento anterior
        self.assertTrue(result.safe_to_save)
        self.assertEqual(result.backup_path.read_text(encoding="utf-8"), PARTIAL)


class AppModulesCompileTest(unittest.TestCase):
    """Os testes de interface são PULADOS quando macro_gui não pode ser importado
    (sem display/Tkinter). Sem esta verificação, um erro de sintaxe no app também
    viraria "pulado" e a suíte terminaria OK. Roda em qualquer máquina."""

    def test_every_app_module_compiles(self):
        folder = Path(__file__).resolve().parent.parent
        modules = sorted(folder.glob("*.py"))
        self.assertIn("macro_gui.py", [m.name for m in modules])
        for module in modules:
            with self.subTest(module=module.name):
                compile(module.read_text(encoding="utf-8"), str(module), "exec")


try:
    import tkinter as tk
    import macro_gui
except Exception as exc:  # sem tkinter, sem display (pyautogui) etc.
    macro_gui = None
    GUI_SKIP = f"interface indisponível: {exc}"
else:
    GUI_SKIP = ""


@unittest.skipIf(macro_gui is None, GUI_SKIP)
class GuiReliabilityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()
        env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": self.tmp.name,
                                           "LOCALAPPDATA": self.tmp.name, "HOME": str(self.home),
                                           # no Windows, Path.home() usa USERPROFILE (não HOME):
                                           # sem isto o teste de desinstalar mexeria na
                                           # Área de Trabalho real do usuário
                                           "USERPROFILE": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        self.app = None

    def open(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"sem display: {exc}")
        with mock.patch.object(macro_gui.MacroGUI, "check_for_updates"):
            self.app = macro_gui.MacroGUI(self.root)
        self.root.update()
        return self.app

    def tearDown(self):
        if self.app is None:
            return
        try:
            alive = self.root.winfo_exists()
        except tk.TclError:  # o próprio teste já fechou a janela
            alive = False
        if alive:
            self.app.click_macro.stop(timeout=1)
            self.app.mouse_mover.stop(timeout=1)
            with mock.patch.object(macro_gui.messagebox, "askyesno", return_value=True):
                self.app.on_close()

    def open_profile_menu(self, app):
        """Monta o menu de perfil sem exibi-lo: no Windows, tk_popup é modal e
        esperaria um clique para sempre."""
        with mock.patch.object(app.profile_menu, "tk_popup"):
            app._open_profile_menu()

    def pump(self, seconds=0.1):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.005)

    def start_both(self, app):
        app.start_macro()
        app.move_interval_var.set("3600")
        app.start_auto_move()
        self.assertTrue(app.click_macro.is_running and app.mouse_mover.is_running)
        self.assertTrue(app.x_entry.instate(["disabled"]))

    def test_keeping_app_open_after_failed_save_resets_stopped_ui(self):
        app = self.open()
        with mock.patch.object(macro_gui.keyboard, "is_pressed", return_value=False), \
                mock.patch.object(macro_gui, "hotkey_supported", return_value=True), \
                mock.patch.object(macro_gui.mouse_backend, "screen_bounds",
                                  return_value=(0, 0, 1920, 1080)):
            self.start_both(app)
            with mock.patch.object(macro_gui.profiles, "save", return_value=False), \
                    mock.patch.object(macro_gui.messagebox, "askyesno", return_value=False):
                app.on_close()                            # "não fechar"
            self.pump()
            self.assertTrue(self.root.winfo_exists())
            # as threads foram paradas: a interface precisa dizer isso
            self.assertFalse(app.click_macro.is_running or app.mouse_mover.is_running)
            self.assertIn("Iniciar macro", app.macro_btn.cget("text"))
            self.assertIn("Ativar movimento", app.auto_move_btn.cget("text"))
            self.assertIn("Parado", app.status_label.cget("text"))
            self.assertIn("Desativado", app.move_status_label.cget("text"))
            self.assertFalse(app.store.any_locked)
            for widget in (app.x_entry, app.y_entry, app.clicks_spin, app.click_interval_entry,
                           app.button_combo, app.hotkey_field, app.move_interval_entry,
                           app.move_distance_entry, app.move_return_check, app.profile_combo):
                self.assertFalse(widget.instate(["disabled"]), widget)
            self.assertTrue(app.capture_btn.enabled and app.profile_new_btn.enabled
                            and app.profile_menu_btn.enabled)
            self.assertFalse(app.mascot.working)
            self.open_profile_menu(app)
            self.assertEqual(app.profile_menu.entrycget(0, "label"), "Salvar alterações")
            self.assertEqual(app.profile_menu.entrycget(0, "state"), "normal")
            self.assertNotIn("ativo", self.root.title())
            self.assertIn("Não salvo", app.profile_pill.cget("text"))   # não mostra "Salvo"
            self.assertIn("foram parados", app.notice.cget("text"))
            # dá para tentar salvar de novo e voltar a usar normalmente
            self.assertTrue(app.save_profile())
            self.assertIn("Salvo", app.profile_pill.cget("text"))
            self.assertNotIn("Não", app.profile_pill.cget("text"))
            app.start_macro()
            self.assertTrue(app.click_macro.is_running)
            app.stop_macro()

    def test_session_without_saving_never_overwrites_corrupted_file(self):
        path = P.profiles_path()
        path.parent.mkdir(parents=True)
        path.write_text(CORRUPTED, encoding="utf-8")
        original = path.read_bytes()
        with mock.patch.object(Path, "replace", side_effect=PermissionError(13, "em uso")):
            app = self.open()
        self.assertIn("Sem salvar", app.profile_pill.cget("text"))
        app.x_var.set("42")
        app.new_profile("Novo")
        self.assertFalse(app.save_profile())
        self.assertIn("não estão sendo salvos", app.notice.cget("text"))
        with mock.patch.object(macro_gui.messagebox, "askyesno") as ask:
            app.on_close()
        ask.assert_not_called()
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual([p.name for p in path.parent.iterdir()], ["profiles.json"])

    def test_partially_invalid_file_without_backup_is_preserved_by_the_app(self):
        import shutil
        path = P.profiles_path()
        path.parent.mkdir(parents=True)
        path.write_text(PARTIAL, encoding="utf-8")
        with mock.patch.object(shutil, "copy2", side_effect=PermissionError(13, "em uso")):
            app = self.open()
        self.assertEqual(path.read_text(encoding="utf-8"), PARTIAL)   # nada gravado ao abrir
        self.assertIn("Sem salvar", app.profile_pill.cget("text"))
        app.x_var.set("5")
        app.on_close()
        self.assertEqual(path.read_text(encoding="utf-8"), PARTIAL)   # nem ao fechar
        self.assertEqual([p.name for p in path.parent.iterdir()], ["profiles.json"])

    def test_disabled_saving_is_indicated_continuously(self):
        path = P.profiles_path()
        path.parent.mkdir(parents=True)
        path.write_text(CORRUPTED, encoding="utf-8")
        with mock.patch.object(Path, "replace", side_effect=PermissionError(13, "em uso")):
            app = self.open()
        app.notice.reset()                                 # o aviso temporário já sumiu
        self.assertIn("Sem salvar", app.profile_pill.cget("text"))
        self.assertIn("perfis não são salvos", self.root.title())
        self.assertIn("NÃO estão sendo salvos", app.profile_pill_tip.text)
        self.assertIn("preservado", app.profile_pill_tip.text)
        self.open_profile_menu(app)
        self.assertIn("desativado nesta sessão", app.profile_menu.entrycget(0, "label"))
        self.assertEqual(app.profile_menu.entrycget(0, "state"), "disabled")
        with mock.patch.object(macro_gui.keyboard, "is_pressed", return_value=False), \
                mock.patch.object(macro_gui, "hotkey_supported", return_value=True), \
                mock.patch.object(macro_gui.mouse_backend, "screen_bounds",
                                  return_value=(0, 0, 1920, 1080)):
            app.start_macro()                              # com o macro rodando continua visível
            self.assertIn("Sem salvar", app.profile_pill.cget("text"))
            self.assertIn("macro ativo", self.root.title())
            self.assertIn("perfis não são salvos", self.root.title())
            app.stop_macro()

    def test_uninstall_keeps_no_save_state_visible(self):
        app = self.open()
        self.assertNotIn("não são salvos", self.root.title())
        with mock.patch.object(macro_gui.messagebox, "askyesno", side_effect=[True, False]), \
                mock.patch.object(macro_gui.messagebox, "showinfo"):
            app.uninstall_app()                            # continua aberto depois
        self.assertIn("Sem salvar", app.profile_pill.cget("text"))
        self.assertIn("perfis não são salvos", self.root.title())
        self.assertIn("desinstalado", app.profile_pill_tip.text)

    def test_uninstall_removes_onedrive_and_legacy_desktop_shortcuts(self):
        onedrive = Path(self.tmp.name) / "Users" / "Ana" / "OneDrive" / "Desktop"
        onedrive.mkdir(parents=True)
        legacy = self.home / "Desktop"
        legacy.mkdir()
        shortcuts = [onedrive / "MacroClicker.lnk", legacy / "MacroClicker.lnk"]
        for s in shortcuts:
            s.write_bytes(b"lnk")
        unrelated = onedrive / "Outro.lnk"
        unrelated.write_bytes(b"lnk")
        app = self.open()
        with mock.patch.object(macro_gui.desktop_folder, "desktop_dir", return_value=onedrive), \
                mock.patch.object(macro_gui.messagebox, "askyesno", side_effect=[True, False]), \
                mock.patch.object(macro_gui.messagebox, "showinfo") as info:
            app.uninstall_app()
        self.assertFalse(any(s.exists() for s in shortcuts))
        self.assertTrue(unrelated.exists())
        summary = info.call_args[0][1]
        self.assertIn(str(onedrive), summary)
        self.assertIn(str(legacy), summary)


if __name__ == "__main__":
    unittest.main()
