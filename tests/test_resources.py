from __future__ import annotations

import unittest

from pyxmlcage import XMLCAGE_ERROR_CODES as ERROR
from pyxmlcage import audit_xml, parse_safe_xml

from helpers import add_generated_test, assert_raises_code, assert_report_has_code, finding_codes, nested_xml, wide_xml


def register(cls, prefix, cases, body):
    for index, case in enumerate(cases):
        label = case[0] if isinstance(case, tuple) else str(case)
        def test(self, case=case):
            body(self, case)
        add_generated_test(cls, "%s_%03d_%s" % (prefix, index, label), test)


class ResourceBoundaryMatrixTests(unittest.TestCase):
    pass


byte_cases = [(8, 8, True), (8, 9, False), (16, 16, True), (16, 17, False), (32, 24, True), (32, 40, False)]


def byte_boundary_case(self, case):
    cap, actual, expected_safe = case
    xml = ("<r>" + "x" * max(0, actual - 7) + "</r>")[:actual]
    if not xml.endswith("</r>"):
        xml = "<r>" + "x" * max(0, actual - 7) + "</r>"
    report = audit_xml(xml, {"max_bytes": cap})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_BYTES"])


register(ResourceBoundaryMatrixTests, "max_bytes", byte_cases, byte_boundary_case)


depth_cases = [(1, 1, True), (1, 2, False), (2, 2, True), (2, 3, False), (8, 8, True), (8, 9, False), (32, 32, True), (32, 33, False)]


def depth_boundary_case(self, case):
    cap, depth, expected_safe = case
    report = audit_xml(nested_xml(depth), {"max_depth": cap, "max_elements": depth + 1})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_DEPTH"])


register(ResourceBoundaryMatrixTests, "max_depth", depth_cases, depth_boundary_case)


element_cases = [(1, 0, True), (1, 1, False), (2, 1, True), (2, 2, False), (10, 9, True), (10, 10, False)]


def element_boundary_case(self, case):
    cap, children, expected_safe = case
    report = audit_xml(wide_xml(children), {"max_elements": cap})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_ELEMENTS"])


register(ResourceBoundaryMatrixTests, "max_elements", element_cases, element_boundary_case)


def make_attrs(count, prefix="a"):
    return " ".join('%s%d="v"' % (prefix, index) for index in range(count))


per_element_cases = [(0, 1, False), (1, 1, True), (1, 2, False), (4, 4, True), (4, 5, False), (64, 64, True), (64, 65, False)]


def per_element_attribute_case(self, case):
    cap, count, expected_safe = case
    xml = "<r " + make_attrs(count) + "/>"
    report = audit_xml(xml, {"max_attributes_per_element": cap, "max_total_attributes": max(100, count)})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_ATTRIBUTES"])


register(ResourceBoundaryMatrixTests, "attrs_per_element", per_element_cases, per_element_attribute_case)


total_attribute_cases = [(0, 1, False), (1, 1, True), (1, 2, False), (4, 4, True), (4, 5, False), (10, 10, True), (10, 11, False)]


def total_attribute_case(self, case):
    cap, count, expected_safe = case
    xml = "<r " + make_attrs(count) + "/>"
    report = audit_xml(xml, {"max_total_attributes": cap, "max_attributes_per_element": max(100, count)})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_ATTRIBUTES"])


register(ResourceBoundaryMatrixTests, "total_attributes", total_attribute_cases, total_attribute_case)


text_cases = [(0, 1, False), (1, 1, True), (1, 2, False), (8, 8, True), (8, 9, False), (64, 64, True), (64, 65, False)]


def text_length_case(self, case):
    cap, length, expected_safe = case
    xml = "<r>" + "x" * length + "</r>"
    report = audit_xml(xml, {"max_text_length": cap})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_TEXT_LENGTH"])


register(ResourceBoundaryMatrixTests, "text_length", text_cases, text_length_case)


attribute_value_cases = [(0, 1, False), (1, 1, True), (1, 2, False), (8, 8, True), (8, 9, False), (32, 32, True), (32, 33, False)]


def attribute_value_case(self, case):
    cap, length, expected_safe = case
    xml = '<r a="' + "x" * length + '"/>'
    report = audit_xml(xml, {"max_attribute_value_length": cap})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_ATTRIBUTE_VALUE_LENGTH"])


register(ResourceBoundaryMatrixTests, "attribute_value_length", attribute_value_cases, attribute_value_case)


name_cases = [(1, 1, True), (1, 2, False), (4, 4, True), (4, 5, False), (16, 16, True), (16, 17, False)]


def name_length_case(self, case):
    cap, length, expected_safe = case
    name = "a" * length
    report = audit_xml("<" + name + "/>", {"max_name_length": cap})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_NAME_LENGTH"])


register(ResourceBoundaryMatrixTests, "name_length", name_cases, name_length_case)


comment_cases = [(0, 1, False), (1, 1, True), (1, 2, False), (4, 4, True), (4, 5, False)]


def comment_count_case(self, case):
    cap, count, expected_safe = case
    xml = "<r>" + "<!--c-->" * count + "</r>"
    report = audit_xml(xml, {"max_comments": cap})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_COMMENTS"])


register(ResourceBoundaryMatrixTests, "comment_count", comment_cases, comment_count_case)


pi_cases = [(0, 1, False), (1, 1, True), (1, 2, False), (4, 4, True), (4, 5, False)]


def pi_count_case(self, case):
    cap, count, expected_safe = case
    xml = "<r>" + "<?pi x?>" * count + "</r>"
    report = audit_xml(xml, {"max_processing_instructions": cap, "allow_processing_instructions": True})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_PROCESSING_INSTRUCTIONS"])


register(ResourceBoundaryMatrixTests, "pi_count", pi_cases, pi_count_case)


entity_count_cases = [(0, 1, False), (1, 1, True), (1, 2, False), (4, 4, True), (4, 5, False)]


def entity_count_case(self, case):
    cap, count, expected_safe = case
    xml = "<r>" + "&amp;" * count + "</r>"
    report = audit_xml(xml, {"max_entity_references": cap})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_ENTITY_REFERENCES"])


register(ResourceBoundaryMatrixTests, "entity_count", entity_count_cases, entity_count_case)


expanded_cases = [(0, 1, False), (1, 1, True), (1, 2, False), (4, 4, True), (4, 5, False)]


def expanded_bytes_case(self, case):
    cap, count, expected_safe = case
    xml = "<r>" + "&#65;" * count + "</r>"
    report = audit_xml(xml, {"max_expanded_text_bytes": cap})
    if expected_safe:
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    else:
        assert_report_has_code(self, report, ERROR["MAX_EXPANDED_TEXT_BYTES"])


register(ResourceBoundaryMatrixTests, "expanded_bytes", expanded_cases, expanded_bytes_case)


class OptionValidationMatrixTests(unittest.TestCase):
    pass


invalid_option_cases = [
    ("unknown option", {"unknown": True}),
    ("max bytes bool", {"max_bytes": True}),
    ("max bytes zero", {"max_bytes": 0}),
    ("max bytes negative", {"max_bytes": -1}),
    ("max bytes float", {"max_bytes": 1.5}),
    ("max bytes string", {"max_bytes": "10"}),
    ("max depth bool", {"max_depth": False}),
    ("max depth zero", {"max_depth": 0}),
    ("max depth negative", {"max_depth": -2}),
    ("max elements zero", {"max_elements": 0}),
    ("max elements string", {"max_elements": "10"}),
    ("attributes per element negative", {"max_attributes_per_element": -1}),
    ("total attributes negative", {"max_total_attributes": -1}),
    ("text length negative", {"max_text_length": -1}),
    ("attribute length negative", {"max_attribute_value_length": -1}),
    ("name length zero", {"max_name_length": 0}),
    ("comments negative", {"max_comments": -1}),
    ("entity references negative", {"max_entity_references": -1}),
    ("expanded bytes negative", {"max_expanded_text_bytes": -1}),
    ("processing instructions negative", {"max_processing_instructions": -1}),
    ("findings zero", {"max_findings": 0}),
    ("too large integer", {"max_bytes": 4294967296}),
    ("allow doctype string", {"allow_doctype": "yes"}),
    ("allow doctype int", {"allow_doctype": 1}),
    ("allow xinclude none", {"allow_xinclude": None}),
    ("allow pi int", {"allow_processing_instructions": 0}),
    ("allow stylesheet string", {"allow_xml_stylesheet": "false"}),
    ("allow schema string", {"allow_external_schema_locations": "false"}),
    ("proto policy invalid", {"proto_policy": "sometimes"}),
    ("proto policy bool", {"proto_policy": True}),
]


def invalid_option_case(self, case):
    _name, options = case
    assert_raises_code(self, ERROR["INVALID_OPTIONS"], audit_xml, "<r/>", options)


register(OptionValidationMatrixTests, "invalid_option", invalid_option_cases, invalid_option_case)


class ResourceAndStatsBehaviorTests(unittest.TestCase):
    def test_options_object_accepted(self):
        report = audit_xml("<r/>", max_depth=1)
        self.assertTrue(report.safe)

    def test_max_findings_limits_scanner_output(self):
        xml = '<!DOCTYPE r [<!ENTITY a "x"><!ENTITY b "y"><!ENTITY c "z">]><r/>'
        report = audit_xml(xml, {"max_findings": 2})
        self.assertEqual(len(report.findings), 2)

    def test_max_findings_one_reports_first_scanner_finding(self):
        xml = '<!DOCTYPE r [<!ENTITY a "x">]><r/>'
        report = audit_xml(xml, {"max_findings": 1})
        self.assertEqual(len(report.findings), 1)
        self.assertEqual(report.findings[0].code, ERROR["DOCTYPE_FORBIDDEN"])

    def test_partial_stats_are_exposed_after_depth_failure(self):
        report = audit_xml(nested_xml(10), {"max_depth": 3})
        self.assertEqual(report.stats.elements, 3)
        self.assertEqual(report.stats.max_depth_observed, 3)

    def test_bytes_stats_count_unicode_utf8_bytes(self):
        report = audit_xml("<r>😀</r>")
        self.assertTrue(report.safe)
        self.assertEqual(report.stats.bytes, len("<r>😀</r>".encode("utf-8")))

    def test_reference_stats_count_predefined_and_numeric(self):
        report = audit_xml("<r>&amp;&#65;</r>")
        self.assertEqual(report.stats.entity_references, 2)
        self.assertEqual(report.stats.expanded_text_bytes, 2)

    def test_text_stats_do_not_count_attributes(self):
        report = audit_xml('<r a="123456">abc</r>')
        self.assertEqual(report.stats.text_characters, 3)
        self.assertEqual(report.stats.attributes, 1)

    def test_invalid_input_type_is_audit_finding(self):
        report = audit_xml(object())
        assert_report_has_code(self, report, ERROR["INVALID_INPUT"])

    def test_parse_invalid_input_type_raises(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], parse_safe_xml, b"<r/>")

    def test_large_element_name_cap_failure_is_stable(self):
        assert_report_has_code(self, audit_xml("<" + "a" * 300 + "/>"), ERROR["MAX_NAME_LENGTH"])

    def test_cdata_uses_text_length_cap(self):
        assert_report_has_code(self, audit_xml("<r><![CDATA[abc]]></r>", {"max_text_length": 2}), ERROR["MAX_TEXT_LENGTH"])

    def test_unicode_text_length_counts_characters_not_bytes(self):
        report = audit_xml("<r>😀😀</r>", {"max_text_length": 2, "max_bytes": 100})
        self.assertTrue(report.safe, ",".join(finding_codes(report)))

    def test_attribute_entities_count_toward_expanded_bytes(self):
        report = audit_xml('<r a="&amp;&amp;"/>', {"max_expanded_text_bytes": 1})
        assert_report_has_code(self, report, ERROR["MAX_EXPANDED_TEXT_BYTES"])

    def test_many_text_nodes_before_large_tail_parse_in_linear_time(self):
        import time

        xml = "<r>" + "a<b/>" * 9000 + "</r><!--" + "x" * 900000 + "-->"
        started = time.perf_counter()
        document = parse_safe_xml(xml)
        self.assertEqual(len(document.root.children), 18000)
        self.assertLess(time.perf_counter() - started, 3.0)

    def test_exact_default_size_small_document_accepted(self):
        report = audit_xml("<r/>", {"max_bytes": 4})
        self.assertTrue(report.safe, ",".join(finding_codes(report)))


if __name__ == "__main__":
    unittest.main()
