"""Loading and validation of the TOML configuration."""
from dataclasses import dataclass
import os
from pathlib import Path
import tomllib


@dataclass
class Item:
    name: str
    uuid: str
    field: str
    target: Path


@dataclass
class Database:
    name: str
    kdbx: Path
    items: list[Item]


@dataclass
class Config:
    databases: list[Database]


def default_config_path() -> Path:
    """Return $XDG_CONFIG_HOME/keepassxc-fs-hook/config.toml."""
    xdg_config_home = os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config'))
    return Path(xdg_config_home) / 'keepassxc-fs-hook' / 'config.toml'


def browser_api_path(config_path: Path) -> Path:
    """Return the pairing keys file, stored next to the app config (browser-api.json)."""
    return config_path.with_name('browser-api.json')


def databases_path(config_path: Path) -> Path:
    """Return the file mapping kdbx paths to KeePassXC database hashes (databases.json)."""
    return config_path.with_name('databases.json')


def load_config(path: Path) -> Config:
    """Load the TOML config at path. Raises ValueError on missing keys."""
    with open(path, 'rb') as f:
        raw = tomllib.load(f)
    try:
        databases = [
            Database(
                name=raw_database['name'],
                kdbx=Path(raw_database['kdbx']),
                items=[
                    Item(
                        name=raw_item['name'],
                        uuid=raw_item['uuid'],
                        field=raw_item['field'],
                        target=Path(raw_item['target']),
                    )
                    for raw_item in raw_database.get('item', [])
                ],
            )
            for raw_database in raw['database']
        ]
    except KeyError as e:
        raise ValueError(f'{path}: missing key {e}') from e
    names = [database.name for database in databases]
    if len(set(names)) != len(names):
        raise ValueError(f'{path}: duplicate database name')
    for database in databases:
        item_names = [item.name for item in database.items]
        if len(set(item_names)) != len(item_names):
            raise ValueError(f'{path}: duplicate item name in database {database.name}')
    return Config(databases=databases)
