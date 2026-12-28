# Changelog

## 1.1.3 - 2026-12-28

- `pyxmlcage audit` opens the input file as bytes on Windows. Without `O_BINARY` Windows reads it as text, which changes line ends and stops at the byte 0x1A, so bytes after that byte were never audited and the reported byte count could be lower than the file size.

## 1.1.2 - 2026-12-24

- Security: `to_element_tree` leaves out comments and processing instructions and joins the text around them, as `ElementTree.fromstring` does. Before, `<id>admin@a.example<!-- -->.evil.example</id>` gave the text `admin@a.example`. Child positions and `len(element)` change for documents with comments. Pass `include_comments=True` for the old result, also in `XmlCage.to_element_tree`.

## 1.1.1 - 2026-12-24

- Corrected the README installation instructions for the published package.
- Removed the production-grade label from the README introduction.

## 1.1.0 - 2026-12-23

- Rejected the 2003 XInclude namespace and made text node parsing faster.
- Kept renamed elements consistent between exports.

## 1.0.0 - 2026-11-27

Initial release.

- Strict XML 1.0 parsing, pre-parse threat auditing, safe serialization, ElementTree bridging, policy controls, a command line interface, and type information.
