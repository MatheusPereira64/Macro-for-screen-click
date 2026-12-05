import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import updater  # noqa: E402


class VersionTest(unittest.TestCase):
    def test_compare(self):
        self.assertEqual(updater.compare_versions("1.1.5", "1.2.0"), -1)
        self.assertEqual(updater.compare_versions("1.10.0", "1.9.9"), 1)
        self.assertEqual(updater.compare_versions("1.2", "1.2.0"), 0)
        self.assertEqual(updater.compare_versions("v1.2.0 ", "1.2.0\n"), 0)

    def test_garbage_does_not_crash(self):
        self.assertEqual(updater.parse_version("abc"), (0,))


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, name, data):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_swaps_executable_and_keeps_backup(self):
        current = self._write("MacroClicker.exe", b"old")
        new = self._write("download.tmp", b"new")
        stale = self._write("MacroClicker_backup_0.9.exe", b"stale")
        backup = updater.install_update(new, current, "MacroClicker_backup_1.0.exe")
        with open(current, "rb") as f:
            self.assertEqual(f.read(), b"new")
        with open(backup, "rb") as f:
            self.assertEqual(f.read(), b"old")
        self.assertFalse(os.path.exists(new))
        self.assertFalse(os.path.exists(stale))

    def test_rolls_back_on_failure(self):
        current = self._write("MacroClicker.exe", b"old")
        missing = os.path.join(self.dir, "does-not-exist.tmp")
        with self.assertRaises(OSError):
            updater.install_update(missing, current, "MacroClicker_backup_1.0.exe")
        with open(current, "rb") as f:
            self.assertEqual(f.read(), b"old")

    def test_validate_executable(self):
        html = self._write("page.exe", b"<html>404</html>")
        with self.assertRaises(ValueError):
            updater.validate_executable(html)
        tiny = self._write("tiny.exe", b"MZ" + b"\0" * 10)
        with self.assertRaises(ValueError):
            updater.validate_executable(tiny)
        ok = self._write("ok.exe", b"MZ" + b"\0" * updater.MIN_EXE_BYTES)
        updater.validate_executable(ok)


if __name__ == "__main__":
    unittest.main()
