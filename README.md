# pyxmlcage

[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/draarivpatel-ui/pyxmlcage/badge)](https://scorecard.dev/viewer/?uri=github.com/draarivpatel-ui/pyxmlcage)

`pyxmlcage` is a production-grade, zero-runtime-dependency Python 3.9+ XML 1.0
security parser, pre-parse threat auditor, safe serializer, and safe
`xml.etree.ElementTree` bridge. It is built for services that accept SAML,
SOAP, RSS, Atom, SVG, configuration XML, or workflow payloads and must not
inherit the dangerous behavior of a general XML parser.

The package never feeds unvetted input bytes to Expat. Its parser is an
iterative strict XML 1.0 implementation with an explicit heap stack, so deep
nesting reaches the configured depth cap instead of Python recursion. Only the
five predefined XML entities and validated numeric character references are
decoded. DTDs, custom entities, XInclude fetching, stylesheet execution, and
external schema resolution are outside the trust boundary and are blocked as
data or markup according to policy. The standard-library test suite contains
exactly 804 tests.

## Publication status

`pyxmlcage` is prepared for PyPI but is not installable from PyPI until the
first trusted-release workflow is run. The exact package name was checked as
unclaimed before release preparation. Until then, install from a source
checkout:

```bash
python3 -m pip install .
```

After publication:

```bash
python3 -m pip install pyxmlcage
```

## Threat model

| Threat | Primary CWE | Defense |
| --- | --- | --- |
| XML external entity file disclosure or SSRF | CWE-611 | `<!DOCTYPE>`, `<!ENTITY>`, `SYSTEM`, and `PUBLIC` identifiers are rejected by policy before parsing. Custom entities are never expanded. |
| Billion Laughs and parameter entity expansion | CWE-776 | General and parameter entity declarations, internal subsets, `ATTLIST` defaults, and unknown entity references are rejected. Numeric and predefined entity counts and replacement bytes are capped. |
| DTD smuggling through mixed case, comments, or a UTF BOM | CWE-611 | A pre-parse lexical scanner recognizes declaration keywords case-insensitively and after comment distortion. CDATA, comments, and processing-instruction data remain inert and do not false-positive. |
| XInclude SSRF or local file inclusion | CWE-918 | Elements in the XInclude namespace are rejected regardless of prefix or default namespace. Lexical `xi:` names are also rejected as cross-parser differentials. |
| XSLT and stylesheet injection | CWE-611 | `xml-stylesheet` and other processing instructions are rejected by default. They can be allowed only as inert data. |
| External schema fetching through `xsi:schemaLocation` or `xsi:noNamespaceSchemaLocation` | CWE-918 | Absolute URLs, scheme-relative URLs, absolute paths, parent traversal, and percent-encoded unreserved or delimiter smuggling forms are rejected by namespace URI regardless of prefix. |
| Depth, element, attribute, text, comment, and processing-instruction bombs | CWE-400 | Every resource is capped before output allocation where output is produced. Parsing and serialization use explicit work stacks. |
| XML Signature Wrapping and parser differentials | CWE-347 | Strict well-formedness, exact tag matching, one root, duplicate-attribute detection, namespace-resolved duplicate detection, and strict NCName validation. |
| Prototype-pollution names in cross-stack object representations | CWE-1321 | Exact and local `__proto__`, `constructor`, and `prototype` names are rejected by default through `proto_policy="reject"`. |
| Encoding confusion | CWE-436 | Byte input must be strict UTF-8. UTF-16 and UTF-32 BOMs and NUL byte patterns are rejected. A non-UTF-8 XML declaration is an encoding mismatch. |

`pyxmlcage` does not fetch external resources. The external-reference checks
exist because downstream consumers often resolve these hints even when the
first parser treats them as strings.

## Quick start

```python
from pyxmlcage import audit_xml, parse_safe_xml, serialize_safe_xml

report = audit_xml(b'<root answer="42">safe</root>')
assert report.safe

document = parse_safe_xml('<root answer="42">safe</root>')
assert document.root.attributes["answer"] == "42"

xml = serialize_safe_xml(document)
assert xml == '<root answer="42">safe</root>'
```

Audit hostile input without raising:

```python
from pyxmlcage import audit_xml

payload = '''<!DOCTYPE r [
<!ENTITY xxe SYSTEM "file:///etc/passwd">
]><r>&xxe;</r>'''
report = audit_xml(payload)
assert not report.safe
for finding in report.findings:
    print(finding.code, finding.line, finding.column, finding.message)
```

Raise on the first finding:

```python
from pyxmlcage import assert_safe_xml, XmlCageError

try:
    assert_safe_xml(payload)
except XmlCageError as error:
    print(error.code, error.findings, error.stats)
```

## API

### Parsing and auditing

- `audit_xml(input_data, options=None, **overrides)`: scan a string, bytes,
  bytearray, or memoryview and return `XmlCageAuditReport` without raising for
  XML findings.
- `assert_safe_xml(input_data, options=None, **overrides)`: return the same
  report when safe, otherwise raise `XmlCageError` with `findings` and `stats`.
- `parse_safe_xml(input_text, options=None, **overrides)`: parse a Unicode XML
  string and return `XmlDocument`.
- `parse_safe_xml_bytes(input_bytes, options=None, **overrides)`: strict UTF-8
  byte-input parser.

### Escaping, serialization, and ElementTree

- `escape_xml_text(value)`: escape text and preserve carriage returns as
  numeric references.
- `escape_xml_attr(value)`: escape attributes and preserve tab, newline, and
  carriage return as numeric references.
- `serialize_safe_xml(node, options=None, **overrides)`: iteratively serialize
  an `XmlDocument`, `XmlElement`, or plain mapping-shaped node tree, then
  post-validate the generated XML with the same security policy.
- `to_element_tree(document)`: construct a standard `xml.etree.ElementTree.Element`
  directly from a validated `XmlDocument` or `XmlElement`. No unvetted bytes
  are passed to Expat. Namespaces use ElementTree Clark notation.

### Reusable policy facade

```python
from pyxmlcage import XmlCage

cage = XmlCage({"max_depth": 8, "max_bytes": 65536})
report = cage.audit(b'<root/>')
document = cage.parse('<root/>')
xml = cage.serialize(document)
```

`create_xml_cage(...)` is an equivalent factory.

## Document model

`parse_safe_xml` returns an `XmlDocument` with:

- `root`: the single `XmlElement` root.
- `xml_declaration`: `XmlDeclaration` or `None`.
- `children`: prolog nodes, root, and epilog nodes in document order.
- `prolog` and `epilog`: comments and processing instructions outside the root.

An `XmlElement` has `name`, `prefix`, `local_name`, `namespace_uri`,
`attributes`, `attribute_list`, `children`, and `depth`. Text, CDATA,
comments, and processing instructions are represented by `XmlText`,
`XmlCData`, `XmlComment`, and `XmlProcessingInstruction`. Namespaces are
resolved during parsing. Unprefixed attributes correctly remain outside the
default element namespace.

The Python model is intentionally mutable and Pythonic, like ElementTree.
Security decisions are made during parsing and again during serialization, so
editing a tree cannot bypass output validation.

## Options

All options are snake_case in Python and can be supplied as a mapping or as
keyword overrides.

| Option | Default | Meaning |
| --- | --- | --- |
| `allow_doctype` | `False` | Permit only a simple canonical `<!DOCTYPE root>` with no subset or external identifier. Custom entities remain impossible. |
| `allow_xinclude` | `False` | Permit XInclude syntax as inert data. pyxmlcage never fetches includes. |
| `allow_processing_instructions` | `False` | Permit ordinary processing instructions. |
| `allow_xml_stylesheet` | `False` | Permit `xml-stylesheet` as inert data. pyxmlcage never fetches or executes it. |
| `allow_external_schema_locations` | `False` | Permit external schema locations as inert data. |
| `proto_policy` | `"reject"` | Reject exact or local `__proto__`, `constructor`, and `prototype` names. Use `"allow"` only for a trusted boundary that needs those literal names. |
| `max_bytes` | `1048576` | Maximum XML input byte length in UTF-8 bytes. During serialization it is also the default output cap when `max_output_bytes` is not supplied. |
| `max_depth` | `32` | Maximum element nesting depth, with the root at depth 1. |
| `max_elements` | `10000` | Maximum element count. |
| `max_attributes_per_element` | `64` | Maximum attributes on one element. |
| `max_total_attributes` | `25000` | Maximum attributes across a document or serialized tree. |
| `max_text_length` | `65536` | Maximum characters in one text node or CDATA section. |
| `max_attribute_value_length` | `8192` | Maximum characters in one decoded attribute value. |
| `max_name_length` | `256` | Maximum XML name or entity-reference name length. |
| `max_comments` | `1000` | Maximum comment count. |
| `max_entity_references` | `10000` | Maximum predefined entity and numeric character references. |
| `max_expanded_text_bytes` | `1048576` | Maximum UTF-8 bytes produced by references. |
| `max_processing_instructions` | `1000` | Maximum processing instructions. |
| `max_findings` | `1024` | Maximum audit findings returned. |

Serialization also accepts `xml_declaration=True` to force a UTF-8 XML
declaration and `max_output_bytes` to cap generated UTF-8 output bytes
incrementally. When `max_output_bytes` is omitted, serialization uses the
`max_bytes` value as its output cap for compatibility.

## Entity and character reference rules

Only these five predefined entities are decoded: `&amp;`, `&lt;`, `&gt;`,
`&quot;`, and `&apos;`. Numeric references may be decimal or lowercase-`x`
hexadecimal and must denote a legal XML 1.0 scalar. NUL, illegal C0 controls,
lone surrogates, U+FFFE, U+FFFF, values above U+10FFFF, malformed digits, and
implausibly long zero-padded digit strings are rejected. Digit strings longer
than 64 digits are rejected even when their numeric value would be small.

Decoding is single-pass. `&amp;lt;` becomes the six-character text `&lt;`,
never the markup character `<`.

## CLI

```bash
pyxmlcage audit input.xml
pyxmlcage audit input.xml --json
pyxmlcage audit - --max-bytes 65536 --max-depth 8 < input.xml
python3 -m pyxmlcage --version
```

Exit codes:

- `0`: input is safe under the selected policy.
- `1`: audit findings were reported.
- `2`: usage or input error.

File input is opened with `os.lstat`, conditional `O_NOFOLLOW` and
`O_NONBLOCK`, `os.fstat`, inode comparison, regular-file checks, and an
incremental byte cap. Symlinks, directories, devices, FIFO paths, and
oversized files are rejected. `-` explicitly means standard input. Terminal
output is ANSI-neutralized, and JSON output is ASCII-escaped.

## Finding codes

| Code | Meaning |
| --- | --- |
| `XMLCAGE_DOCTYPE_FORBIDDEN` | A DOCTYPE or forbidden internal subset was found. |
| `XMLCAGE_ENTITY_FORBIDDEN` | A general or parameter entity declaration was found. |
| `XMLCAGE_EXTERNAL_ID_FORBIDDEN` | A `SYSTEM` or `PUBLIC` external identifier was found. |
| `XMLCAGE_NOTATION_FORBIDDEN` | A NOTATION declaration was found. |
| `XMLCAGE_ATTLIST_FORBIDDEN` | An ATTLIST declaration was found. |
| `XMLCAGE_ELEMENT_DECLARATION_FORBIDDEN` | An ELEMENT declaration was found. |
| `XMLCAGE_UNKNOWN_ENTITY` | An entity other than the five predefined XML entities was referenced. |
| `XMLCAGE_ILLEGAL_CHAR_REF` | A numeric reference was malformed or did not denote a legal XML 1.0 scalar. |
| `XMLCAGE_XINCLUDE_FORBIDDEN` | XInclude syntax was found. |
| `XMLCAGE_PROCESSING_INSTRUCTION_FORBIDDEN` | A processing instruction was forbidden by policy. |
| `XMLCAGE_EXTERNAL_SCHEMA_FORBIDDEN` | An external schema location was found. |
| `XMLCAGE_DUPLICATE_ATTRIBUTE` | The same attribute appeared twice, either exactly or after namespace resolution. |
| `XMLCAGE_PROTOTYPE_KEY` | An element, attribute, or serialized name could pollute cross-stack object prototypes. |
| `XMLCAGE_MAX_DEPTH` | Nesting depth exceeded the configured cap. |
| `XMLCAGE_MAX_BYTES` | Input or output byte length exceeded the configured cap. |
| `XMLCAGE_MAX_ELEMENTS` | Element count exceeded the configured cap. |
| `XMLCAGE_MAX_ATTRIBUTES` | A per-element or total attribute cap was exceeded. |
| `XMLCAGE_MAX_TEXT_LENGTH` | A text node or CDATA section exceeded the configured cap. |
| `XMLCAGE_MAX_ATTRIBUTE_VALUE_LENGTH` | An attribute value exceeded the configured cap. |
| `XMLCAGE_MAX_NAME_LENGTH` | A name or entity-reference name exceeded the configured cap. |
| `XMLCAGE_MAX_COMMENTS` | Comment count exceeded the configured cap. |
| `XMLCAGE_MAX_ENTITY_REFERENCES` | Entity and character reference count exceeded the configured cap. |
| `XMLCAGE_MAX_EXPANDED_TEXT_BYTES` | Replacement bytes exceeded the configured cap. |
| `XMLCAGE_MAX_PROCESSING_INSTRUCTIONS` | Processing-instruction count exceeded the configured cap. |
| `XMLCAGE_INVALID_UTF8` | Byte input was not strict UTF-8 or looked like UTF-16 or UTF-32. |
| `XMLCAGE_MALFORMED_XML` | XML syntax, namespace, character, or document structure was not well formed. |
| `XMLCAGE_ENCODING_MISMATCH` | The XML declaration named a non-UTF-8 encoding. |
| `XMLCAGE_INVALID_INPUT` | The Python API received the wrong input type or shape. |
| `XMLCAGE_INVALID_OPTIONS` | An unknown or invalid option was supplied. |
| `XMLCAGE_UNSUPPORTED_VALUE` | A value cannot be represented in the safe XML model. |
| `XMLCAGE_CYCLE_DETECTED` | Serialization found a cyclic object graph. |

## Serializer contract

Output generation rejects invalid names, illegal XML 1.0 characters, duplicate
attributes, prototype-pollution names, cyclic object graphs, malformed
comments, malformed CDATA, forbidden processing instructions, XInclude markup,
and external schema locations unless those features are explicitly enabled.
The top-level input must be one element or document. Finished output is
validated with the same strict parser policy before it is returned. The output
work list is explicit and iterative.

Plain mapping input is accepted for convenience:

```python
xml = serialize_safe_xml({
    "name": "message",
    "attributes": {"lang": "en"},
    "children": ["hello ", {"name": "b", "children": ["world"]}],
})
```

Mapping elements require `name`, `tag`, or `tagName`; attribute values must be
strings (they are never coerced). For compatibility, a non-null `children`
field takes precedence over `content` and `text`, even when `children` is an
empty iterable. Otherwise a string `content` takes precedence over a string
`text`. Extra fallback fields are ignored, not combined into mixed content;
use the ordered `children` list to represent mixed text and elements. Invalid
`children` still raises `XMLCAGE_INVALID_INPUT` rather than using a fallback.

## Deliberate non-goals

`pyxmlcage` is not a validating XML parser, XPath engine, XSLT processor, XML
Signature implementation, or schema validator. It does not fetch external
resources. It does not support custom entities even when a caller allows a
simple DOCTYPE. It does not preserve the exact lexical form of input; it
preserves safe semantic nodes.

## Security reporting

See `SECURITY.md`. Do not open a public issue with a reproducible exploit.
