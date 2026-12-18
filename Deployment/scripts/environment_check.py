"""Read-only checks for the developer's Windows build environment."""

import json
import os
from pathlib import Path
import subprocess
import sys
from dataclasses import dataclass

import build_installer

ROOT = Path(__file__).resolve().parents[2]
GUIDE_REQUIREMENTS = 'Deployment/requirements-userguide.txt'
REQUIREMENTS = ('requirements.txt', 'Development/requirements.txt', 'Deployment/requirements-build.txt')
ASSETS = (
    ('Application entry point', 'Development/src/main.py', 'file'),
    ('Configuration', 'Development/src/config.py', 'file'),
    ('User guide', 'Development/userguide/USERGUIDE.md', 'file'),
    ('UI directory', 'Development/src/ui', 'directory'),
    ('Login UI', 'Development/src/ui/login.ui', 'file'),
    ('Assets directory', 'Development/src/assets', 'directory'),
    ('Main stylesheet', 'Development/src/assets/qss/main.qss', 'file'),
    ('Activation stylesheet', 'Development/src/assets/qss/activation.qss', 'file'),
    ('Application icon', 'Development/src/assets/ico/selvampos.ico', 'file'),
    ('Installer definition', 'Deployment/installer/SelvamPOS.iss', 'file'),
)


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


def project_python(root=ROOT):
    return Path(root) / '.venv' / 'Scripts' / 'python.exe'


def probe_python(python, requirements):
    """Inspect the project interpreter and declared versions without installing."""
    program = r'''
import importlib.metadata as metadata, json, sys
from pathlib import Path
from pip._vendor.packaging.requirements import Requirement
issues = []
seen = set()
def requirement_lines(path):
    path = Path(path).resolve()
    if path in seen:
        return
    seen.add(path)
    with path.open(encoding='utf-8-sig') as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            # Project manifests use package specifiers and relative -r includes.
            if line.startswith('-r '):
                yield from requirement_lines(path.parent / line[3:].strip())
                continue
            yield line
for path in sys.argv[1:]:
    for line in requirement_lines(path):
        req = Requirement(line)
        if req.marker and not req.marker.evaluate():
            continue
        try:
            version = metadata.version(req.name)
        except metadata.PackageNotFoundError:
            issues.append(f'{req.name}: not installed')
            continue
        if req.specifier and not req.specifier.contains(version, prereleases=True):
            issues.append(f'{req.name}: {version} does not satisfy {req.specifier}')
print(json.dumps({'version': list(sys.version_info[:3]), 'prefix': sys.prefix, 'issues': issues}))
'''
    result = subprocess.run([str(python), '-c', program, *map(str, requirements)],
                            capture_output=True, text=True, timeout=30, check=True,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return json.loads(result.stdout)


def check_environment(root=ROOT, *, platform=None, compiler_finder=None, python_probe=None):
    root = Path(root)
    compiler_finder = compiler_finder or build_installer.find_compiler
    python_probe = python_probe or probe_python
    results = [Check('Windows', (platform or sys.platform) == 'win32',
                     'Windows detected' if (platform or sys.platform) == 'win32' else 'Build requires Windows')]
    python = project_python(root)
    requirements = [root / item for item in REQUIREMENTS]
    missing_files = [str(path) for path in requirements if not path.is_file()]
    results.append(Check('Requirements files', not missing_files,
                         'Root and included requirements files found' if not missing_files else 'Missing: ' + ', '.join(missing_files)))
    if not python.is_file():
        results.append(Check('Project Python', False, f'Not found: {python}'))
        results.append(Check('Dependencies', False, 'Project Python is unavailable'))
    elif missing_files:
        results.append(Check('Project Python', False, f'Found: {python}; version not checked while requirements files are missing'))
        results.append(Check('Dependencies', False, 'Requirements files are missing'))
    else:
        try:
            data = python_probe(python, requirements)
            version = tuple(data['version'])
            expected_prefix = (root / '.venv').resolve()
            prefix_ok = os.path.normcase(os.path.abspath(data['prefix'])) == os.path.normcase(str(expected_prefix))
            version_ok = version == (3, 12, 10) and prefix_ok
            detail = f'{".".join(map(str, version))}; environment: {data["prefix"]}'
            if not version_ok:
                detail += '; expected project .venv with Python 3.12.10'
            results.append(Check('Project Python', version_ok, detail))
            issues = data['issues']
            results.append(Check('Dependencies', not issues,
                                 'All declared requirements are satisfied' if not issues else '; '.join(issues)))
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            results.append(Check('Project Python', False, f'Unable to inspect: {exc}'))
            results.append(Check('Dependencies', False, 'Could not inspect project environment'))
    try:
        compiler = compiler_finder()
        results.append(Check('Inno Setup', True, str(compiler)))
    except (OSError, ValueError) as exc:
        results.append(Check('Inno Setup', False, str(exc)))
    guide_requirements = root / GUIDE_REQUIREMENTS
    if guide_requirements.is_file() and python.is_file():
        try:
            issues = python_probe(python, [guide_requirements])['issues']
            results.append(Check('PDF dependencies', not issues,
                                 ', '.join(issues) or 'User guide dependencies installed'))
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            results.append(Check('PDF dependencies', False, str(exc)))
    else:
        results.append(Check('PDF dependencies', False, f'Check project Python and {guide_requirements}'))
    for label, relative, kind in ASSETS:
        path = root / relative
        ok = path.is_file() if kind == 'file' else path.is_dir()
        if ok and label == 'User guide':
            try:
                list(build_installer.guide_images(path))
            except (OSError, ValueError) as exc:
                results.append(Check(label, False, str(exc)))
                continue
        results.append(Check(label, ok, str(path) if ok else f'Missing {kind}: {path}'))
    return results
