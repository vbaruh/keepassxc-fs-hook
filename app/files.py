"""Atomic writing and removal of extracted secret files."""
import os
from pathlib import Path


def write_secret(target: Path, content: str) -> None:
    """Write content to target atomically with 0600 permissions."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + '.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        f.write(content)
    os.chmod(tmp, 0o600)
    os.replace(tmp, target)


def remove_secret(target: Path) -> None:
    """Remove target if it exists."""
    target.unlink(missing_ok=True)
