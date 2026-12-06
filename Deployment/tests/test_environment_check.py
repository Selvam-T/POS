import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import environment_check as checks


class EnvironmentChecksTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for _, relative, kind in checks.ASSETS:
            path = self.root / relative
            if kind == 'directory':
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
        for relative in checks.REQUIREMENTS:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        python = checks.project_python(self.root)
        python.parent.mkdir(parents=True)
        python.touch()

    def probe(self, *_):
        return {'version': [3, 12, 10], 'prefix': str(self.root / '.venv'), 'issues': []}

    def run_checks(self, **kwargs):
        options = {'platform': 'win32', 'compiler_finder': lambda: Path('ISCC.exe'), 'python_probe': self.probe}
        options.update(kwargs)
        return {item.name: item for item in checks.check_environment(self.root, **options)}

    def test_ready_environment(self):
        self.assertTrue(all(item.ok for item in self.run_checks().values()))

    def test_missing_dependencies_compiler_and_asset_are_reported(self):
        (self.root / 'Development/src/assets/qss/activation.qss').unlink()
        def probe(*_):
            return {'version': [3, 12, 10], 'prefix': str(self.root / '.venv'),
                    'issues': ['cryptography: not installed']}
        def missing_compiler():
            raise ValueError('Inno Setup not found')
        result = self.run_checks(python_probe=probe, compiler_finder=missing_compiler)
        self.assertFalse(result['Dependencies'].ok)
        self.assertIn('cryptography', result['Dependencies'].detail)
        self.assertFalse(result['Inno Setup'].ok)
        self.assertFalse(result['Activation stylesheet'].ok)

    def test_missing_or_wrong_project_python(self):
        checks.project_python(self.root).unlink()
        result = self.run_checks()
        self.assertFalse(result['Project Python'].ok)
        self.assertFalse(result['Dependencies'].ok)
        checks.project_python(self.root).touch()
        result = self.run_checks(python_probe=lambda *_: {'version': [3, 11, 0],
                                                          'prefix': 'other', 'issues': []})
        self.assertFalse(result['Project Python'].ok)

    def test_missing_requirements_does_not_claim_python_was_verified(self):
        (self.root / checks.REQUIREMENTS[0]).unlink()
        result = self.run_checks()
        self.assertFalse(result['Requirements files'].ok)
        self.assertFalse(result['Dependencies'].ok)
        self.assertFalse(result['Project Python'].ok)
        self.assertIn('not checked', result['Project Python'].detail)


if __name__ == '__main__':
    unittest.main()
