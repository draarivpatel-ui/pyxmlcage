# Security policy

## Scope

`pyxmlcage` is itself a security boundary. Reports are especially important
for:

- XML external entity or DTD bypasses.
- Entity expansion or resource-cap bypasses.
- XInclude, stylesheet, or schema-location policy bypasses.
- Namespace or duplicate-attribute parser differentials.
- Recursion, memory, or CPU exhaustion.
- Serializer output that is accepted as safe but is dangerous downstream.
- CLI file handling or terminal injection issues.

## Reporting

Do not open a public issue with a reproducible exploit. After the public
GitHub repository is live, use GitHub private vulnerability reporting at the
repository security tab. If private reporting is unavailable, open a minimal
public issue that asks for a private contact and contains no payload.

Include:

- Affected version and Python version.
- Input classification as string or bytes.
- A minimal reproducer when safe to share privately.
- Expected and actual error codes.
- Whether the issue requires nondefault options.

## Response goals

Maintainers will acknowledge triage as soon as practical, reproduce before
making claims, and ship a regression test with the fix. Security behavior is
verified against live parser output rather than documentation alone.

## Supported versions

The latest 1.x release is the security-supported line until a later support
policy is published.

## Out of scope

- A caller explicitly enabling `allow_xinclude`, stylesheet processing,
  external schema locations, or `proto_policy="allow"` and then treating those
  nodes as executable or resolvable instructions.
- Vulnerabilities in applications that concatenate unescaped XML instead of
  using `serialize_safe_xml`, `escape_xml_text`, and `escape_xml_attr`.
- Resource use within documented configured caps.
