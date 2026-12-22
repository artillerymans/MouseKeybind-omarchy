"""Hyprland global activation binding helpers."""
from __future__ import annotations

import json
import fcntl
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import time


DEFAULT_ACTIVATION_KEY = 'SUPER + B'
DOUBLE_SUPER_KEY = 'SUPER + SUPER_L'
ACTIVATION_DESCRIPTION = 'MouseKeybind-omarchy'
SUPER_DOUBLE_WINDOW = 0.45
MODIFIERS = ('CTRL', 'ALT', 'SHIFT', 'SUPER')


def normalize_hotkey(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError('hotkey must be a string')
    parts = [part.strip().upper() for part in value.split('+')]
    if not parts or any(not part for part in parts):
        raise ValueError('hotkey cannot be empty')
    key = parts[-1]
    modifiers = parts[:-1]
    if any(modifier not in MODIFIERS for modifier in modifiers):
        raise ValueError('hotkey has an unsupported modifier')
    if len(set(modifiers)) != len(modifiers):
        raise ValueError('hotkey repeats a modifier')
    if not key.replace('_', '').isalnum():
        raise ValueError('hotkey has an unsupported key')
    if key in MODIFIERS:
        raise ValueError('hotkey needs a physical key')
    return ' + '.join((*modifiers, key))


def display_hotkey(value: str) -> str:
    value = normalize_hotkey(value)
    if value == DOUBLE_SUPER_KEY:
        return '双击 Super'
    labels = {'CTRL': 'Ctrl', 'ALT': 'Alt', 'SHIFT': 'Shift', 'SUPER': 'Super'}
    return ' + '.join(labels.get(part, part.replace('_', ' ').title()) for part in value.split(' + '))


def executable_command() -> str:
    executable = shutil.which('mousekeybind-omarchy')
    if executable is None:
        executable = Path(__file__).resolve().parent.parent / 'bin' / 'mousekeybind-omarchy'
    return shlex.quote(str(executable))


def register_activation_binding(value: str, previous: str | None = None) -> None:
    value = normalize_hotkey(value)
    commands = []
    if previous:
        previous = normalize_hotkey(previous)
        if previous != value or value == DOUBLE_SUPER_KEY:
            commands.append(f'hl.unbind({json.dumps(previous)})')
    command = f'{executable_command()} --activate'
    if value == DOUBLE_SUPER_KEY:
        commands.append('hl.unbind("SUPER + SUPER_L")')
        command = f'{executable_command()} --super-press'
        commands.extend([
            f'o.rebind("code:125", {json.dumps(ACTIVATION_DESCRIPTION)}, {json.dumps(command)}, '
            '{ release = true, non_consuming = true })',
            f'o.rebind("code:126", {json.dumps(ACTIVATION_DESCRIPTION)}, {json.dumps(command)}, '
            '{ release = true, non_consuming = true })',
        ])
    else:
        commands.extend([
            'hl.unbind("SUPER + SUPER_L")',
            'hl.unbind("code:125")',
            'hl.unbind("code:126")',
        ])
        commands.append(
            f'o.rebind({json.dumps(value)}, {json.dumps(ACTIVATION_DESCRIPTION)}, {json.dumps(command)})'
        )
    result = subprocess.run(
        ['hyprctl', 'eval', '; '.join(commands)],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip() or 'Hyprland 未接受快捷键绑定'
        raise RuntimeError(message)


def handle_super_press() -> None:
    runtime = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp'))
    marker = runtime / 'mousekeybind-omarchy.super-press'
    lock_path = runtime / 'mousekeybind-omarchy.super-press.lock'
    runtime.mkdir(parents=True, exist_ok=True)
    now = time.monotonic()
    launch = False
    with lock_path.open('a+', encoding='utf-8') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            try:
                previous = float(marker.read_text(encoding='ascii'))
            except (FileNotFoundError, ValueError):
                previous = 0.0
            if now - previous <= SUPER_DOUBLE_WINDOW:
                launch = True
                marker.unlink(missing_ok=True)
            else:
                marker.write_text(f'{now:.9f}', encoding='ascii')
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
    if launch:
        executable = shutil.which('mousekeybind-omarchy')
        if executable is None:
            executable = str(Path(__file__).resolve().parent.parent / 'bin' / 'mousekeybind-omarchy')
        subprocess.Popen([executable, '--activate'], start_new_session=True)


def register_overlay_layer_rule() -> None:
    lua = (
        'hl.layer_rule({ match = { namespace = "^mousekeybind-omarchy$" }, '
        'blur = false, ignore_alpha = 1 })'
    )
    result = subprocess.run(
        ['hyprctl', 'eval', lua],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip() or 'Hyprland 未接受选择层规则'
        raise RuntimeError(message)
