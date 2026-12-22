"""CLI for the click-only MouseKeybind-omarchy application."""
import argparse
import math
import os
import sys

from . import __version__


def positive_float(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError('must be a finite positive number')
    return number


def main():
    parser = argparse.ArgumentParser(description='用键盘标签定位并点击 — Hyprland / Wayland')
    parser.add_argument('--version', action='version', version=__version__)
    parser.add_argument('--button', choices=['left', 'right', 'middle'], default='left', help='定位后 Enter 使用的鼠标按键，默认 left')
    parser.add_argument('--double', action='store_true', help='定位后 Enter 执行双击；标签只定位，不自动点击')
    parser.add_argument('--timeout', type=positive_float, default=None, help='无操作自动取消秒数，默认读取配置（120 秒）')
    parser.add_argument('--monitor', help='指定输出名称；默认当前屏幕')
    parser.add_argument('--doctor', action='store_true', help='只检查环境，不移动或点击鼠标')
    parser.add_argument('--quit', action='store_true', help='关闭当前选择器，不依赖浮窗键盘焦点')
    parser.add_argument('--settings', action='store_true', help='打开全局唤起键设置页面')
    parser.add_argument('--activate', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--super-press', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.super_press:
            from .hotkey import handle_super_press
            handle_super_press()
            return 0
        if args.settings:
            from .settings import SettingsWindow
            return SettingsWindow().run()
        from .control import request_stop
        if args.quit or not args.doctor:
            stopped = request_stop()
            if args.quit or stopped:
                print('closed: selector' if stopped else '没有正在运行的选择器')
                return 0
        if not os.environ.get('WAYLAND_DISPLAY') or not os.environ.get('HYPRLAND_INSTANCE_SIGNATURE'):
            raise RuntimeError('需要在 Hyprland 的 Wayland 桌面会话中运行')
        # GI resolves Gtk before layer-shell's interposition unless preloaded.
        if 'libgtk4-layer-shell' not in os.environ.get('LD_PRELOAD', ''):
            import ctypes.util
            library = ctypes.util.find_library('gtk4-layer-shell')
            if not library:
                raise RuntimeError('缺少 gtk4-layer-shell 软件包')
            env = dict(os.environ, GDK_BACKEND='wayland')
            env['LD_PRELOAD'] = library + (' ' + env['LD_PRELOAD'] if env.get('LD_PRELOAD') else '')
            os.execve(sys.executable, [sys.executable, '-m', 'mousemaster_linux', *sys.argv[1:]], env)
        os.environ['GDK_BACKEND'] = 'wayland'
        import gi
        gi.require_version('Gtk4LayerShell', '1.0')
        from gi.repository import Gtk4LayerShell
        gi.require_version('Gtk', '4.0')
        from gi.repository import Gtk
        Gtk.init()
        if not Gtk4LayerShell.is_supported():
            raise RuntimeError('当前合成器不支持 layer-shell')
        from .desktop import Desktop
        from .pointer import Pointer
        desktop = Desktop()
        monitors = desktop.monitors()
        if not monitors:
            raise RuntimeError('没有可用屏幕')
        if args.monitor and args.monitor not in [m['name'] for m in monitors]:
            raise RuntimeError(f'找不到屏幕 {args.monitor}')
        if not args.doctor:
            from .config import load_config
            from .hotkey import register_activation_binding
            try:
                register_activation_binding(load_config().activation_key)
            except RuntimeError as exc:
                print(f'mousekeybind-omarchy: 全局唤起键未注册：{exc}', file=sys.stderr)
        with Pointer() as pointer:
            if args.doctor:
                print('OK: Hyprland IPC / GTK4 layer-shell / Wayland virtual-pointer')
                print('Outputs: ' + ', '.join(m['name'] for m in monitors))
                return 0
            from .app import ClickApp
            return ClickApp(desktop, pointer, monitors, args).run()
    except (ImportError, ValueError, OSError, RuntimeError) as exc:
        print(f'mousekeybind-omarchy: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
