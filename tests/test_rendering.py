"""Pixel-level regressions: fine selection must not hide the target app."""
import math
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cairo
from mousemaster_linux.app import ClickApp
from mousemaster_linux.config import Settings
from mousemaster_linux.model import Rect
from mousemaster_linux.overlay import card, fine_label_layout, text
from mousemaster_linux.selection import Selection
from gi.repository import Pango, PangoCairo


class FineTransparencyTests(unittest.TestCase):
    def setUp(self):
        self.app = ClickApp.__new__(ClickApp)
        self.app.bounds = Rect(0, 0, 1200, 800)
        self.app.settings = Settings(columns=4, rows=4)
        self.app.args = SimpleNamespace(button='left', double=False)
        self.app.target = None
        self.app.selection = Selection(self.app.bounds, 4, 4, self.app.settings.alphabet)
        for char in self.app.selection.session.hints[5].label:
            self.app.selection.type(char)
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1200, 800)
        self.cr = cairo.Context(self.surface)
        self.app._draw(None, self.cr, 1200, 800)
        self.surface.flush()

    def alpha(self, x, y):
        offset = math.floor(y) * self.surface.get_stride() + math.floor(x) * 4
        pixel = int.from_bytes(self.surface.get_data()[offset:offset + 4], sys.byteorder)
        return (pixel >> 24) / 255

    def test_located_mode_removes_dimmer_and_grid_labels(self):
        self.app.target = self.app.selection.session.hints[8].center
        self.app._draw(None, self.cr, 1200, 800)
        self.surface.flush()
        self.assertEqual(self.alpha(10, 100), 0.0)
        self.assertEqual(self.alpha(*self.app.target), 0.0)
        self.assertEqual(self.alpha(*self.app.selection.session.hints[0].center), 0.0)

    def test_coarse_help_cannot_cover_any_labels_even_after_prefix_input(self):
        self.app.selection = Selection(self.app.bounds)
        for prefix in ('', self.app.selection.session.hints[-1].label[0]):
            with self.subTest(prefix=prefix):
                self.app.selection.session.prefix = prefix
                self.app._draw(None, self.cr, 1200, 800)
                self.surface.flush()
                actual = bytes(self.surface.get_data())
                with patch('mousemaster_linux.overlay.draw_hud'):
                    self.app._draw(None, self.cr, 1200, 800)
                self.surface.flush()
                self.assertTrue(actual == bytes(self.surface.get_data()),
                                'Coarse help must not paint over the full-screen labels')

    def test_located_help_explains_arrow_nudge_and_hold_acceleration(self):
        self.app.target = (600, 400)
        with patch('mousemaster_linux.overlay.text', wraps=text) as draw_text:
            self.app._draw(None, self.cr, 1200, 800)
        labels = [call.args[1] for call in draw_text.call_args_list]
        self.assertIn('↑↓←→', labels)
        self.assertIn('微调 / 长按加速', labels)

    def test_fine_help_moves_outside_selection_or_hides_when_no_space(self):
        cases = ((1200, 800, 1, 1, 0, False),
                 (1200, 800, 2, 1, 0, True),
                 (1200, 800, 2, 1, 1, True),
                 (1200, 800, 1, 2, 0, True),
                 (1200, 800, 1, 2, 1, True),
                 (600, 160, 4, 1, 1, False),
                 (1200, 800, 24, 14, 0, True),
                 (1200, 800, 24, 14, 335, True))
        for width, height, columns, rows, index, visible in cases:
            with self.subTest(size=(width, height), grid=(columns, rows), index=index):
                # Exercise global-to-local conversion on negative-origin monitors.
                self.app.bounds = Rect(-width, -height, width, height)
                self.app.selection = Selection(self.app.bounds, columns, rows)
                index = min(index, len(self.app.selection.session.hints) - 1)
                for char in self.app.selection.session.hints[index].label:
                    self.app.selection.type(char)
                surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
                cr = cairo.Context(surface)
                with patch('mousemaster_linux.overlay.card', wraps=card) as help_card:
                    self.app._draw(None, cr, width, height)
                surface.flush()
                actual = bytes(surface.get_data())
                reference = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
                with patch('mousemaster_linux.overlay.draw_hud'):
                    self.app._draw(None, cairo.Context(reference), width, height)
                reference.flush()
                expected = bytes(reference.get_data())
                rect = self.app.selection.session.rect
                x1 = max(0, math.floor(rect.x - self.app.bounds.x - 4))
                y1 = max(0, math.floor(rect.y - self.app.bounds.y - 4))
                x2 = min(width, math.ceil(rect.x - self.app.bounds.x + rect.width + 4))
                y2 = min(height, math.ceil(rect.y - self.app.bounds.y + rect.height + 4))
                for y in range(y1, y2):
                    start, end = y * surface.get_stride() + x1 * 4, y * surface.get_stride() + x2 * 4
                    self.assertTrue(actual[start:end] == expected[start:end],
                                    'Help card or shadow covers fine labels / selected region')
                self.assertEqual(help_card.call_count, int(visible))

    def test_precision_uses_visible_partition_and_exact_pixel_marker_not_tiny_labels(self):
        self.app.bounds = Rect(-3440, -1440, 3440, 1440)
        self.app.selection = Selection(self.app.bounds)
        for _ in range(2):
            for char in self.app.selection.session.hints[20].label:
                self.app.selection.type(char, refine=True)
        self.app.selection.type('1')
        self.assertTrue(self.app.selection.precision)
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 3440, 1440)
        cr = cairo.Context(surface)
        with patch('mousemaster_linux.overlay.draw_fine_labels') as labels, \
                patch('mousemaster_linux.overlay.text', wraps=text) as draw_text:
            self.app._draw(None, cr, 3440, 1440)
        labels.assert_not_called()
        strings = [call.args[1] for call in draw_text.call_args_list]
        self.assertIn('123 上 / 456 中 / 789 下', strings)
        self.assertIn('确认落点', strings)
        x, y = self.app.bounds.pixel_point(self.app.selection.center)
        x, y = x + 3440, y + 1440
        surface.flush()
        offset = y * surface.get_stride() + x * 4
        pixel = int.from_bytes(surface.get_data()[offset:offset + 4], sys.byteorder)
        self.assertEqual(pixel, 0xfffbbf24, 'Amber pixel must be the exact pending cursor coordinate')
        region = self.app.selection.session.rect
        amber_pixels = 0
        for row in range(math.ceil(region.y + 1440), math.floor(region.y + 1440 + region.height)):
            for col in range(math.ceil(region.x + 3440), math.floor(region.x + 3440 + region.width)):
                offset = row * surface.get_stride() + col * 4
                amber_pixels += int.from_bytes(surface.get_data()[offset:offset + 4], sys.byteorder) == 0xfffbbf24
        self.assertEqual(amber_pixels, 1, 'Crosshair arms must stay outside the tiny partition')

    def test_selected_region_background_is_fully_transparent(self):
        rect = self.app.selection.session.rect
        self.assertEqual(self.alpha(rect.x + 3, rect.y + 3), 0.0)

    def test_fine_labels_are_drawn_in_the_original_cells(self):
        for hint in self.app.selection.session.hints:
            r = hint.rect
            ink = max(self.alpha(x, y)
                      for y in range(math.ceil(r.y + 4), math.floor(r.y + r.height - 4))
                      for x in range(math.ceil(r.x + 4), math.floor(r.x + r.width - 4)))
            self.assertGreater(ink, .8, 'Labels must remain at the original target')

    def test_no_detached_panel_is_drawn_beside_the_target(self):
        self.assertAlmostEqual(self.alpha(700, 300), .14, delta=.01)

    def test_fine_labels_fit_default_dense_grid_without_old_tiny_font(self):
        width, height = 3440 / 24 / 6, 1440 / 14 / 6
        label = fine_label_layout(self.cr, 'aa', width, height, 14 * 4 / 3)
        ink, _ = label.get_pixel_extents()
        self.assertLessEqual(ink.width, width - 2)
        self.assertLessEqual(ink.height, height - 2)
        self.assertGreaterEqual(label.get_font_description().get_size() / Pango.SCALE, 11)

    def test_long_fine_labels_stay_inside_their_cell(self):
        label = fine_label_layout(self.cr, 'ababab', 50, 30, 14)
        ink, _ = label.get_pixel_extents()
        self.assertLessEqual(ink.width, 48)
        self.assertLessEqual(ink.height, 28)

    def test_fine_label_backplate_preserves_underlying_content(self):
        hint = self.app.selection.session.hints[0]
        layout = PangoCairo.create_layout(self.cr)
        size = min(self.app.settings.font_size, max(7, hint.rect.height * .36))
        layout.set_font_description(Pango.FontDescription(f'monospace Bold {size}'))
        layout.set_text(hint.label.upper(), -1)
        tw, th = layout.get_pixel_size()
        x, y = hint.center
        # Interior corner of the label backplate, away from glyphs and grid lines.
        self.assertLessEqual(self.alpha(x - tw / 2 - 2, y - th / 2 - 1), .26)

    def test_outside_region_stays_dimmed(self):
        self.assertAlmostEqual(self.alpha(10, 100), .14, delta=.01)

    def test_fine_region_border_remains_visible(self):
        rect = self.app.selection.session.rect
        self.assertGreater(self.alpha(rect.x, rect.y + 3), .8)


if __name__ == '__main__':
    unittest.main()
