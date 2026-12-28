"""pyxmlcage: a zero-dependency XML security parser, auditor, and serializer."""
from __future__ import annotations

__version__ = "1.1.3"
XMLCAGE_VERSION = __version__

from .bridge import to_element_tree
from .config import XmlCageOptions, XmlCageSerializeOptions, merge_options, normalize_options
from .errors import CODE, ERROR_CODES, XMLCAGE_ERROR_CODES, XmlCageError
from .model import (
    XmlAttribute,
    XmlCageAuditReport,
    XmlCageFinding,
    XmlCageStats,
    XmlCData,
    XmlComment,
    XmlDeclaration,
    XmlDocument,
    XmlElement,
    XmlProcessingInstruction,
    XmlText,
)
from .parser import assert_safe_xml, audit_xml, parse_safe_xml, parse_safe_xml_bytes
from .serializer import escape_xml_attr, escape_xml_text, serialize_safe_xml, serialize_with_base


class XmlCage:
    """Reusable policy-bound facade for audit, parse, escape, and serialize."""

    def __init__(self, default_options=None, **overrides) -> None:
        self.options = normalize_options(default_options, **overrides)

    def audit(self, input_data, overrides=None, **keyword_overrides) -> XmlCageAuditReport:
        return audit_xml(input_data, merge_options(self.options, overrides, **keyword_overrides))

    def assert_safe(self, input_data, overrides=None, **keyword_overrides) -> XmlCageAuditReport:
        return assert_safe_xml(input_data, merge_options(self.options, overrides, **keyword_overrides))

    def validate(self, input_data, overrides=None, **keyword_overrides) -> XmlCageAuditReport:
        return self.assert_safe(input_data, overrides, **keyword_overrides)

    def parse(self, input_data, overrides=None, **keyword_overrides) -> XmlDocument:
        return parse_safe_xml(input_data, merge_options(self.options, overrides, **keyword_overrides))

    def parse_bytes(self, input_data, overrides=None, **keyword_overrides) -> XmlDocument:
        return parse_safe_xml_bytes(input_data, merge_options(self.options, overrides, **keyword_overrides))

    @staticmethod
    def escape_text(value: str) -> str:
        return escape_xml_text(value)

    @staticmethod
    def escape_attr(value: str) -> str:
        return escape_xml_attr(value)

    def serialize(self, value, overrides=None, **keyword_overrides) -> str:
        return serialize_with_base(self.options, value, overrides, **keyword_overrides)

    @staticmethod
    def to_element_tree(document, *, include_comments: bool = False):
        return to_element_tree(document, include_comments=include_comments)


def create_xml_cage(default_options=None, **overrides) -> XmlCage:
    return XmlCage(default_options, **overrides)


__all__ = (
    "__version__",
    "XMLCAGE_VERSION",
    "XMLCAGE_ERROR_CODES",
    "ERROR_CODES",
    "CODE",
    "XmlCageError",
    "XmlCageOptions",
    "XmlCageSerializeOptions",
    "XmlAttribute",
    "XmlCageAuditReport",
    "XmlCageFinding",
    "XmlCageStats",
    "XmlCData",
    "XmlComment",
    "XmlDeclaration",
    "XmlDocument",
    "XmlElement",
    "XmlProcessingInstruction",
    "XmlText",
    "XmlCage",
    "create_xml_cage",
    "audit_xml",
    "assert_safe_xml",
    "parse_safe_xml",
    "parse_safe_xml_bytes",
    "escape_xml_text",
    "escape_xml_attr",
    "serialize_safe_xml",
    "to_element_tree",
    "normalize_options",
    "merge_options",
)
