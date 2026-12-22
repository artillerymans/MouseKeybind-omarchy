import json
import subprocess
import unittest
from unittest.mock import patch

from mousemaster_linux.desktop import Desktop, logical_rect


class DesktopTests(unittest.TestCase):
    def test_scaled_rotated_output_coordinates(self):
        self.assertEqual(logical_rect(dict(x=-720, y=40, width=2560, height=1440, scale=2, transform=1)), (-720, 40, 720, 1280))

    def test_monitor_list_excludes_disabled_and_mirrors(self):
        outputs = [dict(name='a', disabled=False, mirrorOf='none'), dict(name='b', disabled=True), dict(name='c', mirrorOf='a')]
        with patch('subprocess.run', return_value=subprocess.CompletedProcess([], 0, json.dumps(outputs), '')):
            self.assertEqual([m['name'] for m in Desktop().monitors()], ['a'])

    def test_absolute_move_is_argument_array(self):
        with patch('subprocess.run', return_value=subprocess.CompletedProcess([], 0, 'ok', '')) as run:
            Desktop().move_to(-10.4, 300.7)
            self.assertEqual(run.call_args.args[0], ['hyprctl', 'dispatch', 'hl.dsp.cursor.move({x = -10, y = 301})'])

    def test_dispatch_error_not_silently_ignored(self):
        with patch('subprocess.run', return_value=subprocess.CompletedProcess([], 0, 'Invalid dispatcher', '')):
            with self.assertRaises(RuntimeError):
                Desktop().move_to(1, 2)

    def test_cursor(self):
        with patch('subprocess.run', return_value=subprocess.CompletedProcess([], 0, '{"x": 8, "y": 9}', '')):
            self.assertEqual(Desktop().cursor(), (8, 9))


if __name__ == '__main__':
    unittest.main()
