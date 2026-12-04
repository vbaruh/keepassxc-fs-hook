"""Tests for app.commands."""
from pathlib import Path

import pytest

from app.commands import find_database
from app.config import Config, Database, Item


def make_config() -> Config:
    return Config(
        databases=[
            Database(name='work', kdbx=Path('/a.kdbx'), items=[]),
            Database(name='personal', kdbx=Path('/b.kdbx'), items=[Item(name='e', uuid='u1', field='password', target=Path('/t'))]),
        ]
    )


def test_find_database() -> None:
    config = make_config()
    assert find_database(config, 'personal').kdbx == Path('/b.kdbx')


def test_find_database_unknown_name_exits() -> None:
    with pytest.raises(SystemExit, match='unknown database name'):
        find_database(make_config(), 'nope')
