"""Safe bridge from a validated pyxmlcage tree to xml.etree.ElementTree."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

from .errors import XMLCAGE_ERROR_CODES as ERROR
from .errors import XmlCageError
from .model import XmlCData, XmlComment, XmlDocument, XmlElement, XmlProcessingInstruction, XmlText
from .parser import XML_NAMESPACE, is_ncname, split_qname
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


def _validate_export_name(value: object, label: str) -> None:
    if not isinstance(value, str) or not value:
        _fail(ERROR["INVALID_INPUT"], label + " must be a non-empty string")
    parts = split_qname(value)
    if parts is None or not is_ncname(parts[1]) or (parts[0] is not None and not is_ncname(parts[0])):
        _fail(ERROR["INVALID_INPUT"], label + " is not a valid XML qualified name")


def _validate_export_namespace(value: Optional[str], label: str) -> None:
    if value is None:
        return
    _validate_export_string(value, label)
    for character in value:
        codepoint = ord(character)
        if codepoint <= 0x20 or character in ('"', "'", "<", ">"):
            _fail(ERROR["INVALID_INPUT"], label + " contains whitespace, a control character, or markup")


def _namespace_scope(source: XmlElement, scope: Dict[str, str]) -> Dict[str, str]:
    """Add the declarations written on ``source`` to the inherited prefix map."""
    declared = {
        name[6:]: value for name, value in source.attributes.items()
        if isinstance(name, str) and (name == "xmlns" or name.startswith("xmlns:"))
    }
    for prefix, uri in declared.items():
        # The same declarations are refused when a document is parsed or written.
        if prefix == "xmlns" or uri == XMLNS_NAMESPACE or (prefix == "xml") != (uri == XML_NAMESPACE):
            _fail(ERROR["MALFORMED_XML"], "a namespace declaration uses a reserved prefix or namespace")
    return dict(scope, **declared) if declared else scope


def _make_et_element(source: XmlElement, scope: Dict[str, str]) -> ET.Element:
    _validate_export_string(source.name, "element name")
    _validate_export_name(source.name, "element name")
    element_parts = split_qname(source.name)
    element_namespace = source.namespace_uri
    # Current declarations take precedence over metadata from parsing.
    if (element_parts[0] or "") in scope or element_parts[0] != source.prefix:
        element_namespace = scope.get(element_parts[0] or "") or None
    if element_parts is not None and element_parts[0] == "xml" and element_namespace is None:
        element_namespace = XML_NAMESPACE
    if element_parts is not None and element_parts[0] is not None and element_namespace is None:
        _fail(ERROR["INVALID_INPUT"], "prefixed element name has no namespace URI in the validated tree")
    _validate_export_namespace(element_namespace, "element namespace URI")
    if source.local_name is not None and not is_ncname(source.local_name):
        _fail(ERROR["INVALID_INPUT"], "element local name is not a valid XML NCName")
    # ``name`` is what the serializer writes. ``local_name`` is stale after a rename.
    tag = _clark_name(element_namespace, element_parts[1], source.name)
    target = ET.Element(tag)
    metadata = {attribute.name: attribute for attribute in source.attribute_list}
    seen_attribute_keys = set()
    for name, value in source.attributes.items():
        _validate_export_name(name, "attribute name")
        if name == "xmlns" or name.startswith("xmlns:"):
            continue
        attribute = metadata.get(name)
        if attribute is not None and attribute.namespace_uri == XMLNS_NAMESPACE:
            continue
        _validate_export_string(value, "attribute value")
        namespace_uri = attribute.namespace_uri if attribute is not None else None
        local_name = attribute.local_name if attribute is not None else split_qname(name)[1]
        if not is_ncname(local_name):
            _fail(ERROR["INVALID_INPUT"], "attribute local name is not a valid XML NCName")
        name_parts = split_qname(name)
        if name_parts[0] is not None and name_parts[0] in scope:
            namespace_uri = scope.get(name_parts[0]) or None
        if name_parts is not None and name_parts[0] == "xml" and namespace_uri is None:
            namespace_uri = XML_NAMESPACE
        if name_parts is not None and name_parts[0] is not None and namespace_uri is None:
            _fail(ERROR["INVALID_INPUT"], "prefixed attribute name has no namespace URI in the validated tree")
        _validate_export_namespace(namespace_uri, "attribute namespace URI")
        key = _clark_name(namespace_uri, local_name, name)
        if key in seen_attribute_keys:
            raise XmlCageError(ERROR["DUPLICATE_ATTRIBUTE"], "duplicate attribute after namespace resolution", {"attribute": name})
        seen_attribute_keys.add(key)
        target.set(key, value)
    return target


class _Frame:
    __slots__ = ("source", "target", "scope", "index", "last_child")

    def __init__(self, source: XmlElement, target: ET.Element, scope: Dict[str, str]) -> None:
        self.source = source
        self.target = target
        self.scope = scope
        self.index = 0
        self.last_child: Optional[ET.Element] = None


def _append_text(frame: _Frame, value: str) -> None:
    _validate_export_string(value, "text value")
    if frame.last_child is None:
        frame.target.text = (frame.target.text or "") + value
    else:
        frame.last_child.tail = (frame.last_child.tail or "") + value


def to_element_tree(document: object, *, include_comments: bool = False) -> ET.Element:
    """Build an ``xml.etree.ElementTree.Element`` from a validated tree.

    No XML bytes or text are ever passed to Expat here. The bridge constructs
    standard Element objects directly and iteratively. Namespace-qualified
    names use ElementTree's Clark notation. XML namespace declaration
    attributes are omitted because ElementTree represents namespaces on tags
    and attribute keys rather than as ordinary attributes.

    CDATA becomes ordinary character data because ElementTree does not retain
    the lexical distinction. Comments and processing instructions are left out
    and the text around them is joined, as the ElementTree parser does. A comment
    node would cut ``element.text`` short, so ``admin<!-- -->.example`` would
    read as ``admin``. Pass ``include_comments=True`` to keep both as
    ``ET.Comment`` and ``ET.ProcessingInstruction`` nodes.
    """

    if isinstance(document, XmlDocument):
        if document.root is None:
            _fail(ERROR["INVALID_INPUT"], "XmlDocument has no root element")
        source_root = document.root
    elif isinstance(document, XmlElement):
        source_root = document
    else:
        _fail(ERROR["INVALID_INPUT"], "to_element_tree expects an XmlDocument or XmlElement")

    root_scope = _namespace_scope(source_root, {})
    root_target = _make_et_element(source_root, root_scope)
    stack: List[_Frame] = [_Frame(source_root, root_target, root_scope)]
    active = {id(source_root)}
    while stack:
        frame = stack[-1]
        children = frame.source.children
        if frame.index >= len(children):
            active.discard(id(frame.source))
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
            if id(child) in active:
                _fail(ERROR["CYCLE_DETECTED"], "cyclic XML element graph detected")
            child_scope = _namespace_scope(child, frame.scope)
            child_target = _make_et_element(child, child_scope)
            frame.target.append(child_target)
            frame.last_child = child_target
            active.add(id(child))
            stack.append(_Frame(child, child_target, child_scope))
            continue
        if isinstance(child, XmlComment):
            _validate_export_string(child.value, "comment value")
            if "--" in child.value or child.value.endswith("-"):
                _fail(ERROR["INVALID_INPUT"], "comment value must not contain a double hyphen or end with a hyphen")
            if not include_comments:
                continue
            child_target = ET.Comment(child.value)
            frame.target.append(child_target)
            frame.last_child = child_target
            continue
        if isinstance(child, XmlProcessingInstruction):
            _validate_export_string(child.target, "processing instruction target")
            _validate_export_name(child.target, "processing instruction target")
            target_parts = split_qname(child.target)
            if target_parts is not None and target_parts[0] is not None:
                _fail(ERROR["INVALID_INPUT"], "processing instruction target must be an NCName without a namespace prefix")
            if child.target.lower().startswith("xml") and child.target.lower() != "xml-stylesheet":
                _fail(ERROR["INVALID_INPUT"], "processing instruction targets beginning with xml are reserved")
            _validate_export_string(child.data, "processing instruction data")
            if "?>" in child.data:
                _fail(ERROR["INVALID_INPUT"], "processing instruction data must not contain its terminator")
            if not include_comments:
                continue
            child_target = ET.ProcessingInstruction(child.target, child.data)
            frame.target.append(child_target)
            frame.last_child = child_target
            continue
        _fail(ERROR["INVALID_INPUT"], "unsupported child node in validated XML tree")
    return root_target
