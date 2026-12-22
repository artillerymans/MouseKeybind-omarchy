import unittest
from mousemaster_linux.model import Rect
from mousemaster_linux.selection import Selection


class SelectionTests(unittest.TestCase):
    def test_third_level_label_locates_without_precision_or_enter(self):
        state = Selection(Rect(0, 0, 1200, 600))
        self.assertTrue(all(len(hint.label) == 1 for hint in state.session.hints))
        for char in state.session.hints[7].label:
            state.type(char)
        second = state.session.hints[8]
        for char in second.label:
            state.type(char)
        self.assertEqual(state.level, 3)
        hint = state.session.hints[8]
        for char in hint.label:
            result = state.type(char)
        self.assertEqual(result, hint.center)
        self.assertFalse(state.precision)

    def test_both_selection_levels_use_single_letter_labels(self):
        state = Selection(Rect(0, 0, 1920, 1080))
        self.assertTrue(all(len(hint.label) == 1 for hint in state.session.hints))
        first = state.session.hints[0]
        state.type(first.label)
        self.assertTrue(state.fine)
        self.assertTrue(all(len(hint.label) == 1 for hint in state.session.hints))
        state.type(state.session.hints[0].label)
        self.assertEqual(state.level, 3)
        self.assertTrue(all(len(hint.label) == 1 for hint in state.session.hints))

    def test_backspace_returns_from_third_to_second_and_first_level(self):
        state = Selection(Rect(0, 0, 1200, 600))
        state.type(state.session.hints[0].label)
        state.type(state.session.hints[0].label)
        self.assertEqual(state.level, 3)
        state.back()
        self.assertEqual(state.level, 2)
        state.back()
        self.assertEqual(state.level, 1)

    def test_final_label_opens_precision_grid_without_committing(self):
        state = Selection(Rect(0, 0, 1200, 600), 4, 2, 'asdf')
        first = state.session.hints[1]
        for char in first.label:
            result = state.type(char)
        self.assertIsNone(result)
        self.assertTrue(state.fine)
        self.assertEqual(state.session.rect, first.rect)
        target = state.session.hints[-1]
        for char in target.label:
            result = state.type(char, refine=True)
        self.assertIsNone(result)
        self.assertTrue(state.precision)
        self.assertEqual(state.session.rect, target.rect)
        self.assertEqual((state.session.columns, state.session.rows), (3, 3))
        self.assertEqual([h.label for h in state.session.hints], list('123456789'))
        self.assertEqual(state.center, target.center)

    def test_backspace_from_fine_returns_to_screen(self):
        state = Selection(Rect(0, 0, 1200, 600), 4, 2, 'asdf')
        for c in state.session.hints[0].label:
            state.type(c)
        state.back()
        self.assertFalse(state.fine)
        self.assertEqual(state.session.rect, state.root)

    def test_precision_refines_to_pixel_scale_and_backtracks_each_level(self):
        state = Selection(Rect(-3440, -1440, 3440, 1440))
        for char in state.session.hints[10].label:
            state.type(char)
        fine = state.session
        for char in fine.hints[20].label:
            state.type(char, refine=True)
        regions = [state.session.rect]
        for digit in '191919':
            if max(state.session.rect.width, state.session.rect.height) <= 1:
                break
            expected = state.session.hints[int(digit) - 1].rect
            self.assertIsNone(state.type(digit))
            self.assertEqual(state.session.rect, expected)
            regions.append(expected)
        self.assertLessEqual(max(state.session.rect.width, state.session.rect.height), 1)
        terminal = state.session.rect
        for char in '159az':
            self.assertIsNone(state.type(char))
            self.assertEqual(state.session.rect, terminal)
        for rect in reversed(regions[:-1]):
            state.back()
            self.assertTrue(state.precision)
            self.assertEqual(state.session.rect, rect)
        state.back()
        self.assertFalse(state.precision)
        self.assertTrue(state.fine)
        self.assertIs(state.session, fine)
        state.back()
        self.assertFalse(state.fine)
        self.assertEqual(state.session.rect, state.root)

    def test_invalid_label_does_not_click(self):
        state = Selection(Rect(0, 0, 1200, 600), 4, 2, 'asdf')
        self.assertIsNone(state.type('!'))
        self.assertFalse(state.fine)

    def test_enter_targets_current_region_center(self):
        state = Selection(Rect(-600, 0, 1200, 600), 4, 2, 'asdf')
        self.assertEqual(state.center, (0, 300))


if __name__ == '__main__':
    unittest.main()
