"""Opt-in real desktop tests; clicks are confined to a dedicated receiver window."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mousemaster_linux.desktop import Desktop, logical_rect
from mousemaster_linux.model import Rect
from mousemaster_linux.selection import Selection
from mousemaster_linux.config import load_config


def ipc(command):
    return json.loads(subprocess.check_output(['hyprctl', command, '-j'], text=True))


def wait_for(fn, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = fn()
        if value:
            return value
        time.sleep(.05)
    raise AssertionError('Timed out waiting for test window / selector / events')


def has_overlay():
    return 'mousekeybind-omarchy' in json.dumps(ipc('layers'))


def key(name):
    assert has_overlay(), 'Refusing to send control keys without the selector'
    subprocess.run(['wtype', '-k', name], check=True)


def type_text(text):
    assert has_overlay(), 'Refusing to type labels without the selector'
    subprocess.run(['wtype', '-d', '80', text], check=True)


def main():
    desktop = Desktop()
    original_cursor = desktop.cursor()
    original_window = ipc('activewindow').get('address')
    receiver = overlay = stealer = held_key = None
    reports = []
    with tempfile.TemporaryDirectory(prefix='mousekeybind-click-', dir=os.environ.get('TMPDIR')) as directory:
        events_file = Path(directory) / 'events.jsonl'
        receiver_log = open(Path(directory) / 'receiver.log', 'w+')
        def events():
            return [json.loads(line) for line in events_file.read_text().splitlines()]
        try:
            receiver_args = ['--entry'] if os.environ.get('MOUSEKEYBIND_TEST_ENTRY') == '1' else []
            receiver = subprocess.Popen(['/usr/bin/python', str(ROOT / 'tests/click_receiver.py'), str(events_file), *receiver_args], stdout=receiver_log, stderr=receiver_log)
            client = wait_for(lambda: next((c for c in ipc('clients') if c['pid'] == receiver.pid), None))
            subprocess.run(['hyprctl', 'dispatch', 'hl.dsp.focus({window = "address:' + client['address'] + '"})'], check=True, capture_output=True)
            time.sleep(.5)
            client = next(c for c in ipc('clients') if c['pid'] == receiver.pid)
            cx, cy = client['at']
            cw, ch = client['size']
            monitor = next(m for m in desktop.monitors() if m['id'] == client['monitor'])
            config = load_config()
            def plan(target, precise=False):
                selection = Selection(Rect(*logical_rect(monitor)), config.columns, config.rows, config.alphabet)
                coarse = min(selection.session.hints, key=lambda h: (h.center[0] - target[0]) ** 2 + (h.center[1] - target[1]) ** 2)
                for char in coarse.label:
                    selection.type(char)
                fine = min(selection.session.hints, key=lambda h: (h.center[0] - target[0]) ** 2 + (h.center[1] - target[1]) ** 2)
                suffix = fine.label
                point = tuple(map(round, fine.center))
                if precise:
                    suffix = fine.label[:-1] + fine.label[-1].upper()
                    for char in fine.label:
                        selection.type(char, refine=True)
                    while max(selection.session.rect.width, selection.session.rect.height) > 1:
                        hint = min(selection.session.hints, key=lambda h: (h.center[0] - target[0]) ** 2 + (h.center[1] - target[1]) ** 2)
                        suffix += hint.label
                        selection.type(hint.label)
                    point = tuple(map(round, target))
                    assert tuple(map(round, selection.center)) == point, ('Precision plan missed known target', selection.center, point)
                x, y = point
                assert cx + 60 < x < cx + cw - 60 and cy + 60 < y < cy + ch - 60, 'Target outside fixture safe area'
                return coarse.label, suffix, point
            coarse, fine, point = plan((cx + cw / 2, cy + ch / 2))
            next_coarse, next_fine, next_point = plan((cx + cw / 2 + 100, cy + ch / 2 + 60))
            cases = [
                ('precision-center', [], [(1, 1)]),
                ('precision-top-left', [], [(1, 1)]),
                ('precision-bottom-right', [], [(1, 1)]),
                ('left', [], [(1, 1)]),
                ('arrow-nudge', [], [(1, 1)]),
                ('right', [], [(3, 1)]),
                ('middle', [], [(2, 1)]),
                ('double-semicolon', [], [(1, 1), (1, 2)]),
                ('configured-double', ['--double'], [(1, 1), (1, 2)]),
                ('configured-right', ['--button', 'right'], [(3, 1)]),
                ('toggle-double', [], [(1, 1), (1, 2)]),
                ('toggle-back', [], [(1, 1)]),
                ('period-exit', [], [(1, 1)]),
                ('reselect', [], [(1, 1), (3, 1)]),
                ('quit-q', [], []),
                ('quit-p', [], []),
                ('cancel', [], []),
                ('focus-lost', [], [(1, 1)]),
                ('external-quit', [], [(1, 1)]),
                ('toggle-exit', [], [(1, 1)]),
            ]
            if receiver_args:
                # Text widgets can consume gesture releases when opening a popup.
                cases = [case for case in cases if case[0] in (
                    'precision-center', 'precision-top-left', 'precision-bottom-right',
                    'left', 'arrow-nudge', 'double-semicolon', 'period-exit', 'quit-q', 'quit-p', 'cancel', 'focus-lost', 'external-quit', 'toggle-exit')]
            if os.environ.get('MOUSEKEYBIND_TEST_CASE'):
                cases = [case for case in cases if case[0] == os.environ['MOUSEKEYBIND_TEST_CASE']]
                assert cases, 'Unknown desktop test case'
            for name, arguments, expected in cases:
                if name.startswith('precision-'):
                    target = {'precision-center': (round(cx + cw / 2) + 7, round(cy + ch / 2) - 5),
                              'precision-top-left': (cx + 80, cy + 80),
                              'precision-bottom-right': (cx + cw - 80, cy + ch - 80)}[name]
                    coarse, fine, point = plan(target, precise=True)
                else:
                    coarse, fine, point = plan((cx + cw / 2, cy + ch / 2))
                events_file.write_text('')
                overlay = subprocess.Popen(['/usr/bin/python', '-m', 'mousemaster_linux', '--monitor', monitor['name'], '--timeout', '8', *arguments], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                wait_for(has_overlay)
                time.sleep(.2)
                screenshot = os.environ.get('MOUSEKEYBIND_SCREENSHOT')
                if name == 'left' and screenshot:
                    subprocess.run(['grim', screenshot.replace('.png', '-coarse.png')], check=True)
                type_text(coarse)
                if name == 'left' and screenshot:
                    time.sleep(.1)
                    subprocess.run(['grim', screenshot.replace('.png', '-fine.png')], check=True)
                if name.startswith('precision-'):
                    shifted = next(i for i, char in enumerate(fine) if char.isupper())
                    if shifted:
                        type_text(fine[:shifted])
                    assert has_overlay(), 'Refusing to send shifted selection without the selector'
                    # wtype uppercase text does not imply a held Shift modifier.
                    subprocess.run(['wtype', '-M', 'shift', '-k', fine[shifted].lower(), '-m', 'shift'], check=True)
                    type_text(fine[shifted + 1:])
                elif name == 'left' and screenshot and len(fine) > 1:
                    type_text(fine[:-1])
                    time.sleep(.1)
                    subprocess.run(['grim', screenshot.replace('.png', '-prefix.png')], check=True)
                    type_text(fine[-1])
                else:
                    type_text(fine)
                if name.startswith('precision-'):
                    if screenshot:
                        time.sleep(.1)
                        subprocess.run(['grim', screenshot.replace('.png', '-precision.png')], check=True)
                    key('Return')
                time.sleep(.15)
                assert overlay.poll() is None, 'Selecting a target must not exit'
                assert not events(), ('Selecting a target must not click or leak keys', events())
                actual = desktop.cursor()
                assert abs(actual[0] - point[0]) <= 1 and abs(actual[1] - point[1]) <= 1, ('Cursor not located', actual, point)
                if name == 'left' and screenshot:
                    subprocess.run(['grim', screenshot], check=True)
                if name.startswith('precision-'):
                    assert actual == point, ('Precision cursor differs from known target', actual, point)
                    key('semicolon')
                elif name in ('left', 'focus-lost', 'external-quit', 'toggle-exit'):
                    key('semicolon')
                elif name == 'arrow-nudge':
                    position = tuple(map(round, point))
                    for direction, dx, dy in (('Right', 1, 0), ('Down', 0, 1),
                                              ('Left', -1, 0), ('Up', 0, -1)):
                        key(direction)
                        position = (position[0] + dx, position[1] + dy)
                        wait_for(lambda: desktop.cursor() == position)
                    assert position[0] + 300 < cx + cw - 40, 'Not enough safe space for acceleration test'
                    assert has_overlay(), 'Refusing to hold an arrow without the selector'
                    held_key = subprocess.Popen(['wtype', '-P', 'Right', '-s', '1400', '-p', 'Right'])
                    samples = []
                    for _ in range(3):
                        time.sleep(.4)
                        samples.append(desktop.cursor())
                    held_key.wait(timeout=3)
                    assert held_key.returncode == 0
                    held_key = None
                    time.sleep(.1)
                    stopped = desktop.cursor()
                    assert all(p[1] == position[1] for p in samples), ('Not horizontal', samples)
                    first = samples[1][0] - samples[0][0]
                    second = samples[2][0] - samples[1][0]
                    assert 0 < first < second, ('Hold did not accelerate', samples)
                    assert 160 < stopped[0] - position[0] < 260, ('Unexpected hold distance', stopped, position)
                    time.sleep(.2)
                    assert desktop.cursor() == stopped, 'Cursor kept moving after release'
                    assert not events(), ('Motion clicked or leaked keys', events())
                    if screenshot:
                        subprocess.run(['grim', screenshot], check=True)
                    key('semicolon')
                    time.sleep(.15)
                    assert desktop.cursor() == stopped, 'Click returned to the old grid center'
                    print(json.dumps(dict(motion_samples=samples, released_at=stopped)), flush=True)
                elif name == 'right':
                    key('apostrophe')
                elif name == 'middle':
                    key('Shift_R')
                elif name == 'double-semicolon':
                    type_text(';;')
                elif name.startswith('configured-'):
                    key('Return')
                elif name.startswith('toggle-'):
                    key('F2')
                    if name == 'toggle-back':
                        key('F2')
                    key('Return')
                elif name == 'period-exit':
                    key('period')
                elif name == 'reselect':
                    key('semicolon')
                    wait_for(lambda: len([e for e in events() if e['kind'] == 'released']) == 1)
                    key('f')
                    type_text(next_coarse + next_fine)
                    assert len([e for e in events() if e['kind'] == 'pressed']) == 1, 'Relocating must not click'
                    key('apostrophe')
                elif name == 'quit-q':
                    key('q')
                elif name == 'quit-p':
                    key('p')
                if expected:
                    try:
                        wait_for(lambda: len([e for e in events() if e['kind'] == 'released']) == len(expected))
                    except AssertionError:
                        overlay.terminate()
                        stdout, stderr = overlay.communicate(timeout=3)
                        raise AssertionError((name, 'receiver events', events(), 'selector output', stdout, stderr))
                if name == 'focus-lost':
                    stealer = subprocess.Popen(['/usr/bin/python', str(ROOT / 'tests/focus_stealer.py')],
                                               env=dict(os.environ, LD_PRELOAD='libgtk4-layer-shell.so.0', GDK_BACKEND='wayland'),
                                               stdout=receiver_log, stderr=receiver_log)
                    wait_for(lambda: overlay.poll() is not None, timeout=2)
                    assert not has_overlay(), 'Unfocused selector must not block the desktop'
                    stealer.terminate()
                    stealer.wait(timeout=3)
                    stealer = None
                elif name in ('external-quit', 'toggle-exit'):
                    stop_args = ['--quit'] if name == 'external-quit' else []
                    stopped = subprocess.run(['/usr/bin/python', '-m', 'mousemaster_linux', *stop_args],
                                             cwd=ROOT, capture_output=True, text=True, timeout=3)
                    assert stopped.returncode == 0, (stopped.stdout, stopped.stderr)
                    wait_for(lambda: overlay.poll() is not None, timeout=2)
                    assert not has_overlay(), 'External stop must remove the overlay'
                elif name not in ('period-exit', 'quit-q', 'quit-p'):
                    assert overlay.poll() is None and has_overlay(), 'Click must stay active until explicit exit'
                    key('Escape')
                stdout, stderr = overlay.communicate(timeout=10)
                assert overlay.returncode == 0, (stdout, stderr)
                assert not stderr.strip(), stderr
                overlay = None
                time.sleep(.15)
                received = events()
                presses = [(e['button'], e['count']) for e in received if e['kind'] == 'pressed']
                releases = [e for e in received if e['kind'] == 'released']
                assert presses == expected, (name, expected, received, stdout)
                assert len(releases) == len(expected), (name, received)
                assert not [e for e in received if e['kind'] == 'key'], ('control keys leaked', received)
                if name.startswith('precision-'):
                    press = next(e for e in received if e['kind'] == 'pressed')
                    received_point = (press['x'] + cx, press['y'] + cy)
                    assert received_point == point, ('Receiver coordinate differs from known target', received_point, point)
                    print(json.dumps(dict(target=point, cursor=actual, received=received_point)), flush=True)
                if name == 'reselect':
                    positions = [(e['x'], e['y']) for e in received if e['kind'] == 'pressed']
                    assert positions[0] != positions[1], 'New target must differ'
                if receiver_args and expected:
                    assert not has_overlay() and ipc('activewindow').get('pid') == receiver.pid, 'Refusing to type outside test input'
                    # Digits avoid leaving Latin letters in a Chinese IME preedit.
                    subprocess.run(['wtype', '-d', '40', '1234567890'], check=True)
                    try:
                        wait_for(lambda: any(e['kind'] == 'text' and e['text'].endswith('1234567890') for e in events()))
                    except AssertionError:
                        raise AssertionError((name, 'Input did not recover after exit', events()))
                reports.append(dict(case=name, passed=True, pressed=presses, releases=len(releases)))
                print(json.dumps(reports[-1], ensure_ascii=False), flush=True)
            receiver_log.flush()
            receiver_log.seek(0)
            assert not receiver_log.read().strip(), 'Test recipient logged an error'
            print(f'PASS: {len(reports)} desktop scenarios; receiver={"text input" if receiver_args else "drawing area"}; no control-key leakage')
        finally:
            for process in (held_key, stealer, overlay, receiver):
                if process and process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
            receiver_log.close()
            desktop.move_to(*original_cursor)
            if original_window:
                subprocess.run(['hyprctl', 'dispatch', 'hl.dsp.focus({window = "address:' + original_window + '"})'], capture_output=True)
    return reports


if __name__ == '__main__':
    main()
