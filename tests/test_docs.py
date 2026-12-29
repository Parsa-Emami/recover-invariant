import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from docs_check import Page, check_links, validate_link, smoke, ROOT


class DocumentationTests(unittest.TestCase):
    def test_repository_links(self):
        files, links, errors = check_links(ROOT)
        self.assertGreater(files, 10)
        self.assertGreater(links, 20)
        self.assertEqual(errors, [])

    def test_documented_examples(self):
        smoke(ROOT)

    def test_upgrade_examples_preserve_the_source_and_discard_failed_output(self):
        guide = (ROOT / "docs/cli.md").read_text(encoding="utf-8").split("## Upgrade\n", 1)[1]
        success, failure = re.findall(r"```sh\n(.*?)```", guide.split("\n## ", 1)[0], re.S)
        function, call = success.rsplit("check_upgrade examples/pass.json", 1)
        self.assertFalse(call.strip())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for module in ROOT.glob("*.py"):
                shutil.copyfile(module, root / module.name)
            examples = root / "examples"
            examples.mkdir()
            for name in ("pass.json", "backup.txt"):
                shutil.copyfile(ROOT / "examples" / name, examples / name)
            (examples / "upgraded.json").write_text("existing user file", encoding="utf-8")

            def snapshot():
                return {file.name: (file.stat().st_ino, file.read_bytes()) for file in examples.iterdir()}

            original = snapshot()
            valid = subprocess.run(["sh", "-c", success], cwd=root, text=True,
                                   capture_output=True, timeout=15, check=False)
            self.assertEqual((valid.returncode, valid.stderr), (0, ""))
            self.assertEqual(json.loads(valid.stdout), {
                "schema": "recover-invariant.checksum.report.v1", "status": "ok", "findings": []})
            self.assertEqual(snapshot(), original)
            invalid = subprocess.run(["sh", "-c", function + failure], cwd=root, text=True,
                                     capture_output=True, timeout=15, check=False)
            self.assertEqual((invalid.returncode, invalid.stdout), (2, ""))
            self.assertEqual(invalid.stderr, "Upgrade failed (exit 2). Verification skipped.\n")
            self.assertEqual(snapshot(), original)

    def test_missing_target(self):
        with self.assertRaises(ValueError):
            validate_link(ROOT, ROOT / "README.md", "missing-doc.md")

    def test_escape(self):
        with self.assertRaises(ValueError):
            validate_link(ROOT, ROOT / "README.md", "../")

    def test_html_anchor(self):
        validate_link(ROOT, ROOT / "docs/index.html", "#quickstart", {"quickstart"})
        with self.assertRaises(ValueError):
            validate_link(ROOT, ROOT / "docs/index.html", "#missing", {"quickstart"})

    def test_duplicate_id(self):
        page = Page()
        page.feed('<p id="x">a</p><p id="x">b</p>')
        self.assertEqual(page.duplicates, {"x"})

    def test_github_main_link(self):
        validate_link(ROOT, ROOT / "docs/index.html",
                      "https://github.com/Parsa-Emami/recover-invariant/blob/main/docs/cli.md")

    def test_bad_scheme(self):
        with self.assertRaises(ValueError):
            validate_link(ROOT, ROOT / "docs/index.html", "javascript:alert(1)")

    def test_detect_broken_markdown(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "README.md").write_text("[bad](no.md)")
            self.assertEqual(len(check_links(root)[2]), 1)

    def test_community_template_links_are_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            templates = root / ".github" / "ISSUE_TEMPLATE"
            templates.mkdir(parents=True)
            (templates / "bug.md").write_text("[missing](../../SECURITY.md)")
            self.assertEqual(len(check_links(root)[2]), 1)

    def test_community_templates_and_governance_present(self):
        for path in ("GOVERNANCE.md", "docs/community.md", ".github/ISSUE_TEMPLATE/config.yml",
                     ".github/ISSUE_TEMPLATE/feedback.md", ".github/pull_request_template.md"):
            self.assertTrue((ROOT / path).is_file(), path)
        config = (ROOT / ".github/ISSUE_TEMPLATE/config.yml").read_text()
        self.assertIn("blank_issues_enabled: false", config)
        self.assertIn("/security/advisories/new", config)
