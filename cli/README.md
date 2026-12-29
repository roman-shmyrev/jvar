# jvar-verify

Command-line verification of a manuscript for JVAR (Journal of Verified AI Research).

What it checks:

- **References.** Finds the DOI in each entry, looks it up in Crossref, then in the DOI system and DataCite, and compares the title, first author and year. A DOI that Crossref does not have is never reported as non-existent. A missing field is not a discrepancy; a field that could not be read reliably sends the entry to manual check.
- **In-text citations.** Every citation must match an entry in the list, and every entry must be cited.
- **Reported numbers.** Recalculates p-values from the test statistics and degrees of freedom printed in the text, adds up the totals in tables, and refits activation energies from printed rate constants. With the `calc` extra it recalculates attached Excel workbooks. What cannot be recalculated goes to manual check. The numbers in attached .xlsx and .csv files are also compared with common random-number generators at ordinary seeds.
- **Disclosure and structure.** Presence of the AI-use statement and required sections. Presence is not proof of completeness: these items always say that a manual check is required.

What it does not check: co-authors, journal, volume and pages; the scientific content of the work.

## Install

Python 3.10 or newer. The package is on PyPI: https://pypi.org/project/jvar-verify/

```
pip install jvar-verify
```

Optional extras: `pdf` (PDF manuscripts), `calc` (recalculate spreadsheets), `ai` (AI first-pass review via the Claude API, uses API credits; needs Python 3.11 or newer).

## Run

```
jvar-verify manuscript.docx --out report.html --json report.json
```

Accepted formats: `.docx`, `.md`, `.txt`, and `.pdf` with the `pdf` extra. `--extra title_page.docx` adds a separate file with declarations. `--offline` skips the registry lookups. `--find-doi` searches Crossref by the text of each reference that has no DOI (that text is sent to Crossref) and suggests a DOI only when exactly one work found has the same title, first author and year; the reference stays a manual check.

`--calc results.xlsx` (with the `calc` extra) recalculates every formula and compares it with the value saved in the file. "Calculation reproduced automatically" is reported only when every formula cell was recalculated and matched; functions the engine does not know, macros, cells without a saved value and error values are sent to manual check. Columns and rows of eight or more typed numbers are compared with NumPy, Python, R, MATLAB `rand` and Excel VBA generators at 199 common seeds; a match means that the numbers were generated, not that anyone cheated, and no match does not show that they were measured. `--calc script.py` runs a script only with `--allow-code`.

AI first-pass review (advisory; the editor decides) against the published checklist, in one of two ways:

- `--ai-review` calls the Claude API (the `ai` extra and an API key; uses API credits);
- `--print-review-prompt` prints the reviewer's instructions, the answer schema and the input for this manuscript; a review written from them elsewhere (for example in an editorial Claude session) is added with `--ai-review-file review.json`. The file is checked against the schema, and the report says how the review was produced.

The review is itself checked: quoted passages are looked up in the manuscript, its calculations are evaluated by the program, and a recommendation that contradicts its own issues is marked.

Hidden text (white letters, hidden or tiny type) and instructions addressed to an AI reviewer are reported and kept out of what the reviewer reads.

Exit code: 0 when nothing failed, 1 when at least one check failed.

## Verified example

[`examples/demo_flawed.md`](https://github.com/roman-shmyrev/jvar/blob/main/cli/examples/demo_flawed.md) is a synthetic manuscript with planted errors. Run against the live registries it reports:

| Planted problem | Result |
|---|---|
| Real DOI attached to a wrong title | Discrepancy: title |
| DOI that does not exist | Manual check: "No record found in Crossref. This does not mean the DOI does not exist"; the DOI system did not find it either |
| Reference without a DOI | Manual check |
| Citation missing from the list (Smith et al. 2021) | Citation without a matching reference |
| Reference never cited | Reference never cited in the text |

The other 5 references: checked fields match. Overall result: problem found (exit code 1).

To reproduce: download `examples/demo_flawed.md` and run `jvar-verify demo_flawed.md --out report.html`. Registry records can change over time; the run above was made on 28 November 2026.

## Tests

```
pip install "./cli[test]"      # from a clone of the repository
python -m pytest -q cli/tests
```

The tests run without network access on public data: recorded registry responses for the control set and the demo manuscript, and synthetic spreadsheets with known answers. Recalculation through Microsoft Excel is tested on request (`JVAR_EXCEL=1`, Windows with Excel). Changes are listed in [`CHANGELOG.md`](CHANGELOG.md); how to report problems and contribute: [`CONTRIBUTING.md`](https://github.com/roman-shmyrev/jvar/blob/main/CONTRIBUTING.md).

## Citing

Every release is archived on Zenodo. To cite jvar-verify (any version): Shmyrev R. *jvar-verify: open verification of manuscripts for JVAR*. Zenodo. https://doi.org/10.5281/zenodo.24665310. Each version also has its own DOI, listed on the Zenodo record (0.6.61: https://doi.org/10.5281/zenodo.25420279; 0.6.59: https://doi.org/10.5281/zenodo.25393901; 0.6.57: https://doi.org/10.5281/zenodo.25391455; 0.6.54: https://doi.org/10.5281/zenodo.25342108; 0.6.49: https://doi.org/10.5281/zenodo.25163461; 0.6.47: https://doi.org/10.5281/zenodo.25161137; 0.6.46: https://doi.org/10.5281/zenodo.25134057; 0.6.44: https://doi.org/10.5281/zenodo.25131656; 0.6.43: https://doi.org/10.5281/zenodo.25016548; 0.6.42: https://doi.org/10.5281/zenodo.24989490; 0.3.5: https://doi.org/10.5281/zenodo.24665311).

## Licence

MIT, see `LICENSE`. The JVAR site texts are licensed separately under CC BY 4.0.
