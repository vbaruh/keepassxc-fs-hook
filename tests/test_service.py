"""Tests for app.service."""
import logging
from pathlib import Path

import pytest
from keepassxc_browser_api.config import BrowserConfig

from app.config import Config, Database, Item
from app.service import extract_database, reconcile


def make_config(tmp_path: Path) -> Config:
    return Config(
        databases=[
            Database(name='db', kdbx=Path('/db.kdbx'), items=[Item(name='e', uuid='u1', field='password', target=tmp_path / 'out')])
        ]
    )


def test_reconcile_extracts_on_unlock_and_removes_on_lock(tmp_path: Path) -> None:
    config = make_config(tmp_path)
    states: dict[Path, bool] = {}
    extracted: list[str] = []
    unlocked = False

    def probe(kdbx: Path) -> bool:
        return unlocked

    def extract(database: Database) -> None:
        extracted.append(str(database.kdbx))
        (tmp_path / 'out').write_text('x')

    reconcile(config, probe, extract, states)
    assert extracted == []
    assert not (tmp_path / 'out').exists()

    unlocked = True
    reconcile(config, probe, extract, states)
    assert extracted == ['/db.kdbx']
    assert (tmp_path / 'out').exists()

    reconcile(config, probe, extract, states)
    assert extracted == ['/db.kdbx']

    (tmp_path / 'out').unlink()
    reconcile(config, probe, extract, states)
    assert extracted == ['/db.kdbx', '/db.kdbx']

    unlocked = False
    reconcile(config, probe, extract, states)
    assert not (tmp_path / 'out').exists()
    assert states[Path('/db.kdbx')] is False


class FakeClient:
    def active_database_hash(self) -> str:
        return 'h'

    def get_database_entries(self) -> list[dict]:
        return [{'title': 't', 'uuid': 'u1', 'url': ''}]


def test_extract_database_warns_clearly_when_entry_has_no_url(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    database = Database(
        name='db',
        kdbx=Path('/db.kdbx'),
        items=[Item(name='e', uuid='u1', field='password', target=tmp_path / 'out')],
    )
    with caplog.at_level(logging.WARNING, logger='app.service'):
        extract_database(FakeClient(), BrowserConfig(), {'/db.kdbx': 'h'}, database)
    assert not (tmp_path / 'out').exists()
    assert 'u1' in caplog.text
    assert 'no URL' in caplog.text
    assert 'get-logins' in caplog.text
