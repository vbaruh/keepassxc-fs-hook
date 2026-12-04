"""Tests for app.config."""
from pathlib import Path

import pytest

from app.config import Config, Database, Item, browser_api_path, databases_path, default_config_path, load_config

EXAMPLE = '''
[[database]]
name = "work"
kdbx = "/home/user/secrets.kdbx"

  [[database.item]]
  entry = "Work/VPN/prod-kubeconfig"
  field = "notes"
  target = "/home/user/.kube/config"

  [[database.item]]
  entry = "Work/VPN/staging-kubeconfig"
  field = "password"
  target = "/home/user/.kube/staging-config"

[[database]]
name = "personal"
kdbx = "/home/user/personal.kdbx"

  [[database.item]]
  entry = "Home/Wifi/router"
  field = "password"
  target = "/home/user/.wifi-password"
'''


def test_load_config(tmp_path: Path) -> None:
    path = tmp_path / 'config.toml'
    path.write_text(EXAMPLE)
    assert load_config(path) == Config(
        databases=[
            Database(
                name='work',
                kdbx=Path('/home/user/secrets.kdbx'),
                items=[
                    Item(entry='Work/VPN/prod-kubeconfig', field='notes', target=Path('/home/user/.kube/config')),
                    Item(entry='Work/VPN/staging-kubeconfig', field='password', target=Path('/home/user/.kube/staging-config')),
                ],
            ),
            Database(
                name='personal',
                kdbx=Path('/home/user/personal.kdbx'),
                items=[Item(entry='Home/Wifi/router', field='password', target=Path('/home/user/.wifi-password'))],
            ),
        ]
    )


def test_load_config_missing_key(tmp_path: Path) -> None:
    path = tmp_path / 'config.toml'
    path.write_text('[[database]]\n  [[database.item]]\n  entry = "a"\n  field = "password"\n')
    with pytest.raises(ValueError, match='missing key'):
        load_config(path)


def test_load_config_duplicate_name(tmp_path: Path) -> None:
    path = tmp_path / 'config.toml'
    path.write_text('[[database]]\nname = "a"\nkdbx = "/x.kdbx"\n[[database]]\nname = "a"\nkdbx = "/y.kdbx"\n')
    with pytest.raises(ValueError, match='duplicate database name'):
        load_config(path)


def test_default_config_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    assert default_config_path() == tmp_path / 'keepass-fs-hook' / 'config.toml'


def test_browser_api_path_lives_next_to_config(tmp_path: Path) -> None:
    config_path = tmp_path / 'keepass-fs-hook' / 'config.toml'
    assert browser_api_path(config_path) == tmp_path / 'keepass-fs-hook' / 'browser-api.json'


def test_databases_path_lives_next_to_config(tmp_path: Path) -> None:
    config_path = tmp_path / 'keepass-fs-hook' / 'config.toml'
    assert databases_path(config_path) == tmp_path / 'keepass-fs-hook' / 'databases.json'
