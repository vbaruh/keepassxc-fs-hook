"""Command line entry point of keepass-fs-hook."""
import argparse
from pathlib import Path

from app.config import Config, browser_api_path, default_config_path, load_config


def pair(config: Config, config_path: Path) -> None:
    """Pair all configured databases with KeePassXC.

    For each database, the user must approve the association in the KeePassXC
    window while that database is the active tab. The pairing keys are stored
    in browser-api.json next to the app config.
    """
    from keepassxc_browser_api.config import BrowserConfig

    from app.kpxc import Client, association_for, association_id

    keys_path = browser_api_path(config_path)
    browser_config = BrowserConfig.load(keys_path)
    client = Client(browser_config)
    for database in config.databases:
        if association_for(browser_config, database.kdbx) is not None:
            print(f'{database.kdbx}: already paired')
            continue
        print(f'{database.kdbx}: approve the association in the KeePassXC window (database must be the active tab)')
        client.associate_with_id(association_id(database.kdbx))
        print(f'{database.kdbx}: paired')
    browser_config.save(keys_path)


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
    args = parser.parse_args()
    config = load_config(args.config)
    if args.command == 'pair':
        pair(config, args.config)
    else:
        from app.service import run
        run(config, args.config)


if __name__ == '__main__':
    main()
