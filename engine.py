import errno
import hashlib
import re
from pathlib import Path

from safe_files import BACKUP_LIMIT, confined_file


def evaluate(data, fixture_path):
    name = data["backup_file"]
    expected = data["sha256"]
    if not isinstance(name, str) or not name or "\x00" in name:
        raise ValueError("invalid backup path")
    supplied = Path(name)
    if supplied.is_absolute() or not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("expected a relative file and a lowercase SHA-256 digest")
    missing = [{"code": "backup_missing_or_outside_fixture_directory"}]
    root = fixture_path.absolute().parent.resolve()
    try:
        candidate = (root / supplied).resolve(strict=True)
    except (FileNotFoundError, NotADirectoryError):
        return missing
    except RuntimeError:
        raise ValueError("unresolvable backup path") from None
    if not candidate.is_relative_to(root) or candidate == root:
        return missing
    try:
        # Resolve permitted in-root aliases first, then traverse the resolved
        # relative path by descriptor; never follow a substituted symlink.
        with confined_file(root, candidate.relative_to(root).parts) as (backup, info):
            if info.st_size > BACKUP_LIMIT:
                raise ValueError("backup exceeds size limit")
            digest = hashlib.sha256()
            remaining = BACKUP_LIMIT + 1
            while remaining:
                chunk = backup.read(min(65536, remaining))
                if not chunk:
                    break
                digest.update(chunk)
                remaining -= len(chunk)
            if not remaining:
                raise ValueError("backup exceeds size limit")
            actual = digest.hexdigest()
    except OSError as error:
        if error.errno in (errno.ENOENT, errno.ENOTDIR):
            return missing
        raise
    return [] if actual == expected else [{"code": "checksum_mismatch"}]
