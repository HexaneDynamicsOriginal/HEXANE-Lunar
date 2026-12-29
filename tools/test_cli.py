"""Regression checks for #2. -S hides distro site packages, including gi."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'Lunar-Installer.pyz'


class OfflineCLI(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)

    def invoke(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, '-I', '-S', *args], cwd=self.home,
            env={'HOME': str(self.home), 'PATH': os.environ['PATH']},
            text=True, capture_output=True, timeout=60)
        self.assertNotIn('Traceback', result.stderr)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        self.assertEqual(list(self.home.iterdir()), [])
        return result.stdout if success else result.stderr

    def test_help(self):
        for args in [(), ('-h',), ('--help',)]:
            self.assertIn('--list', self.invoke(KIT, *args))

    def test_list(self):
        with zipfile.ZipFile(KIT) as z:
            manifest = json.loads(z.read('manifest.json'))
        listing = self.invoke(KIT, '--list').splitlines()
        self.assertEqual(listing[1:], sorted(manifest['files']))

    def test_desktop_commands(self):
        for option in ['--check', '--install', '--pack', '--undo']:
            with self.subTest(option=option):
                error = self.invoke(KIT, option, success=False)
                self.assertIn('PyGObject', error)
                self.assertIn('Zorin 18', error)

    def test_repository_check(self):
        self.assertIn('Passed', self.invoke(ROOT / 'tools/check.py'))


if __name__ == '__main__':
    unittest.main()
