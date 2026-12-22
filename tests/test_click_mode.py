"""Switch click count in the existing selector without touching its target."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from mousemaster_linux.app import ClickApp, Gdk
from mousemaster_linux.config import Settings
from mousemaster_linux.model import Rect
from mousemaster_linux.selection import Selection


class ClickModeTests(unittest.TestCase):
    def setUp(self):
        self.app = ClickApp.__new__(ClickApp)
        self.app.args = SimpleNamespace(double=False, button='left')
        self.app.settings = Settings()
        self.app.selection = Selection(Rect(0, 0, 1200, 800))
        self.app.keycodes = set()
        self.app.pending_clicks = {}
        self.app.motion = None
        self.app.motion_timer = None
        self.app.finished = False
        self.app.busy = False
        self.app.target = None
        self.app.area = Mock()
        self.app._reset_timeout = Mock()
        self.app.fail = Mock(side_effect=AssertionError)

    def press(self):
        self.app._key(None, Gdk.KEY_F2, 68, Gdk.ModifierType(0))

    def test_f2_toggles_single_to_double_and_back(self):
        self.press()
        self.assertTrue(self.app.args.double)
        self.app._release(None, Gdk.KEY_F2, 68, Gdk.ModifierType(0))
        self.press()
        self.assertFalse(self.app.args.double)
        self.assertEqual(self.app.area.queue_draw.call_count, 2)

    def test_toggle_preserves_fine_target_and_partial_label(self):
        for char in self.app.selection.session.hints[7].label:
            self.app.selection.type(char)
        session = self.app.selection.session
        self.app.selection.type(session.hints[2].label[0])
        prefix = session.prefix
        self.press()
        self.assertTrue(self.app.args.double)
        self.assertTrue(self.app.selection.fine)
        self.assertIs(self.app.selection.session, session)
        self.assertEqual(session.prefix, prefix)

    def test_auto_repeat_does_not_toggle_again(self):
        self.press()
        self.press()
        self.assertTrue(self.app.args.double)

    def test_finished_click_cannot_be_changed(self):
        self.app.finished = True
        self.press()
        self.assertFalse(self.app.args.double)
        self.app.area.queue_draw.assert_not_called()


if __name__ == '__main__':
    unittest.main()
