import json
import os
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import profiles as P  # noqa: E402
from settings import Settings  # noqa: E402


class StoreOperationsTest(unittest.TestCase):
    def setUp(self):
        self.store = P.ProfileStore()

    def test_starts_with_default_profile(self):
        self.assertEqual(self.store.names, [P.DEFAULT_PROFILE_NAME])
        self.assertEqual(self.store.active, P.DEFAULT_PROFILE_NAME)
        self.assertEqual(self.store.active_settings, Settings())

    def test_create_uses_defaults_and_normalizes_name(self):
        name = self.store.create("  Jogo    A  ")
        self.assertEqual(name, "Jogo A")
        self.assertEqual(self.store.get("Jogo A"), Settings())
        self.assertEqual(self.store.active, P.DEFAULT_PROFILE_NAME)  # criar não troca o ativo

    def test_create_with_settings(self):
        self.store.create("Trabalho", Settings(x=5, clicks=3))
        self.assertEqual(self.store.get("trabalho").x, 5)  # busca sem diferenciar maiúsculas

    def test_names_are_unique_case_insensitive(self):
        self.store.create("Jogo")
        for dup in ("jogo", "JOGO", " Jogo "):
            with self.assertRaises(P.ProfileError, msg=dup):
                self.store.create(dup)

    def test_invalid_names(self):
        for bad in ("", "   ", "a" * (P.MAX_NAME_LENGTH + 1), "tab\there", "nul\x00", None, 42):
            with self.assertRaises(P.ProfileError, msg=repr(bad)):
                self.store.create(bad)
        self.store.create("a" * P.MAX_NAME_LENGTH)  # exatamente no limite é válido

    def test_profile_limit(self):
        for i in range(P.MAX_PROFILES - 1):
            self.store.create(f"P{i}")
        with self.assertRaises(P.ProfileError):
            self.store.create("um a mais")
        with self.assertRaises(P.ProfileError):
            self.store.duplicate(P.DEFAULT_PROFILE_NAME)

    def test_duplicate_copies_settings_and_names_copies(self):
        self.store.create("Jogo A", Settings(x=11, hotkey="ctrl+f8", click_interval=0.5))
        first = self.store.duplicate("Jogo A")
        second = self.store.duplicate("Jogo A")
        copy_of_copy = self.store.duplicate(first)
        self.assertEqual((first, second, copy_of_copy),
                         ("Jogo A (cópia)", "Jogo A (cópia 2)", "Jogo A (cópia 3)"))
        self.assertEqual(self.store.get(first), self.store.get("Jogo A"))

    def test_duplicate_is_independent(self):
        self.store.create("Base", Settings(x=1))
        copy = self.store.duplicate("Base", "Cópia")
        self.store.update(copy, Settings(x=999))
        self.assertEqual(self.store.get("Base").x, 1)

    def test_get_returns_copies(self):
        s = self.store.get(P.DEFAULT_PROFILE_NAME)
        s.x = -1
        self.assertNotEqual(self.store.active_settings.x, -1)

    def test_rename_keeps_position_and_active(self):
        self.store.create("B")
        self.store.create("C")
        self.store.set_active("B")
        self.assertEqual(self.store.rename("b", "Bravo"), "Bravo")
        self.assertEqual(self.store.names, [P.DEFAULT_PROFILE_NAME, "Bravo", "C"])
        self.assertEqual(self.store.active, "Bravo")

    def test_rename_conflicts_and_case_only_rename(self):
        self.store.create("B")
        with self.assertRaises(P.ProfileError):
            self.store.rename("B", P.DEFAULT_PROFILE_NAME.upper())
        self.assertEqual(self.store.rename("B", "b"), "b")  # só muda maiúsculas: permitido
        self.assertEqual(self.store.check_name("B", ignore="b"), "B")

    def test_update_validates(self):
        with self.assertRaises(P.ProfileError):
            self.store.update(P.DEFAULT_PROFILE_NAME, Settings(clicks=101))
        with self.assertRaises(P.ProfileError):
            self.store.update(P.DEFAULT_PROFILE_NAME, Settings(click_interval=0.001))
        self.assertEqual(self.store.active_settings, Settings())  # nada mudou
        self.store.update(P.DEFAULT_PROFILE_NAME, Settings(clicks=100, click_interval=0.02))
        self.assertEqual(self.store.active_settings.clicks, 100)

    def test_delete_moves_active_to_neighbor(self):
        for n in ("A", "B", "C"):
            self.store.create(n)
        self.store.set_active("B")
        self.assertEqual(self.store.delete("B"), "C")
        self.store.set_active("C")
        self.assertEqual(self.store.delete("C"), "A")  # era o último da lista
        self.assertEqual(self.store.delete(P.DEFAULT_PROFILE_NAME), "A")  # não-ativo: mantém
        self.assertEqual(self.store.names, ["A"])

    def test_cannot_delete_last_profile(self):
        with self.assertRaises(P.ProfileError):
            self.store.delete(P.DEFAULT_PROFILE_NAME)

    def test_unknown_profile(self):
        for op in (lambda: self.store.set_active("x"), lambda: self.store.get("x"),
                   lambda: self.store.delete("x"), lambda: self.store.rename("x", "y")):
            with self.assertRaises(P.ProfileError):
                op()


class LockTest(unittest.TestCase):
    def setUp(self):
        self.store = P.ProfileStore()
        self.store.create("Outro")
        self.store.lock(P.DEFAULT_PROFILE_NAME)

    def test_locked_profile_cannot_be_changed(self):
        name = P.DEFAULT_PROFILE_NAME
        for op in (lambda: self.store.rename(name, "Novo"), lambda: self.store.delete(name),
                   lambda: self.store.update(name, Settings(x=1))):
            with self.assertRaises(P.ProfileLockedError):
                op()
        self.assertEqual(self.store.names, [name, "Outro"])
        self.assertEqual(self.store.get(name), Settings())

    def test_cannot_switch_while_locked(self):
        with self.assertRaises(P.ProfileLockedError):
            self.store.set_active("Outro")
        self.store.set_active(P.DEFAULT_PROFILE_NAME)  # o mesmo perfil: ok
        self.assertEqual(self.store.active, P.DEFAULT_PROFILE_NAME)

    def test_unlock_restores_operations(self):
        self.assertTrue(self.store.is_locked(P.DEFAULT_PROFILE_NAME.lower()))
        self.store.unlock_all()
        self.assertFalse(self.store.any_locked)
        self.store.update(P.DEFAULT_PROFILE_NAME, Settings(x=3))
        self.store.set_active("Outro")
        self.store.delete(P.DEFAULT_PROFILE_NAME)


class PersistenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.path = self.dir / "profiles.json"
        self.legacy = self.dir / "settings.json"

    def tearDown(self):
        self.tmp.cleanup()

    def load(self):
        return P.load(self.path, self.legacy)

    def write(self, data, path=None):
        (path or self.path).write_text(data if isinstance(data, str) else json.dumps(data),
                                       encoding="utf-8")

    def test_round_trip(self):
        store = P.ProfileStore([("Jogo Ação ✓", Settings(x=-1500, y=20, hotkey="ctrl+shift+f8",
                                                         clicks=3, button="right", click_interval=1.5,
                                                         move_interval=0.5, move_distance=500,
                                                         move_return=False)),
                                ("Trabalho", Settings())], active="Trabalho")
        self.assertTrue(P.save(store, self.path))
        result = self.load()
        self.assertEqual(result.source, "profiles")
        self.assertEqual(result.warnings, [])
        self.assertEqual(result.store.names, store.names)
        self.assertEqual(result.store.active, "Trabalho")
        self.assertEqual(result.store.get("Jogo Ação ✓"), store.get("Jogo Ação ✓"))
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["format"],
                         P.FORMAT_VERSION)

    def test_no_files_gives_default(self):
        result = self.load()
        self.assertEqual((result.source, result.store.names), ("default", [P.DEFAULT_PROFILE_NAME]))
        self.assertFalse(self.path.exists())  # carregar não cria arquivos

    def test_legacy_settings_are_migrated_and_left_untouched(self):
        legacy = {"x": -700, "y": 300, "hotkey": "ctrl+f9", "clicks": 4, "button": "middle",
                  "move_interval": 12.5, "move_distance": 40, "move_return": False}
        self.write(legacy, self.legacy)
        before = self.legacy.read_bytes()
        result = self.load()
        self.assertEqual(result.source, "legacy")
        self.assertEqual(result.store.names, [P.DEFAULT_PROFILE_NAME])
        s = result.store.active_settings
        for key, value in legacy.items():
            self.assertEqual(getattr(s, key), value, key)
        self.assertEqual(s.click_interval, 0.08)  # campo novo: padrão de antes
        self.assertEqual(self.legacy.read_bytes(), before)

    def test_broken_legacy_file_gives_defaults(self):
        self.write("{nope", self.legacy)
        result = self.load()
        self.assertEqual(result.source, "default")
        self.assertEqual(result.store.active_settings, Settings())

    def test_corrupted_file_is_moved_aside_not_overwritten(self):
        self.write('{"format": 2, "profiles": [ {"name": "A"')  # JSON truncado
        original = self.path.read_bytes()
        result = self.load()
        corrupt = [p for p in self.dir.iterdir() if p.name.startswith("profiles.corrupt-")]
        self.assertEqual(len(corrupt), 1)
        self.assertEqual(corrupt[0].read_bytes(), original)
        self.assertFalse(self.path.exists())
        self.assertEqual(result.store.names, [P.DEFAULT_PROFILE_NAME])
        self.assertTrue(any("corrompido" in w for w in result.warnings))
        self.assertEqual(result.backup_path, corrupt[0])

    def test_corrupted_file_falls_back_to_legacy(self):
        self.write("\x00\x01garbage")
        self.write({"x": 42}, self.legacy)
        result = self.load()
        self.assertEqual(result.source, "legacy")
        self.assertEqual(result.store.active_settings.x, 42)

    def test_unrecognized_structure_is_treated_as_corrupted(self):
        for data in ([1, 2, 3], {"profiles": "nope"}, {"format": 2}, "null"):
            with self.subTest(data=data):
                for p in self.dir.iterdir():
                    p.unlink()
                self.write(data)
                result = self.load()
                self.assertEqual(result.store.names, [P.DEFAULT_PROFILE_NAME])
                self.assertTrue(any(p.name.startswith("profiles.corrupt-") for p in self.dir.iterdir()))

    def test_partially_invalid_data_is_repaired_with_backup(self):
        data = {"format": 2, "active": "B", "profiles": [
            "not a profile",
            {"name": "A", "x": "abc", "clicks": 500, "click_interval": -1, "hotkey": "a, b"},
            {"name": "", "x": 5},
            {"name": "a", "x": 6},                # nome repetido (maiúsculas)
            {"name": "B", "button": "side", "move_return": "yes", "extra": 1},
        ]}
        self.write(data)
        original = self.path.read_bytes()
        result = self.load()
        store = result.store
        self.assertEqual(store.names, ["A", "Perfil 3", "a (2)", "B"])
        self.assertEqual(store.active, "B")
        a = store.get("A")
        self.assertEqual((a.x, a.clicks, a.click_interval, a.hotkey),
                         (Settings().x, Settings().clicks, Settings().click_interval, "f6"))
        self.assertEqual(store.get("Perfil 3").x, 5)
        self.assertEqual(store.get("B").button, "left")
        self.assertTrue(result.warnings)
        self.assertEqual(result.backup_path.read_bytes(), original)  # .bak antes de regravar

    def test_missing_active_selects_first(self):
        self.write({"format": 2, "active": "sumiu", "profiles": [{"name": "X"}, {"name": "Y"}]})
        result = self.load()
        self.assertEqual(result.store.active, "X")
        self.assertTrue(result.warnings)

    def test_empty_profile_list_gives_default(self):
        self.write({"format": 2, "profiles": []})
        result = self.load()
        self.assertEqual(result.store.names, [P.DEFAULT_PROFILE_NAME])

    def test_too_many_profiles_are_truncated(self):
        self.write({"format": 2, "profiles": [{"name": f"P{i}"} for i in range(P.MAX_PROFILES + 5)]})
        result = self.load()
        self.assertEqual(len(result.store), P.MAX_PROFILES)
        self.assertTrue(result.warnings)

    def test_newer_format_loads_with_warning(self):
        self.write({"format": 99, "profiles": [{"name": "Futuro", "x": 7, "new_field": True}]})
        result = self.load()
        self.assertEqual(result.store.get("Futuro").x, 7)
        self.assertTrue(any("versão mais nova" in w for w in result.warnings))

    def test_unreadable_file_is_never_overwritten(self):
        self.path.mkdir()  # ler um diretório gera OSError (sem permissão/disco)
        result = self.load()
        self.assertFalse(result.safe_to_save)
        self.assertTrue(self.path.is_dir())

    def test_save_failure_returns_false(self):
        blocker = self.dir / "file"
        blocker.write_text("x")
        self.assertFalse(P.save(P.ProfileStore(), blocker / "profiles.json"))

    def test_saved_file_has_no_leftover_temp_files(self):
        P.save(P.ProfileStore(), self.path)
        P.save(P.ProfileStore(), self.path)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["profiles.json"])

    def test_to_dict_contains_every_setting(self):
        entry = P.ProfileStore().to_dict()["profiles"][0]
        self.assertEqual(set(entry) - {"name"}, set(asdict(Settings())))


if __name__ == "__main__":
    unittest.main()
