"""Service loop: watch KeePassXC lock state and reconcile extracted files."""
import json
import logging
import queue
import signal
import socket
import threading
from pathlib import Path
from types import FrameType
from typing import Callable, Optional

from keepassxc_browser_api.config import BrowserConfig
from keepassxc_browser_api.exceptions import KeePassXCError, ProtocolError

from app.config import Config, Database, browser_api_path, databases_path
from app.files import remove_secret, write_secret
from app.kpxc import (
    Client,
    association_for,
    extract_field,
    find_entry_by_uuid,
    hash_for,
    load_hashes,
    socket_path,
)

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 30.0
BROADCAST_ACTIONS = ('database-locked', 'database-unlocked')


class BroadcastListener(threading.Thread):
    """Listens for database-locked/database-unlocked broadcasts on a dedicated socket."""

    def __init__(self, events: 'queue.Queue[str]') -> None:
        super().__init__(daemon=True)
        self.events = events
        self._stopped = threading.Event()

    def stop(self) -> None:
        """Stop the listener thread."""
        self._stopped.set()

    def run(self) -> None:
        while not self._stopped.is_set():
            try:
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.settimeout(5.0)
                sock.connect(socket_path())
                sock.settimeout(None)
                logger.info('listening for KeePassXC lock/unlock broadcasts')
                self._read_loop(sock)
            except OSError as e:
                logger.debug('broadcast listener: %s', e)
                self._stopped.wait(5.0)

    def _read_loop(self, sock: socket.socket) -> None:
        buffer = ''
        decoder = json.JSONDecoder()
        while not self._stopped.is_set():
            data = sock.recv(65536)
            if not data:
                raise OSError('KeePassXC closed the broadcast connection')
            buffer += data.decode('utf-8')
            while buffer:
                try:
                    obj, end = decoder.raw_decode(buffer)
                except json.JSONDecodeError:
                    break
                buffer = buffer[end:].lstrip()
                action = obj.get('action', '')
                if action in BROADCAST_ACTIONS:
                    self.events.put(action)


def reconcile(
    config: Config,
    is_unlocked: Callable[[Path], bool],
    extract: Callable[[Database], None],
    states: dict[Path, bool],
) -> None:
    """Reconcile extracted files with the current lock state of each database."""
    for database in config.databases:
        unlocked = is_unlocked(database.kdbx)
        previous = states.get(database.kdbx, False)
        if unlocked and (not previous or any(not item.target.exists() for item in database.items)):
            extract(database)
        elif not unlocked and previous:
            for item in database.items:
                remove_secret(item.target)
                logger.info('removed %s (database locked)', item.target)
        states[database.kdbx] = unlocked


def make_probe(client: Client, browser_config: BrowserConfig, hashes: dict[str, str]) -> Callable[[Path], bool]:
    """Return a function reporting whether the database of a kdbx path is currently unlocked."""

    def is_unlocked(kdbx: Path) -> bool:
        association = association_for(browser_config, hashes, kdbx)
        if association is None:
            logger.warning('no association for %s - run: keepassxc-fs-hook pair', kdbx)
            return False
        client.disconnect()
        try:
            return client.test_associate(association)
        except KeePassXCError as e:
            logger.debug('test-associate failed for %s: %s', kdbx, e)
            return False

    return is_unlocked


def extract_database(client: Client, browser_config: BrowserConfig, hashes: dict[str, str], database: Database) -> None:
    """Extract all configured items of a database. Only works while it is the active database."""
    expected_hash = hash_for(hashes, database.kdbx)
    if expected_hash is None:
        return
    active_hash = client.active_database_hash()
    if active_hash != expected_hash:
        logger.debug('%s is unlocked but not the active database, skipping extraction', database.kdbx)
        return
    try:
        entries = client.get_database_entries()
    except ProtocolError as e:
        if e.error_code == 19:
            logger.error(
                'KeePassXC denied get-database-entries (code 19): enable '
                '"Allow limited access to all entries in connected databases" in '
                'KeePassXC Settings -> Browser Integration'
            )
            return
        raise
    for item in database.items:
        found = find_entry_by_uuid(entries, item.uuid)
        if found is None:
            logger.error('entry %s (%s) not found in %s', item.name, item.uuid, database.kdbx)
            continue
        uuid, url = found
        if not url:
            logger.warning(
                'item %s with UUID %s has no URL - the browser protocol can only read entries '
                'matched by URL (get-logins), so this item cannot be extracted; set any URL on '
                'the entry in KeePassXC (e.g. keepassxc-fs-hook://%s)',
                item.name, item.uuid, item.name,
            )
            continue
        entry = next((e for e in client.get_logins(url) if e.uuid == uuid), None)
        if entry is None:
            logger.error('entry %s (%s) not returned by get-logins', item.name, url)
            continue
        value = extract_field(entry, item.field)
        if value is None:
            logger.error('field %s not found on entry %s', item.field, item.name)
            continue
        write_secret(item.target, value)
        logger.info('extracted %s -> %s', item.name, item.target)


def remove_all_extracted(config: Config) -> None:
    """Remove the target file of every configured item, logging each removal."""
    for database in config.databases:
        for item in database.items:
            if item.target.exists():
                remove_secret(item.target)
                logger.info('removed %s', item.target)


def _exit_on_sigterm(signum: int, frame: Optional[FrameType]) -> None:
    raise SystemExit(0)


def run(config: Config, config_path: Path) -> None:
    """Run the service loop until stopped; remove all extracted files on shutdown."""
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    remove_all_extracted(config)
    browser_config = BrowserConfig.load(browser_api_path(config_path))
    hashes = load_hashes(databases_path(config_path))
    client = Client(browser_config)
    events: queue.Queue[str] = queue.Queue()
    listener = BroadcastListener(events)
    listener.start()
    probe = make_probe(client, browser_config, hashes)
    states: dict[Path, bool] = {}

    def extract(database: Database) -> None:
        try:
            extract_database(client, browser_config, hashes, database)
        except KeePassXCError as e:
            logger.error('extraction failed for %s: %s', database.kdbx, e)

    previous_sigterm_handler = signal.signal(signal.SIGTERM, _exit_on_sigterm)
    try:
        reconcile(config, probe, extract, states)
        while True:
            try:
                event = events.get(timeout=POLL_INTERVAL_SECONDS)
                logger.debug('broadcast: %s', event)
            except queue.Empty:
                pass
            reconcile(config, probe, extract, states)
    finally:
        signal.signal(signal.SIGTERM, previous_sigterm_handler)
        listener.stop()
        remove_all_extracted(config)
        logger.info('service stopped - removed all extracted files')
