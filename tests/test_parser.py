from __future__ import annotations

import time
import unittest

from pyxmlcage import XMLCAGE_ERROR_CODES as ERROR
from pyxmlcage import audit_xml, parse_safe_xml

from helpers import add_generated_test, assert_report_has_code, finding_codes, nested_xml


def register(cls, prefix, cases, body):
    for index, case in enumerate(cases):
        label = case[0] if isinstance(case, tuple) else str(case)
        def test(self, case=case):
            body(self, case)
        add_generated_test(cls, "%s_%03d_%s" % (prefix, index, label), test)


class ValidDocumentMatrixTests(unittest.TestCase):
    pass


valid_documents = [
    ("empty root", "<root/>", {}),
    ("explicit close root", "<root></root>", {}),
    ("text root", "<root>text</root>", {}),
    ("double quoted attribute", '<root a="1"/>', {}),
    ("single quoted attribute", "<root a='1'/>", {}),
    ("two attributes", '<root a="1" b="2"/>', {}),
    ("attribute whitespace around equals", '<root a = "1"/>', {}),
    ("child element", "<root><child/></root>", {}),
    ("mixed content", "<root>pre<child/>post</root>", {}),
    ("whitespace around document", " \n\t<root/>\n ", {}),
    ("comment before root", "<!--before--><root/>", {}),
    ("comment after root", "<root/><!--after-->", {}),
    ("comment inside root", "<root><!--inside--></root>", {}),
    ("empty comment", "<root><!----></root>", {}),
    ("cdata section", "<root><![CDATA[raw <>& text]]></root>", {}),
    ("empty cdata section", "<root><![CDATA[]]></root>", {}),
    ("cdata with brackets", "<root><![CDATA[a]b]]x]]></root>", {}),
    ("xml declaration only version", '<?xml version="1.0"?><root/>', {}),
    ("xml declaration utf8", '<?xml version="1.0" encoding="UTF-8"?><root/>', {}),
    ("xml declaration lowercase utf8", '<?xml version="1.0" encoding="utf-8"?><root/>', {}),
    ("xml declaration standalone yes", '<?xml version="1.0" standalone="yes"?><root/>', {}),
    ("xml declaration standalone no", '<?xml version="1.0" standalone="no"?><root/>', {}),
    ("xml declaration all fields", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><root/>', {}),
    ("xml declaration single quotes", "<?xml version='1.0' encoding='UTF-8'?><root/>", {}),
    ("xml declaration trailing whitespace", '<?xml version="1.0" ?><root/>', {}),
    ("leading utf8 bom", "\ufeff<root/>", {}),
    ("crlf input", "<root>\r\n<a/>\r\ntext\r</root>", {}),
    ("unicode element name", "<résumé/>", {}),
    ("unicode attribute name", '<root café="yes"/>', {}),
    ("unicode text", "<root>hello π 😀</root>", {}),
    ("unicode attribute value", '<root a="hello π 😀"/>', {}),
    ("underscore name", "<_root/>", {}),
    ("hyphen dot digits after first character", "<a-1.2/>", {}),
    ("simple doctype when allowed", "<!DOCTYPE root><root/>", {"allow_doctype": True}),
    ("ordinary pi when allowed", "<?pi data?><root><?pi two?></root>", {"allow_processing_instructions": True}),
    ("stylesheet pi when allowed", '<root><?xml-stylesheet href="style.xsl"?></root>', {"allow_xml_stylesheet": True}),
    ("default namespace", '<root xmlns="urn:example"><child/></root>', {}),
    ("prefixed namespace", '<x:root xmlns:x="urn:example"><x:child/></x:root>', {}),
    ("xml prefixed attribute", '<root xml:lang="en"/>', {}),
    ("empty default namespace undeclared", '<root xmlns="urn:a"><child xmlns=""><grand/></child></root>', {}),
    ("namespace rebinding", '<root xmlns:x="urn:a"><x:one xmlns:x="urn:b"/><x:two/></root>', {}),
]


def valid_document_case(self, case):
    _name, xml, options = case
    report = audit_xml(xml, options)
    self.assertTrue(report.safe, ",".join(finding_codes(report)))
    document = parse_safe_xml(xml, options)
    self.assertEqual(document.type, "document")
    self.assertIsNotNone(document.root)


register(ValidDocumentMatrixTests, "valid", valid_documents, valid_document_case)


class MalformedDocumentMatrixTests(unittest.TestCase):
    pass


malformed_documents = [
    ("empty input", ""),
    ("whitespace only", " \n\t"),
    ("text only", "hello"),
    ("text before root", "x<root/>"),
    ("text after root", "<root/>x"),
    ("two roots", "<a/><b/>"),
    ("end tag only", "</a>"),
    ("extra end after root", "<a/></a>"),
    ("mismatched case end", "<a></A>"),
    ("nested mismatch", "<a><b></a></b>"),
    ("unclosed root", "<a>"),
    ("unclosed child", "<a><b></a>"),
    ("unterminated start tag", "<a"),
    ("unterminated start tag after name", "<a "),
    ("unterminated end tag", "<a></a"),
    ("empty tag name", "<>"),
    ("space before tag name", "< a/>"),
    ("digit start name", "<1a/>"),
    ("hyphen start name", "<-a/>"),
    ("dot start name", "<.a/>"),
    ("multiple colons in element name", "<a:b:c/>"),
    ("leading colon in element name", "<:a/>"),
    ("trailing colon in element name", "<a:/>"),
    ("multiple colons in attribute name", '<r a:b:c="1"/>'),
    ("missing attribute equals", '<r a "1"/>'),
    ("missing attribute quote", "<r a=1/>"),
    ("unterminated attribute", '<r a="1></r>'),
    ("unterminated single attribute", "<r a='1></r>"),
    ("raw less than in attribute", '<r a="x<y"/>'),
    ("stray ampersand in attribute", '<r a="x&y"/>'),
    ("stray ampersand in text", "<r>x&y</r>"),
    ("empty reference", "<r>&;</r>"),
    ("unterminated reference", "<r>&amp</r>"),
    ("cdata terminator in text", "<r>]]></r>"),
    ("unterminated cdata", "<r><![CDATA[x</r>"),
    ("malformed cdata lowercase", "<r><![cdata[x]]></r>"),
    ("double hyphen comment", "<r><!-- a -- b --></r>"),
    ("comment ending hyphen", "<r><!-- a ---></r>"),
    ("unterminated comment", "<r><!-- a</r>"),
    ("unterminated pi", "<r><?pi x</r>"),
    ("xml declaration wrong version", '<?xml version="1.1"?><r/>'),
    ("xml declaration missing version", '<?xml encoding="UTF-8"?><r/>'),
    ("xml declaration unquoted version", "<?xml version=1.0?><r/>"),
    ("xml declaration bad standalone", '<?xml version="1.0" standalone="maybe"?><r/>'),
    ("xml declaration trailing junk", '<?xml version="1.0" junk?><r/>'),
    ("doctype after root", "<r/><!DOCTYPE r>"),
    ("doctype inside root", "<r><!DOCTYPE r></r>"),
    ("two roots with whitespace", "<a/> \n <b/>"),
    ("unbound element prefix", "<x:a/>"),
    ("unbound attribute prefix", '<a x:b="1"/>'),
    ("prefixed xmlns empty binding", '<a xmlns:x=""><x:b/></a>'),
    ("wrong xml namespace binding", '<a xmlns:xml="wrong"/>'),
    ("xml namespace bound to wrong prefix", '<a xmlns:x="http://www.w3.org/XML/1998/namespace"/>'),
    ("xmlns prefix rebound", '<a xmlns:xmlns="urn:x"/>'),
    ("xmlns namespace bound", '<a xmlns:x="http://www.w3.org/2000/xmlns/"/>'),
    ("namespace uri contains space", '<a xmlns:x="urn:bad space"><x:b/></a>'),
    ("literal nul in text", "<r>\u0000</r>"),
    ("literal control one in text", "<r>\u0001</r>"),
    ("literal control eight in attribute", '<r a="\u0008"/>'),
    ("literal vertical tab", "<r>\u000b</r>"),
    ("literal form feed", "<r>\u000c</r>"),
    ("literal lone high surrogate", "<r>\ud800</r>"),
    ("literal lone low surrogate", "<r>\udc00</r>"),
]


def malformed_document_case(self, case):
    _name, xml = case
    report = audit_xml(xml)
    self.assertFalse(report.safe, "expected unsafe report")
    self.assertTrue(
        any(
            finding.code in (ERROR["MALFORMED_XML"], ERROR["DOCTYPE_FORBIDDEN"], ERROR["UNKNOWN_ENTITY"])
            for finding in report.findings
        ),
        ",".join(finding_codes(report)),
    )
    with self.assertRaises(Exception):
        parse_safe_xml(xml)


register(MalformedDocumentMatrixTests, "malformed", malformed_documents, malformed_document_case)


class NamespaceAndShapeTests(unittest.TestCase):
    pass


duplicate_attribute_documents = [
    ("exact duplicate double quoted", '<r a="1" a="2"/>'),
    ("exact duplicate mixed quotes", "<r a=\"1\" a='2'/>"),
    ("duplicate after namespace resolution", '<r xmlns:a="urn:x" xmlns:b="urn:x" a:v="1" b:v="2"/>'),
    ("duplicate inherited and local namespace attributes", '<r xmlns:a="urn:x"><c xmlns:b="urn:x" a:v="1" b:v="2"/></r>'),
    ("duplicate in child element", '<r><c xmlns:a="urn:x" xmlns:b="urn:x" a:v="1" b:v="2"/></r>'),
]


def duplicate_attribute_case(self, case):
    _name, xml = case
    assert_report_has_code(self, audit_xml(xml), ERROR["DUPLICATE_ATTRIBUTE"])


register(NamespaceAndShapeTests, "duplicate_attribute", duplicate_attribute_documents, duplicate_attribute_case)


qname_boundary_documents = [
    ("digit after element prefix", '<p:2a xmlns:p="urn:x"/>'),
    ("hyphen after element prefix", '<p:-a xmlns:p="urn:x"/>'),
    ("dot after element prefix", '<p:.a xmlns:p="urn:x"/>'),
    ("digit after attribute prefix", '<r xmlns:p="urn:x" p:2a="1"/>'),
    ("hyphen after attribute prefix", '<r xmlns:p="urn:x" p:-a="1"/>'),
    ("dot after attribute prefix", '<r xmlns:p="urn:x" p:.a="1"/>'),
    ("digit in declared namespace prefix", '<r xmlns:2p="urn:x"/>'),
    ("hyphen in declared namespace prefix", '<r xmlns:-p="urn:x"/>'),
    ("dot in declared namespace prefix", '<r xmlns:.p="urn:x"/>'),
]


def qname_boundary_case(self, case):
    _name, xml = case
    assert_report_has_code(self, audit_xml(xml), ERROR["MALFORMED_XML"])


register(NamespaceAndShapeTests, "qname_boundary", qname_boundary_documents, qname_boundary_case)


prototype_names = ["__proto__", "constructor", "prototype"]


def proto_element_case(self, name):
    assert_report_has_code(self, audit_xml("<" + name + "/>"), ERROR["PROTOTYPE_KEY"])


def proto_attribute_case(self, name):
    assert_report_has_code(self, audit_xml('<r ' + name + '="x"/>'), ERROR["PROTOTYPE_KEY"])


def proto_prefixed_element_case(self, name):
    assert_report_has_code(self, audit_xml('<p:' + name + ' xmlns:p="urn:x"/>'), ERROR["PROTOTYPE_KEY"])


def proto_prefixed_attribute_case(self, name):
    assert_report_has_code(self, audit_xml('<r xmlns:p="urn:x" p:' + name + '="x"/>'), ERROR["PROTOTYPE_KEY"])


register(NamespaceAndShapeTests, "proto_element", prototype_names, proto_element_case)
register(NamespaceAndShapeTests, "proto_attribute", prototype_names, proto_attribute_case)
register(NamespaceAndShapeTests, "proto_prefixed_element", prototype_names, proto_prefixed_element_case)
register(NamespaceAndShapeTests, "proto_prefixed_attribute", prototype_names, proto_prefixed_attribute_case)


class ParserBehaviorTests(unittest.TestCase):
    def test_document_ast_shape_and_values(self):
        document = parse_safe_xml('<?xml version="1.0" encoding="UTF-8"?><root a="1"><child>text</child><![CDATA[x]]></root>')
        self.assertEqual(document.type, "document")
        self.assertEqual(document.xml_declaration.version, "1.0")
        self.assertEqual(document.xml_declaration.encoding, "UTF-8")
        self.assertIsNone(document.xml_declaration.standalone)
        root = document.root
        self.assertEqual(root.type, "element")
        self.assertEqual(root.name, "root")
        self.assertEqual(root.local_name, "root")
        self.assertIsNone(root.prefix)
        self.assertIsNone(root.namespace_uri)
        self.assertEqual(root.attributes["a"], "1")
        self.assertEqual(root.attribute_list[0].name, "a")
        self.assertEqual(root.children[0].name, "child")
        self.assertEqual(root.children[0].children[0].type, "text")
        self.assertEqual(root.children[0].children[0].value, "text")
        self.assertEqual(root.children[1].type, "cdata")
        self.assertEqual(root.children[1].value, "x")

    def test_crlf_and_cr_normalize_to_lf(self):
        document = parse_safe_xml("<root>a\r\nb\rc</root>")
        self.assertEqual(document.root.children[0].value, "a\nb\nc")

    def test_cdata_preserves_raw_markup_characters(self):
        document = parse_safe_xml("<root><![CDATA[&amp;<tag>]]></root>")
        self.assertEqual(document.root.children[0].value, "&amp;<tag>")

    def test_mixed_content_preserves_order(self):
        document = parse_safe_xml("<root>a<b/>c<![CDATA[d]]>e</root>")
        self.assertEqual([node.type for node in document.root.children], ["text", "element", "text", "cdata", "text"])
        self.assertEqual([node.name if node.type == "element" else node.value for node in document.root.children], ["a", "b", "c", "d", "e"])

    def test_reserved_xml_targets_rejected_when_pi_allowed(self):
        for xml in (
            '<r><?xml version="1.0"?></r>',
            '<r><?xmlfoo x?></r>',
            '<r><?XmLabc x?></r>',
            ' <?xml version="1.0"?><r/>',
        ):
            with self.subTest(xml=xml):
                assert_report_has_code(self, audit_xml(xml, {"allow_processing_instructions": True}), ERROR["MALFORMED_XML"])

    def test_non_utf8_declaration_uses_encoding_mismatch(self):
        assert_report_has_code(self, audit_xml('<?xml version="1.0" encoding="UTF-16"?><r/>'), ERROR["ENCODING_MISMATCH"])

    def test_unknown_entity_stable_code(self):
        assert_report_has_code(self, audit_xml("<r>&madeup;</r>"), ERROR["UNKNOWN_ENTITY"])

    def test_same_local_names_in_different_namespaces_are_not_duplicates(self):
        xml = '<r xmlns:a="urn:a" xmlns:b="urn:b" a:v="1" b:v="2"/>'
        self.assertTrue(audit_xml(xml).safe)

    def test_qname_ncname_characters_after_first_are_accepted(self):
        xml = '<p:a-2 xmlns:p="urn:x" p:b-2="1"/>'
        self.assertTrue(audit_xml(xml).safe)

    def test_unprefixed_attributes_are_not_in_default_namespace(self):
        document = parse_safe_xml('<r xmlns="urn:default" v="1"/>')
        self.assertEqual(document.root.namespace_uri, "urn:default")
        attribute = [item for item in document.root.attribute_list if item.name == "v"][0]
        self.assertIsNone(attribute.namespace_uri)

    def test_namespace_scope_restored_after_child_closes(self):
        document = parse_safe_xml('<r xmlns:x="urn:a"><x:one xmlns:x="urn:b"/><x:two/></r>')
        self.assertEqual(document.root.children[0].namespace_uri, "urn:b")
        self.assertEqual(document.root.children[1].namespace_uri, "urn:a")

    def test_self_closing_namespace_child_restores_binding_immediately(self):
        document = parse_safe_xml('<r><x:one xmlns:x="urn:b"/><x:two xmlns:x="urn:b"/></r>')
        self.assertEqual(document.root.children[0].namespace_uri, "urn:b")
        self.assertEqual(document.root.children[1].namespace_uri, "urn:b")

    def test_empty_default_namespace_undeclares_only_default(self):
        document = parse_safe_xml('<r xmlns="urn:a" xmlns:x="urn:p"><c xmlns=""><x:in/><out/></c></r>')
        child = document.root.children[0]
        self.assertEqual(child.children[0].namespace_uri, "urn:p")
        self.assertIsNone(child.children[1].namespace_uri)

    def test_similar_but_safe_prototype_names_are_accepted(self):
        xml = '<__proto__x constructorx="1" prototypex="2"><constructor-x/></__proto__x>'
        self.assertTrue(audit_xml(xml).safe)

    def test_proto_policy_allow_permits_literal_names(self):
        self.assertTrue(audit_xml('<__proto__ constructor="x"/>', {"proto_policy": "allow"}).safe)

    def test_proto_policy_reject_is_default(self):
        assert_report_has_code(self, audit_xml('<__proto__ constructor="x"/>'), ERROR["PROTOTYPE_KEY"])

    def test_deep_bomb_hits_depth_quickly_without_recursion(self):
        xml = nested_xml(50000)
        started = time.perf_counter()
        report = audit_xml(xml)
        elapsed = time.perf_counter() - started
        assert_report_has_code(self, report, ERROR["MAX_DEPTH"])
        self.assertLess(elapsed, 1.5, "deep audit took %.3fs" % elapsed)

    def test_moderately_deep_document_parses_iteratively(self):
        depth = 5000
        document = parse_safe_xml(nested_xml(depth), {"max_depth": depth, "max_elements": depth})
        self.assertEqual(document.root.name, "a")

    def test_deep_parse_hits_depth_cap_without_recursion(self):
        started = time.perf_counter()
        error = None
        try:
            parse_safe_xml(nested_xml(50000))
        except Exception as caught:
            error = caught
        elapsed = time.perf_counter() - started
        self.assertIsNotNone(error)
        self.assertEqual(error.code, ERROR["MAX_DEPTH"])
        self.assertNotIsInstance(error, RecursionError)
        self.assertLess(elapsed, 2.0, "deep parse rejection took %.3fs" % elapsed)

    def test_depth_exactly_at_cap_is_accepted(self):
        report = audit_xml(nested_xml(3), {"max_depth": 3, "max_elements": 3})
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
        self.assertEqual(report.stats.max_depth_observed, 3)

    def test_depth_one_beyond_cap_is_rejected(self):
        assert_report_has_code(self, audit_xml(nested_xml(4), {"max_depth": 3}), ERROR["MAX_DEPTH"])

    def test_xml_declaration_fields_represented(self):
        document = parse_safe_xml('<?xml version="1.0" encoding="UTF-8" standalone="no"?><r/>')
        self.assertEqual(document.xml_declaration.encoding, "UTF-8")
        self.assertFalse(document.xml_declaration.standalone)

    def test_simple_allowed_doctype_does_not_create_node(self):
        document = parse_safe_xml("<!DOCTYPE root><root/>", {"allow_doctype": True})
        self.assertEqual(document.root.name, "root")
        self.assertEqual(len(document.children), 1)

    def test_line_and_column_are_reported(self):
        report = audit_xml("<r>\n  &madeup;</r>")
        finding = report.findings[0]
        self.assertEqual(finding.code, ERROR["UNKNOWN_ENTITY"])
        self.assertEqual(finding.details["line"], 2)
        self.assertEqual(finding.details["column"], 3)

    def test_stats_for_safe_mixed_document(self):
        xml = '<r a="1">text<c/><![CDATA[x]]><!--c--></r>'
        report = audit_xml(xml)
        self.assertTrue(report.safe, ",".join(finding_codes(report)))
        self.assertEqual(report.stats.elements, 2)
        self.assertEqual(report.stats.attributes, 1)
        self.assertEqual(report.stats.comments, 1)
        self.assertEqual(report.stats.cdata_sections, 1)
        self.assertGreater(report.stats.bytes, 0)

    def test_processing_instruction_target_with_colon_is_rejected(self):
        for xml in ("<?a:b data?><r/>", "<r><?pi:data?></r>"):
            with self.subTest(xml=xml):
                assert_report_has_code(
                    self,
                    audit_xml(xml, {"allow_processing_instructions": True}),
                    ERROR["MALFORMED_XML"],
                )


if __name__ == "__main__":
    unittest.main()
