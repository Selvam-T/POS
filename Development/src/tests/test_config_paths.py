import os

import config


def test_replaceable_deployment_filenames_are_used():
    assert os.path.basename(config.DB_PATH) == config.DATABASE_FILENAME
    assert os.path.basename(config.LOGIN_BACKGROUND) == config.LOGIN_LOGO_FILENAME


def test_development_path_layout(tmp_path):
    client_root = tmp_path / 'Development'
    project_dir = client_root / 'src'
    layout = config._resolve_path_layout(
        module_file=str(project_dir / 'config.py'),
        executable=str(tmp_path / 'Python' / 'python.exe'),
        frozen=False,
    )

    assert layout['is_packaged'] is False
    assert layout['runtime_dir'] == os.path.abspath(str(project_dir))
    assert layout['app_dir'] == os.path.abspath(str(project_dir))
    assert layout['client_root'] == os.path.abspath(str(client_root))
    assert layout['db_dir'] == os.path.abspath(str(client_root / 'db'))
    assert layout['license_dir'] == os.path.abspath(str(client_root / 'license'))
    assert layout['assets_dir'] == os.path.abspath(str(project_dir / 'assets'))


def test_packaged_path_layout(tmp_path):
    app_dir = tmp_path / 'app'
    internal_dir = app_dir / '_internal'
    layout = config._resolve_path_layout(
        module_file=str(internal_dir / 'config.py'),
        executable=str(app_dir / 'SelvamPOS.exe'),
        frozen=True,
    )

    assert layout['is_packaged'] is True
    assert layout['runtime_dir'] == os.path.abspath(str(internal_dir))
    assert layout['app_dir'] == os.path.abspath(str(app_dir))
    assert layout['client_root'] == os.path.abspath(str(tmp_path))
    assert layout['db_dir'] == os.path.abspath(str(tmp_path / 'db'))
    assert layout['license_dir'] == os.path.abspath(str(tmp_path / 'license'))
    assert layout['logs_dir'] == os.path.abspath(str(tmp_path / 'live_logs'))
    assert layout['backups_dir'] == os.path.abspath(str(tmp_path / 'backups'))
    assert layout['data_dir'] == os.path.abspath(str(tmp_path / 'runtime_data'))
    assert layout['assets_dir'] == os.path.abspath(str(internal_dir / 'assets'))
    assert layout['ui_dir'] == os.path.abspath(str(internal_dir / 'ui'))
