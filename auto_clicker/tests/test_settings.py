import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import settings as s  # noqa: E402


class PersistenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "sub" / "settings.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_returns_defaults(self):
        self.assertEqual(s.load(self.path), s.Settings())

    def test_round_trip(self):
        original = s.Settings(x=-1200, y=300, hotkey="ctrl+f8", clicks=3, button="right",
                              move_interval=0.5, move_distance=250, move_return=False)
        self.assertTrue(s.save(original, self.path))
        self.assertEqual(s.load(self.path), original)
        # nenhum arquivo temporário sobra na pasta
        self.assertEqual(os.listdir(self.path.parent), ["settings.json"])

    def test_corrupted_file_returns_defaults(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{ not json", encoding="utf-8")
        self.assertEqual(s.load(self.path), s.Settings())

    def test_invalid_values_fall_back_individually(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({
            "x": "12", "y": "abc", "hotkey": "a, b", "clicks": 0, "button": "side",
            "move_interval": 0.01, "move_distance": 9999, "move_return": "yes",
        }), encoding="utf-8")
        loaded = s.load(self.path)
        d = s.Settings()
        self.assertEqual(loaded.x, 12)
        self.assertEqual(loaded.y, d.y)
        self.assertEqual(loaded.hotkey, d.hotkey)
        self.assertEqual(loaded.clicks, d.clicks)
        self.assertEqual(loaded.button, d.button)
        self.assertEqual(loaded.move_interval, d.move_interval)
        self.assertEqual(loaded.move_distance, d.move_distance)
        self.assertEqual(loaded.move_return, d.move_return)

    def test_click_limit_applies_to_saved_file(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"clicks": 100}), encoding="utf-8")
        self.assertEqual(s.load(self.path).clicks, 100)
        self.path.write_text(json.dumps({"clicks": 101}), encoding="utf-8")
        self.assertEqual(s.load(self.path).clicks, s.Settings().clicks)

    def test_hotkey_is_normalized_on_load(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"hotkey": "Shift + Ctrl + F6"}), encoding="utf-8")
        self.assertEqual(s.load(self.path).hotkey, "ctrl+shift+f6")

    def test_old_file_without_click_interval_uses_previous_timing(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"x": 1}), encoding="utf-8")
        self.assertEqual(s.load(self.path).click_interval, 0.08)

    def test_from_dict_reports_each_repaired_field(self):
        problems = []
        loaded = s.from_dict({"x": True, "y": 2.5, "clicks": "3", "click_interval": float("nan"),
                              "move_distance": 1e309, "unknown": 1}, problems)
        self.assertEqual(sorted(problems), ["click_interval", "move_distance", "x", "y"])
        self.assertEqual(loaded.clicks, 3)  # texto numérico continua aceito
        problems = []
        s.from_dict(["not", "a", "dict"], problems)
        self.assertEqual(problems, ["*"])

    def test_write_json_atomic(self):
        target = Path(self.tmp.name) / "a" / "b.json"
        self.assertTrue(s.write_json_atomic(target, {"k": "ção"}))
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"k": "ção"})

    def test_save_failure_returns_false(self):
        blocker = Path(self.tmp.name) / "file"
        blocker.write_text("x")
        self.assertFalse(s.save(s.Settings(), blocker / "settings.json"))


class ParsingTest(unittest.TestCase):
    def test_parse_int(self):
        self.assertEqual(s.parse_int(" 42 "), 42)
        self.assertEqual(s.parse_int("-7"), -7)
        for bad in ("", "4.5", "1e3", "abc", "--1"):
            with self.assertRaises(ValueError, msg=bad):
                s.parse_int(bad)

    def test_parse_float_accepts_comma(self):
        self.assertEqual(s.parse_float("0,5"), 0.5)
        self.assertEqual(s.parse_float("30"), 30.0)
        for bad in ("nan", "inf", "", "x"):
            with self.assertRaises(ValueError, msg=bad):
                s.parse_float(bad)

    def test_format_number(self):
        self.assertEqual(s.format_number(30.0), "30")
        self.assertEqual(s.format_number(0.5), "0,5")


class ValidationTest(unittest.TestCase):
    BOUNDS = (-1920, 0, 3840, 1080)  # monitor extra à esquerda do principal

    def test_valid_click(self):
        values, errors = s.validate_click("960", "540", "2", "f6", self.BOUNDS)
        self.assertEqual(errors, {})
        self.assertEqual(values, {"x": 960, "y": 540, "clicks": 2})

    def test_negative_coordinates_on_secondary_monitor_are_accepted(self):
        values, errors = s.validate_click("-1500", "200", "1", "f6", self.BOUNDS)
        self.assertEqual(errors, {})
        self.assertEqual(values["x"], -1500)

    def test_out_of_screen_is_rejected(self):
        _, errors = s.validate_click("5000", "200", "1", "f6", self.BOUNDS)
        self.assertIn("x", errors)
        self.assertIn("fora da tela", errors["x"])

    def test_reports_every_invalid_field(self):
        _, errors = s.validate_click("abc", "", "0", "", self.BOUNDS)
        self.assertEqual(set(errors), {"x", "y", "clicks", "hotkey"})

    def test_click_limit_is_1_to_100(self):
        self.assertEqual((s.MIN_CLICKS, s.MAX_CLICKS), (1, 100))
        for ok in ("1", "100"):
            values, errors = s.validate_click("1", "1", ok, "f6")
            self.assertNotIn("clicks", errors, ok)
            self.assertEqual(values["clicks"], int(ok))
        for bad in ("0", "101", "-1"):
            _, errors = s.validate_click("1", "1", bad, "f6")
            self.assertIn("clicks", errors, bad)
            self.assertIn("1 a 100", errors["clicks"])

    def test_click_interval_is_validated_when_given(self):
        for ok in ("0,02", "0.08", "60"):
            values, errors = s.validate_click("1", "1", "1", "f6", interval_text=ok)
            self.assertNotIn("click_interval", errors, ok)
            self.assertEqual(values["click_interval"], s.parse_float(ok))
        for bad in ("0,01", "61", "abc", "", "nan"):
            _, errors = s.validate_click("1", "1", "1", "f6", interval_text=bad)
            self.assertIn("click_interval", errors, bad)

    def test_click_interval_optional_for_old_callers(self):
        values, errors = s.validate_click("1", "1", "1", "f6")
        self.assertEqual(errors, {})
        self.assertNotIn("click_interval", values)

    def test_validate_move(self):
        self.assertEqual(s.validate_move("0,5", "1"), ({"interval": 0.5, "distance": 1}, {}))
        _, errors = s.validate_move("0.1", "501")
        self.assertEqual(set(errors), {"interval", "distance"})
        _, errors = s.validate_move("abc", "1.5")
        self.assertEqual(set(errors), {"interval", "distance"})


if __name__ == "__main__":
    unittest.main()
