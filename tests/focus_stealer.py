"""Temporary competing layer to exercise genuine compositor keyboard focus loss."""
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Gtk4LayerShell', '1.0')
from gi.repository import GLib, Gtk, Gtk4LayerShell as Layer

Gtk.init()
loop = GLib.MainLoop()
window = Gtk.Window(title='MouseKeybind focus-loss fixture')
Layer.init_for_window(window)
Layer.set_namespace(window, 'mousekeybind-test-focus')
Layer.set_layer(window, Layer.Layer.OVERLAY)
Layer.set_keyboard_mode(window, Layer.KeyboardMode.EXCLUSIVE)
window.set_default_size(40, 40)
window.present()
GLib.timeout_add_seconds(4, lambda: loop.quit() or False)
try:
    loop.run()
finally:
    window.destroy()
