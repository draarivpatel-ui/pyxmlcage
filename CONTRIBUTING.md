# Contributing to pyxmlcage

Thank you for helping improve a security boundary. Correctness, conservatism,
and reproducible evidence matter more than cleverness or speed.

## Ground rules

1. Keep runtime dependencies at zero. Python standard library only.
2. Support Python 3.9 through 3.13. Do not use `match` statements, `tomllib`,
   or newer standard-library-only APIs without a compatibility discussion.
3. Never feed unvetted input to `xml.etree`, `minidom`, SAX, or Expat. The
   strict iterative parser is the trust boundary.
4. Do not weaken a default security policy to make a payload pass. Add a test
   and discuss the threat model instead.
5. Keep parsing and serialization iterative. No recursive descent.
6. Preserve exact error codes unless a documented major-version change is
   proposed.
7. Do not commit secrets, private paths, generated caches, build output, or
   `__pycache__` content.

## Development setup

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -e .
```

The package has no runtime dependencies. Build tooling is needed only when
checking distributions:

```bash
python3 -m pip install build
python3 -m build
```

## Test workflow

Run the standard-library test suite from the repository root:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

Before submitting a change:

- Add a failing regression test for every security fix.
- Include positive and negative cases, not just the payload that prompted the
  change.
- Check namespace-aware behavior when a change touches names or attributes.
- Check byte input as well as string input when a change touches encoding.
- Run a distribution build and inspect the wheel for `py.typed`, no tests,
  and no bytecode caches.

## Security fixes

If the change fixes a vulnerability, coordinate privately as described in
`SECURITY.md`. Do not include exploit details in a public pull request until a
maintainer confirms that coordinated disclosure is complete.

## Pull requests

Keep a pull request focused. Explain the threat, the invariant, the regression
test, and any compatibility impact. Generated documentation or large rewrites
without a behavior reason are unlikely to be accepted.
