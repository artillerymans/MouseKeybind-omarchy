"""Flat TOML configuration contracts for the click overlay."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mousemaster_linux import config


class ConfigTests(unittest.TestCase):
    def test_example_matches_defaults_and_supports_three_stage_selection(self):
        from mousemaster_linux.model import Rect
        from mousemaster_linux.selection import Selection
        example = Path(__file__).resolve().parents[1] / 'config.example.toml'
        self.assertTrue(example.is_file())
        settings = config.load_config(example)
        self.assertEqual(settings, config.Settings())
        selection = Selection(Rect(0, 0, 1920, 1080), settings.columns,
                              settings.rows, settings.alphabet)
        self.assertTrue(all(len(hint.label) == 1 for hint in selection.session.hints))
        target = selection.session.hints[-1]
        self.assertIsNone(selection.type(target.label))
        self.assertTrue(selection.fine)
        self.assertTrue(all(len(hint.label) == 1 for hint in selection.session.hints))
        fine = selection.session.hints[-1]
        self.assertIsNone(selection.type(fine.label))
        third = selection.session.hints[-1]
        self.assertEqual(selection.type(third.label), third.center)

    def test_invalid_values_raise_value_error(self):
        bad_documents = [
            'unknown = 1', 'columns = true', 'columns = 0', 'columns = 257',
            'columns = 3.5', 'rows = "9"', 'rows = -1', 'rows = 257',
            'alphabet = ""', 'alphabet = "a"', 'alphabet = "aba"',
            'alphabet = "a b"', 'alphabet = "AS"', 'alphabet = "a1"', 'alphabet = "中文"', 'alphabet = 12', 'font_size = true',
            'font_size = 3', 'font_size = 129', 'font_size = nan',
            'idle_timeout = -1', 'idle_timeout = inf', 'idle_timeout = 86401',
            '[overlay]\ncolumns = 2', 'columns = [',
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.toml'
            for text in bad_documents:
                with self.subTest(text=text):
                    path.write_text(text, encoding='utf-8')
                    with self.assertRaises(ValueError):
                        config.load_config(path)

    def test_settings_validates_direct_construction(self):
        for values in [{'columns': False}, {'rows': 0}, {'alphabet': 'aa'},
                       {'font_size': '14'}, {'idle_timeout': -1}]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                config.Settings(**values)

    def test_boundaries_are_accepted(self):
        settings = config.Settings(columns=1, rows=256, alphabet='ab', font_size=4, idle_timeout=0)
        self.assertEqual(settings.columns, 1)
        self.assertEqual(config.Settings(font_size=128, idle_timeout=86400).font_size, 128)

    def test_missing_file_defaults_and_default_home_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected = config.Settings()
            self.assertEqual((expected.columns, expected.rows, expected.alphabet,
                              expected.idle_timeout, expected.font_size),
                             (24, 14, 'asdfghjklqwertyuiopzxcvbnm', 120.0, 14.0))
            self.assertEqual(config.load_config(root / 'absent.toml'), expected)
            path = root / '.config/mousekeybind-omarchy/config.toml'
            path.parent.mkdir(parents=True)
            path.write_text('columns = 20\nfont_size = 18\n', encoding='utf-8')
            with patch.object(Path, 'home', return_value=root):
                settings = config.load_config()
            self.assertEqual(settings.columns, 20)
            self.assertEqual(settings.font_size, 18)
            self.assertEqual(settings.rows, 14)

    def test_file_is_reread_on_every_load(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'config.toml'
            path.write_text('rows = 4\nalphabet = "abcd"\nidle_timeout = 30.5\n', encoding='utf-8')
            settings = config.load_config(path)
            self.assertEqual((settings.rows, settings.alphabet, settings.idle_timeout), (4, 'abcd', 30.5))
            path.write_text('rows = 5\n', encoding='utf-8')
            self.assertEqual(config.load_config(path).rows, 5)
