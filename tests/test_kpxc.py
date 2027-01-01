"""Tests for app.kpxc helpers."""
from pathlib import Path

from keepassxc_browser_api.config import Association, BrowserConfig
from keepassxc_browser_api.models import Entry

from app.kpxc import (
    association_for,
    association_id,
    extract_field,
    find_entry_by_uuid,
    hash_for,
    load_hashes,
    save_hashes,
)


def test_association_id_uses_resolved_path() -> None:
    assert association_id(Path('/tmp/x.kdbx')) == 'keepassxc-fs-hook:/tmp/x.kdbx'


def test_association_for_and_hash_for_use_hash_mapping() -> None:
    config = BrowserConfig()
    # the id in the GUI was changed by the user - the mapping must not depend on it
    config.associations['abc123'] = Association(id='keepasscx-fs-cli', id_key='k', key='s')
    hashes = {'/tmp/x.kdbx': 'abc123'}
    assert hash_for(hashes, Path('/tmp/x.kdbx')) == 'abc123'
    assert hash_for(hashes, Path('/tmp/other.kdbx')) is None
    assert association_for(config, hashes, Path('/tmp/x.kdbx')) is not None
    assert association_for(config, hashes, Path('/tmp/other.kdbx')) is None


def test_save_and_load_hashes(tmp_path: Path) -> None:
    path = tmp_path / 'databases.json'
    save_hashes(path, {'/tmp/x.kdbx': 'abc123'})
    assert load_hashes(path) == {'/tmp/x.kdbx': 'abc123'}
    assert load_hashes(tmp_path / 'missing.json') == {}
    import stat
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_find_entry_by_uuid() -> None:
    entries = [
        {'title': 'a', 'uuid': '1', 'url': 'https://a.example'},
        {'title': 'b', 'uuid': '2', 'url': 'https://b.example'},
        {'title': 'c', 'uuid': '3', 'url': ''},
    ]
    assert find_entry_by_uuid(entries, '2') == ('2', 'https://b.example')
    assert find_entry_by_uuid(entries, '3') == ('3', '')
    assert find_entry_by_uuid(entries, 'missing') is None


def test_extract_field() -> None:
    entry = Entry(
        uuid='1',
        name='n',
        login='l',
        password='pw',
        string_fields=[{'KPH: Notes': 'note'}, {'KPH: kubeconfig': 'kube'}],
    )
    assert extract_field(entry, 'password') == 'pw'
    assert extract_field(entry, 'KPH: Notes') == 'note'
    assert extract_field(entry, 'KPH: kubeconfig') == 'kube'
    assert extract_field(entry, 'missing') is None

