import os
import random
import sys
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mouse_mover import MouseMover, MouseMoverConfig  # noqa: E402


class FakeMouse:
    def __init__(self, pos=(500, 500), bounds=(0, 0, 1920, 1080)):
        self.pos = pos
        self.bounds = bounds
        self.moves = []

    def move_to(self, x, y):
        self.moves.append((x, y))
        self.pos = (x, y)


def make_mover(mouse, **kwargs):
    return MouseMover(
        move_to=mouse.move_to,
        get_position=lambda: mouse.pos,
        get_screen_bounds=lambda: mouse.bounds,
        rng=random.Random(42),
        sleep=lambda s: None,
        **kwargs,
    )


class ConfigValidationTest(unittest.TestCase):
    def test_valid(self):
        MouseMoverConfig(interval_seconds=0.5, distance_px=1).validate()

    def test_invalid_interval(self):
        with self.assertRaises(ValueError):
            MouseMoverConfig(interval_seconds=0.1).validate()

    def test_invalid_distance(self):
        for d in (0, 501):
            with self.assertRaises(ValueError):
                MouseMoverConfig(distance_px=d).validate()


class MoveOnceTest(unittest.TestCase):
    def test_moves_and_returns_to_origin(self):
        mouse = FakeMouse()
        mover = make_mover(mouse)
        target = mover.move_once(MouseMoverConfig(distance_px=10, return_to_origin=True))
        self.assertEqual(abs(target[0] - 500), 10)
        self.assertEqual(abs(target[1] - 500), 10)
        # desliza até o destino e volta, passando por pontos intermediários
        self.assertIn(target, mouse.moves)
        self.assertNotEqual(mouse.moves[0], (500, 500))
        self.assertEqual(mouse.moves[-1], (500, 500))
        self.assertGreater(len(mouse.moves), 2)
        for x, y in mouse.moves:
            self.assertTrue(min(500, target[0]) <= x <= max(500, target[0]))
            self.assertTrue(min(500, target[1]) <= y <= max(500, target[1]))
        self.assertEqual(mover.move_count, 1)

    def test_glide_is_visible(self):
        # o cursor precisa ficar no destino por algum tempo antes de voltar
        mouse = FakeMouse()
        slept = []
        mover = MouseMover(move_to=mouse.move_to, get_position=lambda: mouse.pos,
                           get_screen_bounds=lambda: mouse.bounds, rng=random.Random(1),
                           sleep=slept.append)
        mover.move_once(MouseMoverConfig(distance_px=40, return_to_origin=True))
        self.assertGreaterEqual(sum(slept), 0.5)

    def test_does_not_return_when_disabled(self):
        mouse = FakeMouse()
        mover = make_mover(mouse)
        target = mover.move_once(MouseMoverConfig(return_to_origin=False))
        self.assertEqual(mouse.moves[-1], target)
        self.assertNotIn((500, 500), mouse.moves)

    def test_stays_inside_screen_and_avoids_corners(self):
        for pos in [(0, 0), (1919, 1079), (1, 1079), (1919, 0)]:
            mouse = FakeMouse(pos=pos)
            mover = make_mover(mouse)
            for _ in range(20):
                mouse.pos = pos
                x, y = mover.move_once(MouseMoverConfig(distance_px=50, return_to_origin=False))
                self.assertTrue(1 <= x <= 1918, (pos, x))
                self.assertTrue(1 <= y <= 1078, (pos, y))
                self.assertNotEqual((x, y), pos)

    def test_secondary_monitor_with_negative_coordinates(self):
        # monitor à esquerda do principal: desktop virtual começa em x=-1920
        mouse = FakeMouse(pos=(-1000, 300), bounds=(-1920, 0, 3840, 1080))
        mover = make_mover(mouse)
        x, y = mover.move_once(MouseMoverConfig(distance_px=20, return_to_origin=False))
        self.assertEqual(abs(x + 1000), 20)
        self.assertEqual(abs(y - 300), 20)
        self.assertLess(x, 0)


class ThreadingTest(unittest.TestCase):
    def test_runs_periodically_and_stops(self):
        mouse = FakeMouse()
        moved = threading.Event()
        mover = make_mover(mouse, on_move=lambda c: c >= 2 and moved.set())
        mover.start(MouseMoverConfig(interval_seconds=0.5))
        self.assertTrue(mover.is_running)
        self.assertTrue(moved.wait(3))
        mover.stop(timeout=1)
        self.assertFalse(mover.is_running)

    def test_stop_is_immediate_even_with_long_interval(self):
        mover = make_mover(FakeMouse())
        mover.start(MouseMoverConfig(interval_seconds=3600))
        mover.stop(timeout=1)
        self.assertFalse(mover.is_running)

    def test_error_stops_and_reports(self):
        errors = []
        done = threading.Event()

        def boom(x, y):
            raise RuntimeError("failsafe")

        mover = MouseMover(
            move_to=boom,
            get_position=lambda: (100, 100),
            get_screen_bounds=lambda: (0, 0, 800, 600),
            on_error=lambda e: (errors.append(e), done.set()),
        )
        mover.start(MouseMoverConfig(interval_seconds=0.5))
        self.assertTrue(done.wait(3))
        mover.stop(timeout=1)
        self.assertFalse(mover.is_running)
        self.assertIsInstance(errors[0], RuntimeError)

    def test_restart_right_after_stop(self):
        mouse = FakeMouse()
        mover = make_mover(mouse)
        mover.start(MouseMoverConfig(interval_seconds=0.5))
        mover.stop()  # não bloqueante
        self.assertFalse(mover.is_running)
        mover.start(MouseMoverConfig(interval_seconds=0.5))
        self.assertTrue(mover.is_running)
        mover.stop(timeout=1)
        self.assertFalse(mover.is_running)

    def test_invalid_config_does_not_start(self):
        mover = make_mover(FakeMouse())
        with self.assertRaises(ValueError):
            mover.start(MouseMoverConfig(interval_seconds=0))
        self.assertFalse(mover.is_running)


if __name__ == "__main__":
    unittest.main()
