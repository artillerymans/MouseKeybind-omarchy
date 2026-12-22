import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CLITests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(['/usr/bin/python', '-m', 'mousemaster_linux', *args], cwd=ROOT, capture_output=True, text=True, timeout=10)

    def test_help_lists_selection_options(self):
        result = self.run_cli('--help')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--settings', result.stdout)
        self.assertNotIn('--button', result.stdout)

    def test_timeout_must_be_positive(self):
        result = self.run_cli('--timeout', '-1')
        self.assertEqual(result.returncode, 2, result.stderr)

    def test_quit_without_running_instance_needs_no_display(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, XDG_RUNTIME_DIR=directory)
            env.pop('WAYLAND_DISPLAY', None)
            env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)
            result = subprocess.run(['/usr/bin/python', '-m', 'mousemaster_linux', '--quit'],
                                    cwd=ROOT, env=env, capture_output=True, text=True, timeout=3)
            self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(os.environ.get('MOUSEKEYBIND_DESKTOP_TEST') == '1', 'opt-in real desktop test')
    def test_timeout_from_config(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / '.config/mousekeybind-omarchy/config.toml'
            config.parent.mkdir(parents=True)
            config.write_text('idle_timeout = 0.2\n')
            result = subprocess.run(['/usr/bin/python', '-m', 'mousemaster_linux'], cwd=ROOT,
                                    env=dict(os.environ, HOME=directory), capture_output=True, text=True, timeout=3)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('clicked', result.stdout)

    @unittest.skipUnless(os.environ.get('MOUSEKEYBIND_DESKTOP_TEST') == '1', 'opt-in real desktop test')
    def test_overlay_timeout_cancels_without_click(self):
        result = self.run_cli('--timeout', '0.8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        self.assertNotIn('CRITICAL', result.stderr)
        self.assertNotIn('clicked', result.stdout)


if __name__ == '__main__':
    unittest.main()
