"""Tests for app.config."""
from pathlib import Path

import pytest

from app.config import Config, Database, Item, browser_api_path, databases_path, default_config_path, load_config

EXAMPLE = '''
[[database]]
name = "work"
kdbx = "/home/user/secrets.kdbx"

  [[database.item]]
  name = "prod-kubeconfig"
  uuid = "9f2b1c40-1111-4a2b-8c3d-0123456789ab"
  field = "notes"
  target = "/home/user/.kube/config"

  [[database.item]]
  name = "staging-kubeconfig"
  uuid = "9f2b1c40-2222-4a2b-8c3d-0123456789ab"
  field = "password"
  target = "/home/user/.kube/staging-config"

[[database]]
name = "personal"
kdbx = "/home/user/personal.kdbx"

  [[database.item]]
  name = "wifi-router"
  uuid = "9f2b1c40-3333-4a2b-8c3d-0123456789ab"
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
                    Item(name='prod-kubeconfig', uuid='9f2b1c40-1111-4a2b-8c3d-0123456789ab', field='notes', target=Path('/home/user/.kube/config')),
                    Item(name='staging-kubeconfig', uuid='9f2b1c40-2222-4a2b-8c3d-0123456789ab', field='password', target=Path('/home/user/.kube/staging-config')),
                ],
            ),
            Database(
                name='personal',
                kdbx=Path('/home/user/personal.kdbx'),
                items=[Item(name='wifi-router', uuid='9f2b1c40-3333-4a2b-8c3d-0123456789ab', field='password', target=Path('/home/user/.wifi-password'))],
            ),
        ]
    )


def test_load_config_missing_key(tmp_path: Path) -> None:
    path = tmp_path / 'config.toml'
    path.write_text('[[database]]\nname = "a"\nkdbx = "/x.kdbx"\n  [[database.item]]\n  name = "i"\n  field = "password"\n')
    with pytest.raises(ValueError, match='missing key'):
        load_config(path)


def test_load_config_duplicate_item_name(tmp_path: Path) -> None:
    path = tmp_path / 'config.toml'
    path.write_text(
        '[[database]]\nname = "a"\nkdbx = "/x.kdbx"\n'
        '  [[database.item]]\n  name = "i"\n  uuid = "u1"\n  field = "password"\n  target = "/t"\n'
        '  [[database.item]]\n  name = "i"\n  uuid = "u2"\n  field = "password"\n  target = "/t2"\n'
    )
    with pytest.raises(ValueError, match='duplicate item name'):
        load_config(path)


def test_load_config_duplicate_name(tmp_path: Path) -> None:
    path = tmp_path / 'config.toml'
    path.write_text('[[database]]\nname = "a"\nkdbx = "/x.kdbx"\n[[database]]\nname = "a"\nkdbx = "/y.kdbx"\n')
    with pytest.raises(ValueError, match='duplicate database name'):
        load_config(path)


def test_default_config_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    assert default_config_path() == tmp_path / 'keepassxc-fs-hook' / 'config.toml'


def test_browser_api_path_lives_next_to_config(tmp_path: Path) -> None:
    config_path = tmp_path / 'keepassxc-fs-hook' / 'config.toml'
    assert browser_api_path(config_path) == tmp_path / 'keepassxc-fs-hook' / 'browser-api.json'


def test_databases_path_lives_next_to_config(tmp_path: Path) -> None:
    config_path = tmp_path / 'keepassxc-fs-hook' / 'config.toml'
    assert databases_path(config_path) == tmp_path / 'keepassxc-fs-hook' / 'databases.json'
