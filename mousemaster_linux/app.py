"""GTK4 layer-shell targeting and explicit keyboard clicks until user exits."""
import fcntl
import os
from pathlib import Path
import signal
import sys
import time

import cairo
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
gi.require_version('Gtk4LayerShell', '1.0')
from gi.repository import Gdk, GLib, Gtk, Gtk4LayerShell as Layer

from .config import load_config
from .control import control_server, request_stop
from .desktop import logical_rect
from .hotkey import register_overlay_layer_rule
from .model import Rect
from .overlay import draw_overlay
from .selection import Selection
from .surface import SurfaceCommit


NUDGE_KEYS = {
    Gdk.KEY_Left: (-1, 0), Gdk.KEY_Right: (1, 0),
    Gdk.KEY_Up: (0, -1), Gdk.KEY_Down: (0, 1),
}


class ClickApp:
    def __init__(self, desktop, pointer, monitors, args):
        self.desktop, self.pointer, self.monitors, self.args = desktop, pointer, monitors, args
        self.settings = load_config()
        self.loop = GLib.MainLoop()
        self.window = None
        self.finished = False
        self.result = 0
        self.index = next((i for i, m in enumerate(monitors) if m['name'] == args.monitor),
                          next((i for i, m in enumerate(monitors) if m.get('focused')), 0))
        self.keycodes = set()
        self.pending_clicks = {}
        self.tap_buttons = {}
        self.tap_pending = None
        self.tap_timer = None
        self.motion = None
        self.motion_timer = None
        self.timer = None
        self.target = None
        self.busy = False
        self.commit_surface = SurfaceCommit()

    def run(self):
        runtime = Path(os.environ['XDG_RUNTIME_DIR'])
        lock_path = runtime / 'mousekeybind-omarchy.lock'
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'r+') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                if request_stop():
                    return 0
                print('mousekeybind-omarchy: 选择器正在启动；请再次运行以关闭', file=sys.stderr)
                return 1
            with control_server() as control:
                watch = GLib.io_add_watch(control, GLib.IO_IN, self._control_ready)
                try:
                    try:
                        register_overlay_layer_rule()
                    except RuntimeError as exc:
                        print(f'mousekeybind-omarchy: 选择层透明规则未注册：{exc}', file=sys.stderr, flush=True)
                    css = Gtk.CssProvider()
                    css.load_from_data(
                        b'window.mousekeybind-overlay, window.background.mousekeybind-overlay, '
                        b'window.mousekeybind-overlay > * { '
                        b'background: none; background-color: rgba(0, 0, 0, 0); box-shadow: none; }'
                    )
                    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
                    self._show_monitor()
                    self._reset_timeout()
                    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self.cancel)
                    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, self.cancel)
                    self.loop.run()
                finally:
                    GLib.source_remove(watch)
                    if self.window:
                        self.window.destroy()
        return self.result

    def _control_ready(self, control, condition):
        try:
            message, address = control.recvfrom(64)
        except BlockingIOError:
            return GLib.SOURCE_CONTINUE
        if message == b'quit':
            self.cancel()
            try:
                control.sendto(b'ok', address)
            except OSError:
                pass  # The requester may have gone away; still close the overlay.
        return GLib.SOURCE_CONTINUE

    def _reset_timeout(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
        seconds = self.args.timeout if self.args.timeout is not None else self.settings.idle_timeout
        if seconds > 0:
            self.timer = GLib.timeout_add(max(1, round(seconds * 1000)), self.cancel)

    def _show_monitor(self):
        if self.window:
            self.window.destroy()
            self.window = None
            Gdk.Display.get_default().sync()
        monitor = self.monitors[self.index]
        self.bounds = Rect(*logical_rect(monitor))
        self.selection = Selection(self.bounds, self.settings.columns, self.settings.rows, self.settings.alphabet)
        self.target = None
        outputs = Gdk.Display.get_default().get_monitors()
        output = next((outputs.get_item(i) for i in range(outputs.get_n_items())
                       if outputs.get_item(i).get_connector() == monitor['name']), None)
        if output is None:
            raise RuntimeError('显示器已断开；请重新打开选择器')
        window = Gtk.Window(title='MouseKeybind-omarchy — 点击')
        self.window = window
        window.add_css_class('mousekeybind-overlay')
        window.set_decorated(False)
        Layer.init_for_window(window)
        Layer.set_namespace(window, 'mousekeybind-omarchy')
        Layer.set_layer(window, Layer.Layer.OVERLAY)
        Layer.set_monitor(window, output)
        Layer.set_exclusive_zone(window, -1)
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(window, edge, True)
        Layer.set_keyboard_mode(window, Layer.KeyboardMode.EXCLUSIVE)
        area = Gtk.DrawingArea()
        area.set_draw_func(self._draw)
        window.set_child(area)
        self.area = area
        controller = Gtk.EventControllerKey()
        controller.connect('key-pressed', self._key)
        controller.connect('key-released', self._release)
        window.add_controller(controller)
        window.connect('close-request', lambda *_: self.cancel())
        window.connect('notify::is-active', self._focus_changed)
        window.connect('map', self._configure_surface)
        window.present()
        # Also fail open if the compositor never grants keyboard focus on map.
        GLib.timeout_add(1000, self._cancel_if_unfocused, window)
        print(f'ready: {monitor["name"]}', flush=True)

    def _configure_surface(self, window):
        surface = window.get_surface()
        surface.set_opaque_region(cairo.Region())
        surface.set_input_region(cairo.Region())

    def _focus_changed(self, window, _property):
        if not window.is_active():
            self._stop_motion()
            # Button delivery briefly hands focus to the recipient. Allow queued
            # leave/enter events to settle before deciding that control was lost.
            GLib.timeout_add(150, self._cancel_if_unfocused, window)

    def _cancel_if_unfocused(self, window):
        if not self.finished and self.window is window and not window.is_active():
            print('cancelled: keyboard focus lost', flush=True)
            self.cancel()
        return GLib.SOURCE_REMOVE


    def _release(self, controller, keyval, keycode, state):
        self.keycodes.discard(keycode)
        if self.motion is not None and self.motion[0] == keycode:
            self._stop_motion()
        tap_button = self.tap_buttons.pop(keycode, None)
        if tap_button is not None and not self.finished:
            self._queue_tap(tap_button)
        action = self.pending_clicks.pop(keycode, None)
        if action is not None and not self.finished:
            try:
                self.click(*action)
            except Exception as exc:
                self.fail(exc)

    def _key(self, controller, keyval, keycode, state):
        if self.finished or keycode in self.keycodes:
            return True
        self.keycodes.add(keycode)
        self._reset_timeout()
        try:
            if keyval == Gdk.KEY_Escape:
                self.cancel()
            elif self.busy:
                return True
            elif keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
                self._stop_motion()
                self.index = (self.index + (-1 if state & Gdk.ModifierType.SHIFT_MASK else 1)) % len(self.monitors)
                self._show_monitor()
            elif self.target is not None:
                self._normal_key(keyval, keycode)
            elif keyval == Gdk.KEY_BackSpace:
                self.selection.back()
            elif keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                # No accidental screen-center click before a coarse selection.
                if self.selection.fine:
                    self.locate(self.selection.center)
            elif not state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK):
                char = chr(Gdk.keyval_to_unicode(keyval)).lower()
                if self.selection.precision and Gdk.KEY_KP_1 <= keyval <= Gdk.KEY_KP_9:
                    char = str(keyval - Gdk.KEY_KP_1 + 1)
                if char in self.selection.session.alphabet:
                    point = self.selection.type(char, refine=bool(state & Gdk.ModifierType.SHIFT_MASK))
                    if point is not None:
                        self.locate(point)
            if not self.finished:
                self.area.queue_draw()
        except Exception as exc:
            self.fail(exc)
        return True

    def _normal_key(self, keyval, keycode):
        if keyval in NUDGE_KEYS:
            self._stop_motion()
            dx, dy = NUDGE_KEYS[keyval]
            # Match Desktop's integer cursor coordinates before adding a step.
            x, y = map(round, self.target)
            self._move_target(x + dx, y + dy)
            self.motion = (keycode, dx, dy, time.monotonic(), self.target)
            self.motion_timer = GLib.timeout_add(16, self._move_held_arrow)
        elif keyval in (Gdk.KEY_q, Gdk.KEY_p):
            self.cancel()
        elif keyval == Gdk.KEY_f:
            self._stop_motion()
            self.target = None
            self.selection = Selection(self.bounds, self.settings.columns, self.settings.rows, self.settings.alphabet)
        elif keyval in (Gdk.KEY_j, Gdk.KEY_J):
            self.tap_buttons[keycode] = 'left'
        elif keyval in (Gdk.KEY_k, Gdk.KEY_K):
            self.tap_buttons[keycode] = 'middle'
        elif keyval in (Gdk.KEY_l, Gdk.KEY_L):
            self.tap_buttons[keycode] = 'right'
        if keycode in self.pending_clicks or keycode in self.tap_buttons:
            self._stop_motion()

    def _queue_tap(self, button):
        if self.tap_pending is not None:
            if self.tap_pending == button:
                if self.tap_timer is not None:
                    GLib.source_remove(self.tap_timer)
                    self.tap_timer = None
                self.tap_pending = None
                self.click(button, 2, True)
                return
            self._flush_tap()
            if self.finished:
                return
        self.tap_pending = button
        self.tap_timer = GLib.timeout_add(300, self._flush_tap)

    def _flush_tap(self):
        button = self.tap_pending
        self.tap_pending = None
        self.tap_timer = None
        if button is not None and not self.finished:
            self.click(button, 1, True)
        return GLib.SOURCE_REMOVE

    def _stop_motion(self):
        if self.motion_timer is not None:
            GLib.source_remove(self.motion_timer)
            self.motion_timer = None
        self.motion = None

    def _move_target(self, x, y):
        point = self.bounds.pixel_point((x, y))
        if point != self.target:
            self.desktop.move_to(*point)
            self.target = point
            self.area.queue_draw()

    def _move_held_arrow(self):
        if self.motion is None:
            return GLib.SOURCE_REMOVE
        _, dx, dy, started, origin = self.motion
        # A short tap stays at one pixel. Then v(t) = 20 + 240*t px/s;
        # integrate elapsed time, independent of keyboard repeat/frame rate.
        elapsed = max(0, time.monotonic() - started - .2)
        distance = round(20 * elapsed + 120 * elapsed * elapsed)
        point = (origin[0] + dx * distance, origin[1] + dy * distance)
        try:
            self._move_target(*point)
            self._reset_timeout()
        except Exception as exc:
            self._stop_motion()
            self.fail(exc)
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    def fail(self, exc):
        print(f'mousekeybind-omarchy: {exc}', file=sys.stderr, flush=True)
        self.result = 1
        self.cancel()

    def cancel(self):
        self._stop_motion()
        if self.tap_timer is not None:
            GLib.source_remove(self.tap_timer)
            self.tap_timer = None
        self.tap_pending = None
        self.tap_buttons.clear()
        self.finished = True
        if self.window:
            self.window.destroy()
            self.window = None
        self.loop.quit()
        return GLib.SOURCE_REMOVE

    def locate(self, point):
        point = self.bounds.pixel_point(point)
        self.desktop.move_to(*point)
        self.target = point
        print(f'located: {round(point[0])},{round(point[1])}', flush=True)

    def click(self, button, count=1, exit_after=False):
        if self.finished or self.busy or self.target is None:
            return
        self._stop_motion()
        self.busy = True
        point = self.target
        self._send_click(button, count, point, exit_after)

    def _deliver_button(self, button, point):
        # Hyprland routes pointers to EXCLUSIVE layers even with an empty input region.
        # Relinquish the grab for this pair synchronously, with no timer gap.
        display = Gdk.Display.get_default()
        Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.NONE)
        self.commit_surface(self.window.get_surface())
        display.sync()
        try:
            self.desktop.move_to(*point)
            self.pointer.button(button, True)
            self.pointer.sync()
            self.pointer.button(button, False)
            self.pointer.sync()
        finally:
            Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.EXCLUSIVE)
            self.commit_surface(self.window.get_surface())
            display.sync()

    def _send_click(self, button, remaining, point, exit_after):
        if self.finished:
            return GLib.SOURCE_REMOVE
        try:
            self._deliver_button(button, point)
            print(f'clicked: {button} {round(point[0])},{round(point[1])}', flush=True)
            if remaining > 1:
                GLib.timeout_add(100, self._send_click, button, remaining - 1, point, exit_after)
            else:
                self.busy = False
                if exit_after:
                    self.cancel()
        except Exception as exc:
            self.fail(exc)
        return GLib.SOURCE_REMOVE

    def _draw(self, area, cr, width, height):
        draw_overlay(cr, width, height, self.bounds, self.selection, self.target,
                     self.settings, self.args)
