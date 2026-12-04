"""Command line entry point of keepass-fs-hook."""
import argparse
from pathlib import Path

from app.config import default_config_path, load_config


def main() -> None:
    """Parse arguments, load the config and run the service loop."""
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
    args = parser.parse_args()
    config = load_config(args.config)
    from app.service import run
    run(config)


if __name__ == '__main__':
    main()
