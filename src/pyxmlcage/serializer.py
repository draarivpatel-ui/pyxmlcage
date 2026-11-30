"""Safe XML escaping and iterative serialization."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .config import XmlCageSerializeOptions, merge_options, merge_serialize_options, normalize_serialize_options
from .errors import XMLCAGE_ERROR_CODES as ERROR
from .errors import XmlCageError
from .model import (
    XmlCData,
    XmlComment,
    XmlDocument,
    XmlElement,
    XmlProcessingInstruction,
    XmlText,
)
from .parser import (
    _is_legal_xml_codepoint,
    _is_xml_name_codepoint,
    _is_xml_name_start_codepoint,
    parse_string_with_options,
    split_qname,
    utf8_byte_length,
    validate_qname_or_fail,
)


def _fail(code: str, message: str, details: Optional[Mapping[str, Any]] = None) -> None:
    raise XmlCageError(code, message, details)


def assert_escapable_string(value: Any, function_name: str) -> None:
    if not isinstance(value, str):
        _fail(ERROR["INVALID_INPUT"], function_name + " expects a string value")
    for index, character in enumerate(value):
        codepoint = ord(character)
        if 0xD800 <= codepoint <= 0xDFFF:
            _fail(ERROR["INVALID_INPUT"], "lone Unicode surrogate cannot be represented in XML", {"position": index})
        if not _is_legal_xml_codepoint(codepoint):
            _fail(
                ERROR["INVALID_INPUT"],
                "character cannot be represented in XML 1.0",
                {"position": index, "actual": codepoint},
            )


def _escape_common(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def escape_xml_text(value: str) -> str:
    """Escape a Unicode string for XML character data without double-decoding."""

    assert_escapable_string(value, "escape_xml_text")
    return _escape_common(value).replace("\r", "&#13;")


def escape_xml_attr(value: str) -> str:
    """Escape a Unicode string for a double-quoted XML attribute value."""

    assert_escapable_string(value, "escape_xml_attr")
    return (
        _escape_common(value)
        .replace("\t", "&#9;")
        .replace("\n", "&#10;")
        .replace("\r", "&#13;")
    )


def validate_serialized_name(name: Any, options: XmlCageSerializeOptions, kind: str) -> Tuple[Optional[str], str]:
    if not isinstance(name, str) or not name:
        _fail(ERROR["INVALID_INPUT"], "XML " + kind + " name must be a non-empty string")
    if len(name) > options.max_name_length:
        _fail(
            ERROR["MAX_NAME_LENGTH"],
            "maximum XML name length exceeded",
            {"limit": options.max_name_length, "actual": len(name), "name": name[:80]},
        )
    if not _is_xml_name_start_codepoint(ord(name[0])):
        _fail(ERROR["INVALID_INPUT"], "XML " + kind + " name has an invalid first character", {"name": name})
    for character in name[1:]:
        if not _is_xml_name_codepoint(ord(character)):
            _fail(ERROR["INVALID_INPUT"], "XML " + kind + " name has an invalid character", {"name": name})
    try:
        return validate_qname_or_fail(name, None, options, kind)
    except XmlCageError as error:
        if error.code == ERROR["MALFORMED_XML"]:
            raise XmlCageError(ERROR["INVALID_INPUT"], "XML " + kind + " qualified name is malformed", {"name": name}) from None
        raise


def _is_xml_node_instance(node: Any) -> Optional[str]:
    if isinstance(node, str):
        return "text"
    if isinstance(node, XmlElement):
        return "element"
    if isinstance(node, XmlDocument):
        return "document"
    if isinstance(node, XmlText):
        return "text"
    if isinstance(node, XmlCData):
        return "cdata"
    if isinstance(node, XmlComment):
        return "comment"
    if isinstance(node, XmlProcessingInstruction):
        return "processing-instruction"
    return None


def _mapping_value(node: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in node:
            return node[key]
    return None


def serialized_type_of(node: Any) -> Optional[str]:
    instance_type = _is_xml_node_instance(node)
    if instance_type is not None:
        return instance_type
    if not isinstance(node, Mapping):
        return None
    explicit = node.get("type")
    if explicit in ("element", "document", "text", "cdata", "comment", "processing-instruction"):
        return explicit
    if any(key in node for key in ("name", "tag", "tagName")):
        return "element"
    if "root" in node:
        return "document"
    if "value" in node:
        return "text"
    if explicit is None and any(key in node for key in
                                ("children", "attributes", "attribute_list", "attributeList", "text", "content")):
        _fail(ERROR["INVALID_INPUT"],
              "element mapping is missing a name; provide 'name', 'tag', or 'tagName'")
    return None


def serialized_element_name(node: Any) -> Any:
    if isinstance(node, XmlElement):
        return node.name
    assert isinstance(node, Mapping)
    if not any(key in node for key in ("name", "tag", "tagName")):
        _fail(ERROR["INVALID_INPUT"],
              "element mapping is missing a name; provide 'name', 'tag', or 'tagName'")
    return _mapping_value(node, "name", "tag", "tagName")


def _bounded_iterable_list(iterable: Iterable[Any], limit: int, code: str, message: str) -> List[Any]:
    output: List[Any] = []
    for item in iterable:
        if len(output) >= limit:
            _fail(code, message, {"limit": limit, "actual": len(output) + 1})
        output.append(item)
    return output


def serialized_element_children(node: Any, node_limit: int) -> List[Any]:
    if isinstance(node, (XmlElement, XmlDocument)):
        return _bounded_iterable_list(
            node.children,
            node_limit,
            ERROR["INVALID_INPUT"],
            "element children exceed the canonical serialized node bound",
        )
    assert isinstance(node, Mapping)
    children = node.get("children")
    if children is not None:
        if isinstance(children, (str, bytes)) or not isinstance(children, Iterable):
            _fail(ERROR["INVALID_INPUT"], "element children must be an iterable of XML nodes; non-null 'children' takes precedence over 'content' and 'text'")
        return _bounded_iterable_list(
            children,
            node_limit,
            ERROR["INVALID_INPUT"],
            "element children exceed the canonical serialized node bound",
        )
    content = node.get("content")
    if isinstance(content, str):
        return [content]
    text = node.get("text")
    if isinstance(text, str):
        return [text]
    return []


def serialized_attributes(node: Any, attribute_limit: int) -> List[Tuple[Any, Any]]:
    if isinstance(node, XmlElement):
        return _bounded_iterable_list(
            node.attributes.items(),
            attribute_limit,
            ERROR["MAX_ATTRIBUTES"],
            "maximum attributes per element exceeded",
        )
    assert isinstance(node, Mapping)
    attributes = node.get("attributes")
    if attributes is not None:
        if not isinstance(attributes, Mapping):
            _fail(ERROR["INVALID_INPUT"], "element attributes must be a mapping")
        return _bounded_iterable_list(
            attributes.items(),
            attribute_limit,
            ERROR["MAX_ATTRIBUTES"],
            "maximum attributes per element exceeded",
        )
    attribute_list = node.get("attribute_list", node.get("attributeList"))
    if attribute_list is not None:
        if isinstance(attribute_list, (str, bytes)) or not isinstance(attribute_list, Iterable):
            _fail(ERROR["INVALID_INPUT"], "attribute_list must be an iterable")
        entries = _bounded_iterable_list(
            attribute_list,
            attribute_limit,
            ERROR["MAX_ATTRIBUTES"],
            "maximum attributes per element exceeded",
        )
        output = []
        for entry in entries:
            if isinstance(entry, Mapping):
                output.append((entry.get("name"), entry.get("value")))
            elif hasattr(entry, "name") and hasattr(entry, "value"):
                output.append((getattr(entry, "name"), getattr(entry, "value")))
            else:
                _fail(ERROR["INVALID_INPUT"], "attribute entries must be mappings or attribute objects")
        return output
    return []


class _SerializeState:
    __slots__ = ("options", "parts", "output_length", "elements", "attributes", "active")

    def __init__(self, options: XmlCageSerializeOptions) -> None:
        self.options = options
        self.parts: List[str] = []
        self.output_length = 0
        self.elements = 0
        self.attributes = 0
        self.active = set()


def _reserve_serialized(state: _SerializeState, byte_length: int) -> None:
    if state.output_length + byte_length > state.options.max_output_bytes:
        _fail(
            ERROR["MAX_BYTES"],
            "maximum serialized XML byte length exceeded",
            {"limit": state.options.max_output_bytes, "actual": state.output_length + byte_length},
        )
    state.output_length += byte_length


def _append_serialized(state: _SerializeState, part: str) -> None:
    _reserve_serialized(state, utf8_byte_length(part))
    state.parts.append(part)


def _append_escaped_serialized(state: _SerializeState, value: Any, attribute_mode: bool) -> None:
    assert_escapable_string(value, "serialize_safe_xml")
    assert isinstance(value, str)
    limit = state.options.max_attribute_value_length if attribute_mode else state.options.max_text_length
    if len(value) > limit:
        _fail(
            ERROR["MAX_ATTRIBUTE_VALUE_LENGTH" if attribute_mode else "MAX_TEXT_LENGTH"],
            "maximum attribute value length exceeded" if attribute_mode else "maximum text node length exceeded",
            {"limit": limit, "actual": len(value)},
        )
    escaped = escape_xml_attr(value) if attribute_mode else escape_xml_text(value)
    _reserve_serialized(state, utf8_byte_length(escaped))
    state.parts.append(escaped)


def _append_wrapped_serialized(state: _SerializeState, prefix: str, value: str, suffix: str) -> None:
    _reserve_serialized(state, utf8_byte_length(prefix) + utf8_byte_length(value) + utf8_byte_length(suffix))
    state.parts.append(prefix + value + suffix)


def _serialize_declaration(state: _SerializeState, declaration: Any, emit: bool, force_encoding: bool = False) -> None:
    if not emit and declaration is None:
        return
    encoding = None
    standalone = None
    if declaration is not None:
        if isinstance(declaration, Mapping):
            encoding = declaration.get("encoding")
            standalone = declaration.get("standalone")
        else:
            encoding = getattr(declaration, "encoding", None)
            standalone = getattr(declaration, "standalone", None)
    text = '<?xml version="1.0"'
    if encoding is not None or force_encoding:
        text += ' encoding="UTF-8"'
    if standalone is True:
        text += ' standalone="yes"'
    elif standalone is False:
        text += ' standalone="no"'
    text += "?>"
    _append_serialized(state, text)


def _simple_value(node: Any) -> Any:
    if isinstance(node, (XmlText, XmlCData, XmlComment)):
        return node.value
    if isinstance(node, XmlProcessingInstruction):
        return node.data
    if isinstance(node, str):
        return node
    assert isinstance(node, Mapping)
    return node.get("value")


def _serialize_simple_node(state: _SerializeState, node: Any, node_type: str) -> None:
    if node_type == "text":
        value = node if isinstance(node, str) else _simple_value(node)
        if not isinstance(value, str):
            _fail(ERROR["INVALID_INPUT"], "text node value must be a string")
        _append_escaped_serialized(state, value, False)
        return
    if node_type == "cdata":
        value = _simple_value(node)
        if not isinstance(value, str):
            _fail(ERROR["INVALID_INPUT"], "CDATA value must be a string")
        assert_escapable_string(value, "serialize_safe_xml")
        if "]]>" in value:
            _fail(ERROR["INVALID_INPUT"], "CDATA value must not contain its terminator")
        _append_wrapped_serialized(state, "<![CDATA[", value, "]]>")
        return
    if node_type == "comment":
        value = _simple_value(node)
        if not isinstance(value, str):
            _fail(ERROR["INVALID_INPUT"], "comment value must be a string")
        assert_escapable_string(value, "serialize_safe_xml")
        if "--" in value or value.endswith("-"):
            _fail(ERROR["INVALID_INPUT"], "comment value must not contain a double hyphen or end with a hyphen")
        _append_wrapped_serialized(state, "<!--", value, "-->")
        return
    if node_type == "processing-instruction":
        if isinstance(node, XmlProcessingInstruction):
            target = node.target
            data = node.data
        else:
            assert isinstance(node, Mapping)
            target = node.get("target")
            data = node.get("data", "")
        target_parts = validate_serialized_name(target, state.options, "processing instruction target")
        assert isinstance(target, str)
        if target_parts[0] is not None:
            _fail(ERROR["INVALID_INPUT"], "processing instruction target must be an NCName without a namespace prefix")
        if target.lower().startswith("xml") and target.lower() != "xml-stylesheet":
            _fail(ERROR["INVALID_INPUT"], "processing instruction targets beginning with xml are reserved")
        if not isinstance(data, str):
            _fail(ERROR["INVALID_INPUT"], "processing instruction data must be a string")
        assert_escapable_string(data, "serialize_safe_xml")
        if "?>" in data:
            _fail(ERROR["INVALID_INPUT"], "processing instruction data must not contain its terminator")
        stylesheet = target.lower() == "xml-stylesheet"
        if not state.options.allow_xml_stylesheet if stylesheet else not state.options.allow_processing_instructions:
            _fail(
                ERROR["PROCESSING_INSTRUCTION_FORBIDDEN"],
                "processing instruction is forbidden by the XML security policy",
                {"name": target},
            )
        _append_wrapped_serialized(state, "<?" + target + (" " if data else ""), data, "?>")
        return
    _fail(ERROR["INVALID_INPUT"], "unsupported XML node type")


def _document_declaration(node: Any) -> Any:
    if isinstance(node, XmlDocument):
        return node.xml_declaration
    assert isinstance(node, Mapping)
    return node.get("xml_declaration", node.get("xmlDeclaration"))


def _document_root(node: Any) -> Any:
    if isinstance(node, XmlDocument):
        return node.root
    assert isinstance(node, Mapping)
    return node.get("root")


def serialize_safe_xml(input_node: Any, options: Any = None, **overrides: Any) -> str:
    """Serialize a validated node tree with an explicit iterative work stack.

    Generated output is parsed again under the same security policy before it
    is returned. Post-validation is a defense-in-depth boundary, while all
    size limits are also enforced incrementally as output fragments are made.
    """

    normalized = normalize_serialize_options(options, **overrides)
    initial_type = serialized_type_of(input_node)
    if initial_type not in ("element", "document"):
        _fail(ERROR["INVALID_INPUT"], "serialize_safe_xml expects an element or document as its top-level input")
    state = _SerializeState(normalized)
    if initial_type == "element" and normalized.xml_declaration:
        _serialize_declaration(state, None, True, True)
    work: List[Dict[str, Any]] = [{"node": input_node, "depth": 0, "top_level": True}]
    document_declaration_written = initial_type == "element"

    while work:
        item = work.pop()
        close = item.get("close")
        if close == "document":
            state.active.discard(id(item["source"]))
            continue
        if close is True:
            state.active.discard(id(item["source"]))
            _append_serialized(state, "</" + item["name"] + ">")
            continue

        node = item["node"]
        node_type = serialized_type_of(node)
        if node_type is None:
            _fail(ERROR["INVALID_INPUT"], "serialize_safe_xml expects an element, document, or XML node object")

        if node_type == "document":
            if id(node) in state.active:
                _fail(ERROR["CYCLE_DETECTED"], "cyclic XML document graph detected")
            if not item.get("top_level"):
                _fail(ERROR["INVALID_INPUT"], "document nodes are only valid as the top-level serializer input")
            state.active.add(id(node))
            if not document_declaration_written:
                declaration = _document_declaration(node)
                _serialize_declaration(state, declaration, normalized.xml_declaration or declaration is not None, normalized.xml_declaration)
                document_declaration_written = True
            children = serialized_element_children(node, normalized.max_output_bytes)
            root = _document_root(node)
            output_children = list(children)
            if root is not None and not any(child is root for child in output_children):
                epilog = getattr(node, "epilog", []) if not isinstance(node, Mapping) else node.get("epilog", [])
                try:
                    epilog_count = len(epilog)
                except TypeError:
                    epilog_count = 0
                insert_at = len(output_children) - epilog_count if epilog_count <= len(output_children) else len(output_children)
                output_children.insert(insert_at, root)
            work.append({"close": "document", "source": node})
            for child in reversed(output_children):
                work.append({"node": child, "depth": item["depth"]})
            continue

        if node_type != "element":
            _serialize_simple_node(state, node, node_type)
            continue

        if id(node) in state.active:
            _fail(ERROR["CYCLE_DETECTED"], "cyclic XML element graph detected")
        depth = item["depth"] + 1
        if depth > normalized.max_depth:
            _fail(
                ERROR["MAX_DEPTH"],
                "maximum XML nesting depth exceeded",
                {"limit": normalized.max_depth, "actual": depth, "depth": depth},
            )
        state.elements += 1
        if state.elements > normalized.max_elements:
            _fail(
                ERROR["MAX_ELEMENTS"],
                "maximum XML element count exceeded",
                {"limit": normalized.max_elements, "actual": state.elements},
            )
        name = serialized_element_name(node)
        validate_serialized_name(name, normalized, "element")
        assert isinstance(name, str)
        attributes = serialized_attributes(node, normalized.max_attributes_per_element)
        if len(attributes) > normalized.max_attributes_per_element:
            _fail(
                ERROR["MAX_ATTRIBUTES"],
                "maximum attributes per element exceeded",
                {"limit": normalized.max_attributes_per_element, "actual": len(attributes)},
            )
        state.attributes += len(attributes)
        if state.attributes > normalized.max_total_attributes:
            _fail(
                ERROR["MAX_ATTRIBUTES"],
                "maximum total XML attribute count exceeded",
                {"limit": normalized.max_total_attributes, "actual": state.attributes},
            )
        seen = set()
        _append_serialized(state, "<" + name)
        for attribute_name, attribute_value in attributes:
            validate_serialized_name(attribute_name, normalized, "attribute")
            if attribute_name in seen:
                _fail(ERROR["DUPLICATE_ATTRIBUTE"], "duplicate attribute on serialized element", {"attribute": attribute_name})
            seen.add(attribute_name)
            if not isinstance(attribute_value, str):
                _fail(ERROR["INVALID_INPUT"],
                      "attribute %r value must be a string (got %s)" % (attribute_name, type(attribute_value).__name__),
                      {"attribute": attribute_name})
            _append_serialized(state, " " + attribute_name + '="')
            _append_escaped_serialized(state, attribute_value, True)
            _append_serialized(state, '"')
        children = serialized_element_children(node, normalized.max_output_bytes)
        state.active.add(id(node))
        if not children:
            state.active.discard(id(node))
            _append_serialized(state, "/>")
            continue
        _append_serialized(state, ">")
        work.append({"close": True, "name": name, "source": node})
        for child in reversed(children):
            work.append({"node": child, "depth": depth})

    output = "".join(state.parts)
    postvalidation_options = merge_options(normalized, {"max_bytes": normalized.max_output_bytes})
    parse_string_with_options(output, postvalidation_options)
    return output


class _XmlCageSerializerApi:
    """Small namespace used by XmlCage without exposing module internals."""


def serialize_with_base(base_options: Any, value: Any, overrides: Any = None, **keyword_overrides: Any) -> str:
    return serialize_safe_xml(value, merge_serialize_options(base_options, overrides, **keyword_overrides))
