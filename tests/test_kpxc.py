"""Tests for app.kpxc helpers."""
from pathlib import Path

from keepassxc_browser_api.config import Association, BrowserConfig
from keepassxc_browser_api.models import Entry

from app.kpxc import association_for, association_id, entry_title, extract_field, find_entry, hash_for, load_hashes, save_hashes


def test_association_id_uses_resolved_path() -> None:
    assert association_id(Path('/tmp/x.kdbx')) == 'keepass-fs-hook:/tmp/x.kdbx'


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


def test_entry_title() -> None:
    assert entry_title('Work/VPN/prod-kubeconfig') == 'prod-kubeconfig'
    assert entry_title('standalone') == 'standalone'


def test_find_entry() -> None:
    entries = [
        {'title': 'a', 'uuid': '1', 'url': 'https://a.example'},
        {'title': 'b', 'uuid': '2', 'url': 'https://b.example'},
        {'title': 'c', 'uuid': '3', 'url': ''},
    ]
    assert find_entry(entries, 'b') == ('2', 'https://b.example')
    assert find_entry(entries, 'c') is None
    assert find_entry(entries, 'missing') is None
    duplicate = entries + [{'title': 'b', 'uuid': '4', 'url': 'https://b2.example'}]
    assert find_entry(duplicate, 'b') is None


def test_extract_field() -> None:
    entry = Entry(
        uuid='1',
        name='n',
        login='l',
        password='pw',
        string_fields=[{'Key': 'Notes', 'Value': 'note'}, {'Key': 'kubeconfig', 'Value': 'kube'}],
    )
    assert extract_field(entry, 'password') == 'pw'
    assert extract_field(entry, 'notes') == 'note'
    assert extract_field(entry, 'kubeconfig') == 'kube'
    assert extract_field(entry, 'missing') is None
