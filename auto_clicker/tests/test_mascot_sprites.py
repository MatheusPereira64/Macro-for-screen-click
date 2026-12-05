import itertools
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import mascot
except ImportError:  # Python sem tkinter
    mascot = None


@unittest.skipIf(mascot is None, "tkinter indisponível")
class SpriteGridTest(unittest.TestCase):
    POSES = list(itertools.product([False, True], [0, 1], [False, True], [0, 1, 2]))

    def test_dimensions(self):
        for pose in self.POSES:
            grid = mascot.sprite_grid(*pose)
            self.assertEqual(len(grid), mascot.GRID_ROWS)
            self.assertTrue(all(len(r) == mascot.GRID_COLS for r in grid))

    def test_flip_is_mirror_image(self):
        for legs, eyes, arms in itertools.product([0, 1], [False, True], [0, 1, 2]):
            right = mascot.sprite_grid(False, legs, eyes, arms)
            left = mascot.sprite_grid(True, legs, eyes, arms)
            self.assertEqual(left, [list(reversed(r)) for r in right])

    def test_eyes_and_arms(self):
        open_ = mascot.sprite_grid(False, 0, False, mascot.ARMS_REST)
        closed = mascot.sprite_grid(False, 0, True, mascot.ARMS_REST)
        self.assertEqual(open_[2][5], mascot.EYE)      # olho aberto ocupa a linha 2
        self.assertNotEqual(closed[2][5], mascot.EYE)  # fechado, só a linha 3
        up = mascot.sprite_grid(False, 0, False, mascot.ARMS_LEFT_UP)
        self.assertEqual(up[1][0], mascot.BODY_DARK)   # braço esquerdo levantado
        self.assertIsNone(up[4][0])
        self.assertEqual(up[4][15], mascot.BODY_DARK)  # direito continua abaixado


if __name__ == "__main__":
    unittest.main()
