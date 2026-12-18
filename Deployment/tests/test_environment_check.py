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
        for relative in (*checks.REQUIREMENTS, checks.GUIDE_REQUIREMENTS):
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

    def test_probe_follows_relative_includes_and_reports_root_and_nested_packages(self):
        root = self.root / 'requirements.txt'
        app = self.root / 'Development/requirements.txt'
        build = self.root / 'Deployment/requirements-build.txt'
        root.write_text('-r Development/requirements.txt\n-r Deployment/requirements-build.txt\n'
                        'selvampos-nonexistent-root-dependency>=1\n', encoding='utf-8')
        app.write_text('pip>=1\nselvampos-nonexistent-app-dependency>=1\n', encoding='utf-8')
        build.write_text('-r ../Development/requirements.txt\n', encoding='utf-8')
        result = checks.probe_python(sys.executable, [root, app, build])
        self.assertEqual(sorted(result['issues']), [
            'selvampos-nonexistent-app-dependency: not installed',
            'selvampos-nonexistent-root-dependency: not installed',
        ])

    def test_missing_included_manifest_is_reported(self):
        (self.root / 'Deployment/requirements-build.txt').unlink()
        result = self.run_checks()
        self.assertFalse(result['Requirements files'].ok)
        self.assertFalse(result['Dependencies'].ok)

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
