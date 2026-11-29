"""Deterministic source-only rehearsal artifacts. Not a release publisher."""
import argparse
import gzip
import hashlib
import json
import re
import subprocess
import tarfile
import uuid
from pathlib import Path, PurePosixPath

NAME = "recover-invariant"
VERSION = re.compile(r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-beta\.[1-9][0-9]*)?")
COMMIT = re.compile(r"[0-9a-f]{40}")
REQUIRED = {"README.md", "LICENSE", "NOTICE", "check.py", "contracts.py", "engine.py",
            "safe_files.py", "examples/pass-v1.json", "examples/finding.json",
            "examples/backup.txt", "docs/status.md"}


def validate_version(version):
    if not VERSION.fullmatch(version):
        raise ValueError("expected vMAJOR.MINOR.PATCH or vMAJOR.MINOR.PATCH-beta.N")
    return version


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout


def revision(root):
    sha = git(root, "rev-parse", "HEAD").decode("ascii").strip()
    if not COMMIT.fullmatch(sha):
        raise ValueError("invalid revision")
    return sha


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected regular artifact")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archive_name(version):
    return f"{NAME}-{validate_version(version)}.tar.gz"


def sbom(version, sha, archive_digest):
    # Stable per source revision, version and archive digest; required by the pinned attestation action.
    serial = uuid.uuid5(uuid.NAMESPACE_URL, f"https://github.com/Parsa-Emami/recover-invariant/{sha}/{version}/{archive_digest}")
    return {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
            "serialNumber": serial.urn,
            "metadata": {"component": {"type": "application", "bom-ref": NAME, "name": NAME,
                                        "version": version[1:], "licenses": [{"license": {"id": "Apache-2.0"}}],
                                        "hashes": [{"alg": "SHA-256", "content": archive_digest}],
                                        "properties": [{"name": "recover-invariant:source-commit", "value": sha},
                                                       {"name": "recover-invariant:scope", "value": "offline-source-only"}]}},
            "components": [], "dependencies": [{"ref": NAME, "dependsOn": []}]}


def inspect_archive(path, version):
    prefix = f"{NAME}-{version}"
    names = set()
    with tarfile.open(path, "r:gz") as archive:
        for member in archive:
            parts = PurePosixPath(member.name).parts
            if (not parts or parts[0] != prefix or ".." in parts or
                    member.name.startswith("/") or not (member.isfile() or member.isdir())):
                raise ValueError("unsafe archive entry")
            canonical = "/".join(parts)
            if (member.name.rstrip("/") != canonical or "\\" in member.name
                    or any(ord(c) < 32 or ord(c) == 127 for c in member.name)):
                raise ValueError("noncanonical archive entry")
            if canonical in names:
                raise ValueError("duplicate archive entry")
            names.add(canonical)
    if not {f"{prefix}/{name}" for name in REQUIRED}.issubset(names):
        raise ValueError("incomplete source archive")


def build(root, target, version):
    sha = revision(root)
    name = archive_name(version)
    # Exclusive output directory: no overwriting an existing artifact or symlink.
    target.mkdir(mode=0o700, parents=False, exist_ok=False)
    archive = target / name
    # Explicit gzip metadata and exact Git tree, not the working directory.
    raw = git(root, "archive", "--format=tar", f"--prefix={NAME}-{version}/", sha)
    with archive.open("xb") as output:
        with gzip.GzipFile(filename="", fileobj=output, mode="wb", mtime=0, compresslevel=9) as zipped:
            zipped.write(raw)
    inspect_archive(archive, version)
    bom = target / "sbom.cdx.json"
    bom.write_text(json.dumps(sbom(version, sha, digest(archive)), sort_keys=True, indent=2) + "\n", encoding="utf-8")
    (target / "SHA256SUMS").write_text(
        "".join(f"{digest(path)}  {path.name}\n" for path in (archive, bom)), encoding="ascii")
    return verify(target, version, sha)


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate SBOM key")
        obj[key] = value
    return obj


def verify(target, version, sha):
    if not COMMIT.fullmatch(sha):
        raise ValueError("expected full commit SHA")
    name = archive_name(version)
    expected = {name, "sbom.cdx.json", "SHA256SUMS"}
    if target.is_symlink() or not target.is_dir() or {p.name for p in target.iterdir()} != expected:
        raise ValueError("unexpected artifact set")
    archive, bom, sums = (target / name, target / "sbom.cdx.json", target / "SHA256SUMS")
    digest(sums)
    actual = {name: digest(archive), bom.name: digest(bom)}
    if sums.read_text(encoding="ascii") != "".join(f"{value}  {key}\n" for key, value in actual.items()):
        raise ValueError("checksum manifest mismatch")
    if json.loads(bom.read_text(encoding="utf-8"), object_pairs_hook=unique_object) != sbom(version, sha, actual[name]):
        raise ValueError("SBOM profile mismatch")
    inspect_archive(archive, version)
    return {"version": version, "source_commit": sha, "sha256": actual,
            "sbom_profile": "CycloneDX 1.6 offline-source-only", "status": "verified",
            "publication": "not_authorized"}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("version", type=validate_version)
    parser.add_argument("--output", type=Path, default=Path("dist"))
    parser.add_argument("--verify", metavar="COMMIT")
    args = parser.parse_args()
    result = verify(args.output, args.version, args.verify) if args.verify else build(Path.cwd(), args.output, args.version)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
