"""KeePassXC browser protocol helpers built on keepassxc-browser-api."""
import base64
from dataclasses import dataclass
import json
import os
from pathlib import Path
import socket
import tempfile
from typing import Optional

import nacl.public
import nacl.utils
from keepassxc_browser_api.client import BrowserClient
from keepassxc_browser_api.config import Association, BrowserConfig
from keepassxc_browser_api.exceptions import KeePassXCError
from keepassxc_browser_api.models import Entry, Group

ASSOCIATION_ID_PREFIX = 'keepass-fs-hook:'


def socket_path() -> str:
    """Return the KeePassXC browser socket path for Linux."""
    xdg_runtime = os.environ.get('XDG_RUNTIME_DIR', '')
    if xdg_runtime:
        flatpak_path = os.path.join(
            xdg_runtime, 'app', 'org.keepassxc.KeePassXC', 'org.keepassxc.KeePassXC.BrowserServer'
        )
        if os.path.exists(flatpak_path):
            return flatpak_path
        native_path = os.path.join(xdg_runtime, 'org.keepassxc.KeePassXC.BrowserServer')
        if os.path.exists(native_path):
            return native_path
    return os.path.join(tempfile.gettempdir(), 'org.keepassxc.KeePassXC.BrowserServer')


def association_id(kdbx: Path) -> str:
    """Return the association id keepass-fs-hook uses for a kdbx file."""
    return ASSOCIATION_ID_PREFIX + str(kdbx.resolve())


def load_hashes(path: Path) -> dict[str, str]:
    """Load the kdbx path -> KeePassXC database hash mapping."""
    if not path.exists():
        return {}
    with open(path) as f:
        return json.load(f)


def save_hashes(path: Path, hashes: dict[str, str]) -> None:
    """Save the kdbx path -> database hash mapping with 0600 permissions."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(hashes, f, indent=2)
    os.chmod(path, 0o600)


def hash_for(hashes: dict[str, str], kdbx: Path) -> Optional[str]:
    """Return the KeePassXC database hash recorded for a kdbx path."""
    return hashes.get(str(kdbx.resolve()))


def association_for(browser_config: BrowserConfig, hashes: dict[str, str], kdbx: Path) -> Optional[Association]:
    """Return the stored association for a kdbx file, or None if it was never paired."""
    db_hash = hash_for(hashes, kdbx)
    if db_hash is None:
        return None
    return browser_config.associations.get(db_hash)


class Client(BrowserClient):
    """BrowserClient with the extra protocol actions keepass-fs-hook needs."""

    def pair_database(self, kdbx: Path, timeout: float = 120.0) -> str:
        """Associate with the active database (which must be kdbx) and return its database hash.

        The user must approve the association in the KeePassXC window. The
        proposed id is 'keepass-fs-hook:<path>', but the id may be edited in the
        KeePassXC dialog - the returned hash is what matters, not the id.
        """
        self._ensure_keys()
        id_key = nacl.public.PrivateKey.generate()
        inner = {
            'action': 'associate',
            'key': base64.b64encode(bytes(self._public_key)).decode('ascii'),
            'idKey': base64.b64encode(bytes(id_key.public_key)).decode('ascii'),
            'id': association_id(kdbx),
        }
        nonce = nacl.utils.random(nacl.public.Box.NONCE_SIZE)
        message = {
            'action': 'associate',
            'message': self._encrypt(inner, nonce),
            'nonce': base64.b64encode(nonce).decode('ascii'),
        }
        old_timeout = self._socket.gettimeout() if self._socket else None
        if self._socket:
            self._socket.settimeout(timeout)
        response = self._send_json(message)
        if self._socket and old_timeout is not None:
            self._socket.settimeout(old_timeout)
        if not response or 'errorCode' in response:
            raise KeePassXCError(f'associate failed: {response}')
        decrypted = self._decrypt(response.get('message', ''), base64.b64decode(response.get('nonce', '')))
        if not decrypted or not decrypted.get('id') or not decrypted.get('hash'):
            raise KeePassXCError('associate failed: malformed response')
        association = Association(
            id=decrypted['id'],
            id_key=base64.b64encode(bytes(id_key.public_key)).decode('ascii'),
            key=base64.b64encode(bytes(id_key)).decode('ascii'),
        )
        self.config.associations[decrypted['hash']] = association
        return decrypted['hash']

    def get_database_entries(self) -> list[dict]:
        """Return title/uuid/url of all entries of the active database (KeePassXC >= 2.8.0)."""
        inner = {
            'action': 'get-database-entries',
            'keys': self._get_connection_keys(),
        }
        decrypted = self._send_encrypted('get-database-entries', inner)
        return decrypted.get('entries', [])

    def active_database_hash(self) -> Optional[str]:
        """Return the hash of the active database, or None if it is locked."""
        self._ensure_keys()
        response = self._send_get_databasehash()
        if not response or 'errorCode' in response or 'message' not in response:
            return None
        decrypted = self._decrypt(response['message'], base64.b64decode(response['nonce']))
        if not decrypted:
            return None
        return decrypted.get('hash')


def entry_title(entry_path: str) -> str:
    """Return the title part of a 'Group/Subgroup/Title' entry path."""
    return entry_path.rsplit('/', 1)[-1]


@dataclass
class EntryInfo:
    path: str
    uuid: str
    url: str


def group_paths(groups: list[Group]) -> dict[str, str]:
    """Map group uuid -> path relative to the root group (the root name is excluded)."""
    paths: dict[str, str] = {}

    def walk(group: Group, prefix: str) -> None:
        for child in group.children:
            path = f'{prefix}/{child.name}' if prefix else child.name
            paths[child.uuid] = path
            walk(child, path)

    for root in groups:
        walk(root, '')
    return paths


def list_entries(client: Client) -> list[EntryInfo]:
    """List all entries of the active database with full group paths.

    Only entries that have a URL are listed - the protocol can only read those.
    """
    paths = group_paths(client.get_database_groups())
    result = []
    for raw in client.get_database_entries():
        url = raw.get('url', '')
        if not url:
            continue
        for entry in client.get_logins(url):
            if entry.uuid != raw.get('uuid'):
                continue
            group_path = paths.get(entry.group_uuid, '')
            path = f'{group_path}/{entry.name}' if group_path else entry.name
            result.append(EntryInfo(path=path, uuid=entry.uuid, url=url))
    return result


def field_names(entry: Entry) -> list[str]:
    """Return the config-usable field names of an entry: password, notes, custom attributes."""
    names = ['password']
    for string_field in entry.string_fields:
        key = string_field.get('Key', '')
        if key == 'Notes':
            names.append('notes')
        elif key:
            names.append(key)
    return names


def find_entry(entries: list[dict], title: str) -> Optional[tuple[str, str]]:
    """Find an entry by exact title. Return (uuid, url), or None if zero/multiple matches or no URL."""
    matches = [e for e in entries if e.get('title') == title]
    if len(matches) != 1:
        return None
    url = matches[0].get('url', '')
    if not url:
        return None
    return matches[0].get('uuid', ''), url


def extract_field(entry: Entry, field: str) -> Optional[str]:
    """Extract a field from an entry: 'password', 'notes' or a custom attribute name."""
    if field == 'password':
        return entry.password or None
    key = 'Notes' if field == 'notes' else field
    for string_field in entry.string_fields:
        if string_field.get('Key') == key:
            return string_field.get('Value') or None
    return None
