"""The former F2/Enter click mode is no longer part of the interaction."""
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
        self.app.args = SimpleNamespace()
        self.app.settings = Settings()
        self.app.selection = Selection(Rect(0, 0, 1200, 800))
        self.app.keycodes = set()
        self.app.pending_clicks = {}
        self.app.tap_buttons = {}
        self.app.tap_pending = None
        self.app.tap_timer = None
        self.app.motion = None
        self.app.motion_timer = None
        self.app.finished = False
        self.app.busy = False
        self.app.target = None
        self.app.area = Mock()
        self.app._reset_timeout = Mock()
        self.app.fail = Mock(side_effect=AssertionError)

    def test_f2_has_no_click_mode_side_effect(self):
        self.app._key(None, Gdk.KEY_F2, 68, Gdk.ModifierType(0))
        self.assertFalse(self.app.finished)
        self.assertEqual(self.app.pending_clicks, {})
        self.app.area.queue_draw.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
