import unittest
import xml.etree.ElementTree as ET

from pyxmlcage import XmlCageError, parse_safe_xml, serialize_safe_xml, to_element_tree


class RoundTripTests(unittest.TestCase):
    def test_renamed_element_has_one_name_in_both_exports(self):
        document = parse_safe_xml('<a xmlns="u"><b/></a>')
        document.root.children[0].name = "z"
        self.assertEqual(serialize_safe_xml(document), '<a xmlns="u"><z/></a>')
        self.assertEqual(to_element_tree(document)[0].tag, "{u}z")
        document = parse_safe_xml('<p:a xmlns:p="u"><p:b/></p:a>')
        document.root.children[0].name = "p:z"
        self.assertEqual(to_element_tree(document)[0].tag, "{u}z")
        self.assertEqual(ET.fromstring(serialize_safe_xml(document))[0].tag, "{u}z")

    def test_rename_to_another_prefix_uses_that_namespace(self):
        for source, name in (
            ('<p:a xmlns:p="u"><p:b/></p:a>', "z"),
            ('<a xmlns="u" xmlns:q="v"><b/></a>', "q:z"),
            ('<p:a xmlns:p="u" xmlns:q="v"><p:b/></p:a>', "q:z"),
            ('<p:a xmlns:p="u" xmlns="w"><p:b/></p:a>', "z"),
        ):
            with self.subTest(source=source, name=name):
                document = parse_safe_xml(source)
                document.root.children[0].name = name
                expected = ET.fromstring(serialize_safe_xml(document))[0].tag
                self.assertEqual(to_element_tree(document)[0].tag, expected)
        document = parse_safe_xml('<a><b/></a>')
        document.root.children[0].name = "q:z"
        for export in (serialize_safe_xml, to_element_tree):
            with self.assertRaises(XmlCageError):
                export(document)


class NamespaceEditTests(unittest.TestCase):
    def test_changed_declarations_apply_to_descendants(self):
        document = parse_safe_xml('<r xmlns="old" xmlns:p="one"><p:item p:id="42" id="1"/></r>')
        document.root.attributes.update({"xmlns": "new", "xmlns:p": "two"})
        root = to_element_tree(document)
        expected = ET.fromstring(serialize_safe_xml(document))
        self.assertEqual(root.tag, expected.tag)
        self.assertEqual(root[0].tag, expected[0].tag)
        self.assertEqual(root[0].attrib, expected[0].attrib)


if __name__ == "__main__":
    unittest.main()
