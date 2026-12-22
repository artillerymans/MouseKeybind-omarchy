"""Pure model contracts; run with unittest discovery."""
import math
import unittest

from mousemaster_linux import model


class HintSessionTests(unittest.TestCase):
    def test_recursive_selection_refines_until_one_pixel_then_reset_restores(self):
        rect = model.Rect(0, 0, 4, 4)
        session = model.HintSession(rect, 2, 2, 'abcd', recursive=True)
        selected = session.feed('d')
        self.assertEqual(session.rect, selected.rect)
        self.assertEqual(session.hints, model.make_hints(selected.rect, 2, 2, 'abcd'))
        session.backspace()
        self.assertEqual(session.rect, selected.rect)
        session.feed('a')
        self.assertEqual(session.rect.width, 1)
        last_rect = session.rect
        self.assertIsNotNone(session.feed('a'))
        self.assertEqual(session.rect, last_rect)
        session.reset()
        self.assertEqual(session.rect, rect)
        self.assertEqual(session.prefix, '')
        self.assertEqual(session.hints, model.make_hints(rect, 2, 2, 'abcd'))

    def test_filtering_selection_and_editing_preserve_valid_input(self):
        rect = model.Rect(0, 0, 90, 60)
        session = model.HintSession(rect, 3, 2, 'ab')
        original = session.hints
        self.assertIsNone(session.feed('b'))
        self.assertEqual([h.label for h in session.matches], ['baa', 'bab'])
        for invalid in ['b', 'x', '', 'aa', None]:
            self.assertIsNone(session.feed(invalid))
            self.assertEqual(session.prefix, 'b')
        session.backspace()
        self.assertEqual(session.prefix, '')
        session.backspace()
        self.assertEqual(session.matches, original)
        self.assertIsNone(session.feed('a'))
        self.assertIsNone(session.feed('b'))
        selected = session.feed('a')
        self.assertEqual(selected, original[2])
        self.assertEqual(session.prefix, '')
        self.assertIs(session.hints, original)
        self.assertEqual(session.rect, rect)
        session.feed('b')
        session.reset()
        self.assertEqual(session.prefix, '')
        self.assertEqual(session.rect, rect)


class HintTests(unittest.TestCase):
    def test_labels_use_fixed_width_base_alphabet_in_row_major_order(self):
        rect = model.Rect(10, 20, 30, 20)
        hints = model.make_hints(rect, 3, 2, 'ab')
        self.assertEqual([h.label for h in hints], ['aaa', 'aab', 'aba', 'abb', 'baa', 'bab'])
        self.assertEqual(hints[-1].rect, rect.subdivide(5, 3, 2))
        self.assertEqual(hints[-1].center, hints[-1].rect.center)
        default = model.make_hints(rect)
        self.assertEqual(len(default), 144)
        self.assertEqual(len({h.label for h in default}), 144)
        self.assertEqual({len(h.label) for h in default}, {3})
        self.assertEqual(model.make_hints(rect, 1, 1, 'ab')[0].label, 'a')

    def test_invalid_alphabets_and_grid_dimensions_are_rejected(self):
        rect = model.Rect(0, 0, 10, 10)
        for alphabet in ['', 'a', 'aba', 'a ', 'a\n', ['a', 'b']]:
            with self.subTest(alphabet=alphabet), self.assertRaises(ValueError):
                model.make_hints(rect, alphabet=alphabet)
        for columns, rows in [(0, 1), (1, -1), (True, 1), (2.0, 1)]:
            with self.assertRaises(ValueError):
                model.make_hints(rect, columns, rows)


class RectTests(unittest.TestCase):
    def test_subdivision_is_row_major_and_preserves_fractional_geometry(self):
        rect = model.Rect(-10, 20, 100, 50)
        self.assertEqual(rect.center, (40, 45))
        child = rect.subdivide(5, columns=3, rows=2)
        self.assertAlmostEqual(child.x, -10 + 200 / 3)
        self.assertEqual(child.y, 45)
        self.assertAlmostEqual(child.width, 100 / 3)
        self.assertEqual(child.height, 25)
        self.assertEqual(rect.subdivide(0, 1, 1), rect)

    def test_invalid_rectangles_and_subdivisions_are_rejected(self):
        for values in [(0, 0, 0, 1), (0, 0, 1, -1), (math.nan, 0, 1, 1),
                       (0, 0, math.inf, 1), (False, 0, 1, 1), ('0', 0, 1, 1)]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                model.Rect(*values)
        rect = model.Rect(0, 0, 9, 9)
        for index, columns, rows in [(-1, 3, 3), (9, 3, 3), (0, 0, 3),
                                      (0, 3, -1), (1.5, 3, 3), (True, 3, 3),
                                      (0, 2.0, 3), (0, 3, False)]:
            with self.subTest(index=index, columns=columns, rows=rows), self.assertRaises(ValueError):
                rect.subdivide(index, columns, rows)
