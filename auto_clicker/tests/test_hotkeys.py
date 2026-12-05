import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import hotkeys  # noqa: E402

SHIFT, CTRL, ALT = 0x1, 0x4, hotkeys._ALT_MASK


class KeysymTest(unittest.TestCase):
    def test_function_keys(self):
        self.assertEqual(hotkeys.keysym_to_key("F6"), "f6")
        self.assertEqual(hotkeys.keysym_to_key("F12"), "f12")

    def test_named_keys_use_keyboard_library_names(self):
        self.assertEqual(hotkeys.keysym_to_key("Prior"), "page up")
        self.assertEqual(hotkeys.keysym_to_key("Next"), "page down")
        self.assertEqual(hotkeys.keysym_to_key("Return"), "enter")
        self.assertEqual(hotkeys.keysym_to_key("space", " "), "space")

    def test_letters_digits_and_keypad(self):
        self.assertEqual(hotkeys.keysym_to_key("A", "A"), "a")
        self.assertEqual(hotkeys.keysym_to_key("7", "7"), "7")
        self.assertEqual(hotkeys.keysym_to_key("KP_7"), "7")

    def test_modifiers_alone_are_ignored(self):
        for keysym in ("Shift_L", "Control_R", "Alt_L", "Caps_Lock"):
            self.assertIsNone(hotkeys.keysym_to_key(keysym))

    def test_unknown_key_without_char(self):
        self.assertIsNone(hotkeys.keysym_to_key("XF86AudioPlay", ""))


class HotkeyFromEventTest(unittest.TestCase):
    def test_plain_key(self):
        self.assertEqual(hotkeys.hotkey_from_event("F6"), "f6")

    def test_combination_order(self):
        self.assertEqual(hotkeys.hotkey_from_event("F8", "", CTRL | SHIFT), "ctrl+shift+f8")
        self.assertEqual(hotkeys.hotkey_from_event("a", "a", CTRL | ALT), "ctrl+alt+a")

    def test_shift_letter(self):
        self.assertEqual(hotkeys.hotkey_from_event("A", "A", SHIFT), "shift+a")

    def test_shift_is_implicit_in_symbols(self):
        self.assertEqual(hotkeys.hotkey_from_event("exclam", "!", SHIFT), "!")

    def test_modifier_only_returns_none(self):
        self.assertIsNone(hotkeys.hotkey_from_event("Control_L", "", CTRL))


class FormattingTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(hotkeys.normalize(" Shift + CTRL + F6 "), "ctrl+shift+f6")
        self.assertEqual(hotkeys.normalize("page up"), "page up")

    def test_display(self):
        self.assertEqual(hotkeys.display("f6"), "F6")
        self.assertEqual(hotkeys.display("ctrl+page up"), "Ctrl + Page Up")
        self.assertEqual(hotkeys.display("space"), "Espaço")
        self.assertEqual(hotkeys.display("shift+a"), "Shift + A")
        self.assertEqual(hotkeys.display(""), "")

    def test_is_plausible(self):
        for ok in ("f6", "ctrl+f6", "page up", "a"):
            self.assertTrue(hotkeys.is_plausible(ok), ok)
        for bad in ("", "ctrl", "a, b", "a+b", "ctrl++"):
            self.assertFalse(hotkeys.is_plausible(bad), bad)


if __name__ == "__main__":
    unittest.main()
