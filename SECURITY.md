# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| 1.x | Yes |
| < 1.0 | No |

Security fixes land on the latest 1.x release. Upgrade before reporting an issue that only reproduces on an older release.

## Reporting a vulnerability

Report suspected vulnerabilities privately through [GitHub private vulnerability reporting](https://github.com/draarivpatel-ui/pyxmlcage/security/advisories/new). Do not open a public issue for an unpatched vulnerability.

Include:

- The affected pyxmlcage version or commit.
- The Python version and operating system.
- Whether input is string or bytes.
- A minimal reproducer when safe to share privately.
- Expected and actual error codes.
- Whether the issue requires nondefault options.

Do not include real credentials, tokens, cookies, private keys, customer data, XML documents with secrets, or personal data in a report. Redact secrets before attaching logs.

## Acknowledgment and coordinated disclosure timeline

- We aim to acknowledge a vulnerability report within 3 business days.
- We aim to complete initial triage and severity assessment within 14 days.
- We aim to release a fix or documented mitigation within 90 days of confirming a vulnerability, sooner for high severity issues when practical.
- We coordinate public disclosure with the reporter. A public advisory is normally published after a fixed release is available or on a mutually agreed date.
- Credit is given in release notes and the advisory unless the reporter prefers otherwise.
- If a report is not accepted as a vulnerability, we will explain the reasoning before closing the advisory.

## Vulnerability handling process

1. Receive the private report through the GitHub security advisory.
2. Reproduce the issue, determine affected versions and assess severity.
3. Develop a fix with regression tests.
4. Publish the fixed state and prepare the advisory.
5. Publish coordinated disclosure notes with affected and fixed versions.

## Scope

In scope:

- XML external entity or DTD bypasses.
- Entity expansion or resource-cap bypasses.
- XInclude, stylesheet, or schema-location policy bypasses.
- Namespace or duplicate-attribute parser differentials.
- Recursion, memory, or CPU exhaustion.
- Serializer output that is accepted as safe but is dangerous downstream.
- CLI file handling or terminal injection issues.

Out of scope:

- A caller explicitly enabling `allow_xinclude`, stylesheet processing, external schema locations, or `proto_policy="allow"` and then treating those nodes as executable or resolvable instructions.
- Vulnerabilities in applications that concatenate unescaped XML instead of using `serialize_safe_xml`, `escape_xml_text`, and `escape_xml_attr`.
- Resource use within documented configured caps.
