# Changelog

All notable changes to jvar-verify. Dates are UTC.

## 0.3.5 — 2026-11-28

### Fixed
- jvar-verify did not start on Python 3.10 and 3.11: one line of the HTML report used f-string syntax that only Python 3.12+ accepts (a backslash inside a replacement field). The package declares support for Python 3.10+, so this was a real bug, not only a test failure; 0.3.4 did not fix it.
- A test now checks the source for f-string syntax that needs Python 3.12+, so this cannot return unnoticed when the tests run on newer Python.

## 0.3.4 — 2026-11-28

### Fixed
- The test suite failed to start on Python 3.10: the current Claude SDK depends on `httpx2`, which needs Python 3.11+, so an older SDK was installed and a test imported a library it did not have. The AI-review tests now skip cleanly when that library is missing.

### Changed
- The `ai` extra (AI first-pass review through the Claude API) now requires Python 3.11 or newer; the rest of jvar-verify still supports Python 3.10.

## 0.3.3 — 2026-11-28

### Added
- The JSON report records SHA-256 fingerprints of every checked file (`fingerprints`), so a report can be matched to the exact version of a manuscript.
- Public test suite in `tests/` that runs on public data only (recorded registry responses for the control set and the demo manuscript).

## 0.3.2 — 2026-11-28

### Added
- `--print-review-prompt` prints the reviewer's instructions, the answer schema and the input for a manuscript.
- `--ai-review-file review.json` adds a first-pass review written outside the API; the file is checked against the published schema and the report says how the review was produced. An invalid file is reported, not used.

## 0.3.1 — 2026-11-28

### Fixed
- "Calculation reproduced automatically" is now reported only when every formula cell was recalculated and matched its saved value. Previously a workbook without saved values, or with a function unknown to the engine, could be reported as reproduced although nothing was compared. Such cases now give "Calculation not fully reproduced" with the cells to check by hand.
- A failure inside the recalculation engine no longer breaks the whole report.
- The report no longer says "all matching" when nothing was compared.

## 0.3.0 — 2026-11-28 (first public release)

### Added
- Reference check shared with the in-browser checker: DOI lookup in Crossref, then the DOI system and DataCite; comparison of title, first author and year; five record statuses with full evidence. A DOI missing from Crossref is never reported as non-existent.
- In-text citation matching (numeric and author–year), structure and statement checks, optional spreadsheet recalculation (`calc` extra), optional AI first-pass review through the Claude API (`ai` extra), HTML and JSON reports.

### Fixed
- Output on Windows consoles that cannot encode some characters found in references.
- The installed package no longer depends on files of the website (shared texts and styles are bundled).
