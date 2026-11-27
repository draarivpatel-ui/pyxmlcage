"""Safe bridge from a validated pyxmlcage tree to xml.etree.ElementTree."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import List, Optional

from .errors import XMLCAGE_ERROR_CODES as ERROR
from .errors import XmlCageError
from .model import XmlCData, XmlComment, XmlDocument, XmlElement, XmlProcessingInstruction, XmlText
from .serializer import assert_escapable_string

XMLNS_NAMESPACE = "http://www.w3.org/2000/xmlns/"


def _fail(code: str, message: str) -> None:
    raise XmlCageError(code, message)


def _clark_name(namespace_uri: Optional[str], local_name: Optional[str], lexical_name: str) -> str:
    if namespace_uri:
        return "{" + namespace_uri + "}" + (local_name or lexical_name.split(":", 1)[-1])
    return lexical_name


def _validate_export_string(value: str, label: str) -> None:
    try:
        assert_escapable_string(value, "to_element_tree")
    except XmlCageError as error:
        raise XmlCageError(error.code, label + " " + error.reason, error.details) from None


def _make_et_element(source: XmlElement) -> ET.Element:
    _validate_export_string(source.name, "element name")
    tag = _clark_name(source.namespace_uri, source.local_name, source.name)
    target = ET.Element(tag)
    metadata = {attribute.name: attribute for attribute in source.attribute_list}
    for name, value in source.attributes.items():
        if name == "xmlns" or name.startswith("xmlns:"):
            continue
        attribute = metadata.get(name)
        if attribute is not None and attribute.namespace_uri == XMLNS_NAMESPACE:
            continue
        _validate_export_string(name, "attribute name")
        _validate_export_string(value, "attribute value")
        namespace_uri = attribute.namespace_uri if attribute is not None else None
        local_name = attribute.local_name if attribute is not None else None
        key = _clark_name(namespace_uri, local_name, name)
        target.set(key, value)
    return target


class _Frame:
    __slots__ = ("source", "target", "index", "last_child")

    def __init__(self, source: XmlElement, target: ET.Element) -> None:
        self.source = source
        self.target = target
        self.index = 0
        self.last_child: Optional[ET.Element] = None


def _append_text(frame: _Frame, value: str) -> None:
    _validate_export_string(value, "text value")
    if frame.last_child is None:
        frame.target.text = (frame.target.text or "") + value
    else:
        frame.last_child.tail = (frame.last_child.tail or "") + value


def to_element_tree(document: object) -> ET.Element:
    """Build an ``xml.etree.ElementTree.Element`` from a validated tree.

    No XML bytes or text are ever passed to Expat here. The bridge constructs
    standard Element objects directly and iteratively. Namespace-qualified
    names use ElementTree's Clark notation. XML namespace declaration
    attributes are omitted because ElementTree represents namespaces on tags
    and attribute keys rather than as ordinary attributes.

    CDATA becomes ordinary character data because ElementTree does not retain
    the lexical distinction. Comments and processing instructions are preserved
    with ``ET.Comment`` and ``ET.ProcessingInstruction`` node factories.
    """

    if isinstance(document, XmlDocument):
        if document.root is None:
            _fail(ERROR["INVALID_INPUT"], "XmlDocument has no root element")
        source_root = document.root
    elif isinstance(document, XmlElement):
        source_root = document
    else:
        _fail(ERROR["INVALID_INPUT"], "to_element_tree expects an XmlDocument or XmlElement")

    root_target = _make_et_element(source_root)
    stack: List[_Frame] = [_Frame(source_root, root_target)]
    while stack:
        frame = stack[-1]
        children = frame.source.children
        if frame.index >= len(children):
            stack.pop()
            continue
        child = children[frame.index]
        frame.index += 1
        if isinstance(child, str):
            _append_text(frame, child)
            continue
        if isinstance(child, (XmlText, XmlCData)):
            _append_text(frame, child.value)
            continue
        if isinstance(child, XmlElement):
            child_target = _make_et_element(child)
            frame.target.append(child_target)
            frame.last_child = child_target
            stack.append(_Frame(child, child_target))
            continue
        if isinstance(child, XmlComment):
            _validate_export_string(child.value, "comment value")
            child_target = ET.Comment(child.value)
            frame.target.append(child_target)
            frame.last_child = child_target
            continue
        if isinstance(child, XmlProcessingInstruction):
            _validate_export_string(child.target, "processing instruction target")
            _validate_export_string(child.data, "processing instruction data")
            child_target = ET.ProcessingInstruction(child.target, child.data)
            frame.target.append(child_target)
            frame.last_child = child_target
            continue
        _fail(ERROR["INVALID_INPUT"], "unsupported child node in validated XML tree")
    return root_target
