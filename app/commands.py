"""CLI commands for inspecting paired KeePassXC databases."""
import sys
from pathlib import Path

from keepassxc_browser_api.config import BrowserConfig
from keepassxc_browser_api.exceptions import KeePassXCError

from app.config import Config, Database, browser_api_path, databases_path
from app.kpxc import Client, association_for, field_names, hash_for, list_entries, load_hashes


def find_database(config: Config, name: str) -> Database:
    """Return the configured database with the given name, or exit with an error."""
    for database in config.databases:
        if database.name == name:
            return database
    names = ', '.join(database.name for database in config.databases)
    sys.exit(f'unknown database name: {name} (configured: {names})')


def open_named_database(config: Config, config_path: Path, name: str) -> tuple[Client, Database]:
    """Return a client for the named database, which must be paired, unlocked and the active tab."""
    database = find_database(config, name)
    browser_config = BrowserConfig.load(browser_api_path(config_path))
    hashes = load_hashes(databases_path(config_path))
    association = association_for(browser_config, hashes, database.kdbx)
    if association is None:
        sys.exit(f'{name}: not paired - run: keepass-fs-hook pair')
    client = Client(browser_config)
    try:
        unlocked = client.test_associate(association)
    except KeePassXCError as e:
        sys.exit(f'cannot reach KeePassXC: {e}')
    if not unlocked:
        sys.exit(f'{name}: database is locked')
    if client.active_database_hash() != hash_for(hashes, database.kdbx):
        sys.exit(f'{name}: database is unlocked but not the active tab in KeePassXC - switch to it and retry')
    return client, database


def list_items(config: Config, config_path: Path, name: str) -> None:
    """Print all entries of the named database as group/sub-group/title."""
    client, _ = open_named_database(config, config_path, name)
    for info in list_entries(client):
        print(info.path)


def list_item_entries(config: Config, config_path: Path, name: str, item_path: str) -> None:
    """Print the available field names of one entry (password, notes, custom attributes)."""
    client, _ = open_named_database(config, config_path, name)
    match = next((e for e in list_entries(client) if e.path == item_path), None)
    if match is None:
        sys.exit(f'entry not found in {name}: {item_path}')
    entry = next((e for e in client.get_logins(match.url) if e.uuid == match.uuid), None)
    if entry is None:
        sys.exit(f'entry not readable: {item_path}')
    for field_name in field_names(entry):
        print(field_name)
