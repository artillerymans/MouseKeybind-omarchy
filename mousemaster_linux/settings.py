"""Neumorphic GTK4 settings window for the global activation key."""
from __future__ import annotations

import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
from gi.repository import Gdk, GLib, Gtk

from .config import Settings, load_config, save_config
from .hotkey import display_hotkey, normalize_hotkey, register_activation_binding


KEY_NAMES = {
    'BackSpace': 'BACKSPACE',
    'Delete': 'DELETE',
    'Down': 'DOWN',
    'End': 'END',
    'Escape': 'ESCAPE',
    'Home': 'HOME',
    'Insert': 'INSERT',
    'Left': 'LEFT',
    'Page_Down': 'PAGEDOWN',
    'Page_Up': 'PAGEUP',
    'Return': 'RETURN',
    'Right': 'RIGHT',
    'space': 'SPACE',
    'Tab': 'TAB',
    'Up': 'UP',
    'KP_Enter': 'KP_ENTER',
    'Super_L': 'SUPER_L',
    'Super_R': 'SUPER_R',
}


class SettingsWindow:
    def __init__(self):
        self.settings = load_config()
        self.binding = self.settings.activation_key
        self.capturing = False
        self.pending_super = None
        self.pending_timer = None
        self.loop = GLib.MainLoop()
        self.window = None
        self.key_label = None
        self.raw_label = None
        self.status_label = None
        self.record_button = None

    def run(self):
        Gtk.init()
        self._build()
        self.window.present()
        self.loop.run()
        return 0

    def _build(self):
        provider = Gtk.CssProvider()
        provider.load_from_data(self._css().encode('utf-8'))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.window = Gtk.Window(title='MouseKeybind 设置')
        self.window.add_css_class('settings-window')
        self.window.set_default_size(720, 500)
        self.window.set_resizable(False)
        self.window.connect('close-request', self._close_request)

        controller = Gtk.EventControllerKey()
        controller.connect('key-pressed', self._key_pressed)
        self.window.add_controller(controller)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_margin_top(34)
        outer.set_margin_bottom(30)
        outer.set_margin_start(38)
        outer.set_margin_end(38)
        self.window.set_child(outer)

        eyebrow = Gtk.Label(label='MOUSEKEYBIND / 控制中心')
        eyebrow.add_css_class('eyebrow')
        eyebrow.set_xalign(0)
        outer.append(eyebrow)

        title = Gtk.Label(label='唤起设置')
        title.add_css_class('title')
        title.set_xalign(0)
        outer.append(title)

        subtitle = Gtk.Label(label='设置一个全局按键，快速打开区域选择器。')
        subtitle.add_css_class('subtitle')
        subtitle.set_xalign(0)
        outer.append(subtitle)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        card.add_css_class('raised-card')
        card.set_margin_top(28)
        card.set_margin_bottom(22)
        card.set_margin_start(4)
        card.set_margin_end(4)
        card.set_margin_top(28)
        outer.append(card)

        heading_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        card.append(heading_row)
        heading = Gtk.Label(label='全局唤起键')
        heading.add_css_class('card-heading')
        heading.set_xalign(0)
        heading_row.append(heading)
        scope = Gtk.Label(label='Hyprland / Wayland')
        scope.add_css_class('scope')
        scope.set_hexpand(True)
        scope.set_xalign(1)
        heading_row.append(scope)

        description = Gtk.Label(label='快速按下两次设定的按键，选择区域会立即出现在当前屏幕。')
        description.add_css_class('card-description')
        description.set_wrap(True)
        description.set_xalign(0)
        card.append(description)

        binding_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        card.append(binding_row)

        key_surface = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        key_surface.add_css_class('inset-surface')
        key_surface.set_hexpand(True)
        binding_row.append(key_surface)
        self.key_label = Gtk.Label()
        self.key_label.add_css_class('key-label')
        self.key_label.set_xalign(0)
        key_surface.append(self.key_label)
        self.raw_label = Gtk.Label()
        self.raw_label.add_css_class('raw-label')
        self.raw_label.set_xalign(0)
        key_surface.append(self.raw_label)

        self.record_button = Gtk.Button(label='录入按键')
        self.record_button.add_css_class('record-button')
        self.record_button.connect('clicked', self._start_capture)
        binding_row.append(self.record_button)

        hint = Gtk.Label(label='默认按键为 Super + B。录入时按下一个组合键，或连续按两次同一个修饰键。')
        hint.add_css_class('hint')
        hint.set_wrap(True)
        hint.set_xalign(0)
        card.append(hint)

        self.status_label = Gtk.Label()
        self.status_label.add_css_class('status')
        self.status_label.set_xalign(0)
        card.append(self.status_label)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        actions.set_halign(Gtk.Align.END)
        outer.append(actions)
        cancel = Gtk.Button(label='取消')
        cancel.add_css_class('cancel-button')
        cancel.connect('clicked', lambda *_: self._close())
        actions.append(cancel)
        save = Gtk.Button(label='保存')
        save.add_css_class('save-button')
        save.connect('clicked', self._save)
        actions.append(save)

        self._refresh_binding()

    def _css(self):
        return """
        window.settings-window {
            background: #e5e8ed;
            color: #26303b;
        }
        .eyebrow {
            color: #b36a2d;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 1.5px;
        }
        .title {
            margin-top: 8px;
            color: #1f2933;
            font-size: 30px;
            font-weight: 750;
        }
        .subtitle {
            margin-top: 5px;
            color: #66717e;
            font-size: 14px;
        }
        .raised-card {
            padding: 25px;
            border-radius: 22px;
            background: #e5e8ed;
            border: 1px solid #f5f7fa;
            box-shadow: 8px 8px 18px rgba(170, 178, 190, 0.60), -8px -8px 18px rgba(255, 255, 255, 0.90);
        }
        .card-heading {
            color: #283442;
            font-size: 18px;
            font-weight: 700;
        }
        .scope {
            color: #8893a0;
            font-size: 11px;
        }
        .card-description, .hint {
            color: #687483;
            font-size: 13px;
        }
        .inset-surface {
            min-height: 68px;
            padding: 14px 18px;
            border-radius: 14px;
            background: #dfe3e9;
            border: 1px solid #d5d9df;
            box-shadow: inset 4px 4px 9px rgba(170, 178, 190, 0.45), inset -4px -4px 9px rgba(255, 255, 255, 0.75);
        }
        .key-label {
            color: #25313d;
            font-size: 22px;
            font-weight: 700;
        }
        .raw-label {
            color: #8994a0;
            font-size: 11px;
        }
        button.record-button, button.cancel-button, button.save-button {
            min-height: 46px;
            padding: 0 20px;
            border-radius: 13px;
            font-weight: 700;
        }
        button.record-button, button.cancel-button {
            color: #536170;
            background: #e5e8ed;
            border: 1px solid #f5f7fa;
            box-shadow: 5px 5px 10px rgba(170, 178, 190, 0.50), -5px -5px 10px rgba(255, 255, 255, 0.80);
        }
        button.record-button:hover, button.cancel-button:hover {
            background: #edf0f4;
        }
        button.save-button {
            color: #fffaf3;
            background: #bc7130;
            border: 1px solid #cc8649;
            box-shadow: 5px 5px 10px rgba(170, 178, 190, 0.50), -3px -3px 8px rgba(255, 255, 255, 0.65);
        }
        button.save-button:hover {
            background: #c77b38;
        }
        .status {
            color: #b36a2d;
            font-size: 12px;
        }
        """

    def _refresh_binding(self):
        self.key_label.set_label(display_hotkey(self.binding))
        self.raw_label.set_label(self.binding)
        self.status_label.set_label('')

    def _start_capture(self, _button):
        self.capturing = True
        self.pending_super = None
        self._clear_pending_timer()
        self.record_button.set_label('按下组合键…')
        self.status_label.set_label('等待按键输入')
        self.window.grab_focus()

    def _key_pressed(self, _controller, keyval, _keycode, state):
        if not self.capturing:
            return False
        name = Gdk.keyval_name(keyval) or ''
        if name in ('Super_L', 'Super_R'):
            if self.pending_super == name or int(state) & int(Gdk.ModifierType.SUPER_MASK):
                self._set_binding(f'SUPER + {KEY_NAMES[name]}')
            else:
                self.pending_super = name
                self._clear_pending_timer()
                self.pending_timer = GLib.timeout_add(700, self._expire_pending_super)
                self.status_label.set_label('再按一次 Super')
            return True
        key = KEY_NAMES.get(name, name.upper())
        if not key.replace('_', '').isalnum():
            return True
        modifiers = []
        masks = (
            (Gdk.ModifierType.CONTROL_MASK, 'CTRL'),
            (Gdk.ModifierType.ALT_MASK, 'ALT'),
            (Gdk.ModifierType.SHIFT_MASK, 'SHIFT'),
            (Gdk.ModifierType.SUPER_MASK, 'SUPER'),
        )
        state_value = int(state)
        for mask, label in masks:
            if state_value & int(mask):
                modifiers.append(label)
        self._set_binding(normalize_hotkey(' + '.join((*modifiers, key))))
        return True

    def _set_binding(self, value):
        self._clear_pending_timer()
        self.pending_super = None
        self.binding = normalize_hotkey(value)
        self.capturing = False
        self.record_button.set_label('重新录入')
        self.key_label.set_label(display_hotkey(self.binding))
        self.raw_label.set_label(self.binding)
        self.status_label.set_label('按键已录入，可以保存')

    def _expire_pending_super(self):
        self.pending_super = None
        self.pending_timer = None
        if self.capturing:
            self.status_label.set_label('没有完成组合键，请重新录入')
        return GLib.SOURCE_REMOVE

    def _clear_pending_timer(self):
        if self.pending_timer is not None:
            GLib.source_remove(self.pending_timer)
            self.pending_timer = None

    def _save(self, _button):
        try:
            register_activation_binding(self.binding, self.settings.activation_key)
            updated = Settings(
                columns=self.settings.columns,
                rows=self.settings.rows,
                alphabet=self.settings.alphabet,
                font_size=self.settings.font_size,
                idle_timeout=self.settings.idle_timeout,
                activation_key=self.binding,
            )
            save_config(updated)
        except Exception as exc:
            self.status_label.set_label(f'保存失败：{exc}')
            return
        self._close()

    def _close_request(self, *_args):
        self._close()
        return True

    def _close(self):
        self._clear_pending_timer()
        self.loop.quit()
        if self.window:
            self.window.destroy()
