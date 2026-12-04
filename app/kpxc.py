"""KeePassXC browser protocol helpers built on keepassxc-browser-api."""
import base64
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
from keepassxc_browser_api.models import Entry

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


def association_for(browser_config: BrowserConfig, kdbx: Path) -> Optional[Association]:
    """Return the stored association for kdbx, or None if it was never paired."""
    wanted = association_id(kdbx)
    for association in browser_config.associations.values():
        if association.id == wanted:
            return association
    return None


def hash_for(browser_config: BrowserConfig, kdbx: Path) -> Optional[str]:
    """Return the database hash under which the association for kdbx is stored."""
    wanted = association_id(kdbx)
    for db_hash, association in browser_config.associations.items():
        if association.id == wanted:
            return db_hash
    return None


class Client(BrowserClient):
    """BrowserClient with the extra protocol actions keepass-fs-hook needs."""

    def associate_with_id(self, assoc_id: str, timeout: float = 120.0) -> Association:
        """Associate with the active database under a client-chosen id.

        The user must approve the association in the KeePassXC window. The
        association is stored in the config, keyed by the database hash.
        """
        self._ensure_keys()
        id_key = nacl.public.PrivateKey.generate()
        inner = {
            'action': 'associate',
            'key': base64.b64encode(bytes(self._public_key)).decode('ascii'),
            'idKey': base64.b64encode(bytes(id_key.public_key)).decode('ascii'),
            'id': assoc_id,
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
        return association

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
