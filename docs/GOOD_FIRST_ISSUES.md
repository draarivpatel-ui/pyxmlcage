# Good first issues

These ten starter specifications are intentionally narrow. Each should include
regression tests and documentation when behavior changes.

1. **Audit JSON schema snapshot**: Add a test that pins every key emitted by
   the CLI `--json` audit report for safe and unsafe inputs. Do not change the
   schema unless a maintainer approves the compatibility impact.

2. **Namespace fixture matrix**: Add safe fixtures covering nested default
   namespace undeclaration, rebinding, and `xml:lang`. Cross-check namespace
   URIs against namespace-aware `xml.parsers.expat` output.

3. **Character-reference boundary proof**: Add generated tests for the highest
   legal and first illegal decimal and hexadecimal scalar values around every
   XML 1.0 range boundary.

4. **CLI path diagnostics**: Improve the clarity of CLI input errors without
   echoing terminal-control characters, secret file contents, or unbounded
   paths. Add symlink, FIFO, directory, and race-shaped tests.

5. **Serializer convenience validation**: Add clearer error messages for
   mapping-shaped nodes missing `name`, using non-string attribute values, or
   mixing `children` and `text`. Keep the current strict behavior.

6. **ElementTree mixed-content fixture**: Expand `to_element_tree` tests for
   text, tails, nested elements, comments, processing instructions, and CDATA
   normalization. Assert the exact tree shape rather than only serialization.

7. **Stats consistency audit**: Add tests proving every `XmlCageStats` counter
   for a mixed safe document and for a document rejected after partial work.
   Document counters that count attempted nodes rather than accepted nodes.

8. **Line and column indexer**: Add multibyte Unicode and CRLF normalization
   cases proving one-based line and column details on scanner and parser
   findings.

9. **No-recursion regression evidence**: Add a measurable test that parsing,
   auditing, serializing, and ElementTree conversion of a very deep allowed
   tree do not use recursive Python calls. Keep the test fast.

10. **Documentation examples as tests**: Extract README examples into tested
    fixtures or duplicate them exactly in tests so examples cannot drift from
    the public API.
