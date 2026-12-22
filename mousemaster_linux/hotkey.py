"""Hyprland global activation binding helpers."""
from __future__ import annotations

import json
from pathlib import Path
import shlex
import shutil
import subprocess


DEFAULT_ACTIVATION_KEY = 'SUPER + SUPER_L'
ACTIVATION_DESCRIPTION = 'MouseKeybind-omarchy'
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
    if value == DEFAULT_ACTIVATION_KEY:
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
        if previous != value:
            commands.append(f'hl.unbind({json.dumps(previous)})')
    command = f'{executable_command()} --activate'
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
