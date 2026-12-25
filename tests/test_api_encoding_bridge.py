from __future__ import annotations

import tracemalloc
import unittest
import xml.etree.ElementTree as ET
import xml.parsers.expat as expat_module

from pyxmlcage import XMLCAGE_ERROR_CODES as ERROR
from pyxmlcage import XmlCage, XmlCageError, XmlCageOptions, create_xml_cage
from pyxmlcage import audit_xml, assert_safe_xml, parse_safe_xml, parse_safe_xml_bytes, serialize_safe_xml, to_element_tree

from helpers import add_generated_test, assert_raises_code, assert_report_has_code, finding_codes, nested_xml


def register(cls, prefix, cases, body):
    for index, case in enumerate(cases):
        label = case[0] if isinstance(case, tuple) else str(case)
        def test(self, case=case):
            body(self, case)
        add_generated_test(cls, "%s_%03d_%s" % (prefix, index, label), test)


class ByteInputMatrixTests(unittest.TestCase):
    pass


valid_byte_cases = [
    ("bytes simple", b"<r/>"),
    ("bytes text", "<r>π 😀</r>".encode("utf-8")),
    ("bytes bom", b"\xef\xbb\xbf<r/>"),
    ("bytes declaration", b'<?xml version="1.0" encoding="UTF-8"?><r/>'),
    ("bytes crlf", b"<r>a\r\nb</r>"),
    ("bytearray", bytearray(b"<r/>")),
    ("memoryview", memoryview(b"<r/>")),
    ("memoryview slice", memoryview(b"xx<r/>yy")[2:-2]),
    ("bytes entity", b"<r>&amp;&#65;</r>"),
    ("bytes cdata", b"<r><![CDATA[x]]></r>"),
]


def valid_bytes_case(self, case):
    _name, data = case
    document = parse_safe_xml_bytes(data)
    self.assertEqual(document.root.name, "r")
    self.assertTrue(audit_xml(data).safe)


register(ByteInputMatrixTests, "valid_bytes", valid_byte_cases, valid_bytes_case)


invalid_byte_cases = [
    ("invalid continuation", b"<r>\x80</r>"),
    ("overlong slash", b"<r>\xc0\xaf</r>"),
    ("overlong nul", b"<r>\xc0\x80</r>"),
    ("truncated two byte", b"<r>\xc2</r>"),
    ("truncated three byte", b"<r>\xe2\x82</r>"),
    ("truncated four byte", b"<r>\xf0\x9f\x98</r>"),
    ("utf8 surrogate", b"<r>\xed\xa0\x80</r>"),
    ("utf16le bom", "<r/>".encode("utf-16-le")),
    ("utf16be bom", "<r/>".encode("utf-16-be")),
    ("utf16le bom marked", b"\xff\xfe" + "<r/>".encode("utf-16-le")),
    ("utf16be bom marked", b"\xfe\xff" + "<r/>".encode("utf-16-be")),
    ("utf32le bom marked", b"\xff\xfe\x00\x00" + "<r/>".encode("utf-32-le")),
    ("utf32be bom marked", b"\x00\x00\xfe\xff" + "<r/>".encode("utf-32-be")),
    ("utf32le pattern", "<r/>".encode("utf-32-le")),
    ("utf32be pattern", "<r/>".encode("utf-32-be")),
    ("utf8 noncharacter fffe", "<r>\ufffe</r>".encode("utf-8")),
    ("utf8 noncharacter ffff", "<r>\uffff</r>".encode("utf-8")),
]


def invalid_bytes_case(self, case):
    _name, data = case
    report = audit_xml(data)
    self.assertFalse(report.safe)
    self.assertTrue(
        any(f.code in (ERROR["INVALID_UTF8"], ERROR["MALFORMED_XML"]) for f in report.findings),
        ",".join(finding_codes(report)),
    )
    assert_raises_code(self, ERROR["INVALID_UTF8"] if "noncharacter" not in case[0] else ERROR["MALFORMED_XML"], parse_safe_xml_bytes, data)


register(ByteInputMatrixTests, "invalid_bytes", invalid_byte_cases, invalid_bytes_case)


encoding_declaration_cases = [
    ("utf16", "UTF-16"),
    ("utf16le", "UTF-16LE"),
    ("latin1", "ISO-8859-1"),
    ("ascii", "US-ASCII"),
    ("utf8 no hyphen", "UTF8"),
    ("shift jis", "Shift_JIS"),
]


def encoding_mismatch_case(self, case):
    _name, encoding = case
    xml = '<?xml version="1.0" encoding="%s"?><r/>' % encoding
    assert_report_has_code(self, audit_xml(xml), ERROR["ENCODING_MISMATCH"])


register(ByteInputMatrixTests, "encoding_mismatch", encoding_declaration_cases, encoding_mismatch_case)


class ApiAndCageTests(unittest.TestCase):
    def test_error_exposes_code_reason_details_and_dict(self):
        error = None
        try:
            parse_safe_xml("<r>&madeup;</r>")
        except XmlCageError as caught:
            error = caught
        self.assertIsNotNone(error)
        self.assertEqual(error.code, ERROR["UNKNOWN_ENTITY"])
        self.assertIn("unknown", error.reason)
        self.assertEqual(error.details["name"], "madeup")
        self.assertEqual(error.to_dict()["code"], ERROR["UNKNOWN_ENTITY"])

    def test_assert_safe_returns_report_when_clean(self):
        report = assert_safe_xml("<r/>")
        self.assertTrue(report.safe)
        self.assertEqual(report.stats.elements, 1)

    def test_audit_bytes_max_bytes_finding(self):
        assert_report_has_code(self, audit_xml(b"<r></r>", {"max_bytes": 3}), ERROR["MAX_BYTES"])

    def test_parse_bytes_rejects_string_input(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], parse_safe_xml_bytes, "<r/>")

    def test_parse_string_rejects_bytes_input(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], parse_safe_xml, b"<r/>")

    def test_cage_default_options_are_applied(self):
        cage = XmlCage({"max_depth": 1})
        self.assertFalse(cage.audit("<a><b/></a>").safe)

    def test_cage_method_override_beats_default(self):
        cage = XmlCage({"max_depth": 1})
        self.assertTrue(cage.audit("<a><b/></a>", {"max_depth": 2}).safe)

    def test_cage_keyword_override_beats_default(self):
        cage = XmlCage(max_depth=1)
        self.assertTrue(cage.audit("<a><b/></a>", max_depth=2).safe)

    def test_cage_parse_bytes(self):
        cage = create_xml_cage()
        self.assertEqual(cage.parse_bytes(b"<r/>").root.name, "r")

    def test_cage_escapers(self):
        cage = XmlCage()
        self.assertEqual(cage.escape_text("&"), "&amp;")
        self.assertEqual(cage.escape_attr("\t"), "&#9;")

    def test_cage_serialize_uses_default_policy(self):
        cage = XmlCage({"max_elements": 1})
        error = None
        try:
            cage.serialize({"name": "r", "children": [{"name": "c"}]})
        except Exception as caught:
            error = caught
        self.assertEqual(error.code, ERROR["MAX_ELEMENTS"])

    def test_cage_serialize_override(self):
        cage = XmlCage({"max_elements": 1})
        self.assertEqual(cage.serialize({"name": "r", "children": [{"name": "c"}]}, {"max_elements": 2}), "<r><c/></r>")

    def test_cage_assert_safe_alias_validate(self):
        cage = XmlCage()
        self.assertTrue(cage.assert_safe("<r/>").safe)
        self.assertTrue(cage.validate("<r/>").safe)

    def test_options_dataclass_accepted(self):
        options = XmlCageOptions(max_depth=1)
        self.assertTrue(audit_xml("<r/>", options).safe)
        self.assertFalse(audit_xml("<r><c/></r>", options).safe)

    def test_options_object_is_frozen(self):
        options = XmlCageOptions()
        with self.assertRaises(Exception):
            options.max_depth = 2

    def test_module_exports_version_and_error_codes(self):
        import pyxmlcage

        self.assertEqual(pyxmlcage.__version__, "1.1.2")
        self.assertGreaterEqual(len(pyxmlcage.XMLCAGE_ERROR_CODES), 30)
        for name in ("audit_xml", "assert_safe_xml", "parse_safe_xml", "parse_safe_xml_bytes", "serialize_safe_xml", "to_element_tree", "XmlCage"):
            self.assertTrue(hasattr(pyxmlcage, name), name)

    def test_utf8_bom_does_not_hide_doctype(self):
        xml = "\ufeff<!DOCTYPE r><r/>"
        assert_report_has_code(self, audit_xml(xml), ERROR["DOCTYPE_FORBIDDEN"])

    def test_audit_invalid_utf8_stats_count_bytes(self):
        report = audit_xml(b"<r>\x80</r>")
        self.assertEqual(report.stats.bytes, len(b"<r>\x80</r>"))


class ExpatDifferentialTests(unittest.TestCase):
    def test_prefix_binding_does_not_leak_to_siblings(self):
        xml = '<r><a xmlns:p="urn:local"><p:item/></a><p:item/></r>'
        with self.assertRaises(expat_module.ExpatError):
            expat_shape(xml)
        assert_report_has_code(self, audit_xml(xml), ERROR["MALFORMED_XML"])


def expat_shape(xml):
    parser = expat_module.ParserCreate(namespace_separator=" ")
    events = []
    parser.StartElementHandler = lambda name, attrs: events.append(("start", name, dict(sorted(attrs.items()))))
    parser.EndElementHandler = lambda name: events.append(("end", name))
    parser.CharacterDataHandler = lambda data: events.append(("text", data))
    parser.Parse(xml, True)
    return events


def coalesce_text_events(events):
    output = []
    for event in events:
        if event[0] == "text" and output and output[-1][0] == "text":
            output[-1] = ("text", output[-1][1] + event[1])
        elif event[0] != "text" or event[1]:
            output.append(event)
    return output


def cage_shape(xml):
    document = parse_safe_xml(xml)

    def element_key(element):
        if element.namespace_uri:
            return element.namespace_uri + " " + element.local_name
        return element.name

    def attrs_key(element):
        attrs = {}
        for attribute in element.attribute_list:
            if attribute.name == "xmlns" or attribute.name.startswith("xmlns:"):
                continue
            key = attribute.namespace_uri + " " + attribute.local_name if attribute.namespace_uri else attribute.name
            attrs[key] = attribute.value
        return dict(sorted(attrs.items()))

    events = [("start", element_key(document.root), attrs_key(document.root))]
    stack = [(document.root, 0)]
    while stack:
        element, index = stack[-1]
        if index >= len(element.children):
            events.append(("end", element_key(element)))
            stack.pop()
            continue
        child = element.children[index]
        stack[-1] = (element, index + 1)
        if child.type == "element":
            events.append(("start", element_key(child), attrs_key(child)))
            stack.append((child, 0))
        elif child.type in ("text", "cdata"):
            events.append(("text", child.value))
    return coalesce_text_events(events)

safe_fixture_xmls = [
    '<r xmlns="urn:outer"><a xmlns=""><b xmlns="urn:inner"/><c/></a><d/></r>',
    '<p:r xmlns:p="urn:a"><p:x xmlns:p="urn:b" p:id="1"><p:y/></p:x><p:z p:id="2"/></p:r>',
    '<r xmlns="urn:default" xml:lang="en" lang="local"><a xml:lang="fr"/><b xml:lang=""/></r>',
    "<r/>",
    "<r>text</r>",
    "<r a=\"1\"/>",
    "<r a=\"1\" b=\"2\"/>",
    "<r><a/><b/></r>",
    "<r>pre<a/>post</r>",
    "<r>&amp;&lt;&gt;</r>",
    "<r>&#65;&#x42;</r>",
    "<x:r xmlns:x=\"urn:x\"><x:a/></x:r>",
    "<r xmlns=\"urn:d\"><a/></r>",
    "<r xmlns:x=\"urn:x\" x:a=\"v\"/>",
    "<r xml:lang=\"en\"/>",
    "<résumé café=\"π\">😀</résumé>",
    "<r><a><b><c>deep</c></b></a></r>",
    "<r a=\"&amp;&#65;\"/>",
]


def differential_fixture_case(self, xml):
    self.assertEqual(coalesce_text_events(expat_shape(xml)), cage_shape(xml))


register(ExpatDifferentialTests, "expat_differential", safe_fixture_xmls, differential_fixture_case)


class ElementTreeBridgeTests(unittest.TestCase):
    def test_added_attribute_uses_inherited_namespace(self):
        document = parse_safe_xml('<r xmlns:p="urn:items"><item/></r>')
        document.root.children[0].attributes["p:id"] = "42"
        self.assertEqual(to_element_tree(document)[0].attrib, {"{urn:items}id": "42"})

    def test_simple_element_and_attributes(self):
        root = to_element_tree(parse_safe_xml('<r a="1" b="2">text</r>'))
        self.assertIsInstance(root, ET.Element)
        self.assertEqual(root.tag, "r")
        self.assertEqual(root.attrib, {"a": "1", "b": "2"})
        self.assertEqual(root.text, "text")

    def test_namespace_clark_names(self):
        root = to_element_tree(parse_safe_xml('<x:r xmlns:x="urn:x" x:a="v" xml:lang="en"><x:c/></x:r>'))
        self.assertEqual(root.tag, "{urn:x}r")
        self.assertEqual(root.attrib["{urn:x}a"], "v")
        self.assertEqual(root.attrib["{http://www.w3.org/XML/1998/namespace}lang"], "en")
        self.assertEqual(root[0].tag, "{urn:x}c")
        self.assertNotIn("xmlns:x", root.attrib)

    def test_default_namespace_applies_to_elements_not_attributes(self):
        root = to_element_tree(parse_safe_xml('<r xmlns="urn:d" a="v"><c/></r>'))
        self.assertEqual(root.tag, "{urn:d}r")
        self.assertEqual(root[0].tag, "{urn:d}c")
        self.assertEqual(root.attrib["a"], "v")

    def test_mixed_content_text_and_tail(self):
        root = to_element_tree(parse_safe_xml("<r>pre<a/>mid<b/>post</r>"))
        self.assertEqual(root.text, "pre")
        self.assertEqual(root[0].tail, "mid")
        self.assertEqual(root[1].tail, "post")

    def test_cdata_becomes_character_data(self):
        root = to_element_tree(parse_safe_xml("<r>a<![CDATA[b]]>c</r>"))
        self.assertEqual(root.text, "abc")

    def test_comments_and_processing_instructions_preserved(self):
        document = parse_safe_xml("<r>a<!--c--><?pi d?>z</r>", {"allow_processing_instructions": True})
        root = to_element_tree(document, include_comments=True)
        self.assertEqual(len(root), 2)
        self.assertEqual(root[0].tag, ET.Comment)
        self.assertEqual(root[1].tag, ET.ProcessingInstruction)
        self.assertEqual(root[1].tail, "z")

    def test_deep_conversion_is_iterative(self):
        depth = 1000
        document = parse_safe_xml(nested_xml(depth), {"max_depth": depth, "max_elements": depth})
        root = to_element_tree(document)
        self.assertEqual(root.tag, "a")
        count = 0
        node = root
        while len(node):
            count += 1
            node = node[0]
        self.assertEqual(count, depth - 1)

    def test_element_input_accepted(self):
        document = parse_safe_xml("<r><c/></r>")
        root = to_element_tree(document.root)
        self.assertEqual(root.tag, "r")

    def test_invalid_input_type_rejected(self):
        assert_raises_code(self, ERROR["INVALID_INPUT"], to_element_tree, {"name": "r"})

    def test_illegal_manual_text_rejected(self):
        from pyxmlcage import XmlElement

        assert_raises_code(self, ERROR["INVALID_INPUT"], to_element_tree, XmlElement("r", {}, ["\x01"]))

    def test_cyclic_manual_tree_rejected(self):
        from pyxmlcage import XmlElement

        root = XmlElement("a")
        child = XmlElement("b")
        root.children.append(child)
        child.children.append(root)
        assert_raises_code(self, ERROR["CYCLE_DETECTED"], to_element_tree, root)

    def test_invalid_manual_element_and_attribute_names_rejected(self):
        from pyxmlcage import XmlElement

        assert_raises_code(self, ERROR["INVALID_INPUT"], to_element_tree, XmlElement("1a"))
        assert_raises_code(self, ERROR["INVALID_INPUT"], to_element_tree, XmlElement("r", {"1a": "v"}))
        assert_raises_code(self, ERROR["INVALID_INPUT"], to_element_tree, XmlElement("p:r"))

    def test_oversized_bytearray_and_memoryview_rejected_before_copying(self):
        from pyxmlcage import parse_safe_xml_bytes as parse_bytes

        for make_input in (lambda data: data, lambda data: memoryview(data)):
            with self.subTest(make_input=make_input):
                data = bytearray(b"x" * (1024 * 1024))
                tracemalloc.start()
                try:
                    assert_raises_code(self, ERROR["MAX_BYTES"], parse_bytes, make_input(data), {"max_bytes": 1})
                    _current, peak = tracemalloc.get_traced_memory()
                finally:
                    tracemalloc.stop()
                self.assertLess(peak, 256 * 1024)


if __name__ == "__main__":
    unittest.main()
