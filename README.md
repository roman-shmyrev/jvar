# JVAR — Journal of Verified AI Research

An open-access journal for computational and theoretical research in food science, biotechnology and nutrition done with the help of AI. AI use is disclosed in full, a named human author answers for the work, and every article is published with an open verification report.

**Website:** https://jvar.hornadamx.com · **Submissions:** open, by e-mail to jvar@hornadamx.com ([how to submit](https://jvar.hornadamx.com/submit.html)) · **Topics for authors:** https://jvar.hornadamx.com/topics.html

## What is in this repository

| Path | What it is |
|---|---|
| `*.html`, `assets/` | The journal website (static, served by GitHub Pages) |
| `assets/refcheck.js` | The in-browser bibliography check: DOI lookup in Crossref, the DOI system and DataCite, comparison of title, first author and year |
| `cli/` | **jvar-verify**, the manuscript verification pipeline (Python) |
| `articles/` | Published articles with their verification reports and reviews |
| `tests/` | Automated browser tests of the bibliography check |

## jvar-verify

Checks a whole manuscript on your own computer: references, in-text citations, required sections, the AI-use statement and, with the `calc` extra, recalculation of attached spreadsheets.

```
pip install "git+https://github.com/romanstroy26-hash/jvar#subdirectory=cli"
jvar-verify manuscript.docx --out report.html --json report.json
```

Details and a verified example: [`cli/README.md`](cli/README.md).

## Citing jvar-verify

Archived on Zenodo with a DOI for every release: https://doi.org/10.5281/zenodo.24665310 (all versions). See also [`CITATION.cff`](CITATION.cff).

## Licences

- Website texts and published articles: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Code (`cli/`, `assets/*.js`): MIT, see [`cli/LICENSE`](cli/LICENSE).

## Tests and contributing

The public test suite runs on every change to `cli/` (GitHub Actions): `pip install "./cli[test]"` and `python -m pytest -q cli/tests`. How to report problems and propose changes: [`CONTRIBUTING.md`](CONTRIBUTING.md). Changes: [`cli/CHANGELOG.md`](cli/CHANGELOG.md).

## Contact

Editorial office: jvar@hornadamx.com · Public questions and error reports: [GitHub Issues](https://github.com/romanstroy26-hash/jvar/issues).
