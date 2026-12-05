"""
Detecção da Área de Trabalho (desktop_folder.py) — Windows SIMULADO.

A API do Shell (SHGetKnownFolderPath) e o registro (winreg) são falsos, e as
pastas "C:\\Users\\...\\OneDrive\\Desktop" são pastas temporárias. Verifica a
lógica de escolha; não substitui o teste manual num Windows com OneDrive.
"""
import ctypes
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import desktop_folder  # noqa: E402

REG_SZ, REG_EXPAND_SZ = 1, 2


class FakeShell32:
    def __init__(self, path=None, hresult=0):
        self.path, self.hresult, self.guids = path, hresult, []

    def SHGetKnownFolderPath(self, guid_ref, flags, token, out_ref):
        g = guid_ref._obj
        self.guids.append((g.Data1, g.Data2, g.Data3, bytes(g.Data4)))
        if self.hresult == 0:
            out_ref._obj.value = self.path
        return self.hresult


def fake_winreg(value=None, kind=REG_EXPAND_SZ, expand=None, fail=False):
    mod = types.ModuleType("winreg")
    mod.HKEY_CURRENT_USER, mod.REG_SZ, mod.REG_EXPAND_SZ = object(), REG_SZ, REG_EXPAND_SZ
    mod.opened = []

    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def open_key(root, sub):
        if fail:
            raise FileNotFoundError(2, "chave não encontrada")
        mod.opened.append(sub)
        return Key()
    mod.OpenKey = open_key
    mod.QueryValueEx = lambda key, name: (value, kind)
    mod.ExpandEnvironmentStrings = expand or (lambda s: s)
    return mod


class DesktopFolderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.profile = root / "Users" / "Ana"                  # %USERPROFILE%
        self.onedrive_desktop = self.profile / "OneDrive" / "Desktop"
        self.onedrive_desktop.mkdir(parents=True)
        self.home = root / "home"
        self.home.mkdir()
        for p in (mock.patch.object(sys, "platform", "win32"),
                  mock.patch.object(Path, "home", return_value=self.home),
                  mock.patch.dict(os.environ, {"USERPROFILE": str(self.profile),
                                               "OneDrive": str(self.profile / "OneDrive")})):
            p.start()
            self.addCleanup(p.stop)

    def windows(self, shell32=None, winreg=None):
        """Instala shell32/ole32 e winreg simulados."""
        self.ole32 = mock.Mock()
        windll = mock.Mock(shell32=shell32 or FakeShell32(hresult=-1), ole32=self.ole32)
        patches = [mock.patch.object(ctypes, "windll", windll, create=True),
                   mock.patch.dict(sys.modules, {"winreg": winreg or fake_winreg(fail=True)})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_known_folder_api_finds_onedrive_desktop(self):
        shell32 = FakeShell32(path=str(self.onedrive_desktop))
        self.windows(shell32=shell32)
        self.assertEqual(desktop_folder.desktop_dir(), self.onedrive_desktop)
        self.assertEqual(shell32.guids[0][:3], (0xB4BFCC3A, 0xDB2C, 0x424C))
        self.assertEqual(shell32.guids[0][3], bytes.fromhex("B0297FE99A87C641"))
        self.ole32.CoTaskMemFree.assert_called_once()           # memória liberada

    def test_memory_is_freed_even_when_api_fails(self):
        self.windows(shell32=FakeShell32(hresult=-2147024894))  # E_FILENOTFOUND
        desktop_folder.desktop_dir()
        self.ole32.CoTaskMemFree.assert_called_once()

    def test_registry_value_is_expanded_when_api_fails(self):
        expanded = []
        reg = fake_winreg(value=r"%USERPROFILE%\OneDrive\Desktop",
                          expand=lambda s: expanded.append(s) or str(self.onedrive_desktop))
        self.windows(winreg=reg)
        # sem %OneDrive%: só o valor do registro (expandido) pode levar até a pasta
        with mock.patch.dict(os.environ, {"USERPROFILE": str(self.profile)}, clear=True):
            self.assertEqual(desktop_folder.desktop_dir(), self.onedrive_desktop)
        self.assertEqual(expanded, [r"%USERPROFILE%\OneDrive\Desktop"])
        self.assertEqual(reg.opened, [desktop_folder.SHELL_FOLDERS_KEY])

    def test_registry_plain_string_is_used_as_is(self):
        self.windows(winreg=fake_winreg(value=str(self.onedrive_desktop), kind=REG_SZ,
                                        expand=lambda s: "NÃO DEVIA EXPANDIR"))
        self.assertEqual(desktop_folder.desktop_dir(), self.onedrive_desktop)

    def test_missing_folder_from_api_is_skipped(self):
        ghost = self.profile / "sumiu" / "Desktop"
        self.windows(shell32=FakeShell32(path=str(ghost)),
                     winreg=fake_winreg(value=str(self.onedrive_desktop), kind=REG_SZ))
        self.assertEqual(desktop_folder.desktop_dir(), self.onedrive_desktop)

    def test_api_unavailable_and_registry_missing_use_environment(self):
        self.windows()
        del ctypes.windll.shell32            # ex.: API indisponível
        local = self.profile / "Desktop"
        local.mkdir()
        self.assertEqual(desktop_folder.desktop_dir(), local)
        local.rmdir()                        # sem Desktop local: usa o do OneDrive
        self.assertEqual(desktop_folder.desktop_dir(), self.onedrive_desktop)

    def test_everything_fails_falls_back_to_home_desktop(self):
        self.windows()
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(desktop_folder.desktop_dir(), self.home / "Desktop")

    def test_non_windows_uses_home_desktop_without_windows_apis(self):
        with mock.patch.object(sys, "platform", "linux"):
            self.assertEqual(desktop_folder.desktop_dir(), self.home / "Desktop")

    def test_shortcut_locations_cover_onedrive_and_legacy_desktop(self):
        self.windows(shell32=FakeShell32(path=str(self.onedrive_desktop)))
        self.assertEqual(desktop_folder.shortcut_locations(),
                         [self.onedrive_desktop / "MacroClicker.lnk",
                          self.home / "Desktop" / "MacroClicker.lnk"])
        with mock.patch.object(desktop_folder, "desktop_dir", return_value=self.home / "Desktop"):
            self.assertEqual(desktop_folder.shortcut_locations(),
                             [self.home / "Desktop" / "MacroClicker.lnk"])  # sem repetir

    def test_shortcut_script_targets_detected_desktop(self):
        import criar_atalho_desktop as script
        # pasta do script simulada com um .exe falso: o teste não depende do repositório
        fake_dir = Path(self.tmp.name) / "auto_clicker"
        (fake_dir / "dist").mkdir(parents=True)
        (fake_dir / "dist" / "MacroClicker.exe").write_bytes(b"MZ")
        with mock.patch.object(script, "__file__", str(fake_dir / "criar_atalho_desktop.py")), \
                mock.patch.object(script, "desktop_dir", return_value=self.onedrive_desktop), \
                mock.patch.object(script, "HAS_WIN32COM", False), \
                mock.patch("subprocess.run", return_value=mock.Mock(returncode=0, stderr="")) as run, \
                mock.patch("builtins.print"):
            self.assertTrue(script.criar_atalho_desktop())
        powershell = run.call_args[0][0][-1]
        self.assertIn(str(self.onedrive_desktop / "MacroClicker.lnk"), powershell)
        self.assertIn(str(fake_dir / "dist" / "MacroClicker.exe"), powershell)


if __name__ == "__main__":
    unittest.main()
