"""Some utility functions for the run module."""

import os
import stat
import tempfile
from pathlib import Path


def create_build_dir(work_dir: Path, name: str) -> Path:
    """Create a new directory in work_dir to build a program in.

    It is called name if possible. If that is taken, e.g. by another submission
    with the same file name, a unique suffix is added. Safe to call concurrently.
    """
    build_dir = work_dir / name
    try:
        # Don't check for existence first: another thread may create it in between
        build_dir.mkdir(parents=True)
    except FileExistsError:
        build_dir = Path(tempfile.mkdtemp(prefix=f'{name}-', dir=work_dir))
    return build_dir


def check_build_dir(build_dir: Path) -> str | None:
    """Check that a build only produced regular files and directories.

    Symlinks are not followed.

    Returns:
        an error message listing everything else (symlinks, fifos, sockets,
        devices, ...) found in build_dir, or None if there is nothing else.
    """
    special = []
    for path, dirnames, filenames in os.walk(build_dir):
        for name in dirnames + filenames:
            entry = Path(path) / name
            mode = entry.lstat().st_mode
            if not stat.S_ISREG(mode) and not stat.S_ISDIR(mode):
                special.append(entry.relative_to(build_dir))
    if not special:
        return None
    names = ', '.join(str(path) for path in sorted(special))
    return f'Build produced something other than regular files and directories: {names}'
