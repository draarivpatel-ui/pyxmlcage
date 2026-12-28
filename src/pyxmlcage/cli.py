"""Command-line interface for pyxmlcage."""
from __future__ import annotations

import json
import os
import stat
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import XMLCAGE_VERSION
from .errors import XMLCAGE_ERROR_CODES as ERROR
from .model import XmlCageAuditReport, XmlCageFinding, XmlCageStats
from .parser import audit_xml

DEFAULT_MAX_BYTES = 1048576
DEFAULT_MAX_DEPTH = 32


def usage() -> str:
    return "\n".join(
        (
            "pyxmlcage " + XMLCAGE_VERSION,
            "",
            "Usage:",
            "  pyxmlcage audit <file-or-dash> [--max-bytes N] [--max-depth N] [--json]",
            "  pyxmlcage --version",
            "  pyxmlcage --help",
            "",
            "Use - as the input path to read standard input.",
            "Exit codes: 0 safe, 1 unsafe findings, 2 usage or input error.",
        )
    )


def ansi_neutralize(value: Any) -> str:
    """Return terminal-safe text with control bytes rendered as escapes."""

    text = str(value)
    output: List[str] = []
    for character in text:
        codepoint = ord(character)
        if character in ("\n", "\t"):
            output.append(character)
        elif codepoint < 0x20 or 0x7F <= codepoint <= 0x9F:
            output.append("\\x%02x" % codepoint)
        else:
            output.append(character)
    return "".join(output)


def _stderr(text: str) -> None:
    sys.stderr.write(ansi_neutralize(text) + "\n")


def _stdout(text: str) -> None:
    sys.stdout.write(ansi_neutralize(text) + "\n")


def _usage_error(message: str) -> int:
    _stderr("pyxmlcage: " + message + "\n\n" + usage())
    return 2


def _parse_limit(value: str) -> Optional[int]:
    if not value or any(character < "0" or character > "9" for character in value):
        return None
    try:
        parsed = int(value, 10)
    except ValueError:
        return None
    if parsed < 1 or parsed > 4294967295:
        return None
    return parsed


def _parse_audit_args(args: Sequence[str]) -> Optional[Dict[str, Any]]:
    result: Dict[str, Any] = {
        "json": False,
        "max_bytes": DEFAULT_MAX_BYTES,
        "max_depth": DEFAULT_MAX_DEPTH,
        "input": None,
    }
    index = 0
    positional_only = False
    while index < len(args):
        token = args[index]
        if not positional_only and token == "--":
            positional_only = True
            index += 1
            continue
        if not positional_only and token == "--json":
            if result["json"]:
                return None
            result["json"] = True
            index += 1
            continue
        if not positional_only and token in ("--max-bytes", "--max-depth"):
            if index + 1 >= len(args):
                return None
            parsed = _parse_limit(args[index + 1])
            if parsed is None:
                return None
            result["max_bytes" if token == "--max-bytes" else "max_depth"] = parsed
            index += 2
            continue
        if not positional_only and (token.startswith("--max-bytes=") or token.startswith("--max-depth=")):
            flag, value = token.split("=", 1)
            parsed = _parse_limit(value)
            if parsed is None:
                return None
            result["max_bytes" if flag == "--max-bytes" else "max_depth"] = parsed
            index += 1
            continue
        if not positional_only and token.startswith("-") and token != "-":
            return None
        if result["input"] is not None:
            return None
        result["input"] = token
        index += 1
    return result if result["input"] is not None else None


def _zero_stats(byte_count: int) -> XmlCageStats:
    return XmlCageStats(bytes=byte_count)


def _oversized_report(actual: int, limit: int) -> XmlCageAuditReport:
    finding = XmlCageFinding(
        ERROR["MAX_BYTES"],
        "maximum XML byte length exceeded",
        {"limit": limit, "actual": actual},
    )
    return XmlCageAuditReport(False, (finding,), _zero_stats(actual))


def _read_all_from_fd(fd: int, max_bytes: int) -> Tuple[bool, int, Optional[bytes]]:
    chunks: List[bytes] = []
    total = 0
    while True:
        wanted = min(65536, max_bytes - total + 1)
        chunk = os.read(fd, wanted)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            return True, total, None
        chunks.append(chunk)
    return False, total, b"".join(chunks)


def _read_input(input_path: str, max_bytes: int) -> Tuple[bool, int, Optional[bytes]]:
    if input_path == "-":
        return _read_all_from_fd(0, max_bytes)

    # Without O_BINARY Windows changes line ends and stops at the byte 0x1A.
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    if hasattr(os, "O_NONBLOCK"):
        flags |= os.O_NONBLOCK

    fd: Optional[int] = None
    try:
        path_stat = os.lstat(input_path)
        if not stat.S_ISREG(path_stat.st_mode):
            raise OSError("input is not a regular file")
        fd = os.open(input_path, flags)
        open_stat = os.fstat(fd)
        if not stat.S_ISREG(open_stat.st_mode):
            raise OSError("input is not a regular file")
        if (path_stat.st_dev, path_stat.st_ino) != (open_stat.st_dev, open_stat.st_ino):
            raise OSError("input file changed while it was being opened")
        if open_stat.st_size > max_bytes:
            return True, open_stat.st_size, None
        return _read_all_from_fd(fd, max_bytes)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass


def _print_report(report: XmlCageAuditReport, json_output: bool) -> None:
    if json_output:
        sys.stdout.write(json.dumps(report.to_dict(), ensure_ascii=True, indent=2) + "\n")
        return
    if report.safe:
        _stdout("pyxmlcage audit: safe")
        _stdout(
            "bytes: %d, elements: %d, max depth: %d"
            % (report.stats.bytes, report.stats.elements, report.stats.max_depth_observed)
        )
        return
    _stdout("pyxmlcage audit: unsafe")
    for finding in report.findings:
        line = finding.details.get("line")
        column = finding.details.get("column")
        location = "line %s, column %s: " % (line, column) if isinstance(line, int) and isinstance(column, int) else ""
        _stdout("- " + finding.code + " " + location + finding.message)


def _run_audit(args: Sequence[str]) -> int:
    parsed = _parse_audit_args(args)
    if parsed is None:
        return _usage_error("audit requires exactly one input and accepts only --max-bytes, --max-depth and --json")
    try:
        oversized, actual, data = _read_input(parsed["input"], parsed["max_bytes"])
    except (OSError, ValueError) as error:
        _stderr("pyxmlcage: unable to read input as a regular file or standard input stream: " + error.__class__.__name__)
        return 2
    if oversized or data is None:
        report = _oversized_report(actual, parsed["max_bytes"])
    else:
        report = audit_xml(data, {"max_bytes": parsed["max_bytes"], "max_depth": parsed["max_depth"]})
    _print_report(report, parsed["json"])
    return 0 if report.safe else 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    command = args[0] if args else None
    if command in ("--help", "-h"):
        _stdout(usage())
        return 0
    if command is None:
        return _usage_error("missing command")
    if command in ("--version", "-v"):
        _stdout("pyxmlcage " + XMLCAGE_VERSION)
        return 0
    if command == "audit":
        return _run_audit(args[1:])
    return _usage_error("unknown command " + repr(command))


if __name__ == "__main__":
    raise SystemExit(main())
