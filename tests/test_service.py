"""Tests for app.service.reconcile."""
from pathlib import Path

from app.config import Config, Database, Item
from app.service import reconcile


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
