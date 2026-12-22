"""Original-style flow: locate first, click explicitly, stay active."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from mousemaster_linux.app import ClickApp, Gdk
from mousemaster_linux.model import Rect
from mousemaster_linux.selection import Selection


class InteractionTests(unittest.TestCase):
    def setUp(self):
        args = SimpleNamespace(button='left', double=False, monitor=None, timeout=120)
        self.app = ClickApp(Mock(), Mock(), [], args)
        self.app.bounds = Rect(0, 0, 1200, 800)
        self.app.selection = Selection(self.app.bounds)
        self.app.window = Mock()
        self.app.area = Mock()
        self.app._reset_timeout = Mock()
        self.app.commit_surface = Mock()

        for name in ('mousemaster_linux.app.Layer.set_keyboard_mode', 'mousemaster_linux.app.Gdk.Display.get_default'):
            patcher = patch(name)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.app.fail = Mock(side_effect=AssertionError)
        self.app.finish = Mock()

    def key(self, keyval, state=Gdk.ModifierType(0)):
        self.app._key(None, keyval, keyval, state)
        self.app._release(None, keyval, keyval, state)

    def type_label(self, label):
        for char in label:
            self.key(Gdk.unicode_to_keyval(ord(char)))

    def locate(self):
        self.type_label(self.app.selection.session.hints[7].label)
        hint = self.app.selection.session.hints[8]
        self.type_label(hint.label)
        return tuple(map(round, hint.center))

    def test_final_label_locates_without_enter_click_or_exit(self):
        point = self.locate()
        self.app.desktop.move_to.assert_called_once_with(*point)
        self.assertEqual(self.app.target, point)
        self.app.pointer.button.assert_not_called()
        self.app.window.destroy.assert_not_called()
        self.app.finish.assert_not_called()
        self.assertFalse(self.app.finished)


    def test_precision_digits_refine_without_moving_or_clicking_until_enter(self):
        self.type_label(self.app.selection.session.hints[7].label)
        label = self.app.selection.session.hints[8].label
        self.type_label(label[:-1])
        self.key(Gdk.unicode_to_keyval(ord(label[-1].upper())), Gdk.ModifierType.SHIFT_MASK)
        self.assertTrue(self.app.selection.precision)
        window = self.app.window
        first = self.app.selection.session.rect
        self.type_label('19')
        self.assertLess(self.app.selection.session.rect.width, first.width / 3)
        refined = self.app.selection.session.rect
        for key in (Gdk.KEY_Left, Gdk.KEY_semicolon, Gdk.KEY_apostrophe, Gdk.KEY_period):
            self.key(key)
        self.assertEqual(self.app.selection.session.rect, refined)
        self.app.desktop.move_to.assert_not_called()
        self.app.pointer.button.assert_not_called()
        self.key(Gdk.KEY_BackSpace)
        self.assertGreater(self.app.selection.session.rect.width, refined.width)
        self.key(Gdk.KEY_KP_9)
        self.assertEqual(self.app.selection.session.rect, refined)
        self.key(Gdk.KEY_Return)
        self.assertEqual(self.app.target, tuple(map(round, refined.center)))
        self.app.pointer.button.assert_not_called()
        self.assertIs(self.app.window, window)
        self.key(Gdk.KEY_semicolon)
        self.assertEqual(self.app.pointer.button.call_count, 2)

    def test_located_marker_and_click_use_same_integer_coordinate_inside_screen(self):
        self.app.bounds = Rect(-1200, -800, 1200, 800)
        for point, expected in (((-100.6, -200.4), (-101, -200)),
                                ((-.2, -.2), (-1, -1)),
                                ((-1200.2, -800.2), (-1200, -800))):
            with self.subTest(point=point):
                self.app.locate(point)
                self.assertEqual(self.app.target, expected)
                self.app.desktop.move_to.assert_called_with(*expected)
                self.key(Gdk.KEY_semicolon)
                self.app.desktop.move_to.assert_called_with(*expected)

    def test_arrows_nudge_selected_point_one_logical_pixel(self):
        self.locate()
        for keyval, dx, dy in ((Gdk.KEY_Left, -1, 0), (Gdk.KEY_Right, 1, 0),
                               (Gdk.KEY_Up, 0, -1), (Gdk.KEY_Down, 0, 1)):
            with self.subTest(key=keyval):
                self.app.target = (100.5, 200.5)
                self.key(keyval)
                expected = (100 + dx, 200 + dy)
                self.assertEqual(self.app.target, expected)
                self.app.desktop.move_to.assert_called_with(*expected)
        self.app.pointer.button.assert_not_called()
        self.assertFalse(self.app.finished)
        self.key(Gdk.KEY_semicolon)
        self.app.desktop.move_to.assert_called_with(*expected)

    def test_held_arrow_accelerates_linearly_until_release(self):
        self.locate()
        x, y = map(round, self.app.target)
        with patch('time.monotonic', return_value=10) as clock, \
                patch('mousemaster_linux.app.GLib.timeout_add', return_value=123) as timer, \
                patch('mousemaster_linux.app.GLib.source_remove') as remove:
            self.app._key(None, Gdk.KEY_Right, 114, Gdk.ModifierType(0))
            self.assertEqual(self.app.target, (x + 1, y))
            timer.assert_called_once()
            tick = timer.call_args.args[1]
            # OS key repeat must neither add steps nor restart acceleration.
            self.app._key(None, Gdk.KEY_Right, 114, Gdk.ModifierType(0))
            timer.assert_called_once()
            for now, distance in ((10.1, 0), (10.7, 40), (11.2, 140), (11.7, 300)):
                clock.return_value = now
                self.assertTrue(tick())
                self.assertEqual(self.app.target, (x + 1 + distance, y))
            self.app._release(None, Gdk.KEY_Right, 114, Gdk.ModifierType(0))
            remove.assert_called_once_with(123)
            clock.return_value = 12
            self.assertFalse(tick())
            self.assertEqual(self.app.target, (x + 301, y))
        self.assertNotIn(114, self.app.keycodes)
        self.app.pointer.button.assert_not_called()

    def test_motion_stops_on_reselection_click_exit_focus_loss_or_monitor_change(self):
        for action in ('reselect', 'click', 'exit', 'focus', 'monitor'):
            with self.subTest(action=action):
                self.setUp()
                self.locate()
                with patch('mousemaster_linux.app.GLib.timeout_add', return_value=123), \
                        patch('mousemaster_linux.app.GLib.source_remove') as remove:
                    self.app._key(None, Gdk.KEY_Right, 114, Gdk.ModifierType(0))
                    if action == 'reselect':
                        self.key(Gdk.KEY_f)
                    elif action == 'click':
                        self.key(Gdk.KEY_semicolon)
                    elif action == 'exit':
                        self.key(Gdk.KEY_Escape)
                    elif action == 'focus':
                        self.app.window.is_active.return_value = False
                        self.app._focus_changed(self.app.window, None)
                    else:
                        self.app.monitors = [{}, {}]
                        with patch.object(self.app, '_show_monitor'):
                            self.key(Gdk.KEY_Tab)
                    remove.assert_called_once_with(123)
                    point = self.app.target
                    self.assertFalse(self.app._move_held_arrow())
                    self.assertEqual(self.app.target, point)

    def test_arrow_motion_stays_inside_current_monitor_with_negative_origin(self):
        self.app.bounds = Rect(-1200, -800, 1200, 800)
        for keyval, point in ((Gdk.KEY_Left, (-1200, -400)),
                              (Gdk.KEY_Right, (-1, -400)),
                              (Gdk.KEY_Up, (-600, -800)),
                              (Gdk.KEY_Down, (-600, -1))):
            with self.subTest(key=keyval), patch('time.monotonic', return_value=10) as clock:
                self.app.target = point
                self.app._key(None, keyval, keyval, Gdk.ModifierType(0))
                try:
                    self.assertEqual(self.app.target, point)
                    clock.return_value = 20
                    self.app._move_held_arrow()
                    self.assertEqual(self.app.target, point)
                finally:
                    self.app._release(None, keyval, keyval, Gdk.ModifierType(0))

    def test_arrows_do_not_move_during_coarse_or_fine_selection(self):
        for fine in (False, True):
            if fine:
                self.type_label(self.app.selection.session.hints[7].label)
            for keyval in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down):
                self.key(keyval)
            self.app.desktop.move_to.assert_not_called()
            self.assertIsNone(self.app.motion_timer)
            self.assertIsNone(self.app.target)

    def test_new_direction_resets_acceleration_without_diagonal_motion(self):
        self.locate()
        self.app.target = (400, 400)
        with patch('time.monotonic', return_value=10) as clock:
            self.app._key(None, Gdk.KEY_Right, 114, Gdk.ModifierType(0))
            clock.return_value = 11.2
            self.app._move_held_arrow()
            x, y = self.app.target
            self.app._key(None, Gdk.KEY_Up, 111, Gdk.ModifierType(0))
            self.app._release(None, Gdk.KEY_Right, 114, Gdk.ModifierType(0))
            clock.return_value = 11.9
            self.app._move_held_arrow()
            self.assertEqual(self.app.target, (x, y - 41))
            self.app._release(None, Gdk.KEY_Up, 111, Gdk.ModifierType(0))

    def test_motion_failure_closes_overlay_without_changing_target(self):
        self.locate()
        with patch('time.monotonic', return_value=10) as clock:
            self.app._key(None, Gdk.KEY_Right, 114, Gdk.ModifierType(0))
            point = self.app.target
            self.app.desktop.move_to.side_effect = RuntimeError('IPC unavailable')
            self.app.fail = ClickApp.fail.__get__(self.app)
            clock.return_value = 10.7
            with patch('sys.stderr'):
                self.assertFalse(self.app._move_held_arrow())
            self.assertEqual(self.app.target, point)
            self.assertTrue(self.app.finished)
            self.assertIsNone(self.app.motion_timer)

    def test_click_waits_for_key_release_before_relinquishing_focus(self):
        self.locate()
        self.app._key(None, Gdk.KEY_semicolon, 47, Gdk.ModifierType(0))
        self.app.pointer.button.assert_not_called()
        self.app._release(None, Gdk.KEY_semicolon, 47, Gdk.ModifierType(0))
        self.assertEqual(self.app.pointer.button.call_count, 2)

    def test_semicolon_clicks_once_and_keeps_mode_active(self):
        self.locate()
        self.key(Gdk.KEY_semicolon)
        self.assertEqual(self.app.pointer.button.call_args_list, [
            (('left', True),), (('left', False),)])
        self.assertFalse(self.app.finished)
        self.app.window.destroy.assert_not_called()

    def test_two_semicolons_produce_two_independent_clicks(self):
        self.locate()
        self.key(Gdk.KEY_semicolon)
        self.key(Gdk.KEY_semicolon)
        self.assertEqual(self.app.pointer.button.call_count, 4)

    def test_right_and_middle_are_available_without_relaunch(self):
        self.locate()
        self.key(Gdk.KEY_apostrophe)
        self.key(Gdk.KEY_Shift_R)
        self.assertEqual(self.app.pointer.button.call_args_list, [
            (('right', True),), (('right', False),),
            (('middle', True),), (('middle', False),)])

    def test_j_k_l_select_left_middle_and_right_clicks(self):
        self.locate()
        self.key(Gdk.KEY_j)
        self.key(Gdk.KEY_k)
        self.key(Gdk.KEY_l)
        self.assertEqual(self.app.pointer.button.call_args_list, [
            (('left', True),), (('left', False),),
            (('middle', True),), (('middle', False),),
            (('right', True),), (('right', False),),
        ])

    def test_repeating_j_produces_two_clicks(self):
        self.locate()
        self.key(Gdk.KEY_j)
        self.key(Gdk.KEY_j)
        self.assertEqual(self.app.pointer.button.call_count, 4)

    def test_period_left_clicks_and_exits(self):
        self.locate()
        self.key(Gdk.KEY_period)
        self.assertEqual(self.app.pointer.button.call_count, 2)
        self.assertTrue(self.app.finished)
        self.assertIsNone(self.app.window)

    def test_f_returns_to_hints_without_clicking(self):
        self.locate()
        self.key(Gdk.KEY_f)
        self.assertIsNone(self.app.target)
        self.assertFalse(self.app.selection.fine)
        self.assertEqual(self.app.selection.session.prefix, '')
        self.app.pointer.button.assert_not_called()

    def test_reselect_keeps_the_window_mapped_without_frame_callbacks(self):
        self.locate()
        window = self.app.window
        self.key(Gdk.KEY_f)
        self.assertIs(self.app.window, window)
        self.assertIsNone(self.app.target)
        window.destroy.assert_not_called()
        window.set_visible.assert_not_called()
        window.get_frame_clock.assert_not_called()

    def test_q_and_p_exit_only_in_normal_mode(self):
        for keyval in (Gdk.KEY_q, Gdk.KEY_p):
            with self.subTest(key=keyval):
                self.setUp()
                self.locate()
                self.key(keyval)
                self.assertTrue(self.app.finished)
                self.app.pointer.button.assert_not_called()

    def test_click_keys_do_nothing_during_hint_input(self):
        self.key(Gdk.KEY_semicolon)
        self.key(Gdk.KEY_apostrophe)
        self.key(Gdk.KEY_period)
        self.app.pointer.button.assert_not_called()
        self.assertFalse(self.app.finished)

    def test_lost_keyboard_focus_closes_overlay(self):
        window = self.app.window
        window.is_active.return_value = False
        self.app._cancel_if_unfocused(window)
        self.assertTrue(self.app.finished)
        window.destroy.assert_called_once()

    def test_focus_restored_after_click_does_not_exit(self):
        window = self.app.window
        window.is_active.return_value = False
        with patch('mousemaster_linux.app.GLib.timeout_add') as timer:
            self.app._focus_changed(window, None)
        self.assertFalse(self.app.finished)
        delay, callback, target = timer.call_args.args
        self.assertEqual(delay, 150)
        window.is_active.return_value = True
        callback(target)
        self.assertFalse(self.app.finished)
        window.destroy.assert_not_called()

    def test_old_monitor_focus_callback_does_not_close_new_overlay(self):
        old_window = self.app.window
        old_window.is_active.return_value = False
        self.app.window = Mock()
        self.app._cancel_if_unfocused(old_window)
        self.assertFalse(self.app.finished)
        self.app.window.destroy.assert_not_called()


if __name__ == '__main__':
    unittest.main()
