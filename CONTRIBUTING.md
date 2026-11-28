# Contributing to JVAR and jvar-verify

Thank you for helping. This repository holds the JVAR website and **jvar-verify** (`cli/`), the open verification pipeline for research manuscripts.

## Reporting a problem

Open an issue: https://github.com/romanstroy26-hash/jvar/issues

Helpful reports include:

- the reference string (or a minimal manuscript excerpt) that was checked;
- what the check reported and what you expected;
- the version (`jvar-verify --help` header or the report footer) and, for the browser check, the browser.

**Do not post unpublished manuscripts or confidential material in issues.** Send those to the editorial office instead: jvar@hornadamx.com.

Reports of a wrong "match" or a wrong "discrepancy" are especially valuable: they are how the matching rules improve.

## Proposing a change

Pull requests are welcome. Please:

1. Keep the rules that the whole project rests on:
   - a DOI missing from Crossref is never reported as non-existent;
   - a missing field is never a discrepancy, and a field that could not be read reliably sends the record to manual check;
   - "Calculation reproduced automatically" only when every formula cell was recalculated and matched;
   - the browser model (`assets/refcheck.js`) and the Python model (`cli/jvar_verify/refcheck.py`) are line-by-line ports and must change together.
2. Add or update tests; the public suite must pass: `pip install "./cli[test]"` and `python -m pytest -q cli/tests`.
3. Describe in the pull request any use of AI tools (which tools, what they did, and that you reviewed the result).

The package in `cli/` is maintained from the maintainer's working copy, which also holds private test data (a labelled set built from an unpublished manuscript). Accepted pull requests are applied there and republished, so the merged commit may look slightly different from yours.

## Support and governance

- Maintainer: Roman Shmyrev (founder of JVAR).
- Issues are answered on a best-effort basis; there is no guaranteed response time.
- Releases are listed in [`cli/CHANGELOG.md`](cli/CHANGELOG.md).
- Licences: code (`cli/`, `assets/*.js`) — MIT; website texts and published articles — CC BY 4.0.
- Conduct: be respectful and specific; criticism of results is welcome, personal attacks are not.
