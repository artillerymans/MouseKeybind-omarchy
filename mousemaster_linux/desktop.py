"""Small, checked Hyprland IPC adapter; never invokes a shell."""
import json
import math
import subprocess


def logical_rect(monitor):
    width, height = monitor['width'], monitor['height']
    if monitor.get('transform', 0) % 2:
        width, height = height, width
    scale = monitor.get('scale', 1)
    if scale <= 0:
        raise ValueError('Invalid output scale')
    return (monitor['x'], monitor['y'], round(width / scale), round(height / scale))


class Desktop:
    def _run(self, *args):
        result = subprocess.run(['hyprctl', *args], capture_output=True, text=True, timeout=3, check=True)
        return result.stdout.strip()

    def monitors(self):
        return [m for m in json.loads(self._run('monitors', '-j'))
                if not m.get('disabled') and m.get('mirrorOf', 'none') in ('none', '')]

    def cursor(self):
        pos = json.loads(self._run('cursorpos', '-j'))
        return pos['x'], pos['y']

    def move_to(self, x, y):
        if not all(math.isfinite(v) for v in (x, y)):
            raise ValueError('Coordinates must be finite')
        result = self._run('dispatch', f'hl.dsp.cursor.move({{x = {round(x)}, y = {round(y)}}})')
        if result != 'ok':
            raise RuntimeError(f'Hyprland rejected cursor movement: {result}')
