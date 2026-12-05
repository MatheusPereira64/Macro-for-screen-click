import os
import random
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from click_macro import ClickConfig, ClickMacro  # noqa: E402


class FakeInput:
    def __init__(self):
        self.pressed = False
        self.clicks = []
        self.lock = threading.Lock()

    def click(self, x, y, clicks, button):
        with self.lock:
            self.clicks.append((x, y, clicks, button))


def make_macro(inp, bounds=(0, 0, 1920, 1080), **kwargs):
    return ClickMacro(click=inp.click, is_pressed=lambda key: inp.pressed,
                      get_screen_bounds=lambda: bounds, rng=random.Random(3), **kwargs)


class TargetTest(unittest.TestCase):
    def test_jitter_stays_within_three_pixels(self):
        macro = make_macro(FakeInput())
        cfg = ClickConfig(x=500, y=400, hotkey="f6")
        for _ in range(200):
            x, y = macro.target_for(cfg)
            self.assertLessEqual(abs(x - 500), 3)
            self.assertLessEqual(abs(y - 400), 3)

    def test_jitter_never_reaches_failsafe_corner(self):
        macro = make_macro(FakeInput())
        for corner in [(0, 0), (1919, 1079), (0, 1079), (1919, 0)]:
            cfg = ClickConfig(x=corner[0], y=corner[1], hotkey="f6")
            for _ in range(50):
                x, y = macro.target_for(cfg)
                self.assertTrue(1 <= x <= 1918 and 1 <= y <= 1078, (corner, x, y))

    def test_negative_coordinates_on_left_monitor(self):
        macro = make_macro(FakeInput(), bounds=(-1920, 0, 3840, 1080))
        x, _ = macro.target_for(ClickConfig(x=-1000, y=300, hotkey="f6"))
        self.assertLess(x, -990)

    def test_delay_range(self):
        macro = make_macro(FakeInput())
        delays = [macro.next_delay() for _ in range(500)]
        self.assertGreaterEqual(min(delays), 0.04)
        self.assertLessEqual(max(delays), 0.12)


class IntervalTest(unittest.TestCase):
    def test_custom_interval_range(self):
        macro = make_macro(FakeInput())
        for interval in (0.02, 1.0, 60.0):
            delays = [macro.next_delay(interval) for _ in range(300)]
            self.assertGreaterEqual(min(delays), interval * 0.5 - 1e-9)
            self.assertLessEqual(max(delays), interval * 1.5 + 1e-9)

    def test_default_interval_matches_previous_behavior(self):
        self.assertEqual(ClickConfig(x=1, y=1, hotkey="f6").interval, 0.08)

    def test_loop_uses_configured_interval(self):
        inp = FakeInput()
        inp.pressed = True
        macro = make_macro(inp)
        seen = []
        macro.next_delay = lambda interval=0.08: (seen.append(interval), 0.005)[1]
        macro.start(ClickConfig(x=1, y=1, hotkey="f6", interval=0.3))
        deadline = time.monotonic() + 2
        while len(seen) < 3 and time.monotonic() < deadline:
            time.sleep(0.01)
        macro.stop(timeout=1)
        self.assertGreaterEqual(len(seen), 3)
        self.assertEqual(set(seen), {0.3})


class LoopTest(unittest.TestCase):
    def test_clicks_only_while_hotkey_is_held(self):
        inp = FakeInput()
        macro = make_macro(inp)
        macro.start(ClickConfig(x=10, y=20, hotkey="f6", clicks=2, button="right"))
        time.sleep(0.15)
        self.assertEqual(inp.clicks, [])
        inp.pressed = True
        time.sleep(0.4)
        inp.pressed = False
        time.sleep(0.15)
        count = len(inp.clicks)
        self.assertGreaterEqual(count, 2)
        self.assertTrue(all(c[2:] == (2, "right") for c in inp.clicks))
        time.sleep(0.2)
        self.assertEqual(len(inp.clicks), count)  # soltou a tecla: parou de clicar
        macro.stop(timeout=1)
        self.assertFalse(macro.is_running)

    def test_restart_never_runs_two_loops(self):
        # Regressão: parar e iniciar rápido deixava duas threads clicando
        inp = FakeInput()
        inp.pressed = True
        macro = make_macro(inp)
        cfg = ClickConfig(x=10, y=20, hotkey="f6")
        macro.start(cfg)
        time.sleep(0.05)
        first_thread = macro._thread
        macro.stop()
        macro.start(cfg)
        first_thread.join(1)
        self.assertFalse(first_thread.is_alive())
        alive = [t for t in threading.enumerate() if t.name == "ClickMacro"]
        self.assertEqual(len(alive), 1)
        macro.stop(timeout=1)

    def test_error_stops_and_is_reported(self):
        errors, done = [], threading.Event()

        def boom(*_):
            raise RuntimeError("failsafe")

        macro = ClickMacro(click=boom, is_pressed=lambda k: True,
                           on_error=lambda e: (errors.append(e), done.set()))
        macro.start(ClickConfig(x=1, y=1, hotkey="f6"))
        self.assertTrue(done.wait(2))
        macro.stop(timeout=1)
        self.assertFalse(macro.is_running)
        self.assertIsInstance(errors[0], RuntimeError)

    def test_stop_is_immediate(self):
        macro = make_macro(FakeInput())
        macro.start(ClickConfig(x=1, y=1, hotkey="f6"))
        started = time.monotonic()
        macro.stop(timeout=1)
        self.assertLess(time.monotonic() - started, 0.2)
        self.assertFalse(macro.is_running)


if __name__ == "__main__":
    unittest.main()
