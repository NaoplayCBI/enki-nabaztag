"""Conservative cleanup of private audio spools on POSIX hosts."""
import fcntl
import logging
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import time

LOG = logging.getLogger(__name__)
ORPHAN_GRACE = 900
SCAN_INTERVAL = 60
PREFIX = "enki-private-"
MARKER = ".owner.lock"
NAME = re.compile(r"enki-private-[a-z0-9_]{8}")


def _private_directory(info):
    return (stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o700)


def _private_marker(info):
    return (stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1)


def create_spool():
    """Return a path and an open, exclusively locked ownership descriptor."""
    path = Path(tempfile.mkdtemp(prefix=PREFIX))
    fd = None
    try:
        fd = os.open(path / MARKER, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.fchmod(fd, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return path, fd
    except BaseException:
        if fd is not None:
            os.close(fd)
        shutil.rmtree(path, ignore_errors=True)
        raise


def close_spool(path, fd):
    """Keep the ownership lock until normal shutdown cleanup finishes."""
    try:
        shutil.rmtree(path, ignore_errors=True)
    finally:
        os.close(fd)


def _old_tree(path, cutoff):
    """Reject unexpected objects and require every entry to be old enough."""
    info = path.lstat()
    if max(info.st_mtime, info.st_ctime) > cutoff or info.st_uid != os.getuid():
        return False
    if stat.S_ISDIR(info.st_mode):
        return _private_directory(info) and all(_old_tree(p, cutoff) for p in path.iterdir())
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def purge_orphans(root, active, *, now=None):
    """Remove only expired, marked, unlocked spools; never follow symlinks.

    Legacy unmarked directories require manual review with the old process
    stopped. A lock is proof of ownership only for versions using this protocol.
    """
    if not shutil.rmtree.avoids_symlink_attacks:
        return
    cutoff = (time.time() if now is None else now) - ORPHAN_GRACE
    try:
        candidates = list(Path(root).iterdir())
    except OSError:
        LOG.warning("Unable to enumerate private audio spools")
        return
    for candidate in candidates:
        if candidate == active or not NAME.fullmatch(candidate.name):
            continue
        fd = None
        try:
            directory = candidate.lstat()
            if not _private_directory(directory):
                continue
            fd = os.open(candidate / MARKER, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            marker = os.fstat(fd)
            if not _private_marker(marker):
                continue
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            if not os.path.samestat(directory, candidate.lstat()):
                continue
            if not os.path.samestat(marker, (candidate / MARKER).lstat()):
                continue
            if _old_tree(candidate, cutoff):
                shutil.rmtree(candidate)
        except FileNotFoundError:
            continue
        except OSError:
            LOG.warning("Unable to inspect or remove a private audio spool")
        finally:
            if fd is not None:
                os.close(fd)
