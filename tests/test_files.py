"""Tests for app.files."""
import os
import stat
from pathlib import Path

from app.files import remove_secret, write_secret


def test_write_secret_creates_parent_dirs_and_0600(tmp_path: Path) -> None:
    target = tmp_path / 'sub' / 'config'
    write_secret(target, 'secret')
    assert target.read_text() == 'secret'
    assert stat.S_IMODE(target.stat().st_mode) == 0o600


def test_write_secret_replaces_existing_file(tmp_path: Path) -> None:
    target = tmp_path / 'config'
    target.write_text('old')
    os.chmod(target, 0o644)
    write_secret(target, 'new')
    assert target.read_text() == 'new'
    assert stat.S_IMODE(target.stat().st_mode) == 0o600


def test_remove_secret(tmp_path: Path) -> None:
    target = tmp_path / 'config'
    write_secret(target, 'x')
    remove_secret(target)
    assert not target.exists()
    remove_secret(target)
