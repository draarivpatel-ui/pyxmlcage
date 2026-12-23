from __future__ import annotations

import unittest

from pyxmlcage import XMLCAGE_ERROR_CODES as ERROR
from pyxmlcage import assert_safe_xml, audit_xml, parse_safe_xml

from helpers import add_generated_test, assert_raises_code, assert_report_has_code, finding_codes


def register(cls, prefix, cases, body):
    for index, case in enumerate(cases):
        label = case[0] if isinstance(case, tuple) else str(case)
        def test(self, case=case):
            body(self, case)
        add_generated_test(cls, "%s_%03d_%s" % (prefix, index, label), test)


class XxeAndDtdAttackTests(unittest.TestCase):
    pass


xxe_payloads = [
    ("passwd file entity", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><r>&xxe;</r>'),
    ("cloud metadata entity", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "http://169.254.169.254/latest/meta-data">]><r>&xxe;</r>'),
    ("https metadata entity", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "https://169.254.169.254/latest/meta-data">]><r>&xxe;</r>'),
    ("php filter entity", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "php://filter/convert.base64-encode/resource=/etc/passwd">]><r>&xxe;</r>'),
    ("expect entity", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "expect://id">]><r>&xxe;</r>'),
    ("gopher entity", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "gopher://127.0.0.1:25/xHELO">]><r>&xxe;</r>'),
    ("jar entity", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "jar:http://example.test/a.jar!/x">]><r>&xxe;</r>'),
    ("netdoc entity", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "netdoc:///etc/passwd">]><r>&xxe;</r>'),
    ("single quoted system id", "<!DOCTYPE r [<!ENTITY xxe SYSTEM 'file:///etc/passwd'>]><r>&xxe;</r>"),
    ("public external id", '<!DOCTYPE r [<!ENTITY xxe PUBLIC "-//X//EN" "http://example.test/x">]><r>&xxe;</r>'),
    ("internal custom entity", '<!DOCTYPE r [<!ENTITY xxe "secret">]><r>&xxe;</r>'),
    ("parameter entity declaration", '<!DOCTYPE r [<!ENTITY % xxe SYSTEM "file:///etc/passwd">]><r/>'),
    ("parameter entity indirect", '<!DOCTYPE r [<!ENTITY % a "<!ENTITY xxe SYSTEM \'file:///etc/passwd\'>"> %a;]><r>&xxe;</r>'),
    ("external parameter entity", '<!DOCTYPE r [<!ENTITY % xxe SYSTEM "http://example.test/x.dtd"> %xxe;]><r/>'),
    ("entity in attlist default", '<!DOCTYPE r [<!ATTLIST r a CDATA "&xxe;">]><r/>'),
    ("notation external", '<!DOCTYPE r [<!NOTATION n SYSTEM "http://example.test/n">]><r/>'),
    ("doctype system only", '<!DOCTYPE r SYSTEM "http://example.test/evil.dtd"><r/>'),
    ("doctype public only", '<!DOCTYPE r PUBLIC "-//X//EN" "http://example.test/evil.dtd"><r/>'),
    ("utf8 bom xxe", '\ufeff<!DOCTYPE r [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><r>&xxe;</r>'),
    ("newline before xxe", '\n<!DOCTYPE r [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><r>&xxe;</r>'),
    ("xml declaration then xxe", '<?xml version="1.0"?><!DOCTYPE r [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><r>&xxe;</r>'),
    ("spaces in entity declaration", '<!DOCTYPE r [<!ENTITY    xxe    SYSTEM    "file:///etc/passwd">]><r>&xxe;</r>'),
    ("comment before entity declaration", '<!DOCTYPE r [<!--c--><!ENTITY xxe SYSTEM "file:///etc/passwd">]><r>&xxe;</r>'),
    ("comment inside entity keyword", '<!DOCTYPE r [<!ENT<!-- -->ITY xxe SYSTEM "file:///etc/passwd">]><r>&xxe;</r>'),
    ("mixed case entity keyword", '<!DOCTYPE r [<!EnTiTy xxe SYSTEM "file:///etc/passwd">]><r>&xxe;</r>'),
    ("lowercase entity keyword", '<!DOCTYPE r [<!entity xxe SYSTEM "file:///etc/passwd">]><r>&xxe;</r>'),
    ("mixed case system keyword", '<!DOCTYPE r [<!ENTITY xxe SyStEm "file:///etc/passwd">]><r>&xxe;</r>'),
    ("lowercase public keyword", '<!DOCTYPE r [<!ENTITY xxe public "-//X//EN" "http://example.test/x">]><r>&xxe;</r>'),
    ("attribute entity use", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><r a="&xxe;"/>'),
    ("entity reference repeated", '<!DOCTYPE r [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><r>&xxe;&xxe;&xxe;</r>'),
    ("cdata is inert", '<r><![CDATA[<!ENTITY xxe SYSTEM "file:///etc/passwd">]]></r>'),
    ("comment content is inert", '<!-- <!ENTITY xxe SYSTEM "file:///etc/passwd"> --><r/>'),
]


def xxe_case(self, case):
    name, xml = case
    report = audit_xml(xml)
    if name.endswith("is inert"):
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
    elif "attlist" in name:
        assert_report_has_code(self, report, ERROR["ATTLIST_FORBIDDEN"])
    elif "notation" in name:
        assert_report_has_code(self, report, ERROR["NOTATION_FORBIDDEN"])
    elif "doctype" in name:
        assert_report_has_code(self, report, ERROR["EXTERNAL_ID_FORBIDDEN"])
    else:
        assert_report_has_code(self, report, ERROR["ENTITY_FORBIDDEN"])


register(XxeAndDtdAttackTests, "xxe", xxe_payloads, xxe_case)


billion_payloads = [
    '<!DOCTYPE lolz [<!ENTITY lol "laugh"><!ENTITY lol1 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;"><!ENTITY lol2 "&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;">]><lolz>&lol2;</lolz>',
    '<!DOCTYPE a [<!ENTITY x "1234567890"><!ENTITY y "&x;&x;&x;&x;&x;&x;&x;&x;&x;&x;"><!ENTITY z "&y;&y;&y;&y;&y;&y;&y;&y;&y;&y;">]><a>&z;</a>',
    '<!DOCTYPE a [<!ENTITY x "x"><!ENTITY x2 "&x;&x;"><!ENTITY x3 "&x2;&x2;"><!ENTITY x4 "&x3;&x3;"><!ENTITY x5 "&x4;&x4;">]><a>&x5;</a>',
    '<!DOCTYPE a [<!ENTITY x "a very large replacement text that would be copied repeatedly"><!ENTITY y "&x;&x;&x;&x;">]><a>&y;&y;&y;&y;</a>',
    '<!DOCTYPE a [<!ENTITY % p "<!ENTITY x \'expanded\'>"><!ENTITY x "trigger">]><a>&x;</a>',
]


def billion_case(self, xml):
    report = audit_xml(xml)
    assert_report_has_code(self, report, ERROR["ENTITY_FORBIDDEN"])
    error = None
    try:
        parse_safe_xml(xml)
    except Exception as caught:
        error = caught
    self.assertIsNotNone(error)
    self.assertIn(error.code, (ERROR["DOCTYPE_FORBIDDEN"], ERROR["ENTITY_FORBIDDEN"]))


register(XxeAndDtdAttackTests, "billion", billion_payloads, billion_case)


deceptive_declarations = [
    ("comment split doctype", '<!DOCT<!-- -->YPE r><r/>'),
    ("comment split doctype after bang", '<!<!-- -->DOCTYPE r><r/>'),
    ("comment split entity", '<!DOCTYPE r [<!ENT<!-- -->ITY x "y">]><r/>'),
    ("mixed case doctype", '<!DoCtYpE r><r/>'),
    ("lowercase doctype", '<!doctype r><r/>'),
    ("uppercase entity", '<!DOCTYPE r [<!ENTITY x "y">]><r/>'),
    ("bom before doctype", '\ufeff<!DOCTYPE r><r/>'),
    ("bom and xml declaration before doctype", '\ufeff<?xml version="1.0"?><!DOCTYPE r><r/>'),
]


def deceptive_case(self, case):
    _name, xml = case
    assert_report_has_code(self, audit_xml(xml), ERROR["DOCTYPE_FORBIDDEN"])


register(XxeAndDtdAttackTests, "deceptive", deceptive_declarations, deceptive_case)


class EntityReferenceAttackTests(unittest.TestCase):
    pass


invalid_decimal_references = [
    0, 1, 2, 3, 4, 5, 6, 7, 8, 11, 12, 14, 15, 16, 17, 18, 19,
    20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31,
    55296, 56319, 57343, 65534, 65535, 1114112, 1114113, 9999999,
]


def invalid_decimal_case(self, value):
    assert_report_has_code(self, audit_xml("<r>&#%s;</r>" % value), ERROR["ILLEGAL_CHAR_REF"])


register(EntityReferenceAttackTests, "invalid_decimal", invalid_decimal_references, invalid_decimal_case)


invalid_hex_references = [
    "0", "1", "8", "B", "C", "E", "1F", "D800", "DBFF", "DC00", "DFFF",
    "FFFE", "FFFF", "110000", "FFFFFF", "GG", "12G", "-1", "+1",
]


def invalid_hex_case(self, value):
    assert_report_has_code(self, audit_xml("<r>&#x%s;</r>" % value), ERROR["ILLEGAL_CHAR_REF"])


register(EntityReferenceAttackTests, "invalid_hex", invalid_hex_references, invalid_hex_case)


malformed_references = [
    "#", "#x", "#X41", "# 41", "#x 41", "#x1 2", "amp extra", "AMP", "Amp", "LT",
    "madeup", "xxe", "nbsp", "copy", "xml", "xmlns", "_private", "%xxe",
]


def malformed_reference_case(self, body):
    report = audit_xml("<r>&%s;</r>" % body)
    self.assertFalse(report.safe)
    self.assertTrue(
        any(finding.code in (ERROR["UNKNOWN_ENTITY"], ERROR["ILLEGAL_CHAR_REF"]) for finding in report.findings),
        ",".join(finding_codes(report)),
    )


register(EntityReferenceAttackTests, "malformed_reference", malformed_references, malformed_reference_case)


valid_references = [
    ("#9", 0x9), ("#10", 0xA), ("#13", 0xD), ("#32", 0x20), ("#38", 0x26),
    ("#60", 0x3C), ("#62", 0x3E), ("#34", 0x22), ("#39", 0x27), ("#65", 0x41),
    ("#x9", 0x9), ("#xA", 0xA), ("#xD", 0xD), ("#x20", 0x20), ("#x26", 0x26),
    ("#x3C", 0x3C), ("#x3E", 0x3E), ("#x22", 0x22), ("#x27", 0x27), ("#x41", 0x41),
    ("#x7E", 0x7E), ("#xA0", 0xA0), ("#xD7FF", 0xD7FF), ("#xE000", 0xE000),
    ("#xFFFD", 0xFFFD), ("#x10000", 0x10000), ("#x1F600", 0x1F600), ("#x10FFFF", 0x10FFFF),
    ("#00065", 0x41), ("#x000041", 0x41), ("#0000000065", 0x41), ("#x0000000041", 0x41),
]


def valid_reference_case(self, case):
    reference, codepoint = case
    document = parse_safe_xml("<r>&%s;</r>" % reference)
    self.assertEqual(document.root.children[0].value, chr(codepoint))


register(EntityReferenceAttackTests, "valid_reference", valid_references, valid_reference_case)


class XincludeStylesheetAndSchemaTests(unittest.TestCase):
    pass


xinclude_payloads = [
    '<xi:include xmlns:xi="http://www.w3.org/2001/XInclude" href="file:///etc/passwd"/>',
    '<xi:include xmlns:xi="http://www.w3.org/2001/XInclude" href="http://169.254.169.254/latest/meta-data"/>',
    '<xi:include xmlns:xi="http://www.w3.org/2001/XInclude" parse="text" href="file:///etc/passwd"/>',
    '<xi:include xmlns:xi="http://www.w3.org/2001/XInclude"><xi:fallback>fallback</xi:fallback></xi:include>',
    '<xi:fallback xmlns:xi="http://www.w3.org/2001/XInclude">fallback</xi:fallback>',
    '<include xmlns="http://www.w3.org/2001/XInclude" href="file:///etc/passwd"/>',
    '<x:include xmlns:x="http://www.w3.org/2001/XInclude" href="file:///etc/passwd"/>',
    '<r><xi:include xmlns:xi="http://www.w3.org/2001/XInclude" href="file:///etc/passwd"/></r>',
    '<xi:include href="file:///etc/passwd"/>',
    '<Xi:include xmlns:Xi="http://www.w3.org/2001/XInclude" href="file:///etc/passwd"/>',
    '<x:include xmlns:x="http://www.w3.org/2003/XInclude" href="file:///etc/passwd"/>',
    '<r xmlns="http://www.w3.org/2003/XInclude"><include parse="text" href="file:///etc/passwd"/></r>',
]


def xinclude_case(self, xml):
    assert_report_has_code(self, audit_xml(xml), ERROR["XINCLUDE_FORBIDDEN"])


register(XincludeStylesheetAndSchemaTests, "xinclude", xinclude_payloads, xinclude_case)


pi_payloads = [
    '<?xml-stylesheet type="text/xsl" href="http://example.test/x.xsl"?><r/>',
    '<?xml-stylesheet type="text/xsl" href="file:///etc/passwd"?><r/>',
    '<r><?xml-stylesheet type="text/xsl" href="http://example.test/x.xsl"?></r>',
    '<r><?xml-stylesheet href="data:text/xsl,<x"/?></r>',
    '<r><?pi data?></r>',
    '<?pi data?><r/>',
    '<r><?php echo 1; ?></r>',
    '<r><?xmlfoo data?></r>',
    '<r><?x-a valid?></r>',
    '<?xml-stylesheet href="a"?><r><?xml-stylesheet href="b"?></r>',
]


def pi_case(self, xml):
    assert_report_has_code(self, audit_xml(xml), ERROR["PROCESSING_INSTRUCTION_FORBIDDEN"])


register(XincludeStylesheetAndSchemaTests, "processing_instruction", pi_payloads, pi_case)


schema_locations = [
    "http://169.254.169.254/latest/meta-data",
    "https://example.test/schema.xsd",
    "file:///etc/passwd",
    "ftp://example.test/schema.xsd",
    "gopher://example.test/x",
    "//example.test/schema.xsd",
    "/etc/passwd",
    "\\\\server\\share\\schema.xsd",
    "../secret.xsd",
    "sub/../../secret.xsd",
    "HtTp://example.test/schema.xsd",
]


def schema_pair_case(self, location):
    xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="urn:example %s"/>' % location
    assert_report_has_code(self, audit_xml(xml), ERROR["EXTERNAL_SCHEMA_FORBIDDEN"])


register(XincludeStylesheetAndSchemaTests, "schema_location", schema_locations, schema_pair_case)


def schema_no_namespace_case(self, location):
    xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="%s"/>' % location
    assert_report_has_code(self, audit_xml(xml), ERROR["EXTERNAL_SCHEMA_FORBIDDEN"])


register(XincludeStylesheetAndSchemaTests, "no_namespace_schema", schema_locations, schema_no_namespace_case)


percent_schema_cases = [
    ("percent encoded parent traversal", "%2e%2e/secret.xsd"),
    ("mixed case percent encoded parent traversal", "%2E%2e/secret.xsd"),
    ("single encoded dot in traversal", ".%2e/secret.xsd"),
    ("percent encoded scheme letters", "%68%74%74%70://example.test/schema.xsd"),
    ("percent encoded slash after traversal", "..%2fsecret.xsd"),
    ("percent encoded colon in scheme", "http%3a//example.test/schema.xsd"),
]


def percent_schema_case(self, case):
    _name, location = case
    xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="%s"/>' % location
    assert_report_has_code(self, audit_xml(xml), ERROR["EXTERNAL_SCHEMA_FORBIDDEN"])


register(XincludeStylesheetAndSchemaTests, "percent_schema", percent_schema_cases, percent_schema_case)


class FocusedAttackBehaviorTests(unittest.TestCase):
    def test_assert_safe_throws_first_with_findings(self):
        error = None
        try:
            assert_safe_xml(xxe_payloads[0][1])
        except Exception as caught:
            error = caught
        self.assertIsNotNone(error)
        self.assertEqual(error.code, ERROR["DOCTYPE_FORBIDDEN"])
        self.assertTrue(any(finding.code == ERROR["ENTITY_FORBIDDEN"] for finding in error.findings))

    def test_entity_reference_count_cap(self):
        xml = "<r>" + "&#65;" * 5 + "</r>"
        assert_report_has_code(self, audit_xml(xml, {"max_entity_references": 4}), ERROR["MAX_ENTITY_REFERENCES"])

    def test_expanded_text_byte_cap(self):
        xml = "<r>" + "&#65;" * 5 + "</r>"
        assert_report_has_code(self, audit_xml(xml, {"max_expanded_text_bytes": 4}), ERROR["MAX_EXPANDED_TEXT_BYTES"])

    def test_astral_reference_counts_four_bytes(self):
        xml = "<r>" + "&#x1F600;" * 3 + "</r>"
        report = audit_xml(xml, {"max_expanded_text_bytes": 12})
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
        self.assertEqual(report.stats.expanded_text_bytes, 12)

    def test_astral_reference_cap_boundary(self):
        xml = "<r>" + "&#x1F600;" * 4 + "</r>"
        assert_report_has_code(self, audit_xml(xml, {"max_expanded_text_bytes": 12}), ERROR["MAX_EXPANDED_TEXT_BYTES"])

    def test_xinclude_can_be_allowed_as_inert_data(self):
        xml = xinclude_payloads[0]
        report = audit_xml(xml, {"allow_xinclude": True})
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
        self.assertEqual(parse_safe_xml(xml, {"allow_xinclude": True}).root.name, "xi:include")

    def test_ordinary_processing_instruction_can_be_allowed(self):
        report = audit_xml('<r><?pi data?></r>', {"allow_processing_instructions": True})
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
        node = parse_safe_xml('<r><?pi data?></r>', {"allow_processing_instructions": True}).root.children[0]
        self.assertEqual(node.type, "processing-instruction")
        self.assertEqual(node.target, "pi")
        self.assertEqual(node.data, "data")

    def test_declaration_text_inside_allowed_pi_is_inert(self):
        for xml in (
            '<r><?pi <!DOCTYPE foo>?></r>',
            '<?pi <!ENTITY x "y">?><r/>',
            '<r><?pi <!ATTLIST r a CDATA #IMPLIED>?></r>',
        ):
            with self.subTest(xml=xml):
                report = audit_xml(xml, {"allow_processing_instructions": True})
                self.assertTrue(report.safe, ",".join(finding_codes(report)))

    def test_unterminated_pi_hiding_declaration_is_malformed(self):
        report = audit_xml('<r><?pi <!DOCTYPE foo></r>', {"allow_processing_instructions": True})
        self.assertFalse(report.safe)
        self.assertIn(ERROR["MALFORMED_XML"], finding_codes(report))

    def test_stylesheet_remains_denied_when_pi_allowed(self):
        assert_report_has_code(
            self,
            audit_xml('<r><?xml-stylesheet href="x"?></r>', {"allow_processing_instructions": True}),
            ERROR["PROCESSING_INSTRUCTION_FORBIDDEN"],
        )

    def test_stylesheet_can_be_allowed_as_inert_data(self):
        report = audit_xml('<r><?xml-stylesheet href="x"?></r>', {"allow_xml_stylesheet": True})
        self.assertTrue(report.safe, ",".join(finding_codes(report)))

    def test_schema_entity_encoded_scheme_is_decoded(self):
        xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="&#x68;ttp://example.test/x"/>'
        assert_report_has_code(self, audit_xml(xml), ERROR["EXTERNAL_SCHEMA_FORBIDDEN"])

    def test_reserved_percent_space_relative_schema_is_inert(self):
        xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="schema%20file.xsd"/>'
        report = audit_xml(xml)
        self.assertTrue(report.safe, ",".join(finding_codes(report)))

    def test_schema_alternate_prefix_bound_to_xsi_is_rejected(self):
        xml = '<r xmlns:s="http://www.w3.org/2001/XMLSchema-instance" s:noNamespaceSchemaLocation="https://example.test/x"/>'
        assert_report_has_code(self, audit_xml(xml), ERROR["EXTERNAL_SCHEMA_FORBIDDEN"])

    def test_unbound_xsi_external_schema_is_rejected_as_schema_risk(self):
        xml = '<r xsi:noNamespaceSchemaLocation="https://example.test/x"/>'
        assert_report_has_code(self, audit_xml(xml), ERROR["EXTERNAL_SCHEMA_FORBIDDEN"])

    def test_same_directory_relative_schema_is_inert(self):
        xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="schema.xsd"/>'
        self.assertTrue(audit_xml(xml).safe)

    def test_external_schema_can_be_allowed_as_inert_data(self):
        xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="https://example.test/x"/>'
        self.assertTrue(audit_xml(xml, {"allow_external_schema_locations": True}).safe)

    def test_attlist_stable_code(self):
        assert_report_has_code(self, audit_xml('<!DOCTYPE r [<!ATTLIST r a CDATA #IMPLIED>]><r/>'), ERROR["ATTLIST_FORBIDDEN"])

    def test_element_declaration_stable_code(self):
        assert_report_has_code(self, audit_xml('<!DOCTYPE r [<!ELEMENT r ANY>]><r/>'), ERROR["ELEMENT_DECLARATION_FORBIDDEN"])

    def test_notation_stable_code(self):
        assert_report_has_code(self, audit_xml('<!DOCTYPE r [<!NOTATION n SYSTEM "x">]><r/>'), ERROR["NOTATION_FORBIDDEN"])

    def test_predefined_entities_decode_in_text(self):
        document = parse_safe_xml('<r>&amp;&lt;&gt;&quot;&apos;</r>')
        self.assertEqual(document.root.children[0].value, '&<>"\'')

    def test_predefined_entities_decode_in_attributes(self):
        document = parse_safe_xml('<r a="&amp;&lt;&gt;&quot;&apos;"/>')
        self.assertEqual(document.root.attributes["a"], '&<>"\'')

    def test_literal_attribute_whitespace_normalizes_but_references_do_not(self):
        document = parse_safe_xml('<r a="x\ny\tz&#10;end"/>')
        self.assertEqual(document.root.attributes["a"], "x y z\nend")

    def test_double_decoding_never_happens_in_text(self):
        document = parse_safe_xml('<r>&amp;lt;</r>')
        self.assertEqual(document.root.children[0].value, "&lt;")

    def test_double_decoding_never_happens_in_attribute(self):
        document = parse_safe_xml('<r a="&amp;lt;"/>')
        self.assertEqual(document.root.attributes["a"], "&lt;")

    def test_huge_leading_zero_decimal_digit_bomb_rejected(self):
        xml = "<r>&#" + "0" * 100 + "65;</r>"
        assert_report_has_code(self, audit_xml(xml), ERROR["ILLEGAL_CHAR_REF"])

    def test_huge_leading_zero_hex_digit_bomb_rejected(self):
        xml = "<r>&#x" + "0" * 100 + "41;</r>"
        assert_report_has_code(self, audit_xml(xml), ERROR["ILLEGAL_CHAR_REF"])

    def test_scanner_respects_cdata_lexical_boundary(self):
        xml = '<r><![CDATA[<!DOCTYPE evil [<!ENTITY x SYSTEM "file:///x">]>]]></r>'
        self.assertTrue(audit_xml(xml).safe)

    def test_scanner_respects_comment_lexical_boundary(self):
        xml = '<!-- <!DOCTYPE evil [<!ENTITY x SYSTEM "file:///x">]> --><r/>'
        self.assertTrue(audit_xml(xml).safe)

    def test_repeated_percent_encoded_schema_traversal_is_rejected(self):
        for location in (
            "%252e%252e%252fsecret.xsd",
            "%252e%252e/secret.xsd",
            "%25252e%25252e/secret.xsd",
        ):
            with self.subTest(location=location):
                xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="%s"/>' % location
                assert_report_has_code(self, audit_xml(xml), ERROR["EXTERNAL_SCHEMA_FORBIDDEN"])

    def test_repeated_percent_encoded_schema_scheme_is_rejected(self):
        xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="%2568%2574%2574%2570://example.test/x"/>'
        assert_report_has_code(self, audit_xml(xml), ERROR["EXTERNAL_SCHEMA_FORBIDDEN"])

    def test_percent_encoded_edge_whitespace_does_not_hide_schema_scheme_or_traversal(self):
        for location in ("%20http://example.test/x", "%09https://example.test/x", "%20%20../secret.xsd"):
            with self.subTest(location=location):
                xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="%s"/>' % location
                assert_report_has_code(self, audit_xml(xml), ERROR["EXTERNAL_SCHEMA_FORBIDDEN"])

    def test_reserved_percent_space_inside_relative_schema_remains_inert(self):
        xml = '<r xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="schema%20file.xsd"/>'
        self.assertTrue(audit_xml(xml).safe)


if __name__ == "__main__":
    unittest.main()
