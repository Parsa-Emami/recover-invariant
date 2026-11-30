"""Validate repository documentation links and executable CLI examples."""
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
REPO_PREFIX = "https://github.com/Parsa-Emami/recover-invariant/blob/main/"
MD_LINK = re.compile(r"(?<!!)\[[^\]\n]+\]\(([^)\s]+)\)")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()
        self.duplicates = set()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            key = values["id"]
            if key in self.ids:
                self.duplicates.add(key)
            self.ids.add(key)
        for attr in ("href", "src"):
            if attr in values:
                self.links.append(values[attr])


def validate_link(root, source, link, ids=None):
    if link.startswith(REPO_PREFIX):
        link = link[len(REPO_PREFIX):]
        base = root
    else:
        base = source.parent
    parsed = urlsplit(link)
    if parsed.scheme in ("http", "https", "mailto"):
        return
    if parsed.scheme or parsed.netloc:
        raise ValueError("unsupported link scheme")
    if not parsed.path:
        if parsed.fragment and ids is not None and unquote(parsed.fragment) not in ids:
            raise ValueError("missing HTML anchor")
        return
    target = (base / unquote(parsed.path)).resolve()
    if not target.is_relative_to(root.resolve()) or not target.exists():
        raise ValueError("missing or outside repository target")


def check_links(root):
    files = sorted(set(root.glob("*.md")) | set((root / "docs").rglob("*.md"))
                   | set((root / "docs").rglob("*.html"))
                   | set((root / ".github").rglob("*.md")))
    checked = 0
    errors = []
    for source in files:
        content = source.read_text(encoding="utf-8")
        ids = None
        if source.suffix == ".html":
            page = Page()
            page.feed(content)
            ids = page.ids
            links = page.links
            if page.duplicates:
                errors.append(f"{source.relative_to(root)}: duplicate HTML ids")
        else:
            links = MD_LINK.findall(content)
        for link in links:
            try:
                validate_link(root, source, link, ids)
            except ValueError as exc:
                errors.append(f"{source.relative_to(root)}: {link}: {exc}")
            checked += 1
    return len(files), checked, errors


def smoke(root):
    schema = "recover-invariant.checksum.report.v1"
    for fixture, code, status, findings in (
        ("examples/pass-v1.json", 0, "ok", []),
        ("examples/finding.json", 1, "findings", [{"code": "checksum_mismatch"}]),
    ):
        result = subprocess.run([sys.executable, "-B", "check.py", "--output-version", "v1", fixture],
                                cwd=root, capture_output=True, text=True, timeout=15, check=False)
        if result.returncode != code or result.stderr or json.loads(result.stdout) != {
                "schema": schema, "status": status, "findings": findings}:
            raise ValueError("documented CLI example differs from implementation")


def main():
    files, links, errors = check_links(ROOT)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    smoke(ROOT)
    print(json.dumps({"files_checked": files, "link_references_checked": links,
                      "cli_examples_passed": 2, "external_urls_fetched": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
