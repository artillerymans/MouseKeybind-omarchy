"""Controlled click recipient used only by desktop_click_test.py."""
import json
import os
import sys
import gi

gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, GLib

Gtk.init()
loop = GLib.MainLoop()
window = Gtk.Window(title='MouseKeybind isolated click test')
window.set_default_size(900, 600)
window.set_decorated(False)  # Receiver coordinates share the compositor client origin.
entry_mode = '--entry' in sys.argv[2:]
area = Gtk.TextView() if entry_mode else Gtk.DrawingArea()
window.set_child(area)


def record(kind, **values):
    with open(sys.argv[1], 'a') as f:
        f.write(json.dumps(dict(kind=kind, **values)) + '\n')


def draw(area, cr, width, height):
    cr.set_source_rgb(.10, .15, .23)
    cr.paint()
    cr.set_source_rgb(.8, .88, 1)
    cr.select_font_face('sans')
    cr.set_font_size(26)
    cr.move_to(40, 70)
    cr.show_text('MouseKeybind: isolated click verification')
    # High-detail light target: exposes opacity regressions hidden by flat backgrounds.
    cr.rectangle(width / 2 - 200, height / 2 - 90, 400, 180)
    dark = os.environ.get('MOUSEKEYBIND_TEST_DARK') == '1'
    cr.set_source_rgb(*((.12, .15, .20) if dark else (.95, .96, .98)))
    cr.fill()
    cr.set_source_rgb(*((.90, .94, .98) if dark else (.12, .18, .26)))
    cr.set_font_size(17)
    cr.move_to(width / 2 - 175, height / 2 - 55)
    cr.show_text('Keep the target visible')
    for i, label in enumerate(('Cancel', 'Apply', 'Done')):
        x = width / 2 - 175 + i * 115
        cr.rectangle(x, height / 2 - 18, 100, 36)
        cr.set_source_rgb(.30, .48, .68)
        cr.set_line_width(1)
        cr.stroke()
        cr.set_source_rgb(*((.90, .94, .98) if dark else (.12, .18, .26)))
        cr.move_to(x + 16, height / 2 + 5)
        cr.show_text(label)


if not entry_mode:
    area.set_draw_func(draw)
else:
    area.get_buffer().connect('changed', lambda b: record('text', text=b.get_text(*b.get_bounds(), True)))
gesture = Gtk.GestureClick()
gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
gesture.set_button(0)
gesture.connect('pressed', lambda g, n, x, y: record('pressed', button=g.get_current_button(), count=n, x=x, y=y))
gesture.connect('released', lambda g, n, x, y: record('released', button=g.get_current_button(), count=n, x=x, y=y))
area.add_controller(gesture)
keys = Gtk.EventControllerKey()
keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
keys.connect('key-pressed', lambda c, val, code, state: record('key', keyval=val) or False)
window.add_controller(keys)
window.connect('close-request', lambda *_: loop.quit())
GLib.timeout_add_seconds(45, lambda: loop.quit() or False)
window.present()
loop.run()
