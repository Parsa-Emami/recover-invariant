import io
import tarfile
import json
import tempfile
import unittest
import uuid
from pathlib import Path

from release_artifacts import archive_name, build, digest, inspect_archive, revision, validate_version, verify, unique_object, sbom, verify_source

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_version_policy(self):
        for value in ("v0.0.0", "v0.1.0-beta.1", "v1.2.3"):
            self.assertEqual(validate_version(value), value)
        for value in ("v01.2.3", "v1.2.3-beta.0", "../v1.2.3", "v1.2.3\n", "latest"):
            with self.assertRaises(ValueError):
                validate_version(value)

    def test_reproducible_build_and_verify(self):
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / "a", Path(directory) / "b"
            x = build(ROOT, a, "v0.0.0-beta.1")
            y = build(ROOT, b, "v0.0.0-beta.1")
            self.assertEqual(x, y)
            self.assertEqual(x["publication"], "not_authorized")
            self.assertEqual(verify(a, "v0.0.0-beta.1", revision(ROOT)), x)
            for path in a.iterdir():
                self.assertEqual(path.read_bytes(), (b / path.name).read_bytes())

    def test_refuse_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileExistsError):
                build(ROOT, Path(directory), "v0.0.0")

    def test_tampered_archive_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "dist"
            build(ROOT, dest, "v0.0.0")
            with (dest / archive_name("v0.0.0")).open("ab") as stream:
                stream.write(b"tamper")
            with self.assertRaises(ValueError):
                verify(dest, "v0.0.0", revision(ROOT))

    def test_wrong_revision_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "dist"
            build(ROOT, dest, "v0.0.0")
            with self.assertRaises(ValueError):
                verify(dest, "v0.0.0", "0" * 40)

    def test_wrong_sbom_even_with_recomputed_checksums(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "dist"
            build(ROOT, dest, "v0.0.0")
            bom = dest / "sbom.cdx.json"
            data = json.loads(bom.read_text())
            data["components"] = [{"name": "unreviewed"}]
            bom.write_text(json.dumps(data))
            archive = dest / archive_name("v0.0.0")
            (dest / "SHA256SUMS").write_text(f"{digest(archive)}  {archive.name}\n{digest(bom)}  {bom.name}\n")
            with self.assertRaises(ValueError):
                verify(dest, "v0.0.0", revision(ROOT))

    def test_extra_file_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "dist"
            build(ROOT, dest, "v0.0.0")
            (dest / "unexpected").touch()
            with self.assertRaises(ValueError):
                verify(dest, "v0.0.0", revision(ROOT))

    def test_symlink_artifact_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "dist"
            build(ROOT, dest, "v0.0.0")
            bom = dest / "sbom.cdx.json"
            other = Path(directory) / "other"
            bom.rename(other)
            bom.symlink_to(other)
            with self.assertRaises(ValueError):
                verify(dest, "v0.0.0", revision(ROOT))

    def test_duplicate_sbom_keys_rejected(self):
        with self.assertRaises(ValueError):
            json.loads('{"version":1,"version":2}', object_pairs_hook=unique_object)

    def test_unsafe_archive_members_rejected(self):
        for name, kind in (("../escape", tarfile.REGTYPE),
                           ("recover-invariant-v0.0.0/a/./b", tarfile.REGTYPE),
                           ("recover-invariant-v0.0.0/link", tarfile.SYMTYPE)):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "test.tar.gz"
                with tarfile.open(path, "w:gz") as archive:
                    entry = tarfile.TarInfo(name)
                    entry.type = kind
                    if kind == tarfile.SYMTYPE:
                        entry.linkname = "/outside"
                    else:
                        entry.size = 1
                    archive.addfile(entry, io.BytesIO(b"x") if kind == tarfile.REGTYPE else None)
                with self.assertRaises(ValueError):
                    inspect_archive(path, "v0.0.0")

    def test_cyclonedx_serial_is_deterministic_and_artifact_specific(self):
        first = sbom("v0.0.0-beta.1", "a" * 40, "b" * 64)
        second = sbom("v0.0.0-beta.1", "a" * 40, "c" * 64)
        self.assertEqual(first, sbom("v0.0.0-beta.1", "a" * 40, "b" * 64))
        self.assertEqual(uuid.UUID(first["serialNumber"]).version, 5)
        self.assertNotEqual(first["serialNumber"], second["serialNumber"])

    def test_source_match(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "dist"
            build(ROOT, dest, "v0.0.0")
            self.assertTrue(verify_source(ROOT, dest, "v0.0.0", revision(ROOT))["git_source_match"])

    def test_rehashed_altered_source_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "dist"
            version = "v0.0.0"
            sha = revision(ROOT)
            build(ROOT, dest, version)
            archive = dest / archive_name(version)
            replacement = Path(directory) / "replacement.tar.gz"
            with tarfile.open(archive, "r:gz") as original, tarfile.open(replacement, "w:gz") as changed:
                for member in original:
                    stream = original.extractfile(member) if member.isfile() else None
                    if member.name.endswith("/README.md"):
                        data = b"altered source"
                        member.size = len(data)
                        stream = io.BytesIO(data)
                    changed.addfile(member, stream)
            replacement.replace(archive)
            bom = dest / "sbom.cdx.json"
            bom.write_text(json.dumps(sbom(version, sha, digest(archive))))
            (dest / "SHA256SUMS").write_text(f"{digest(archive)}  {archive.name}\n{digest(bom)}  {bom.name}\n")
            self.assertEqual(verify(dest, version, sha)["status"], "verified")
            with self.assertRaises(ValueError):
                verify_source(ROOT, dest, version, sha)
