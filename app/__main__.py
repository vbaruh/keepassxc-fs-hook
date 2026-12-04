"""Command line entry point of keepass-fs-hook."""
import argparse
from pathlib import Path

from app.config import Config, browser_api_path, databases_path, default_config_path, load_config


def pair(config: Config, config_path: Path) -> None:
    """Pair all configured databases with KeePassXC.

    For each database, the user must approve the association in the KeePassXC
    window while that database is the active tab. The pairing keys are stored
    in browser-api.json and the kdbx path -> database hash mapping in
    databases.json, both next to the app config.
    """
    from keepassxc_browser_api.config import BrowserConfig

    from app.kpxc import Client, association_for, load_hashes, save_hashes

    keys_path = browser_api_path(config_path)
    hashes_path = databases_path(config_path)
    browser_config = BrowserConfig.load(keys_path)
    hashes = load_hashes(hashes_path)
    client = Client(browser_config)
    changed = False
    for database in config.databases:
        if association_for(browser_config, hashes, database.kdbx) is not None:
            print(f'{database.kdbx}: already paired')
            continue
        print(f'{database.kdbx}: approve the association in the KeePassXC window (database must be the active tab)')
        db_hash = client.pair_database(database.kdbx)
        hashes[str(database.kdbx.resolve())] = db_hash
        changed = True
        print(f'{database.kdbx}: paired')
    browser_config.save(keys_path)
    if changed:
        save_hashes(hashes_path, hashes)


def main() -> None:
    """Parse arguments, load the config and run the requested command."""
    parser = argparse.ArgumentParser(
        prog='keepass-fs-hook',
        description='Extract secrets on the filesystem while a KeePassXC database is unlocked.',
    )
    parser.add_argument(
        '--config',
        type=Path,
        default=default_config_path(),
        help='path to the TOML config file (default: %(default)s)',
    )
    subparsers = parser.add_subparsers(dest='command', required=True)
    subparsers.add_parser('run', help='run the service loop')
    subparsers.add_parser('pair', help='pair the configured databases with KeePassXC')
    list_items_parser = subparsers.add_parser('list-items', help='list all entries of a database as group/sub-group/title')
    list_items_parser.add_argument('name', help='name of the [[database]] in the config')
    list_item_entries_parser = subparsers.add_parser('list-item-entries', help='list the available field names of an entry')
    list_item_entries_parser.add_argument('name', help='name of the [[database]] in the config')
    list_item_entries_parser.add_argument('item', help='entry path as shown by list-items')
    args = parser.parse_args()
    config = load_config(args.config)
    if args.command == 'pair':
        pair(config, args.config)
    elif args.command == 'run':
        from app.service import run
        run(config, args.config)
    elif args.command == 'list-items':
        from app.commands import list_items
        list_items(config, args.config, args.name)
    else:
        from app.commands import list_item_entries
        list_item_entries(config, args.config, args.name, args.item)


if __name__ == '__main__':
    main()
