from __future__ import annotations

import json
import unittest

from helpers import TempDirTestCase, run_cli

from pyxmlcage.cli import _read_input


class WindowsReadTests(TempDirTestCase):
    """Without O_BINARY Windows reads a file as text: line ends change and reading stops at the byte 0x1A."""

    def test_read_input_returns_the_exact_file_bytes(self):
        content = b"<r>one\r\ntwo\x1athree</r>\r\n"
        path = self.write_file("bytes.xml", content)
        oversized, total, data = _read_input(str(path), 1048576)
        self.assertFalse(oversized)
        self.assertEqual(total, len(content))
        self.assertEqual(data, content)

    def test_cli_counts_the_bytes_that_are_on_disk(self):
        content = b"<r>\r\nok\r\n</r>\r\n"
        path = self.write_file("crlf.xml", content)
        result = run_cli(["audit", str(path), "--json"])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout.decode("utf-8"))
        self.assertTrue(report["safe"])
        self.assertEqual(report["stats"]["bytes"], len(content))

    def test_cli_audits_the_content_after_0x1a(self):
        content = b"<r>ok</r>\x1a<r>hidden</r>"
        path = self.write_file("hidden.xml", content)
        result = run_cli(["audit", str(path), "--json"])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        report = json.loads(result.stdout.decode("utf-8"))
        self.assertFalse(report["safe"])


if __name__ == "__main__":
    unittest.main()
