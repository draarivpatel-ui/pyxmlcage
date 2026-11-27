from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"


def nested_xml(depth, name="a"):
    return "<{0}>".format(name) * depth + "x" + "</{0}>".format(name) * depth


def wide_xml(width):
    return "<r>" + "".join("<a%d/>" % index for index in range(width)) + "</r>"


def finding_codes(report):
    return [finding.code for finding in report.findings]


def assert_report_has_code(testcase, report, code):
    testcase.assertIn(code, finding_codes(report), ",".join(finding_codes(report)))


def assert_raises_code(testcase, code, function, *args, **kwargs):
    with testcase.assertRaises(Exception) as caught:
        function(*args, **kwargs)
    testcase.assertEqual(getattr(caught.exception, "code", None), code, str(caught.exception))
    return caught.exception


def safe_fragment(value, limit=48):
    text = re.sub(r"[^A-Za-z0-9]+", "_", str(value)).strip("_")
    return (text or "case")[:limit]


def add_generated_test(cls, label, function):
    name = "test_" + safe_fragment(label, 80)
    if hasattr(cls, name):
        raise AssertionError("duplicate generated test name " + name)
    setattr(cls, name, function)


def generate_cases(cls, prefix, cases, body):
    for index, case in enumerate(cases):
        def test(self, case=case):
            body(self, case)
        label = "%s_%03d_%s" % (prefix, index, case[0] if isinstance(case, tuple) else case)
        add_generated_test(cls, label, test)


def cli_env():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC_DIR)
    env.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    return env


def run_cli(args, input_bytes=None, timeout=10):
    command = [sys.executable, "-m", "pyxmlcage"] + list(args)
    return subprocess.run(
        command,
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=cli_env(),
        cwd=str(REPO_ROOT),
        timeout=timeout,
    )


class TempDirTestCase(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory(prefix="pyxmlcage-test-")
        self.tempdir = Path(self._temporary.name)

    def tearDown(self):
        self._temporary.cleanup()

    def write_file(self, name, data):
        path = self.tempdir / name
        if isinstance(data, str):
            path.write_text(data, encoding="utf-8")
        else:
            path.write_bytes(data)
        return path
