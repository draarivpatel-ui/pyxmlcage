from __future__ import annotations

import time
import unittest

from pyxmlcage import XMLCAGE_ERROR_CODES as ERROR
from pyxmlcage import XmlCData, XmlComment, XmlDocument, XmlElement, XmlProcessingInstruction, XmlText
from pyxmlcage import audit_xml, escape_xml_attr, escape_xml_text, parse_safe_xml, serialize_safe_xml

from helpers import add_generated_test, assert_raises_code, assert_report_has_code, nested_xml


def register(cls, prefix, cases, body):
    for index, case in enumerate(cases):
        label = case[0] if isinstance(case, tuple) else str(case)
        def test(self, case=case):
            body(self, case)
        add_generated_test(cls, "%s_%03d_%s" % (prefix, index, label), test)


class EscapeMatrixTests(unittest.TestCase):
    pass


escape_cases = [
    ("plain", "plain", "plain"),
    ("ampersand", "&", "&amp;"),
    ("less than", "<", "&lt;"),
    ("greater than", ">", "&gt;"),
    ("double quote", '"', "&quot;"),
    ("single quote", "'", "&apos;"),
    ("all markup", "&<>\"'", "&amp;&lt;&gt;&quot;&apos;"),
    ("carriage return", "a\rb", "a&#13;b"),
    ("unicode", "π 😀", "π 😀"),
    ("already escaped text", "&lt;", "&amp;lt;"),
    ("mixed newline text", "a\nb", "a\nb"),
    ("mixed tab text", "a\tb", "a\tb"),
]


def escape_text_case(self, case):
    _name, value, expected = case
    self.assertEqual(escape_xml_text(value), expected)


register(EscapeMatrixTests, "escape_text", escape_cases, escape_text_case)


attribute_escape_cases = [
    ("plain", "plain", "plain"),
    ("ampersand", "&", "&amp;"),
    ("less than", "<", "&lt;"),
    ("greater than", ">", "&gt;"),
    ("double quote", '"', "&quot;"),
    ("single quote", "'", "&apos;"),
    ("carriage return", "a\rb", "a&#13;b"),
    ("newline", "a\nb", "a&#10;b"),
    ("tab", "a\tb", "a&#9;b"),
    ("all whitespace", "\t\n\r", "&#9;&#10;&#13;"),
    ("already escaped", "&lt;", "&amp;lt;"),
    ("unicode", "π 😀", "π 😀"),
]


def escape_attr_case(self, case):
    _name, value, expected = case
    self.assertEqual(escape_xml_attr(value), expected)


register(EscapeMatrixTests, "escape_attr", attribute_escape_cases, escape_attr_case)


illegal_escape_cases = [
    ("nul", "\x00"),
    ("control one", "\x01"),
    ("bell", "\x07"),
    ("vertical tab", "\x0b"),
    ("form feed", "\x0c"),
    ("delete-ish control", "\x1f"),
    ("lone high surrogate", "\ud800"),
    ("lone low surrogate", "\udc00"),
]


def illegal_escape_text_case(self, case):
    _name, value = case
    assert_raises_code(self, ERROR["INVALID_INPUT"], escape_xml_text, value)


def illegal_escape_attr_case(self, case):
    _name, value = case
    assert_raises_code(self, ERROR["INVALID_INPUT"], escape_xml_attr, value)


register(EscapeMatrixTests, "illegal_escape_text", illegal_escape_cases, illegal_escape_text_case)
register(EscapeMatrixTests, "illegal_escape_attr", illegal_escape_cases, illegal_escape_attr_case)


class SerializeValidMatrixTests(unittest.TestCase):
    pass


valid_serialize_cases = [
    ("empty element", {"name": "empty"}, None, "<empty/>"),
    ("text child", {"name": "root", "children": ["text"]}, None, "<root>text</root>"),
    ("escaped text", {"name": "root", "children": ["&<>"]}, None, "<root>&amp;&lt;&gt;</root>"),
    ("attribute", {"name": "root", "attributes": {"a": "1"}}, None, '<root a="1"/>'),
    ("escaped attribute", {"name": "root", "attributes": {"a": "&<>\""}}, None, '<root a="&amp;&lt;&gt;&quot;"/>'),
    ("two children", {"name": "root", "children": [{"name": "a"}, {"name": "b"}]}, None, "<root><a/><b/></root>"),
    ("mixed children", {"name": "root", "children": ["a", {"name": "b"}, "c"]}, None, "<root>a<b/>c</root>"),
    ("nested", {"name": "root", "children": [{"name": "a", "children": [{"name": "b"}]}]}, None, "<root><a><b/></a></root>"),
    ("content shorthand", {"name": "root", "content": "text"}, None, "<root>text</root>"),
    ("text shorthand", {"name": "root", "text": "text"}, None, "<root>text</root>"),
    ("tag alias", {"tag": "root"}, None, "<root/>"),
    ("tagName alias", {"tagName": "root"}, None, "<root/>"),
    ("explicit element type", {"type": "element", "name": "root"}, None, "<root/>"),
    ("cdata node", {"name": "root", "children": [{"type": "cdata", "value": "<raw>"}]}, None, "<root><![CDATA[<raw>]]></root>"),
    ("comment node", {"name": "root", "children": [{"type": "comment", "value": "ok"}]}, None, "<root><!--ok--></root>"),
    ("pi node allowed", {"name": "root", "children": [{"type": "processing-instruction", "target": "pi", "data": "x"}]}, {"allow_processing_instructions": True}, "<root><?pi x?></root>"),
    ("stylesheet allowed", {"name": "root", "children": [{"type": "processing-instruction", "target": "xml-stylesheet", "data": "href=\"x\""}]}, {"allow_xml_stylesheet": True}, '<root><?xml-stylesheet href="x"?></root>'),
    ("xml model element", XmlElement("root", {"a": "1"}, [XmlText("text")]), None, '<root a="1">text</root>'),
    ("xml model cdata", XmlElement("root", {}, [XmlCData("<x>")]), None, "<root><![CDATA[<x>]]></root>"),
    ("xml model comment", XmlElement("root", {}, [XmlComment("ok")]), None, "<root><!--ok--></root>"),
    ("xml model pi", XmlElement("root", {}, [XmlProcessingInstruction("pi", "x")]), {"allow_processing_instructions": True}, "<root><?pi x?></root>"),
]


def valid_serialize_case(self, case):
    _name, node, options, expected = case
    output = serialize_safe_xml(node, options or {})
    self.assertEqual(output, expected)
    self.assertTrue(audit_xml(output, options or {}).safe)


register(SerializeValidMatrixTests, "serialize_valid", valid_serialize_cases, valid_serialize_case)


class SerializeInvalidNameMatrixTests(unittest.TestCase):
    pass


invalid_name_cases = [
    "1a", "-a", ".a", ":a", "a:", "a:b:c", "", "a b", "a/b", "a<", "a>", "a&", "a=\"", "?", "!",
    "__proto__", "constructor", "prototype", "p:2a", "p:-a", "p:.a",
]


def invalid_element_name_case(self, name):
    error = None
    try:
        serialize_safe_xml({"name": name})
    except Exception as caught:
        error = caught
    self.assertIsNotNone(error)
    self.assertIn(error.code, (ERROR["INVALID_INPUT"], ERROR["PROTOTYPE_KEY"], ERROR["MALFORMED_XML"]))


def invalid_attribute_name_case(self, name):
    if name == "":
        node = {"name": "r", "attribute_list": [{"name": name, "value": "x"}]}
    else:
        node = {"name": "r", "attributes": {name: "x"}}
    error = None
    try:
        serialize_safe_xml(node)
    except Exception as caught:
        error = caught
    self.assertIsNotNone(error)
    self.assertIn(error.code, (ERROR["INVALID_INPUT"], ERROR["PROTOTYPE_KEY"], ERROR["MALFORMED_XML"]))


register(SerializeInvalidNameMatrixTests, "invalid_element_name", invalid_name_cases, invalid_element_name_case)
register(SerializeInvalidNameMatrixTests, "invalid_attribute_name", invalid_name_cases, invalid_attribute_name_case)


class SerializerBehaviorTests(unittest.TestCase):
    def test_round_trip_parse_output(self):
        original = '<root a="1">pre<child/>post</root>'
        document = parse_safe_xml(original)
        self.assertEqual(serialize_safe_xml(document), original)

    def test_round_trip_unicode(self):
        original = '<root café="π 😀">hello π 😀</root>'
        document = parse_safe_xml(original)
        self.assertEqual(serialize_safe_xml(document), original)

    def test_round_trip_namespace(self):
        original = '<x:root xmlns:x="urn:example" xml:lang="en"><x:child/></x:root>'
        document = parse_safe_xml(original)
        self.assertEqual(serialize_safe_xml(document), original)

    def test_xml_declaration_preserved(self):
        for original in (
            '<?xml version="1.0" encoding="UTF-8"?><root/>',
            '<?xml version="1.0"?><root/>',
            '<?xml version="1.0" standalone="yes"?><root/>',
        ):
            document = parse_safe_xml(original)
            self.assertEqual(serialize_safe_xml(document), original)

    def test_xml_declaration_forced(self):
        output = serialize_safe_xml({"name": "root"}, {"xml_declaration": True})
        self.assertEqual(output, '<?xml version="1.0" encoding="UTF-8"?><root/>')

    def test_document_prolog_and_epilog_preserved(self):
        original = '<!--before--><root/><!--after-->'
        document = parse_safe_xml(original)
        self.assertEqual(serialize_safe_xml(document), original)

    def test_text_carriage_return_round_trips(self):
        output = serialize_safe_xml({"name": "r", "children": ["a\rb"]})
        self.assertEqual(output, "<r>a&#13;b</r>")
        self.assertEqual(parse_safe_xml(output).root.children[0].value, "a\rb")

    def test_attribute_whitespace_round_trips(self):
        output = serialize_safe_xml({"name": "r", "attributes": {"a": "x\ny\tz\r"}})
        self.assertEqual(output, '<r a="x&#10;y&#9;z&#13;"/>')
        self.assertEqual(parse_safe_xml(output).root.attributes["a"], "x\ny\tz\r")

    def test_direct_cycle_rejected(self):
        node = {"name": "r"}
        node["children"] = [node]
        assert_raises_code(self, ERROR["CYCLE_DETECTED"], serialize_safe_xml, node)

    def test_indirect_cycle_rejected(self):
        root = {"name": "root"}
        child = {"name": "child"}
        root["children"] = [child]
        child["children"] = [root]
        assert_raises_code(self, ERROR["CYCLE_DETECTED"], serialize_safe_xml, root)

    def test_shared_dag_node_is_not_false_cycle(self):
        child = {"name": "child"}
        output = serialize_safe_xml({"name": "root", "children": [child, child]})
        self.assertEqual(output, "<root><child/><child/></root>")

    def test_document_cycle_rejected(self):
        document = {"type": "document"}
        element = {"name": "r", "children": [document]}
        document["children"] = [element]
        assert_raises_code(self, ERROR["CYCLE_DETECTED"], serialize_safe_xml, document)

    def test_nonstring_attribute_rejected(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, {"name": "r", "attributes": {"a": 1}})

    def test_nonstring_text_rejected(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, {"name": "r", "children": [{"type": "text", "value": 1}]})

    def test_top_level_text_rejected(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, "text")

    def test_unknown_node_rejected(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, {"name": "r", "children": [object()]})

    def test_comment_double_hyphen_rejected(self):
        node = {"name": "r", "children": [{"type": "comment", "value": "a--b"}]}
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, node)

    def test_comment_trailing_hyphen_rejected(self):
        node = {"name": "r", "children": [{"type": "comment", "value": "a-"}]}
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, node)

    def test_cdata_terminator_rejected(self):
        node = {"name": "r", "children": [{"type": "cdata", "value": "a]]>b"}]}
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, node)

    def test_pi_terminator_rejected(self):
        node = {"name": "r", "children": [{"type": "processing-instruction", "target": "pi", "data": "a?>b"}]}
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, node, {"allow_processing_instructions": True})

    def test_pi_policy_rejected_by_default(self):
        node = {"name": "r", "children": [{"type": "processing-instruction", "target": "pi", "data": "x"}]}
        assert_raises_code(self, ERROR["PROCESSING_INSTRUCTION_FORBIDDEN"], serialize_safe_xml, node)

    def test_exact_duplicate_attribute_list_rejected(self):
        node = {"name": "r", "attribute_list": [{"name": "a", "value": "1"}, {"name": "a", "value": "2"}]}
        assert_raises_code(self, ERROR["DUPLICATE_ATTRIBUTE"], serialize_safe_xml, node)

    def test_namespace_resolved_duplicate_generated_attributes_rejected(self):
        node = {
            "name": "r",
            "attributes": {
                "xmlns:p": "urn:x",
                "xmlns:q": "urn:x",
                "p:id": "1",
                "q:id": "2",
            },
        }
        assert_raises_code(self, ERROR["DUPLICATE_ATTRIBUTE"], serialize_safe_xml, node)

    def test_xinclude_output_policy_rejected(self):
        node = {"name": "xi:include", "attributes": {"xmlns:xi": "http://www.w3.org/2001/XInclude", "href": "file:///x"}}
        assert_raises_code(self, ERROR["XINCLUDE_FORBIDDEN"], serialize_safe_xml, node)

    def test_xinclude_output_can_be_allowed(self):
        node = {"name": "xi:include", "attributes": {"xmlns:xi": "http://www.w3.org/2001/XInclude", "href": "file:///x"}}
        output = serialize_safe_xml(node, {"allow_xinclude": True})
        self.assertIn("xi:include", output)

    def test_schema_output_policy_rejected(self):
        node = {
            "name": "r",
            "attributes": {
                "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
                "xsi:schemaLocation": "urn:x https://example.invalid/x.xsd",
            },
        }
        assert_raises_code(self, ERROR["EXTERNAL_SCHEMA_FORBIDDEN"], serialize_safe_xml, node)

    def test_schema_output_can_be_allowed(self):
        node = {
            "name": "r",
            "attributes": {
                "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
                "xsi:schemaLocation": "urn:x https://example.invalid/x.xsd",
            },
        }
        output = serialize_safe_xml(node, {"allow_external_schema_locations": True})
        self.assertIn("schemaLocation", output)

    def test_proto_output_rejected(self):
        assert_raises_code(self, ERROR["PROTOTYPE_KEY"], serialize_safe_xml, {"name": "__proto__"})

    def test_proto_output_can_be_allowed(self):
        output = serialize_safe_xml({"name": "__proto__"}, {"proto_policy": "allow"})
        self.assertEqual(output, "<__proto__/>")

    def test_illegal_text_character_rejected(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, {"name": "r", "children": ["\x01"]})

    def test_illegal_attribute_character_rejected(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, {"name": "r", "attributes": {"a": "\x01"}})

    def test_lone_surrogate_text_rejected(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, {"name": "r", "children": ["\ud800"]})

    def test_lone_surrogate_attribute_rejected(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, {"name": "r", "attributes": {"a": "\udc00"}})

    def test_serialized_max_bytes_enforced_incrementally(self):
        node = {"name": "root", "children": ["x" * 100]}
        assert_raises_code(self, ERROR["MAX_BYTES"], serialize_safe_xml, node, {"max_bytes": 20})

    def test_serialized_text_length_enforced(self):
        node = {"name": "r", "children": ["x" * 10]}
        assert_raises_code(self, ERROR["MAX_TEXT_LENGTH"], serialize_safe_xml, node, {"max_text_length": 5})

    def test_serialized_attribute_length_enforced(self):
        node = {"name": "r", "attributes": {"a": "x" * 10}}
        assert_raises_code(self, ERROR["MAX_ATTRIBUTE_VALUE_LENGTH"], serialize_safe_xml, node, {"max_attribute_value_length": 5})

    def test_serialized_depth_enforced(self):
        document = parse_safe_xml(nested_xml(10), {"max_depth": 10, "max_elements": 10})
        assert_raises_code(self, ERROR["MAX_DEPTH"], serialize_safe_xml, document, {"max_depth": 3})

    def test_serialized_element_count_enforced(self):
        node = {"name": "r", "children": [{"name": "a"}, {"name": "b"}]}
        assert_raises_code(self, ERROR["MAX_ELEMENTS"], serialize_safe_xml, node, {"max_elements": 2})

    def test_serialized_attribute_count_enforced(self):
        node = {"name": "r", "attributes": {"a": "1", "b": "2"}}
        assert_raises_code(self, ERROR["MAX_ATTRIBUTES"], serialize_safe_xml, node, {"max_total_attributes": 1})

    def test_deep_serialization_is_iterative(self):
        depth = 3000
        document = parse_safe_xml(nested_xml(depth), {"max_depth": depth, "max_elements": depth})
        started = time.perf_counter()
        output = serialize_safe_xml(document, {"max_depth": depth, "max_elements": depth})
        elapsed = time.perf_counter() - started
        self.assertEqual(output.count("<a>"), depth)
        self.assertLess(elapsed, 1.5)

    def test_deep_serializer_hits_depth_cap_without_recursion(self):
        depth = 50000
        root = XmlElement("a")
        current = root
        for _index in range(depth - 1):
            child = XmlElement("a")
            current.children.append(child)
            current = child
        error = None
        try:
            serialize_safe_xml(root)
        except Exception as caught:
            error = caught
        self.assertIsNotNone(error)
        self.assertEqual(error.code, ERROR["MAX_DEPTH"])
        self.assertNotIsInstance(error, RecursionError)

    def test_postvalidation_catches_unbound_prefix(self):
        assert_raises_code(self, ERROR["MALFORMED_XML"], serialize_safe_xml, {"name": "p:r"})

    def test_postvalidation_catches_xmlns_rebinding(self):
        node = {"name": "r", "attributes": {"xmlns:xmlns": "urn:x"}}
        assert_raises_code(self, ERROR["MALFORMED_XML"], serialize_safe_xml, node)

    def test_prolog_pi_document_preserved_when_allowed(self):
        original = '<?pi before?><root/><!--after-->'
        document = parse_safe_xml(original, {"allow_processing_instructions": True})
        output = serialize_safe_xml(document, {"allow_processing_instructions": True})
        self.assertEqual(output, original)

    def test_empty_comment_and_cdata_serialize(self):
        output = serialize_safe_xml({"name": "r", "children": [{"type": "comment", "value": ""}, {"type": "cdata", "value": ""}]})
        self.assertEqual(output, "<r><!----><![CDATA[]]></r>")

    def test_output_does_not_double_decode_entities(self):
        output = serialize_safe_xml({"name": "r", "children": ["&lt;"]})
        self.assertEqual(output, "<r>&amp;lt;</r>")
        self.assertEqual(parse_safe_xml(output).root.children[0].value, "&lt;")

    def test_max_output_bytes_is_enforced_incrementally(self):
        node = {"name": "root", "children": ["x" * 100]}
        error = assert_raises_code(
            self,
            ERROR["MAX_BYTES"],
            serialize_safe_xml,
            node,
            {"max_bytes": 1000, "max_output_bytes": 20},
        )
        self.assertEqual(error.details["limit"], 20)

    def test_explicit_max_output_bytes_can_exceed_input_byte_cap(self):
        node = {"name": "r", "children": ["x" * 30]}
        output = serialize_safe_xml(node, {"max_bytes": 10, "max_output_bytes": 100})
        self.assertEqual(output, "<r>" + "x" * 30 + "</r>")

    def test_invalid_max_output_bytes_rejected(self):
        for value in (0, -1, True, "20"):
            with self.subTest(value=value):
                assert_raises_code(
                    self,
                    ERROR["INVALID_OPTIONS"],
                    serialize_safe_xml,
                    {"name": "r"},
                    {"max_output_bytes": value},
                )

    def test_infinite_empty_text_iterable_is_bounded(self):
        def infinite_empty_text():
            while True:
                yield ""

        assert_raises_code(
            self,
            ERROR["INVALID_INPUT"],
            serialize_safe_xml,
            {"name": "r", "children": infinite_empty_text()},
            {"max_output_bytes": 64},
        )

    def test_infinite_attribute_iterable_is_bounded(self):
        def infinite_attributes():
            while True:
                yield {"name": "a", "value": "v"}

        assert_raises_code(
            self,
            ERROR["MAX_ATTRIBUTES"],
            serialize_safe_xml,
            {"name": "r", "attribute_list": infinite_attributes()},
            {"max_attributes_per_element": 4},
        )

    def test_nested_document_node_rejected(self):
        node = {"name": "r", "children": [{"type": "document", "root": {"name": "x"}, "children": [{"name": "x"}]}]}
        assert_raises_code(self, ERROR["INVALID_INPUT"], serialize_safe_xml, node)

    def test_processing_instruction_target_with_colon_rejected(self):
        node = {"name": "r", "children": [{"type": "processing-instruction", "target": "a:b", "data": "x"}]}
        assert_raises_code(
            self,
            ERROR["INVALID_INPUT"],
            serialize_safe_xml,
            node,
            {"allow_processing_instructions": True},
        )


if __name__ == "__main__":
    unittest.main()


class MappingDiagnosticsTests(unittest.TestCase):
    def test_missing_element_name_is_actionable(self):
        from pyxmlcage import XmlCageError
        for node in ({"type": "element"}, {"children": []},
                     {"attributes": {}}, {"text": "hello"}):
            with self.subTest(node=node), self.assertRaises(XmlCageError) as caught:
                serialize_safe_xml(node)
            self.assertEqual(caught.exception.code, ERROR["INVALID_INPUT"])
            self.assertIn("missing a name", str(caught.exception))
            self.assertIn("tagName", str(caught.exception))

    def test_attribute_error_identifies_name_and_type(self):
        from pyxmlcage import XmlCageError
        for value in (1, None, [], {}):
            with self.subTest(value=value), self.assertRaises(XmlCageError) as caught:
                serialize_safe_xml({"name": "root", "attributes": {"count": value}})
            self.assertEqual(caught.exception.code, ERROR["INVALID_INPUT"])
            self.assertIn("count", str(caught.exception))
            self.assertIn(type(value).__name__, str(caught.exception))

    def test_invalid_children_explains_ignored_fallbacks(self):
        from pyxmlcage import XmlCageError
        with self.assertRaises(XmlCageError) as caught:
            serialize_safe_xml({"name": "root", "children": "wrong", "text": "fallback"})
        self.assertEqual(caught.exception.code, ERROR["INVALID_INPUT"])
        self.assertIn("takes precedence", str(caught.exception))

    def test_children_precedence_preserves_accepted_shapes(self):
        for key in ("name", "tag", "tagName"):
            with self.subTest(key=key):
                self.assertEqual(serialize_safe_xml({key: "root", "children": ["chosen"],
                    "content": "ignored", "text": "ignored"}), "<root>chosen</root>")
                self.assertEqual(serialize_safe_xml({key: "root", "children": [],
                    "content": "ignored", "text": "ignored"}), "<root/>")

    def test_null_children_falls_back_to_content_then_text(self):
        self.assertEqual(serialize_safe_xml({"name": "root", "children": None,
            "content": "chosen", "text": "ignored"}), "<root>chosen</root>")
        self.assertEqual(serialize_safe_xml({"name": "root", "children": None,
            "text": "chosen"}), "<root>chosen</root>")

    def test_valid_namespaced_string_attributes_are_unchanged(self):
        self.assertEqual(serialize_safe_xml({"name": "p:root", "attributes": {
            "xmlns:p": "urn:example", "p:count": "1"}}),
            '<p:root xmlns:p="urn:example" p:count="1"/>')
