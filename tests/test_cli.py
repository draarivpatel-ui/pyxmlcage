from __future__ import annotations

import json
import os
import stat
import unittest

from helpers import TempDirTestCase, register, run_cli


class CliArgumentMatrixTests(TempDirTestCase):
    pass


argument_cases = [
    ("no arguments", [], 2),
    ("unknown command", ["wat"], 2),
    ("unknown command ansi", ["wat\x1b[31m"], 2),
    ("audit missing input", ["audit"], 2),
    ("audit two inputs", ["audit", "a", "b"], 2),
    ("unknown option", ["audit", "--wat", "x"], 2),
    ("json repeated", ["audit", "-", "--json", "--json"], 1),
    ("max bytes missing", ["audit", "-", "--max-bytes"], 2),
    ("max bytes alpha", ["audit", "-", "--max-bytes", "abc"], 2),
    ("max bytes negative", ["audit", "-", "--max-bytes", "-1"], 2),
    ("max bytes zero", ["audit", "-", "--max-bytes", "0"], 2),
    ("max bytes unicode digit", ["audit", "-", "--max-bytes", "٣"], 2),
    ("max depth missing", ["audit", "-", "--max-depth"], 2),
    ("max depth alpha", ["audit", "-", "--max-depth", "abc"], 2),
    ("max depth zero", ["audit", "-", "--max-depth", "0"], 2),
]


def argument_case(self, case):
    _name, args, expected = case
    result = run_cli(args, input_bytes=b"<r/>")
    if _name == "json repeated":
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.returncode, 2)
    else:
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
    self.assertNotIn(b"\x1b", result.stdout + result.stderr)


register(CliArgumentMatrixTests, "cli_args", argument_cases, argument_case)


class CliBehaviorTests(TempDirTestCase):
    def test_version(self):
        result = run_cli(["--version"])
        self.assertEqual(result.returncode, 0)
        self.assertIn(b"pyxmlcage 1.1.3", result.stdout)

    def test_short_version(self):
        result = run_cli(["-v"])
        self.assertEqual(result.returncode, 0)
        self.assertIn(b"pyxmlcage 1.1.3", result.stdout)

    def test_help(self):
        result = run_cli(["--help"])
        self.assertEqual(result.returncode, 0)
        self.assertIn(b"Usage:", result.stdout)
        self.assertIn(b"audit <file-or-dash>", result.stdout)

    def test_short_help(self):
        result = run_cli(["-h"])
        self.assertEqual(result.returncode, 0)
        self.assertIn(b"Usage:", result.stdout)

    def test_safe_file_exit_zero_human(self):
        path = self.write_file("safe.xml", '<r a="1">ok</r>')
        result = run_cli(["audit", str(path)])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(b"pyxmlcage audit: safe", result.stdout)
        self.assertIn(b"elements: 1", result.stdout)

    def test_safe_audit_json_schema(self):
        result = run_cli(["audit", "-", "--json"], input_bytes=b'<root id="a">hi</root>')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            "safe": True,
            "findings": [],
            "stats": {
                "bytes": 22, "elements": 1, "max_depth_observed": 1,
                "attributes": 1, "text_characters": 2, "comments": 0,
                "cdata_sections": 0, "processing_instructions": 0,
                "entity_references": 0, "expanded_text_bytes": 0,
            },
        })

    def test_mismatched_end_tag_audit_json_schema(self):
        result = run_cli(["audit", "-", "--json"], input_bytes=b"<r>\n  </x>")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            "safe": False,
            "findings": [{
                "code": "XMLCAGE_MALFORMED_XML",
                "message": "end tag does not match the open element",
                "position": 6, "line": 2, "column": 3,
                "name": "x", "expected": "r", "xml_name": "x",
            }],
            "stats": {
                "bytes": 10, "elements": 1, "max_depth_observed": 1,
                "attributes": 0, "text_characters": 3, "comments": 0,
                "cdata_sections": 0, "processing_instructions": 0,
                "entity_references": 0, "expanded_text_bytes": 0,
            },
        })

    def test_safe_file_exit_zero_json(self):
        path = self.write_file("safe.xml", '<r a="1">ok</r>')
        result = run_cli(["audit", str(path), "--json"])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout.decode("utf-8"))
        self.assertTrue(report["safe"])
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["stats"]["elements"], 1)

    def test_xxe_file_exit_one_json(self):
        path = self.write_file("xxe.xml", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><r>&xxe;</r>')
        result = run_cli(["audit", str(path), "--json"])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        report = json.loads(result.stdout.decode("utf-8"))
        self.assertFalse(report["safe"])
        codes = [finding["code"] for finding in report["findings"]]
        self.assertIn("XMLCAGE_DOCTYPE_FORBIDDEN", codes)
        self.assertIn("XMLCAGE_ENTITY_FORBIDDEN", codes)

    def test_xxe_file_exit_one_human_has_line_column(self):
        path = self.write_file("xxe.xml", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><r>&xxe;</r>')
        result = run_cli(["audit", str(path)])
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"pyxmlcage audit: unsafe", result.stdout)
        self.assertIn(b"line 1, column 1", result.stdout)
        self.assertNotIn(b"\x1b", result.stdout)

    def test_stdin_safe(self):
        result = run_cli(["audit", "-"], input_bytes=b"<r/>")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_stdin_xxe(self):
        payload = b'<!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]><r/>'
        result = run_cli(["audit", "-"], input_bytes=payload)
        self.assertEqual(result.returncode, 1)

    def test_stdin_max_bytes(self):
        result = run_cli(["audit", "-", "--max-bytes", "3"], input_bytes=b"<r/>")
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"XMLCAGE_MAX_BYTES", result.stdout)

    def test_file_max_bytes_equals_form(self):
        path = self.write_file("safe.xml", "<r/>")
        result = run_cli(["audit", str(path), "--max-bytes=3"])
        self.assertEqual(result.returncode, 1)

    def test_file_max_bytes_exact(self):
        path = self.write_file("safe.xml", "<r/>")
        result = run_cli(["audit", str(path), "--max-bytes", "4"])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_file_max_depth(self):
        path = self.write_file("deep.xml", "<a><b/></a>")
        result = run_cli(["audit", str(path), "--max-depth", "1"])
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"XMLCAGE_MAX_DEPTH", result.stdout)

    def test_file_max_depth_equals_form(self):
        path = self.write_file("deep.xml", "<a><b/></a>")
        result = run_cli(["audit", str(path), "--max-depth=2"])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_missing_file_input_error(self):
        result = run_cli(["audit", str(self.tempdir / "missing.xml")])
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(b"\x1b", result.stderr)

    def test_directory_rejected(self):
        result = run_cli(["audit", str(self.tempdir)])
        self.assertEqual(result.returncode, 2)

    def test_symlink_rejected(self):
        target = self.write_file("target.xml", "<r/>")
        link = self.tempdir / "link.xml"
        os.symlink(str(target), str(link))
        result = run_cli(["audit", str(link)])
        self.assertEqual(result.returncode, 2)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO support required")
    def test_fifo_rejected_without_blocking(self):
        fifo = self.tempdir / "input.fifo"
        os.mkfifo(str(fifo))
        result = run_cli(["audit", str(fifo)], timeout=5)
        self.assertEqual(result.returncode, 2)

    def test_device_rejected(self):
        result = run_cli(["audit", "/dev/null"])
        self.assertEqual(result.returncode, 2)

    def test_hardlink_regular_file_accepted(self):
        target = self.write_file("target.xml", "<r/>")
        link = self.tempdir / "hard.xml"
        os.link(str(target), str(link))
        result = run_cli(["audit", str(link)])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_oversized_regular_file_exit_one_not_two(self):
        path = self.write_file("big.xml", "<r>" + "x" * 100 + "</r>")
        result = run_cli(["audit", str(path), "--max-bytes", "10"])
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"XMLCAGE_MAX_BYTES", result.stdout)

    def test_json_output_ascii_escaped(self):
        path = self.write_file("unicode.xml", "<résumé>π</résumé>")
        result = run_cli(["audit", str(path), "--json"])
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("π".encode("utf-8"), result.stdout)

    def test_invalid_utf8_file_is_unsafe_not_input_error(self):
        path = self.write_file("bad.xml", b"<r>\x80</r>")
        result = run_cli(["audit", str(path), "--json"])
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout.decode("utf-8"))
        self.assertEqual(report["findings"][0]["code"], "XMLCAGE_INVALID_UTF8")

    def test_double_dash_allows_dash_like_filename(self):
        path = self.write_file("-safe.xml", "<r/>")
        result = run_cli(["audit", "--", str(path)])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_non_xml_text_is_finding(self):
        path = self.write_file("text.xml", "hello")
        result = run_cli(["audit", str(path)])
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"XMLCAGE_MALFORMED_XML", result.stdout)

    def test_output_has_no_ansi_escape_even_for_ansi_command(self):
        result = run_cli(["bad\x1b[31mcommand"])
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(b"\x1b", result.stdout + result.stderr)
        self.assertIn(b"\\x1b", result.stderr)


if __name__ == "__main__":
    unittest.main()
