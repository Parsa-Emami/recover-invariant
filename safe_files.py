"""Descriptor-based local reads; fail closed when POSIX protections are unavailable."""
import os
import stat
from contextlib import contextmanager

FIXTURE_LIMIT = 2 * 1024 * 1024
BACKUP_LIMIT = 64 * 1024 * 1024


def require_platform():
    if (not all(hasattr(os, name) for name in ("O_NOFOLLOW", "O_NONBLOCK", "O_DIRECTORY"))
            or os.open not in os.supports_dir_fd):
        raise ValueError("secure local file reads require POSIX descriptor support")


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@contextmanager
def regular_file(path, *, dir_fd=None):
    require_platform()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("not a regular file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            yield stream, before
            if identity(os.fstat(fd)) != identity(before):
                raise ValueError("file changed during read")
    finally:
        os.close(fd)


@contextmanager
def confined_file(root, parts):
    require_platform()
    if not parts or any(part in ("", ".", "..") for part in parts):
        raise ValueError("invalid confined path")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(root, flags)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        with regular_file(parts[-1], dir_fd=fd) as value:
            yield value
    finally:
        os.close(fd)
