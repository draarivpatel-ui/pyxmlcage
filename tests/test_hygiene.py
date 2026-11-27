from __future__ import annotations

import os
import re
import subprocess
import unittest
from pathlib import Path

from helpers import REPO_ROOT


EXCLUDED_DIRS = {".git", "build", "dist", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache"}
TEXT_SUFFIXES = {".py", ".md", ".toml", ".yml", ".yaml", ".txt", ".in", ".gitattributes", ".gitignore"}


def filesystem_files():
    output = []
    for root, dirs, files in os.walk(str(REPO_ROOT)):
        dirs[:] = [name for name in dirs if name not in EXCLUDED_DIRS and not name.endswith(".egg-info")]
        for name in files:
            if name.endswith((".pyc", ".pyo")):
                continue
            output.append(str(Path(root, name).relative_to(REPO_ROOT)))
    return sorted(output)


def tracked_files():
    try:
        result = subprocess.run(
            ["git", "ls-files"],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return filesystem_files()
    if result.returncode != 0:
        return filesystem_files()
    files = sorted(line for line in result.stdout.decode("utf-8").splitlines() if line)
    return files or filesystem_files()


def read_text_file(relative):
    return (REPO_ROOT / relative).read_text(encoding="utf-8")


class RepositoryHygieneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = tracked_files()

    def test_file_inventory_is_not_empty(self):
        self.assertGreater(len(self.files), 20)

    def test_no_tracked_pycache_or_bytecode(self):
        bad = [name for name in self.files if "__pycache__" in name or name.endswith((".pyc", ".pyo"))]
        self.assertEqual(bad, [])

    def test_no_build_or_distribution_output_tracked(self):
        bad = [name for name in self.files if name.startswith(("build/", "dist/")) or name.endswith(".egg-info/PKG-INFO")]
        self.assertEqual(bad, [])

    def test_no_em_or_en_dashes_in_public_text(self):
        offenders = []
        for name in self.files:
            path = REPO_ROOT / name
            if path.suffix not in TEXT_SUFFIXES and path.name not in (".gitattributes", ".gitignore", "LICENSE"):
                continue
            data = path.read_bytes()
            if b"\xe2\x80\x94" in data or b"\xe2\x80\x93" in data:
                offenders.append(name)
        self.assertEqual(offenders, [])

    def test_no_private_paths_or_private_emails(self):
        offenders = []
        markers = (b"/" + b"Users/", b"/" + b"home/", b"someone" + b"@gmail.com", b"handle-redacted286" + b"@gmail.com")
        for name in self.files:
            path = REPO_ROOT / name
            if path.suffix not in TEXT_SUFFIXES and path.name not in (".gitattributes", ".gitignore", "LICENSE"):
                continue
            data = path.read_bytes()
            if any(marker in data for marker in markers):
                offenders.append(name)
        self.assertEqual(offenders, [])

    def test_no_secret_vendor_prefixes(self):
        offenders = []
        prefixes = (b"s" + b"k-", b"g" + b"hp_", b"github" + b"_pat_", b"A" + b"KIA", b"x" + b"ox", b"g" + b"sk_", b"nvapi" + b"-", b"tvly" + b"-", b"tskey" + b"-")
        for name in self.files:
            path = REPO_ROOT / name
            if path.suffix not in TEXT_SUFFIXES:
                continue
            data = path.read_bytes()
            if any(prefix in data for prefix in prefixes):
                offenders.append(name)
        self.assertEqual(offenders, [])

    def test_pyproject_identity_and_python_floor(self):
        content = read_text_file("pyproject.toml")
        self.assertIn('name = "pyxmlcage"', content)
        self.assertIn('version = "1.0.0"', content)
        self.assertIn('requires-python = ">=3.9"', content)
        self.assertIn('license = "MIT"', content)
        self.assertIn("dependencies = []", content)

    def test_pyproject_src_layout_and_pytyped(self):
        content = read_text_file("pyproject.toml")
        self.assertIn('package-dir = { "" = "src" }', content)
        self.assertIn('pyxmlcage = ["py.typed"]', content)
        self.assertTrue((REPO_ROOT / "src/pyxmlcage/py.typed").exists())

    def test_cli_entry_point_configured(self):
        content = read_text_file("pyproject.toml")
        self.assertIn('pyxmlcage = "pyxmlcage.cli:main"', content)

    def test_project_urls_point_at_public_repo(self):
        content = read_text_file("pyproject.toml")
        self.assertIn("https://github.com/draarivpatel-ui/pyxmlcage", content)
        self.assertNotIn("aariv.me", content)

    def test_ci_matrix_and_unit_command(self):
        content = read_text_file(".github/workflows/ci.yml")
        self.assertEqual(content.count("ubuntu-24.04"), 1)
        for version in ("3.9", "3.10", "3.11", "3.12", "3.13"):
            self.assertIn('"%s"' % version, content)
        self.assertIn("PYTHONPATH=src python3 -m unittest discover -s tests", content)
        self.assertIn("pyxmlcage/py.typed", content)

    def test_publish_workflow_is_oidc_hardened(self):
        content = read_text_file(".github/workflows/publish.yml")
        self.assertIn("id-token: write", content)
        self.assertIn("name: pypi", content)
        self.assertIn("pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086", content)
        self.assertNotIn("PYPI_TOKEN", content)
        self.assertNotIn("password:", content)

    def test_readme_threat_model_and_codes(self):
        content = read_text_file("README.md")
        for required in ("## Threat model", "## Quick start", "## Finding codes", "## Publication status", "CWE-611", "CWE-776", "xsi:schemaLocation", "xml-stylesheet"):
            self.assertIn(required, content)
        self.assertGreaterEqual(content.count("`XMLCAGE_"), 30)

    def test_good_first_issues_has_ten_numbered_specs(self):
        content = read_text_file("docs/GOOD_FIRST_ISSUES.md")
        count = sum(1 for line in content.splitlines() if re.match(r"^(?:[1-9]|10)\. \*\*", line))
        self.assertEqual(count, 10)

    def test_security_contributing_templates_exist(self):
        for name in (
            "CONTRIBUTING.md",
            "SECURITY.md",
            "LICENSE",
            ".github/PULL_REQUEST_TEMPLATE.md",
            ".github/ISSUE_TEMPLATE/bug_report.yml",
            ".github/ISSUE_TEMPLATE/feature_request.yml",
            ".github/ISSUE_TEMPLATE/config.yml",
        ):
            self.assertIn(name, self.files)

    def test_no_untrusted_expat_entrypoints_in_source(self):
        for name in self.files:
            if not name.startswith("src/") or not name.endswith(".py"):
                continue
            content = read_text_file(name)
            self.assertNotIn("xml.dom.minidom", content)
            self.assertNotIn("xml.sax", content)
            self.assertNotIn("ET.parse", content)
            self.assertNotIn("ET.fromstring", content)
            self.assertNotIn("ElementTree.parse", content)
            self.assertNotIn("expat.ParserCreate", content)

    def test_no_recursive_descent_markers_in_parser(self):
        content = read_text_file("src/pyxmlcage/parser.py")
        self.assertIn("explicit heap stack", content)
        self.assertNotIn("def _parse_start_tag(ctx):\n    return _parse_start_tag", content)

    def test_python_39_compatibility_markers(self):
        for name in self.files:
            if name.startswith("src/") and name.endswith(".py"):
                content = read_text_file(name)
                self.assertIn("from __future__ import annotations", content, name)
                self.assertIsNone(re.search(r"^\s*match\s+[^:]+:\s*$", content, re.MULTILINE), name)
                self.assertNotIn("tomllib", content)

    def test_license_is_mit(self):
        content = read_text_file("LICENSE")
        self.assertIn("MIT License", content)
        self.assertIn("Permission is hereby granted", content)

    def test_no_coauthored_trailer_in_repository_files(self):
        offenders = []
        for name in self.files:
            path = REPO_ROOT / name
            if path.suffix in TEXT_SUFFIXES and "Co-Authored" + "-By" in read_text_file(name):
                offenders.append(name)
        self.assertEqual(offenders, [])

    def test_source_files_have_no_tabs_or_trailing_whitespace_in_python(self):
        offenders = []
        for name in self.files:
            if not name.endswith(".py"):
                continue
            for number, line in enumerate(read_text_file(name).splitlines(), 1):
                if line.endswith((" ", "\t")):
                    offenders.append("%s:%d" % (name, number))
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
