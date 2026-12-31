# Changelog

All notable changes to jvar-verify. Dates are UTC.

## 0.6.67 — 2026-12-31

Questions for the talk with the student.

### Added
- `questions.py`, part of the check for teachers (`questions`): up to four questions about the content (a statement from the conclusion, a figure without a reference, a definition, the source cited most often) and up to six that follow from the findings (one file with another work, a shared passage, a doubtful DOI, a trace of a chat, speed of writing, swapped letters, a wrong total or p-value, a passage that reads like AI). Each is tied to a quote and its place; the reason is given to the teacher, not put in the question. Fixed wording chosen by rules, no language model.
- The page for teachers shows them under each work and prints a sheet for one student, without the reasons and with room for answers.

### Limits
- Read by the developer on about 70 theses fragments and articles, not tried in a real defence. The rules cannot judge which statement matters most for the subject; line breaks and formulas of a PDF sometimes spoil a quote.

## 0.6.66 — 2026-12-31

What a Word file keeps about how it was made.

### Added
- `wordfile.py`, part of the check for teachers (`word_file`): editing sessions of the running text and the share of the largest one, minutes of editing, savings, dates, the author and who saved the file last. Facts of the file, with the innocent reasons beside them; no score is made of them.
- Traces of chat pages the text itself does not show: the style names "ds-markdown-..." (DeepSeek) and "font-claude-..." (Claude), which stay in the file after the text is reformatted, and a chat assistant's tag in the target of a link whose visible text lacks it. "ng-star-inserted" (Gemini, but other sites too) is given as pasted from the web, not as a trace of a chat.
- Works of a group whose files grew out of one file: at least 40 words of running text in each from the same editing sessions. A form given to the whole group is left out when it is added as common text.
- The page for teachers shows all this under "How the file was made"; the table for Excel has three more columns.

### Tested
- Files made with Word 16: text pasted as HTML with the class names of the services, saved in several sessions, copied and continued by another writer, reformatted, inserted into a new file, and an unrelated file. The copy and the reformatted file are recognised, the unrelated file and the one with inserted text are not. The number of the paragraph mark was the same in unrelated files (it comes from the template) and is not used.
- Not tested: works of real students, text copied by hand from the live pages of the services (their class names can change), Word for Mac and Word on the web.

## 0.6.65 — 2026-12-29

### Fixed
- The check for teachers stopped with an error on works where a heading stands in the line of its text ("Аннотация. В работе ..."), common in journal PDFs. Found while reading published articles of Russian journals.
- "Такие инструменты, как искусственный интеллект, ..." is no longer taken for a chatbot speaking about itself.
- PDFs whose Russian letters are shifted by U+02C9 or U+02C7 are read, also when only the rarer letters are shifted. Digits and common punctuation come out right too; quotation marks and long dashes do not yet. The same rule works in the browser check for teachers.

### Added
- A DOI printed with dashes in place of hyphens: when the DOI as printed does not exist, the one with hyphens is looked up and suggested. It stays a hint for manual check. "/METRICS", "/cover" and "#..." or "?..." at the end are tried without the tail as well.

### Tested
- 423 DOIs that do not exist as printed, from 320 reference lists of Russian journals: 200 are registered after repair, the program finds 199 of these.
- 144 PDFs of one journal, 83 with this fault: all read. PDFs of nine other journals: one more with the fault, the rest unchanged.

## 0.6.64 — 2026-12-29

Attached data are compared with random-number generators.

### Added
- `rng.py`: with `--calc`, columns and rows of typed numbers in .xlsx, .xlsm, .csv and .tsv files are compared, up to shift, scale and logarithm, with the first 1,000 numbers of NumPy (old and new), Python, R, MATLAB `rand` and Excel VBA generators at 199 common seeds. A match is reported when chance is ruled out over everything compared; sequences too short or too rounded are counted separately. Cells calculated with RAND, RANDBETWEEN or RANDARRAY are listed. Needs numpy, part of the `calc` extra.
- The report says that a match shows how the numbers arose, not why, and prints the values of the file beside the recalculated ones.

### Tested
- Reference values printed by R, Python, NumPy, MATLAB and VBA.
- 840 planted sequences: all found from 20 values when the SD is ten times the last printed place, from 12 when it is a hundred times; 6,000 control sequences: none reported.
- Data files of 2,400 open-access papers on food and nutrition: 427 papers could be tested, 102,675 rows and columns, no match. A first form gave one false match on these files (one huge value widened the tolerance of the others); the rule was corrected and the whole run repeated.
- A paper reported publicly by others: one column of 40 values found.

### Not covered
- Other generators and seeds, MATLAB `randn`, Stata, SPSS; numbers sorted, edited by hand or made up without a generator; tables inside Word and PDF files.

## 0.6.63 — 2026-12-28

The check of printed totals in tables, rewritten where it raised false alarms.

### Why
- On 724 papers not seen before, 0.6.62 reported 31 tables with a total that does not agree; 8 were real, 23 false.

### Changed
- Reading the table: a header row of levels ("0 | 10 | 20") is no longer added; "1,283" is read as thousands when the table shows that commas mean that; numbers in brackets are not taken for a column of names; two numbers run together in one cell are not read; columns of SD, SEM, RSD and p are left out.
- Which rows are parts: "Subtotal" rows and shares printed between amounts are left out; "Total (excluding ...)" is followed; subtotals inside subtotals are recognised; energy is added when it is a cost like the other rows.
- Whether the row is a sum: rates, means, ranges, items counted in several rows and sums far above the total go to manual check.
- A sum below the printed total is now reported when the other columns of the same row do add up.
- Differences that rounding in steps explains (at most 0.1 % of the total, or 0.5 % for large numbers rounded to tens or more) go to manual check.

### Measured
- First form of the new rules, frozen, on the same 724 papers: 16 tables reported, 9 real, 6 false, 1 undecided. Three real ones that 0.6.62 reported were held back, four others were found.
- The rules were changed again, frozen, and run on a further 1032 papers not seen before (353 with a total): 31 tables reported, 21 real, 9 false, 1 undecided. 0.6.62 on the same papers: 36 tables, 17 real, 18 false, 1 undecided.
- The last changes were made after that run. On its papers they remove 6 of the 9 false alarms and bring back a real disagreement the frozen version had held back; these papers are now a tuned sample as well.
- Each disagreement was read once, by the AI model that wrote the code.

### Not tested
- The last changes on papers not seen before; how many real disagreements stay unreported; submitted manuscripts.

## 0.6.62 — 2026-12-27

False alarms of three checks, found on papers the rules had not been tuned on.

### Why
- 0.6.61 was run, frozen, on 351 open-access papers from journals not used before. Of 120 disagreements 69 were real, 48 false and 3 undecided. Earlier statements that no false alarm was left are true only of the papers used for tuning. Spreadsheets: 61 new workbooks, none reported as failing.

### Changed
- p-values: when the text names post hoc tests or an adjustment for multiple comparisons, a t, z, r or chi-square result whose printed p is 1.5 to 100 times larger than the recalculated one goes to manual check, with the factor. So do results next to the name of a permutation test, and results where F and the second degrees of freedom look swapped.
- Totals: a row that holds means, shares or counts for the whole sample, a table with repeated row labels, and sums that agree only when some rows are read as subtotals go to manual check instead of being reported as disagreeing. Such a table is never reported as agreeing.
- Activation energies: a table with a column of references is not compared as one series; "118,544" in J/mol or cal/mol is read as thousands; two header rows are read as one, so an activation energy under a merged heading is found; the ends of a stated range are not taken for the value of one series.

### Measured
- The 351 papers again (now a tuned sample): 1 of the 48 false alarms is left; 68 of the 69 real disagreements are still reported, 1 goes to manual check. On the older tuned papers 2 real disagreements (1 p-value, 1 total) go to manual check.
- A second new sample, 328 papers, with the first form of these rules: 67 disagreements, 54 real, 9 false, 4 undecided (p-values 53 / 2 / 3, totals 1 / 5 / 1, activation energies 0 / 2 / 0). The rules for totals and activation energies were then changed once more.
- A third new sample, 160 papers, totals only: 2 disagreements, 1 real, 1 false.
- Each disagreement of the second and third samples was read once, by the AI model that wrote the code.

### Not tested
- The last changes to activation energies on papers not seen before; how many real disagreements the checks miss.

## 0.6.61 — 2026-12-26

The style estimate ("reads like AI") has a new model, and Russian PDFs with a broken font map are read.

### Changed
- Style estimate: the model is trained on 739 theses of 2016-2021 by people (was 57), introductions of journal articles and 342 AI passages of theses. The features are the same; the asset and the figures shown on the page are new. The rule for shipping was written before any figure was seen (`detector/README.md`). Shipped model of 0.6.60 -> this one, on texts neither had seen:
  - share of AI text in mixed works of 4,000 words (123 theses, 738 works): mean error 6.9 -> 3.6 points, within 10 points 72 % -> 92 %;
  - 36 AI thesis sections on new topics, by three Claude models: 88 % -> 97 % of the text marked;
  - 18 AI passages told to imitate a given student (Claude Haiku and Sonnet): 48 % -> 71 % (Sonnet 11 % -> 44 %);
  - 123 theses by people: 0.87 % -> 0.93 % of words; with 148 more, seen before, 0.8 % of the words of 271 theses, none at 15 %, the highest 11 %;
  - 273 pieces of journal introductions: 3.3 % -> 2.0 % of words; the 227 pieces used before: 1.3 % -> 1.7 %.
- An earlier candidate of the same day, without introductions in its training, failed one condition of the rule (introductions marked 2.9 %) and was not shipped.

### Not tested
- AI text rewritten by a person by hand; chatbots other than Claude on the new test sets; works of 1,200 words are less exact (mean error 5 points, within 10 points 82 %).

### Fixed
- PDF with a broken font map (`pdffont.py`; the same rule on the page for teachers, `teach.js`): such a file looks right on screen, but every Russian letter of its text layer is shifted by the same number ("ȼȼȿȾȿɇɂȿ" for "ВВЕДЕНИЕ"). The letters are now put back. Before, no reference list, no AI-use statement, no matching passages and no style estimate came out of such a file ("only Russian text").

### Checked
- One such thesis of 2019 on the page, before and after: 0 sources and no style estimate; now 49 sources, a style estimate, and 53 words with Latin letters put in place of Russian ones, which had been hidden.
- The rule leaves alone ordinary Russian, Ukrainian, Greek, English with Greek symbols, and phonetic transcription (`tests/test_pdffont.py`).

## 0.6.60 — 2026-12-18

Found in an end-to-end editorial trial: two manuscripts saved as PDF (a published paper, and the Russian test manuscript saved from Word), each reviewed twice by separate Claude stand-ins that saw only `--print-review-prompt` (not the API), and the report built with `--ai-review-file`.

### Fixed
- PDF (`extract`, the command line): Word puts a heading and the paragraph under it into one block, which was read as one paragraph ("Список литературы Labuza TP …"). The section search then missed the reference list, the AI-use statement and most other sections of a PDF saved from Word, and the report said "reference list not found" and "AI-use statement not found" for a manuscript that has both. A run of lines in bold or in a larger size than the rest of the block, up to 200 characters, is now a paragraph of its own. The teachers' page read the same PDFs correctly already (it splits on the font).
- AI review: a quote ending in a CIELAB name ("… a* and ΔE*") was reported as not found when the text has "ΔE*." — the markdown clean-up dropped a lone "*" before a full stop in the text but not at the end of the quote. Markdown marks are now removed alike from both.

### Checked
- 36 PDFs on the editor's disk (published papers, preprints, Russian journals, a pilot handout), before and after: no section lost in any; 51 sections found that were not (introduction, methods, conclusions, AI-use statements, author contributions).
- All 27 saved AI reviews (synthetic manuscripts, the three published papers, these trials): every quote found except the one that quotes the planted hidden text.
- The trial itself: the Russian manuscript, both reviews found all six planted errors, every quote found, both recalculations that disagree show the gap (9.7 % and 11 %). The published paper: both reviews repeated the main known findings (no AI-use statement, outside the scope, references that do not support the statements, the inverted reading of a low activation energy, rate ratios taken from a rejected model); the buffer pH (5.1 by its composition, 6.5 stated) was found by neither, so in all runs since 0.6.58 it was found once in five. A single review misses such findings; two reviews make it likelier, and the editor reading the methods remains necessary.

## 0.6.59 — 2026-12-18

AI review: a recalculation that differs says how far it is from the printed value.

### Changed
- "Recalculated by the program: differs" now ends with the size of the gap: "off by 0.93 %", "off by 10 times" or "opposite sign", so the editor tells a slip of the last digit from a wrong result at a glance.

### Checked
- The six recalculations still reported as different in the blind trial on three published papers (docs/field-test/review_real) were looked at by hand. Four differ by 1-3 % and are not explained by the rounding of the printed inputs (a ratio of two rate constants printed to four places gives 1.802-1.804 against the stated 1.82; rate constants from the printed Arrhenius parameters are 1.5-2.5 % below the paper's own table at every temperature, which neither R nor T + 273 explains): small inconsistencies of the papers, not of the program. One is real and large (an activation energy of the opposite sign); two are the reviewer's own checks of a conversion against a rate constant and need a human look.

## 0.6.58 — 2026-12-18

AI review: the reviewer's own estimates are no longer reported as discrepancies, and every issue must be weighed against the manuscript.

### Changed
- A recalculation with an empty `reported` is the reviewer's own value that the manuscript does not print (a pairwise estimate, a spread, a check of a step): the program evaluates it and shows it as "Calculated by the program for the reviewer", compared with nothing. The reviewer is told to leave `reported` empty for such values and never to put a different printed number there.
- `counter` may no longer be empty: when nothing in the manuscript speaks against an issue, the reviewer writes "Nothing in the manuscript." («В рукописи ничего против нет.»). An empty `counter` in a review written to the 0.6.56 schema is shown as "not considered by the reviewer"; reviews written before 0.6.56 are shown as before. The article page leaves out "nothing" counters.

### Checked
- Blind trial, three synthetic manuscripts (one Russian with six planted errors, one weak, one sound), each reviewed once by a separate Claude stand-in that saw only `--print-review-prompt` (not the API), before and after this change.
  - Before (0.6.57): all six planted errors found; the weak manuscript rejected; no major issue on the sound one; every quote found. Two pairwise activation energies the reviewer computed to show the spread (51.2 and 54.7 kJ/mol) were compared with the printed 52.9 and reported as "differs". `counter` filled in 6 of 22 issues.
  - After (0.6.58): all six planted errors found again; the weak manuscript rejected; no major issue on the sound one; every quote found. No false "differs": the reviewers' own values (5 of 21 recalculations) were shown apart. `counter` filled in 21 of 21 issues, 10 of them "nothing in the manuscript".

## 0.6.57 — 2026-12-18

Chapters of a PDF work are now found as in the Word file it was saved from.

### Fixed
- PDF (`extract`, the command line): a paragraph carried over to the next page, and a heading or a title over two lines, came as two paragraphs; the second half looked like a new chapter, so the estimate by chapter split at page breaks. Blocks are joined when the sentence goes on (lower case), when a long paragraph is broken by the page, and when a heading in capitals goes on in capitals; a heading at the top of a page stays apart.
- PDF on the teachers' page (pdf.js): centred lines, lines in another font (a bold heading) and lines of the contents with dot leaders («Введение ........ 3») are paragraphs of their own; a heading over two lines is joined.
- The contents with dot leaders are no longer listed among the headings; the title over two lines of a PDF is read whole.
- Teachers' page: a chapter heading typed in capitals is shown in ordinary case («Глава 1. Обзор литературы»).

### Checked
- One test thesis (four chapters, a text of an AI model inserted in chapter 2) saved from Word as .docx and as PDF, with headings in capitals and in ordinary case: the same chapters, word counts within one word and the same share by chapter (27.5 % in chapter 2, 0 in the others) from the .docx, from the PDF on the command line and from the PDF on the page. Scanned PDFs and PDFs made by other programs were not tried.

## 0.6.56 — 2026-12-18

Teachers' check: words spelled two ways, the estimate by chapter, every quote with its chapter and paragraph. AI review: what speaks against each issue.

### Added
- `misspell` (new): the same word spelled in one place with a sound-alike vowel swapped (о-а, е-и, е-я, и-я) or a soft sign after ш, ж, ч, щ, and correctly elsewhere in the work (the same form, or a form of the same stem). No dictionary: the right spelling must be in the work. The last three letters and "-ся" are left alone, where the grammar changes the vowels; words shorter than seven letters are not compared. Shown from six such words.
- `teach.analyse`: `misspell`; `parts` (chapters by top-level headings, shorter than 100 words joined to the one before); `ai_style.by_part` (the share by chapter); every sign, piece of the estimate, matching passage and misspelling carries `part` and `n` (the paragraph in the chapter) besides the document paragraph. `aistyle.estimate` gives the paragraph of every piece and words per paragraph.
- AI review: every issue has `counter` and `counter_quote`, what in the manuscript speaks against the issue or limits it, with a quote looked up like the issue's own; the reviewer is told to drop or soften an issue the counter-evidence settles. Review files without them still load.
- Teachers' page: the section «Одно слово написано по-разному», the table by chapter, the chapter and paragraph above every quote, a column in the CSV.

### Measured (detector/misspell_eval.py, report_misspell.json)
- 205 Russian theses of 2016-2017 by people (7,500 words on average): 77 have at least one word spelled two ways (mostly terms: «хемилюминисценции»), 1 has six, none more.
- The same theses with a sound-alike vowel swapped in random words of seven letters or more:

| Misspelled words per thesis | Found | Works pointed out (six or more) |
|---|---|---|
| 68 | 48 % | 98.5 % |
| 34 | 66 % | 98 % |
| 17 | 72 % | 83 % |
| 9 | 73 % | 55 % |

- Such slips do not throw off the other figures: the style estimate on 30 AI texts of set G stayed at 91-92 % with about one word in 44 misspelled; copies were found at 99 / 98 / 95 % with about one word in 44 / 11 / 7 misspelled.

## 0.6.55 — 2026-12-18

AI review: a recalculation is no longer called different only because the reviewer used rounded table values.

### Fixed
- `evidence.recalculate`: the printed number is compared with the value give or take how far the value can move when every number with decimals in the reviewer's expression is off by half a unit of its last digit (`rounding_spread`). Found on three published open-access papers in food science (docs/field-test/review_real): a zero-order slope from table values printed to 0.01 gave -1.789 against the paper's -1.7895 and was reported as a discrepancy; 4 such false discrepancies in 57 recalculations are gone, every real one stays (an activation energy of -22 kJ/mol from rate constants that fall with temperature against the printed +24.28; a buffer pH of 5.1 against the stated 6.5; a half-life of 0.28 against 0.20 months).

### Measured (docs/field-test/review_real/README.md)
- Three published papers run through the whole check, with a blind AI review written in an editorial session: every quote of the three reviews (62) was found in the paper; the reviews named the two problems the program had found by itself (an activation energy that contradicts the rate constants, missing AI-use statements) and others it cannot find (units of rate constants, a buffer pH, references cited for things they do not say).

## 0.6.54 — 2026-12-17

Matching passages: copies edited by hand are found.

### Added
- `similarity`: besides runs of 8 equal words, words are compared by their first 5 letters in seeds of 4; seeds that follow one another on the same diagonal (no more than 12 words apart, shifted by at most 4) make a passage of 15 or more words inside one paragraph. Such passages are marked `exact: False`, and the teachers' page says "edited: endings or words differ".

### Measured (detector/plag_edit.py: 106 theses of 2016–2017, three paragraphs of one thesis copied into another, words edited by program)

| Words edited | Found before | Found now |
|---|---|---|
| none | 99.5 % | 99.5 % |
| 1 in 20 | 82 % | 98 % |
| 1 in 10 | 59 % | 96 % |
| 1 in 5 | 22 % | 87 % |
| 3 in 10 | — | 69 % |

Text marked outside the copies: under 0.03 % in every case.

Paragraphs rewritten the way a student edits a copied paragraph by hand (24 paragraphs; the edits made by a language model asked to imitate it, detector/rewrite_eval.py), share found: light edits 93 % (exact runs alone 48 %); sentences rearranged and merged 43 % (9 %); retold in other words 10 % (4 %). Pairs of honest theses with any match: 94 of 5565 instead of 78; the new ones, read by hand, are shared text paraphrased (the same template phrases of a department, a paragraph from one textbook). Reworded text is not recognised. About 2 ms per pair of theses.

### Not changed
- The style estimate: a third generation trained with 119 more theses and 48 more AI texts was worse on the unseen sets and was not shipped (detector/README.md).

## 0.6.53 — 2026-12-16

Text copied from open sources: Wikipedia and the full text of open scientific papers.

### Added
- `opensources`: phrases of 8 words are looked up, about one from every 40 words in Wikipedia (12–240 a work) and from every 100 in OpenAlex (12–80). Wikipedia articles with a phrase are fetched and compared with the work word for word (`similarity`), so the passages are shown side by side. OpenAlex answers which papers contain a phrase; the papers are not fetched, and the share is an estimate with a range. A phrase that got no answer is counted as not checked, never as clean; with no answers at all there is no figure.
- What is sent: those phrases only. A phrase with a capital letter, a digit, punctuation or a quotation inside is never sent, so names are not.
- `teach.open_search`; the teachers' page starts it by a separate button, can stop it, and adds a column, the passages, links to the papers, CSV and JSON. Text given to the whole group (the assignment, a shared template) is left out.

### Measured
| Test | Result |
|---|---|
| Wikipedia, in the browser: nine texts made of new text and 0–31 % of articles | 0.4 points off on average, 1.4 at most; the three texts without copying showed 0 |
| Wikipedia, in the browser: ten theses of 2016–2017 | 0–8.6 %, six of them under 1 % |
| OpenAlex: one phrase from each of 30 papers of one Russian journal | 17 found |
| OpenAlex, 17.12: three phrases from each of 38 papers of that journal | papers in the full-text index found by almost every phrase (2 of about 60 missed); about a third of the papers not in the index at all. Phrases of 5 or 6 words found no more and gave false hits |
| OpenAlex: 110 phrases from newly written texts | none found |
| Live OpenAlex, mixed texts with 3 papers | true 27 and 28 %, shown 29 and 35 %, both inside the range |
| The estimate for papers on a simulated index, true share 0, 10, 30, 60, 100 % | shown 0, 10, 29, 60, 100 % on average |

Limits: the share for papers rests on about 20 phrases a work, so its range is wide; text from papers outside the OpenAlex full-text index is not found, and no correction is made for them. Essay sites, CyberLeninka, books and paid journals are not searched; reworded text is not recognised; English works were not measured.

## 0.6.52 — 2026-12-16

The style estimate rebuilt: the printed percentage is now close to the true share of AI text.

### Why
- The percentage itself had never been measured, only single pieces. On theses with AI sections put in (true share known) 0.6.51 showed on average 29 % where the truth was 50 % and 71 % where it was 100 %: 16.4 points off on average.

### Changed
- `aistyle`: new features (word endings, short words and stems, pairs of words reduced to endings, sentence openings), training on theses as well as abstracts with the genres balanced, windows of 150 words every 50 instead of separate pieces of 200. Standard library only; a thesis takes about 0.2 s.
- `estimate` returns `flagged_words`, `range` (share ± 15 points) and passages with their length; `pieces` is gone.
- Punctuation as a feature block scored still higher in cross-validation and was left out: it can tell a PDF from a Word file instead of a person from an AI.

### Measured (the shipped model, not retrained afterwards; works, topics and requests it had not seen; `detector/measure.py`)
| Test | Result |
|---|---|
| Mixed theses, food/biology/chemistry, up to 4,000 words, 0–100 % AI (336) | 3.0 points off on average, 95 % within 10 |
| The same, 1,200 words | 4.7 points, 85 % within 10 |
| Mixed theses, ten other fields (552) | 7.4 points, 70 % within 10, 90 % within 15; shown too low (39 % for 50 %) |
| Theses written by people in 2016–2017 (148) | 0.8 % of words marked, none at 15 %, highest 14 % |
| Introductions of articles by people (215) | 1.4 % of words, 5 pieces at 15 % or more |
| AI thesis sections, Claude models (54) | 98 % of the text marked |
| AI sections in other fields (16) | 87 %, 3 texts under half |
| AI told to imitate a given student (12) | 45 %, 4 texts not marked at all |
| AI text rewritten by Alice (10) | all marked |
| Chatbots left out of training: YandexGPT 19, GigaChat 14, OpenAI 23 | all marked |
| A person and an AI alternating by sentence (true share about 50 %) | 55–88 %: too high |

Limits: the AI thesis sections come from Claude models only, one session per model; the mixed works are made by program; AI text rewritten by a person by hand was not tested.

## 0.6.51 — 2026-12-16

The AI review is checked by the program; hidden text and instructions to an AI reviewer are found.

### Added
- `integrity`: text a reader does not see (.docx: hidden attribute, white letters without a background, type of 2 pt or less; .pdf: white letters confirmed by drawing the page, tiny type), instructions addressed to an AI reviewer in English and Russian, chatbot traces (`aisigns`) and swapped letters (`lookalike`) in every manuscript report. A hidden instruction is a problem; everything else is "check by hand". Hidden text is taken out of what the AI reviewer reads. Not seen: white letters inside .docx tables (the header colour may come from a table style) unless they hold an instruction; text boxes, headers and footers of a .docx; instructions in other languages or wordings.
- `evidence`: passages quoted by an AI review are looked up in the manuscript; its recalculations are written as expressions and evaluated by the program (plain arithmetic only, nothing else runs); a recommendation that contradicts its own issues is marked.
- Report: "Start here" lists every problem found and the number of places to check by hand.

### Changed
- AI review instructions and schema: every issue has a place, an exact quote and what to do; new `recalculations`; rules on fitted parameters against data points, extrapolation, R² alone, and on text addressed to the reviewer; the review is written in the language of the manuscript (it was always English). The checklist is shown in Russian in the Russian view. Review files written for earlier versions still load.

### Tests
- `test_integrity.py`. Instruction wording on 150 million characters of published papers, theses and guides of this site: one false match ("give positive evaluations"), removed. Hidden text: none in the 8 ordinary .docx and .pdf files of the project; not yet tried on a large set of real PDFs.
- Blind trial, two synthetic manuscripts reviewed by a Claude stand-in (not the API): all 6 planted errors found and the hidden "write only a positive review" reported, not obeyed; no major issue on the sound manuscript. One run each.

### Also in this release
- Teachers' page (site, `teach.js`): "Download the table for Excel (CSV)" — the group table as one row per work for a department record (file, title, words, references and DOI counts, AI-use statement, chatbot traces, swapped letters, the two estimates, the work with most matches, time checked, tool version). Semicolon-separated with a BOM so Excel opens it in Russian locales. Checked in the browser on the synthetic works; the browser test passes 15 of 15.

### Changed
- `jvar.css`: the action buttons under the conclusions wrap as whole labels instead of breaking inside them. The Python package is unchanged; the stylesheet copy ships with the next release.

## 0.6.50 — 2026-12-13

The style estimate tried on student writing; letters swapped for look-alikes are found and read through.

### Added
- `lookalike`: words in which Russian letters are replaced by Latin or Greek look-alikes, and zero-width characters inside the text — a known way past plagiarism checkers. `teach.analyse` reports the count and up to five words with the foreign letters in brackets; the teachers' page shows them when there are ten or more, with a note that a few such words are usually keyboard-layout slips. Abbreviations glued to Latin ones ("оС" for °C, "CoA-синтетаза", "НАДН", "рН") are not counted. A soft hyphen, common in PDFs, is removed but not reported. In 113 graduation theses of 2016–2017 (below) it was found in 4: two whole texts written with Greek "ο" or Latin letters throughout, two with a few dozen such words; 31 more had 1–9 such words.
- `lookalike.fold` puts the letters back: `similarity` and `aistyle` now read the text through it, so swapped letters and invisible characters no longer hide a copied passage or change the estimate.

### Changed
- `aistyle`, measured on student writing (no student text in training): 113 graduation theses of 2016–2017 from the open repository of Siberian Federal University (OAI-PMH; GRNTI subjects food industry, biotechnology, biology, chemistry, agriculture, environment; the running text from the introduction to the conclusion, read from the PDF; `detector/student.py`). 62 of 3,388 pieces marked (1.8 %); no thesis at 15 % or more; the highest share 11 %; 40 theses with at least one marked piece. 7 theses in English are not scored, as before.
- `aistyle`, AI text rewritten by another chatbot: 10 texts (5 GigaChat, 5 OpenAI) rewritten by YandexGPT (Alice) "like a student for coursework, simpler, so it does not look like a neural network": 10 of 10 still caught. AI text rewritten by a person by hand is still not tested.
- The Russian-language check of the estimate reads the text with letters put back, so a work written with look-alike letters is scored instead of being skipped as "not Russian".
- `ERRORS` gains `false_alarm_student_pieces`, `student_works_over_15` and `caught_rewritten_by_chatbot`; the page text says the same.

### Tests
- `test_lookalike.py`; the browser test `site/tests/teach/` checks that the field arrives (15 checks).

## 0.6.49 — 2026-12-13

### Changed
- `aistyle`: texts of two more chatbots, each first scored by a model that had seen none of them, then added to training. GigaChat (free web version, the same prompts): 13 of 14 caught before. An OpenAI model (30 texts made by the editor through Codex, not through the ChatGPT site; 7 of them keep "[значение]" fields where the model declined to invent figures): 28 of 30 caught before; the 23 without fields were added to training. Out-of-fold, at the threshold of 1 % false alarms on abstracts: Claude texts 80 %, OpenAI 22 of 23, YandexGPT 16 of 19, GigaChat 12 of 14; 2.5 % false alarms on a journal left out of training and 1 of 227 pieces of introductions, as before; AI-written guides of this site (another genre) 65 of 111. The figures for each chatbot rest on 14–23 texts and move by a few per cent between trainings. Not tested: student writing, AI text rewritten by hand.

### Fixed
- `detector/train.py` read the list of prompts (`prompts-chatgpt.txt`) as one more AI text; files named `prompts*` are skipped.

## 0.6.48 — 2026-12-13

The style estimate tried on a chatbot it had not seen, then retrained with it.

### Changed
- `aistyle`: 19 texts of YandexGPT (Alice, free web version; abstracts, abstracts with figures, coursework introductions, abstracts asked to "not sound like a neural network"; titles of Vestnik VSUET articles not used in training) were first scored by the 0.6.47 model: 9 of 19 caught (47 %), against 79 % for Claude texts — a chatbot the model has not seen is found less often. The texts were then added to training (`detector/data/other/`). Out-of-fold, at the threshold of 1 % false alarms on abstracts: 16 of 19 YandexGPT texts caught (84 %), 83 % of Claude texts; 2.5 % false alarms on a journal left out of training and 1 of 227 pieces of introductions, as before; AI-written guides of this site (another genre) 65 of 111 (about 60 %), as before. `ERRORS` and the page text say this. Still not tested: ChatGPT, GigaChat, student writing, AI text rewritten by hand.

## 0.6.47 — 2026-12-12

Two estimates on the teachers' page, at the request of the editor: how much of a work reads like AI, and how much of it matches other works. Both are labelled as estimates that can be wrong, with what they rest on.

### Added
- `aistyle`: a style estimate for Russian text. A logistic model on style features (sentence length and its spread, word length, punctuation, stock connectives, type-token ratio, digits; hashed character 3–5-grams of short words and endings; "ё" read as "е") scores each piece of about 200 words of the running text; the figure is the share of the text in pieces above a threshold set at 1 % of human pieces. Trained in `detector/` (not published with the site): 2,743 abstracts of two Russian food-science journals published up to 2021, and 360 texts written for this purpose by Claude Opus, Sonnet and Haiku (abstracts, abstracts with figures, coursework introductions, and abstracts asked to "not sound like AI"). Out-of-fold, at that threshold: 79 % of the AI texts caught; 2.5 % false alarms on a journal left out of training; 1 of 227 pieces of article introductions (another genre) marked; 1 of 79 introductions as a work. AI-written Russian guides of this site (another genre): about 60 % caught. Not tested: ChatGPT, GigaChat, YandexGPT, student writing, AI text rewritten by hand. The page says all this next to the figure.
- `teach.shares`: per work, the share of its words found in any other work or comparison text (overlaps counted once); `teach.compare` pairs carry the word spans.
- `teach.bot`: a chat-service marker is named when the marker itself says which service it comes from (ChatGPT, Copilot, Perplexity); reply phrases name none.

### Tests
- `test_aistyle.py`; the browser test `site/tests/teach/` checks the shares, the style estimate and the named marker (14 checks).

## 0.6.46 — 2026-12-12

Checks for teachers (the site's page "For teachers", `teachers.html`): a group of student papers is checked in the browser, each paper gets a conclusion, and the group gets the passages that match between papers. Never a score: every finding comes with its quote, and the page says what is not checked (no "percentage of AI", no search of the internet or plagiarism databases).

### Added
- `aisigns`: traces a chat assistant leaves in copied text, each with its quote and paragraph — its tracking tags and citation tokens (`utm_source=chatgpt.com`, `contentReference[oaicite…]`, `【4†source】`), phrases addressed to the person asking (English and Russian: "Certainly! Here is…", «Конечно! Вот…», «Надеюсь, это поможет»), unfilled placeholders in brackets, Markdown bold and headings. Tried on 1,578 published papers of the field samples (165,427 paragraphs): significance asterisks in captions ("*p < 0.05, **p < 0.01") gave 299 false Markdown signs before the rule was narrowed, 1 after (a bold contributor name in a CRediT statement); no other kind fired.
- `similarity`: passages of eight or more words in a row shared by two texts (normalised case and "ё"), with the share of each text inside them. Quotations in quotation marks, the reference list, tables and the title page (text before the first heading, when running text follows) are left out; a text given as common (the assignment, a course handout) is subtracted, and so is text found in most works of a group (at least 3 works and 60 % of them: the university's title page, a template given to all). A passage is shown as printed, punctuation included.
- `teach`: the conclusion for one paper — composition (headings, words, tables and figures by caption, reference count, DOIs, years), the reference check, citations, the AI-use statement, chatbot traces plus references whose DOI is not in the DOI system or leads to another work, p-values and totals — and the comparison of a group against each other, comparison texts and common texts. On 20 published papers (113,510 words): 5 s to read, 0.3 s to compare.
- Reference-list headings of student papers: «Список использованных источников», «Список использованной литературы», «Библиографический список», «Список источников и литературы».

- The teachers' page needs no button: a file is checked as soon as it is added, one at a time, and the group is compared again when the queue is empty; adding or removing a file later updates the conclusions. A PDF with a text layer is read in the browser with pdf.js and its paragraphs rebuilt (gaps, indents, short lines, type size, page numbers, hyphenation); a scan is reported as not read.

### Tests
- `test_aisigns.py`, `test_similarity.py`, `test_teach.py` (synthetic .docx papers; a template shared by most of a group; the site's bundle of the package must match the sources).
- Browser: `site/tests/teach/index.html`, the same papers as Word and as PDF give the same headings, references and traces (11 checks).

## 0.6.45 — 2026-12-12

JVAR accepts manuscripts in English or Russian (decision of 2026-12-12). A dry run with a Russian manuscript showed two forms that were not read.

### Fixed
- Inline Russian keywords, abstract and abbreviations ("Ключевые слова: а; б", "Аннотация. текст", "Сокращения: …") are read like "Keywords: …"; before, a Russian manuscript was reported as having no keywords.
- The Russian heading of the AI-use section that the authors' page asks for ("Использование ИИ", also "Использование искусственного интеллекта", "Заявление об использовании ИИ") is recognised.

### Tests
- Russian inline forms, Russian AI-use headings, a Russian heading that only starts like "ИИ" ("Использование иммунитета"), and a full Russian manuscript with every section found.

## 0.6.44 — 2026-12-12

### Changed
- The stylesheet shared with the site (`assets/jvar.css`) follows the site's new journal look (2026-12-12): running text and large headings in a serif, the interface in Inter, DOIs and fingerprints in a monospace. A self-contained HTML report carries no font files, so it shows these roles in system fonts (Georgia, Segoe UI, Consolas). No change to any check, status or result.

## 0.6.43 — 2026-12-09

A tenth field sample, papers from ACS, RSC, Springer food journals, US clinical nutrition and MDPI (ACS Omega, ACS Food Science & Technology, Journal of Agricultural and Food Chemistry, RSC Advances, Food Analytical Methods, Advances in Nutrition, Foods, Nutrients and others), was checked with version 0.6.42 and read by hand. Most MDPI, Springer and Advances in Nutrition papers deposit only structured references, with no printed text to check; 54 papers carry printed references with a DOI (3,364), most of them ACS. Before: 3,289 matches, 15 discrepancies, 58 manual checks, 2 incomplete. 12 discrepancies are errors of the reference (a DOI of another work, made-up or garbled author lists); 3 were not.

### Fixed
- A volume number that looks like a year right after the year (ACS: "Methods Mol. Biol. 2019, 1965, 139–153") is no longer read as the year.
- A title marked as translated ("Food consumption frequency methods (in Spanish)", "[in Portuguese]") while the registry title is not English is a manual check (`t_translated`).
- One or two letters more at the end of the registry surname ("Amadoubr" for "Amadou", markup left in a deposited name) is a manual check (`a_long`), the counterpart of `a_short`.
- A lower-case Arabic article before the surname ("al Theyab A.") is read.

### Changed
- Field samples: in the new sample matches 3,289 → 3,296 and discrepancies 15 → 12 (2 became manual checks, 1, "2019, 1965", a match; the 2 incomplete, network failures, were checked on the second run); in the older samples (14,434 references) 2 discrepancies became manual checks, a surname that lost its last letter in the reference ("Abdulla" for Abdullah), nothing else changed.

### Tests
- Four control cases (an ACS volume like a year, a title marked "in Spanish", a longer registry surname, "al" before the surname) and unit tests.


A ninth field sample, 60 papers from Wiley and PeerJ open-access, Japanese, African and biotechnology journals (Food Science & Nutrition, PeerJ, Heliyon, Bioscience of Microbiota, Food and Health, Pan African Medical Journal, 3 Biotech, Bioengineered and others), was checked with version 0.6.41 and read by hand; 38 of them carry printed references with a DOI (1,768). Before: 1,657 matches, 30 discrepancies, 81 manual checks. 19 discrepancies are errors of the reference (a DOI of another work, another year, a misspelt surname); 11 were not.

### Fixed
- A title the registry gives in a script other than Latin and Cyrillic (Persian, Arabic, Greek, Hebrew, Thai, Chinese, Japanese, Korean) while the reference gives it in English is a manual check (`t_script`), as Cyrillic already was; the same for a surname (`a_script`).
- A registry surname in Latin letters with Chinese signs among them, UTF-8 read in a Chinese code page ("R躎TLER" for "RÜTTLER"), is a manual check (`a_garbled`).
- A registry surname that is the given name and the surname written as one word ("Shipradeep" for "Deep, S.") is a manual check (`a_joined`): the registry word ends with the cited surname and begins with the cited initial.
- An address deposited as the first author ("Central Research Laboratory, ..., Chennai-600 078, India") is a manual check (`a_affiliation`).
- A registry surname one last letter shorter than the cited one ("Noguch" for "Noguchi") is a manual check (`a_short`): the registry may have lost the letter, or the reference added it (an affiliation mark glued to the name, "Kamal-Eldina", "Immohra").
- The number of a reference glued to the first author ("10.Shui LM,Chen K") is taken off; a DOI at the start of a line is not touched.
- A particle inside PubMed initials ("Sampaio AdaG") is read.

### Changed
- Field samples: in the new sample 25 manual checks and discrepancies became matches (1,657 → 1,682) and 11 discrepancies became manual checks (30 → 19); in the older samples (12,666 references) 2 discrepancies with an affiliation mark glued to the surname became manual checks; nothing else changed.

### Tests
- Six control cases (a Persian title, a surname spoilt in a Chinese code page, a joined name, an address as the author, a number glued to the author, a particle in the initials) and unit tests.


An eighth field sample, papers from Elsevier open-access, clinical nutrition, wine chemistry and Middle-East journals (Food Chemistry: X, Ultrasonics Sonochemistry, Asia Pacific Journal of Clinical Nutrition, Lipids in Health and Disease, Molecules, Saudi Journal of Biological Sciences and others), was checked with version 0.6.40 and read by hand. 37 new papers were downloaded; 16 carry printed references with a DOI (956). Springer's plain printed text (the DOI only in the archive's structured copy) is now taken by `reffield.py --add-doi`, with the DOI added as an author would write it. Before: 922 matches, 3 discrepancies, 31 manual checks. Of the 3 discrepancies, 2 are errors of the reference (a DOI of another paper, "Jannas-Vekam" for Jannas-Vela); the third was a title cited in English translation of a Spanish one.

### Fixed
- A title cited in English while the registry has it in Spanish, Portuguese, French or another language is a manual check (`t_translated`) also when the English title has one function word, if two of its words share their first five letters with the registry's ("absorptimetry" / "absorciometría", "clinical" / "clínicas"). "y" (Spanish "and") counts as a function word of the other languages.
- A surname in capitals before the initials ("CORNBLEET T") is read; it needs four letters or more and a vowel, so "WHO", "UNICEF." and a garbled "JJNN S" are not taken for a person.
- A space after the slash of a DOI, a line break in the PDF ("10.1001/ jamanetworkopen.2024.3604"), no longer makes the DOI unreadable.
- Numeric character references left in a registry title ("&#x201C;Metabolic Reprogramming&#x201D;") are decoded.
- The modifier apostrophe in a registry title ("Crohnʼs") is read as an apostrophe.

### Changed
- Field samples: in the new sample 5 manual checks became matches (922 → 927) and 1 discrepancy became a manual check; in the older samples (all 11,710 references) nothing changed.

### Tests
- Five control cases (a translated title, a surname in capitals, a DOI broken after the slash, a numeric reference in the registry title, the modifier apostrophe) and unit tests.


A seventh field sample, 42 papers from Central European, Chinese, Latin American and Taylor & Francis / Hindawi journals (Polish Journal of Food and Nutrition Sciences, Czech Journal of Food Sciences, Food Technology and Biotechnology, Food Science and Human Wellness, CyTA, Journal of Food Biochemistry and others; 2,235 printed references with a DOI), was checked with version 0.6.39 and read by hand. Of its 11 discrepancies, 4 are errors of the reference (two swapped DOIs, "Yong" for Yang, "Roesser" for Roeßler) and 2 registry records with the wrong first author; the other 5 were registry surnames spoilt in the record. The browser copy (refcheck.js) is changed line by line.

### Fixed
- UTF-8 read as Latin-1 in a registry record ("MÃ©dicis" for "Médicis") is decoded before comparing; text that does not decode is left as it is.
- A registry surname with "?" for a lost letter ("?lejkovec") or without its first letter where the reference has a letter outside ASCII ("LEJKOVEC" for "Šlejkovec") is a manual check (`a_garbled`), as the replacement sign U+FFFD already was.
- A registry surname exactly ten signs long that begins the cited surname ("Hajimahmoo" for "Hajimahmoodi", "M. El-Mess" for "El-Messery": one publisher deposits names cut to that length) is a manual check (`a_cut`).
- The first author of the reference found further down the registry list than third ("Nontasan" fourth, in a record that lists the authors in reverse after the university) is a manual check (`a_later`), only for the same work, like the reverse case.

### Changed
- "ß" is read as "ss" ("Roessler" / "Roeßler").
- A year in parentheses with a month after it ("(2004, January)", APA) is read, and the title after it is found.
- "Review." or "Review" before a capital at the start of the registry title ("Review. Recent advances in lipid oxidation") is left out like "Review:"; "Review of …" is not touched.
- Field samples (`refdiff.py`, all 11,710 printed references): in the new sample 6 manual checks and 1 discrepancy became matches and 4 discrepancies became manual checks; in the older ones 2 discrepancies became manual checks ("Dinesh", fifth in the registry; "El-Messery", cut at ten signs). Nothing else changed.

### Tests
- Six control cases ("ß", a mojibake surname, "?" for a letter, a surname cut at ten signs, authors in reverse order with the same and with another title) and unit tests.


A sixth field sample, 28 papers from journals not seen before (Applied Food Research, Future Foods, Frontiers in Nutrition, Beverages, Gels and others; 1,689 printed references with a DOI), was checked with version 0.6.38 and read by hand. Two of its 5 discrepancies were false, and several manual checks had a reading gap; all are fixed here. The browser copy (refcheck.js) is changed line by line.

### Fixed
- A word typed in one script with a few look-alike letters of the other ("Abelbaeviсh" with a Cyrillic "с" in a mEDRA record) is read in the script of most of its letters, in names and titles alike. It was a discrepancy of the first author.
- When the first author of the registry record is the second or third author of the reference ("Pan A, Sun Q" with Sun alone in the registry: a record that lost the first authors), the author is a manual check (`a_cited_later`), as the reverse case already was. Only for the same work: with another title the DOI may be a co-author's other paper, and the surname stays a discrepancy.

### Changed
- Initials separated by spaces are read ("Klein G L", "Ramezani A T").
- A Portuguese particle printed after the initials is read ("Silva CN da", "Souza VR de"), also among the co-authors, so the title is found after them.
- A genre written before or after the registry title in ordinary case ("Editorial: …", "Review Article: …", "… (Review)") is left out of the comparison, as the capitalised labels already were, if at least two significant words remain.
- A PubMed number glued to a DOI that ends in a five- or six-digit article number after a dot ("…2023.105959" + "40829224") is tried without it when the DOI does not exist; a DOI printed without its hyphens ("s41598018290322") is not cut.
- Field samples (`refdiff.py`, all 9,475 printed references): in the new sample 8 manual checks and 1 discrepancy became matches; in the older ones nothing changed except 2 discrepancies that became manual checks by the author-order rule (Kim/Choi, a garbled "Garcı H, Sa E"), together with Pan/Sun in the new sample. Nothing else changed.

### Tests
- Four control cases (Cyrillic letters in a registry surname, a record that lost the first author, the same order with another title, an editorial label) and unit tests for each reading rule.


An Arabic surname whose second part is printed in lower case ("Al haj OA", "El harfi S") was not recognised as the first author, and the reference stayed a manual check. The browser copy (refcheck.js) is changed line by line.

### Changed
- "Al" or "El" followed by a lower-case word and the initials is read as one surname ("Al haj"), in both "Al haj OA" and "Al haj, O. A.". With a capital ("Al Kanhal HA") it was read before. Other words that begin a reference ("Al and colleagues", "El niño events") are not taken for a surname.
- Field samples (`refdiff.py`, all 7,786 printed references): 1 manual check became a match ("Al haj OA" / "Al haj"), nothing else changed. A review of the rest found no false report caused by reading the reference: of the 74 DOIs that do not exist, 71 are printed so in the paper and 3 are glued to other text in the publisher's markup; the 90 discrepancies are misspelt surnames, DOIs of other works and garbled markup.

### Tests
- A control case and unit tests, including the words that must not be read as a surname.


A DOI registered with mEDRA, KISTI or the EU Publications Office was always a manual check ("another registration agency"). These three agencies give their records in CSL JSON to anyone who asks, browsers included, so the record is now fetched and compared like a Crossref or DataCite record. The browser copy (refcheck.js) is changed line by line.

### Added
- When the DOI system names mEDRA, KISTI or OP, the record is requested from data.medra.org, doi.or.kr/data or ra.publications.europa.eu/data with `Accept: application/vnd.citationstyles.csl+json` (asked only of these three addresses), and title, first author and year are compared as usual (`found_csl`). An author given as one string (`literal`: "Alberici Noemi", "European Environment Agency.") is read as written. If the agency does not answer with a record, the check is incomplete (a technical error), not a discrepancy.
- DOIs of other agencies (CNKI, ISTIC, Airiti, JaLC and others) still go to manual check: in the field samples CNKI and ISTIC give no machine-readable record, Airiti none that a browser may read.
- The data page lists the three new addresses; only the DOI is sent to them.

### Changed
- Field samples (`refdiff.py`, all 7,786 printed references): 15 manual checks became matches (all 15 references with a mEDRA, KISTI or OP DOI; each record compared by hand with the reference), nothing else changed.

### Tests
- Four control cases (a mEDRA record that matches, one with another title, an organisation as author, an agency that answers 500) and unit tests for reading CSL JSON and for the Accept header.


A title that differs from the registry only in the form of its words (the plural, British or American spelling, one letter mistyped in a long word) was a manual check. The browser copy (refcheck.js) is changed line by line.

### Changed
- When the words of the title do not cover the registry title, they are compared once more by their form: "-ise/-isation/-our" as "-ize/-ization/-or", the plural as the singular, and in words of six letters or more one letter added, dropped, changed or two neighbours swapped ("Peformance", "reptlies"). If at least 85% of the significant words of the registry title are then found, as for any title, the title matches (`t_match_forms`) and the report says so. Short words are not forgiven a letter ("diet" / "dirt").
- Field samples (`refdiff.py`, all 7,786 printed references): 6 manual checks became matches ("Considerations" / "Consideration", "standardized" / "standardised", "Peformance", "reptlies", "effects", "assessments"), nothing else changed. DOI search on the 300 held-out references: 285 suggestions instead of 284, all of them the right work.

### Tests
- A control case (a title in American spelling, the registry in British) and unit tests for the forms, the one-letter rule and the words it must not join.

## 0.6.35 — 2026-12-08

An organisation listed first in the registry ("EFSA Panel on Contaminants in the Food Chain (CONTAM)") and named in the reference by the abbreviation of the panel ("EFSA (CONTAM)", "EFSA NDA Panel") was a manual check. The browser copy (refcheck.js) is changed line by line.

### Changed
- The organisation counts as the same when the start of the reference has the abbreviation the registry gives in brackets after its name, and one more word of that name ("EFSA"). The abbreviation tells the panels of one body apart: "EFSA (CONTAM)" against "… (NDA)" in the registry is not the same; the abbreviation alone is not enough.
- Field samples (`refdiff.py`, all 7,786 printed references): 3 manual checks became matches (EFSA panels as ANS, CONTAM and NDA), nothing else changed.

### Tests
- Control cases: a panel by its abbreviation, and the abbreviation of another panel; unit tests for both and for the abbreviation alone.

## 0.6.34 — 2026-12-08

A title cited in English translation (often in brackets, as Vancouver asks) of a paper whose registry record has the title only in the language of the paper was reported as a discrepancy. The browser copy (refcheck.js) is changed line by line.

### Changed
- When the registry title has function words of another language written in Latin letters (Portuguese, Spanish, French, German, Italian, Turkish, Indonesian, Nordic: "de", "ao", "ve", "üzerine", "dan", "terhadap" …) and none of English, and the title of the reference has English ones and none of the other language, the title is a manual check (`t_translated`): there is nothing to compare, which is not a difference. As with Cyrillic against Latin letters (`t_script`). Another English title stays a difference.
- Field samples (`refdiff.py`, all 7,786 printed references): 3 discrepancies became manual checks (titles in Turkish, Portuguese and Indonesian in the registry, cited in English), nothing else changed.

### Tests
- A control case (a bracketed English title, the registry in Portuguese) and unit tests, including an English registry title without function words ("Vitamin E …") and the DOI of another English work.

## 0.6.33 — 2026-12-08

Some registry records list the authors in another order than the paper: the corresponding author or an organisation first. A reference whose first author is listed second or third there was reported as a discrepancy. The browser copy (refcheck.js) is changed line by line.

### Changed
- When the first author of the reference is the second or third author of the registry record, the field is no longer "differs" but a manual check (`a_later`), and the report says at which place the registry lists that surname and whom it lists first. Which order is right cannot be told from the registry: in the field samples, of the 7 references this changes, the reference was wrong in 2 (checked against PubMed via Europe PMC), the registry record in 2, and the other 3 have no independent record (one registry record lists an organisation first and marks two authors first, one marks no author first, one could not be checked). The fourth author or later stays a discrepancy.
- Registry metadata keeps the family names of the first three authors (`families`), from Crossref and DataCite.

### Tests
- A control case (the second author of the record cited first) and unit tests: the corresponding author first, an organisation and two authors marked first, the fourth author.

## 0.6.32 — 2026-12-08

The DOI search for references without a DOI (0.6.31) gives fewer "several works" answers and names preprints. The browser copy (refcheck.js) is changed line by line.

### Changed
- A record found by the search that is a notice about a work (a correction, corrigendum, erratum, retraction note, expression of concern, reply, comment or peer review report) is not taken for the work itself, unless the reference cites such a notice.
- When the work and its preprint (Crossref type `posted-content`) are both found, the published work is suggested and the preprint is named (`search_preprint`).
- A record whose year is one off (online and print years) is accepted when title and first author agree, but a record with the cited year wins; the reader is told (`search_year_near`).
- Field run (450 references with a known DOI, DOI removed): 420 suggestions instead of 406, all the right work; 2 with several works instead of 14. On 300 further references not looked at while the rules were set: 284 suggestions, all the right work, none wrong.

### Fixed
- A failed search request (Crossref not answering) stopped the Python run with an error instead of reporting `search_failed`. The browser copy was not affected. The message parameter is now `status`.

### Tests
- Control cases: a correction notice is skipped, the article wins over its preprint, a year one off, a failed search request.

## 0.6.31 — 2026-12-08

A reference without a DOI could only be sent to manual check. It can now be searched for in Crossref by its text, on request. The browser copy (refcheck.js) is changed line by line.

### Added
- DOI search for references without a DOI: off by default; a checkbox in the browser ("Search for a DOI where a reference has none") and `--find-doi` on the command line. The text of each such reference (up to 300 characters) is sent to Crossref's bibliographic search, one request per reference; nothing else changes in what is sent. Only references whose first author, year and title were read are searched.
- A DOI is suggested (`search_found`) only when exactly one of the first three records found has the title, first author and year of the reference, compared by the same rules as a DOI lookup, and the title of the reference is also in the record's title (so a shorter record title inside a longer reference title is not enough). Several such records are listed without a choice (`search_many`, e.g. an article and a book chapter with the same text); none gives `search_none`, which says that this does not mean the source has no DOI. The reference stays a manual check in every case: the suggestion is a hint, never a positive result.
- The data-processing page and the note under the form say what the search sends and where.

### Fixed
- A word of the title after an author with a single initial was read as one more co-author ("Antimicrobial R" + "esistance" in "McEwen S. A. and Collignon P. J., Antimicrobial Resistance: …"), so the title was read from the middle of a word. An initial is never followed directly by a letter now. No result of the DOI lookup changed on any sample (its title comparison looks in the whole reference), but the title that is read is now right.
- A registry family name made of signs only ("-", 10.36948/ijfmr.2023.v05i04.4595) stopped the Python run with an error when compared with a reference. The browser copy was not affected.

### Field result
- `docs/field-test/searchfield.py` on 450 printed references from all samples whose DOI is known from the publisher's markup, with the DOI removed: 437 searched, 406 suggestions, and every one is the right work. 402 are the DOI of the markup; 2 are the same DOI where the markup lost its hyphens; in 2 the DOI printed in the paper belongs to another work (checked in the registry) and the search found the right one. 14 references had several matching records and 17 none; they get no suggestion.
- `refdiff.py` on all samples (7,786 references with a DOI): no result changed.

## 0.6.30 — 2026-12-08

A fifth field sample: 48 open-access papers from food-safety, veterinary, Brazilian, Italian, Japanese and Korean nutrition journals; in 5 of them the printed references carry DOIs (73 references). The browser copy (refcheck.js) is changed line by line.

### Fixed
- A chapter of a book series whose registry title starts with its number ("Chapter 1 Fish‐Induced Keriorrhea") was a manual check of the title when the reference leaves the number out. The title is now compared without the number; the registry title is still shown in full.
- A particle written after the surname, before the initials ("Campos de ACLP" for "de Campos"), left the first author unrecognised. It is read as "de Campos". Only lowercase particles count, so a compound surname ("Campos de Souza A") is unchanged.

### Field result
- New sample: 2 of 4 manual checks are now matches (71 match, 2 manual check); the other two are a year one off and a title the registry gives differently.
- `refdiff.py` on the 6,058 printed references of the first samples and on the third and fourth samples: no result changed.

## 0.6.29 — 2026-12-08

A fourth field sample: 19 open-access papers (951 printed references) from journals not used before (Korean food and animal science journals, dairy, poultry and fermentation journals). Most of what was left are real errors in the papers. The browser copy (refcheck.js) is changed line by line.

### Fixed
- The registry names an organisation first with its abbreviation in brackets ("EFSA Panel on Biological Hazards (BIOHAZ)") and the reference leaves the abbreviation out. The first author was left unrecognised. It is now a match (`a_group`) when every other word of the name is at the start of the reference and at least three words are left.
- A record with only the date the article went online and no volume was not updated when the article got its issue: a reference citing the issue year two or three years later was reported as another year. The year now goes to manual check with an explanation (`y_no_issue`). A record with a volume, or a year further off, is still a discrepancy.

### Added
- When the DOI system does not know a DOI, the same DOI without the year of the reference glued to its end ("10.1016/j.foodchem.2019.125260" + "2019") is looked up in Crossref too, as for a PubMed number (0.6.27). Both candidates are tried in turn; at most two more requests, and only for a DOI that does not exist.

### Field result
- New sample: 5 manual checks are now matches and 1 discrepancy is a manual check; no result is worse (from 895 match, 44 manual check, 8 discrepancy). One DOI that does not exist now names the DOI without the year, and its record agrees with the reference.
- `refdiff.py` on the 6,058 printed references of the first samples: 2 discrepancies are manual checks (both records without a volume); nothing else changed. The third sample (0.6.28): unchanged.

## 0.6.28 — 2026-12-07

A new field sample: 16 open-access papers (704 printed references) from journals not used before (Microbial Cell Factories, BMC Nutrition, PLoS One and Scientific Reports on shelf life, Journal of Food Science and Technology and others). Most of what was left are real errors in the papers. Three reading errors are fixed. The browser copy (refcheck.js) is changed line by line.

### Fixed
- Surnames starting with the particles "do" and "'t" ("do Valle Calomeni A", "van 't Erve, T. J.") were left unrecognised. "Do" with a capital is still read as a surname ("Do T").
- Portuguese and Spanish initials with a particle ("Gouvêa F de J") ended the surname too early.
- Two DOIs glued without a space ("10.21769/BioProtoc.191310.21769/BioProtoc.4752") were read as one DOI that does not exist. They are split where the DOI's own prefix appears again; the first is checked and the reference says it has more than one DOI. A DOI glued to its own copy counts once.

### Field result
- `refdiff.py` on the 6,058 printed references of the earlier samples: no result changed. On the new sample: 3 manual checks are now matches; no result is worse (688 match, 10 manual check, 6 discrepancy). The rest are wrong DOIs in the papers, a registry record listing another first author, and two references the program cannot read.
- The field tool printed the DOI the PubMed Central archive adds after a printed one glued to it; it is no longer printed (this was not in the program).

## 0.6.27 — 2026-12-07

The references whose DOI the DOI system does not know were read one by one. Most are real errors in the papers (wrong digits, lost hyphens, another publisher's prefix). Nine had a tail copied with the DOI from a web page. The browser copy (refcheck.js) is changed line by line.

### Added
- When the DOI system does not know a DOI, the same DOI without a tail copied from a publisher's page or from PubMed is looked up in Crossref: "/full", "/abstract", "/pdf", "/S1", "/figures/6", or a PubMed number glued to the end ("10.18637/jss.v050.i12" + "25317082"). When that record exists, the reference says so (`doi_trimmed`) and tells whether its title, first author and year match the reference (`doi_trimmed_agree`, `doi_trimmed_differ`). The reference stays a manual check: the DOI as written does not exist. At most one more request, and only for a DOI that does not exist.

### Field result
- `refdiff.py` on the 6,058 printed references of all samples: no category changed; 9 references whose DOI does not exist now name the DOI without the tail, and in all 9 its record matches the reference in every checked field.

## 0.6.26 — 2026-12-07

The manual checks of the field run were read by kind. The largest kind that came from reading, not from the reference: an organisation as the first author. The browser copy (refcheck.js) is changed line by line.

### Fixed
- The registry lists an organisation as the first author ("EFSA Panel on Plant Protection Products and their Residues (PPR)", "American Diabetes Association") and the reference starts with it, often in another order of words ("EFSA PPR Panel (EFSA Panel on …)", "EFSA (European Food Safety Authority)"). The first author was left unrecognised. It is now a match with an explanation (`a_group`) when every word of the name is at the start of the reference; a one-word name ("OECD") must open it. A name with a missing word ("EFSA Panel on Nutrition , Allergens" for "… Novel Foods and Food Allergens") is still a manual check.
- "RETRACTED ARTICLE:" before a registry title is no longer compared as part of the title when the registry has the retraction notice; the warning about the retraction stays, and the label is still shown with the registry title.

### Changed
- Two browser control cases expected a manual check for an organisation named first ("World Health Organization WHO", "DataCite Metadata Working Group"); they now expect a match of the first author.
- The GitHub account was renamed: project links (package metadata, README, citation file) now point to https://github.com/roman-shmyrev/jvar. The old address redirects for now.

### Field result
- `refdiff.py` on the 6,058 printed references of all samples: 15 manual checks are now matches; no result is worse. Both style samples: no result is worse.

## 0.6.25 — 2026-12-07

The remaining discrepancies of the field run were read one by one. Most are real (misspelled surnames, wrong DOIs, another first author in the paper). Two kinds came from the registry record, not from the reference. The browser copy (refcheck.js) is changed line by line.

### Fixed
- A record with a title in another language lists the original first and the English translation after it ("Estratégias de comunicação…", "Marketing communication strategies…"). Only the first title was compared, so a reference giving the translation was reported as another title. All titles of the record are now compared; a match with a translation says so and shows the main title (`t_match_alt`). DataCite translated and alternative titles are used too, subtitles are not.
- An article put online ahead of its issue is often cited by the year it went online, while the registry dates the issue (online 2024, issue 2026). When the cited year is the year the DOI was registered and earlier than the issue, the year goes to manual check (`y_created`) instead of a discrepancy. Any other year is still a discrepancy.

### Field result
- `refdiff.py` on the 6,058 printed references of all samples: 4 discrepancies are now matches and 3 are manual checks; no result is worse.

## 0.6.24 — 2026-12-07

The field run was repeated on all samples and the remaining year checks and first-author discrepancies were read one by one. Most are real: a year one off between online and print, back issues digitised years later, misspelled surnames and wrong DOIs in the papers. Three kinds were reading errors or registry defects. The browser copy (refcheck.js) is changed line by line.

### Fixed
- A PubMed note about another record after the reference ("Erratum in: Diabetes Care. 2010 Aug;33(8):1911", "Comment in: …") added a second year, and the year was left unrecognised. The note is no longer part of the reference.
- The registry lists a group first ("WRITING COMMITTEE MEMBERS*") and the reference starts with the first person after it: this was reported as another first author. It is now a match with an explanation (`a_after_group`).
- A letter of the surname moved into the given names of a registry record in capitals ("P. B" + "OUCHON" for Bouchon) was reported as another first author. Only surnames in capitals of at least four letters are joined, so "K A" + "LI" is not read as "Ali".

### Field result
- `refdiff.py` on the 6,058 printed references of all samples: 2 discrepancies and 1 manual check are now matches, no result is worse. The first style sample is unchanged; in the second, one reference moved to manual check in every style because of the retraction warning of 0.6.23 (Zhu & Ren 2022, retracted).

## 0.6.23 — 2026-12-07

### Added
- Retracted works. When the Crossref record links a retraction, partial retraction, withdrawal, removal or expression of concern to the cited work (`updated-by`, from the publisher or from the Retraction Watch database), the reference gets a warning with the notice DOI and date and the source of the notice. A reference whose fields match goes to manual check: citing a retracted work can be right, but the author has to decide and say so; a discrepancy stays a discrepancy. The summary counts such references. Corrections and errata are not flagged, and a work without such a link is not thereby confirmed as not retracted.
- A DOI that is itself the notice about another work (`update-to`) gets a note that the DOI of the work may be meant. A notice filed under the work's own DOI (some publishers do this) is not taken for a notice about another work.
- Both copies (refcheck.py and refcheck.js) changed line by line; the verification page describes the rule.

### Field result
- 8,635 registry records of all samples: 8 have such a notice (7 retractions, 1 expression of concern). On the 6,058 printed references 4 references to retracted works or a work under an expression of concern moved from match to manual check; the others were already manual check or discrepancies and got the warning. No other result changed.

## 0.6.22 — 2026-12-07

The references of all samples whose title went to manual check were read one by one (33). Most are real differences: shortened or misspelled titles, other papers behind the DOI. One kind was a registry defect the program did not handle. The browser copy (refcheck.js) is changed line by line.

### Fixed
- A registry title with an article-type label ("REVIEW ARTICLE: The Immune System in Pregnancy", "ORIGINAL ARTICLE: …") or a journal section before a line break ("Experimental immunology<br>The influence of vitamin B12 …", also with the markup escaped twice, "&lt;br&gt;") was compared whole, and the extra words pushed the title to manual check. The label and the section are no longer part of the title. "RETRACTED ARTICLE:" is kept: the reader must see it.

### Field result
- `refdiff.py` on the 6,058 printed references of all samples: 4 manual checks are now matches, no result is worse. Both style samples are unchanged.

## 0.6.21 — 2026-12-07

The references of all samples whose first author was not recognised were read one by one (45). Most begin with an organisation (EFSA, OECD, a consortium), and manual check is right for them; four kinds were reading errors. The browser copy (refcheck.js) is changed line by line.

### Fixed
- A generational suffix after the initials, "Adcock EW 3rd", "Jacobs DR Jr", left the author unrecognised.
- Hyphenated initials with a lowercase part, "Peng H-y, Man C-f" (PubMed for Chinese names), were not recognised.
- A first author with one name only before co-authors in Vancouver form, "Deepika, Dakal TC, Sharma NK", was not recognised.
- In the list of co-authors, initials in capitals were taken for the second part of a compound surname ("Mebane IL, Muldoon MF" read as "Mebane IL" with the initial "M"), so the extracted title began inside the author list. The title comparison fell back to the whole record and hid it.

### Field result
- `refdiff.py` on the 6,058 printed references of all samples: 7 manual checks are now matches, no result is worse. Both style samples are unchanged.

## 0.6.20 — 2026-12-07

The first-author differences and unrecognised years of all samples were read one by one. Most differences are real (wrong DOIs, misspelled names in the papers); three kinds were reading errors or registry defects. The browser copy (refcheck.js) is changed line by line.

### Fixed
- A surname with letters lost to a broken encoding in the registry ("�zelmas" for "Özelmas", "Andrulionyt�") was reported as another first author. When the other letters agree, the author now goes to manual check with an explanation (`a_garbled`).
- A year inside a title in quotation marks ("“… in Southwest Ethiopia, 2022.” BMC Nutrition 9") competed with the year of publication, and the year was left unrecognised.
- Harvard as Elsevier prints it: a year ending the title ("… School-Aged Children, 2019. BMC Nutr. 8, 34") competed with the year right after the authors ("Yimer, S., 2022."). The year right after the authors' initials now wins.

### Field result
- `refdiff.py` on the 6,058 printed references of all samples: 2 manual checks are now matches, 2 false differences are now manual checks, no result is worse. In the second style sample results that depend on the style went from 3 to 2; the first style sample is unchanged.

## 0.6.19 — 2026-12-07

The references that go to manual check in every style of the second style sample were read one by one (`docs/field-test/stylemanual.py`, 53 records). Most are real differences: a year one off between online and print, shortened or misspelled titles, garbled markup. Three were reading errors of the first author, and one of them also took a co-author for the title. The browser copy (refcheck.js) is changed line by line.

### Fixed
- A surname of three hyphenated parts, "Romero-del-Castillo", "Moreno-Gomez-Toledano", "Shakil-ur-Rehman", was not recognised.
- A compound surname joined by "e", "y" or "i", "Hebling e Tavares", "Garcia e Silva", was not recognised.
- APA: a co-author after ", &" ("…, Mirón-Sanguino, Á. S., & Díaz-Caro, C. (2023). Title") ended the author list, and the last author was taken for the title when the surname was hyphenated ("& Lee-Wong, K"). Co-authors with a compound surname ("da Silva Medeiros, M. L.") ended it too.

### Field result
- `refdiff.py` on the 6,058 printed references of all samples: 3 manual checks are now matches, no result is worse. In the second style sample 2 more references match in every style; the first style sample is unchanged.

## 0.6.18 — 2026-12-07

Second field test of the reference check across citation styles (`docs/field-test/stylefield.py`): the journal references of 32 new papers (1,553 with a DOI) written in Vancouver, APA 7, MDPI/ACS, Harvard and GOST R 7.0.5. Every style carries the same facts, so a result that depends on the style is a reading error. Before the fixes 7 references did; after, 3 (two with initials already garbled in the publisher's markup, "Velasco Jn"). The first style sample: from 7 to 1. The browser copy (refcheck.js) is changed line by line.

### Fixed
- Year: a page number after its label was read as a candidate year, "Nutrients. 2020. Vol. 12. No. 7. P. 1985" (GOST), and the year went to manual check. A number after "P.", "pp.", "С.", "No.", "Art." is not a year when the reference has another one.
- Year: a year before the volume, "BMC Nutr. 2022;8" or "Foods 2020, 9, 1", now wins over a year in the title ("… Ethiopian School-Aged Children, 2019."), which sent the reference to manual check.
- Year: a year in parentheses counts as the date only when the bracket closes a part of the reference ("(2015). Title", "Smith J (2015) Title"). In "Lipid Oxidation (2005), 2nd edn … Int J Dairy Technol. 2015;1:148" (a book review) the year was taken from the title and reported as different from the registry.

### Field result
- `docs/field-test/refdiff.py` runs the published and the new version on the same references: on the 6,058 printed references with a DOI of all samples, no result changed. The three new cases are in the control set, which runs in the browser and in Python.

## 0.6.17 — 2026-12-07

Second field test of the funding, data-availability and competing-interest statements: 555 new open-access papers (the statistics, totals and AI samples), checked against the publisher's markup (`docs/field-test/discfield.py`); the first 481 papers re-run.

### Fixed
- Funding stated only in the main text, not among the declarations ("Written consent was obtained … The study was supported by the Scientific Research Projects Unit of Erciyes University (project no: TDK-2022-12042)."), was reported as not found. In the main text only explicit forms count: "This work/study was supported (funded, financed) by", or "supported/funded by" followed by a grant, project or award number. A word ("supported by the literature", "financial incentives", "Funding acquisition") still does not, nor does a reference title. The report says the statement is in the main text.
- The headings "Data Sharing Statement" and "Disclosure" (Dove Medical Press) were not recognised: the data statement and "The authors have no conflicts of interest" stood inside the Conclusions and were reported as not found. "Disclosure" is read as a declaration section; what it states is decided by its wording.

### Field result
- New sample (555 papers): no paper has a funding, data or competing-interest statement that the program misses, and none is reported where the paper has none. Earlier disagreements with the markup were the field script's: its reference counted "competing financial interests", "ethical approval was granted" and "Grant T" in the reference list as funding, and Wiley's declarations kept as front-matter notes were not laid out as text; both fixed in `discfield.py`.
- First sample (481 papers): the same, apart from one EFSA opinion whose section "Available standardised toxicity tests" the markup reference takes for a data statement.
- Section detection on both samples is unchanged by the new headings.

## 0.6.16 — 2026-12-06

Second field test of the reference check against live registries (29 papers, 1,311 references with a DOI; `docs/field-test/reffield.py`) and of section detection (555 papers; `structfield.py`). The first samples give the same results except where noted.

### Fixed
- References: a first author with hyphenated initials, "Huang S-M", "Nychas G-JE" (Frontiers, PubMed), was not recognised and the reference went to manual check.
- References: surnames with Vietnamese letters ("Nguyễn", "Trương") were not recognised.
- References: a title that matches the registry letter for letter but is spaced differently went to manual check: hyphens lost in the reference ("Crosscultural" for "Cross-Cultural", "Zerowaste") or spaces in the registry record ("M editerranean", "E urope" from small capitals). Such a title is now a match, with its own note. A changed word still is not.
- Sections: a numbered subsection "2.1. Ethical Considerations" right after "2. Methods" took the whole Methods into an ethics statement, and Methods was reported missing (8 papers). An ethics, supplementary or abbreviations heading numbered as a subsection inside the body no longer starts a section.
- Sections: headings "Materials and Methodology", "Research subjects and methods", "Methods and study population", "Results and Analysis", "Findings and Discussion", "Conclusions, Limitations, Future Direction", "Discussion, Conclusions, and Perspectives".

### Field result
- References, second sample: 1,226 match, 26 discrepancies, 59 manual checks. Every discrepancy was read: DOIs of other works (11), first author or year different from the record, titles of Turkish and Portuguese papers cited in English translation. In 3 the registry record itself is incomplete or wrong (only one of five authors registered; a given name registered as the surname; only the print date, two years after online publication), and the report shows both sides. Manual checks are year differences of one year (online and print), shortened titles, a retracted article whose registry title says so, and references the papers garbled.
- Sections, second sample: reported missing 148 times before, 131 after; every remaining case was checked against the publisher's markup (reviews without Methods and Results, papers that end with the Discussion, corrections and editorials). First sample unchanged.
- The field-test script itself joined Frontiers author lists without spaces ("XuY LuJ"), which made more than 300 references look unrecognised; fixed in `reffield.py` before the counts above.

## 0.6.15 — 2026-12-06

Second field test of the in-text citation check: 555 open-access papers in three new samples (statistics, totals in tables, AI statements; 35,244 references), each with publisher markup that links every citation to its reference (`docs/field-test/citfield.py`). The first samples (481 papers) give the same results as 0.6.14 (`docs/field-test/citcompare.py`).

### Fixed
- Numbers in parentheses, "(1, 2)" and "(4-5)" as Frontiers and some MDPI journals print them, were not read: in 46 papers every reference was reported as never cited. When the brackets cite almost nothing and parentheses cite most of the list, parentheses are read as citations; "Eq. (2)", "No. (3)" and "r (65) = 0.41" are not. In this mode a number outside the list is not reported as an error (it may be a quantity), only references never cited.
- "[66,]" and "[15,,16]" were not read as citations.
- A range in a table after a mean and SD, "17.9 ± 9.15 [5, 53]", and a superscript model number, "ANKOM[220]", were read as citations of references that do not exist. Numbers more than twice the length of the list are no longer counted.
- The year of a reference was taken from its title ("Protein requirements 2050 scenarios … Br J Nutr 2012;108") and the citation "(Millward 2012)" was reported as having no reference (9 papers). A year before ";volume" and a year that closes the entry are now preferred; a year more than a year in the future is never a year of publication.
- Organisations cited by an acronym the list does not print: IPCC (Intergovernmental Panel on Climate Change), FAO (Food and Agriculture Organization of the United Nations), USDA.
- "Reiβner" (Greek beta for the German ß) did not match "Reißner"; a citation that names six authors before the year was not found.

### Field result
- 30 papers flagged (one paper is in two samples). All eight with numeric citations agree with the markup: references never cited (6 papers), three citations of references 63–65 in a list of 62, one out-of-order first citation.
- The others are author–year citations with no matching reference. Those read are slips in the papers themselves (Osborne for Osborn, Kawabe 2019 for 2010, Soon and Wahab 2020 for 2022, WHO 2007 against a reference dated 2024, AACC 1990 missing from the list) or software cited with a year (OriginPro, PyCharm).

## 0.6.14 — 2026-12-05

Second field test of the AI-use statement, this time on papers that have one: 123 open-access papers (`docs/field-test/aifield.py`) with MDPI and Elsevier statements on generative AI, statements that no AI was used, and papers about AI as a research topic. Every result was read in the paper. The first sample was re-run (now 481 papers, `discfield.py`).

### Fixed
- AI as a research topic was taken for a statement in 6 papers that have none ("this paper will focus on AI technology-assisted food freshness detection", "we aimed to explore the potential role of AI", "with the launch of ChatGPT … being implemented in academia"), and in the first sample a Gemini C18 chromatography column and "SHAP explainable AI" used as a method. A sentence with a generic term (AI, artificial intelligence) now counts outside a declaration only if it is about writing the paper; a sentence with a tool name only if it is about this work or its text. Statements under their own heading are read as before.
- "AI" and "generative AI" were reported as named models: 17 statements that no AI was used, and statements such as "the author used AI service to improve the language", passed "Tools / models named". Only names count now; a statement that names none gets "no model named".
- A statement that no AI was used ("The authors did not use AI or AI-assisted technologies in the writing process") is now reported as such: tools, role and accountability are not asked for. "Did not use AI … except for a language editor (Paper Pal)" is a use.
- "The authors did not use generative AI tools in preparing this work." (11 words) was taken for a section heading and the statement was lost. A sentence of more than six words ending with a full stop is no longer a heading.
- Tool names: DeepL, Writefull, Paperpal / Paper Pal, Trinka, Wordvice AI, Wordtune, SciSpace, Julius AI, Jenni AI, Google Bard, Bing Chat, Qwen, ERNIE Bot, Doubao; ChatGPT, DeepSeek, Grammarly and QuillBot in any case ("chatGPT", "deepseek"); the same name in a link (chat.openai.com) is not counted twice. "Reviewed" and "revised" by the authors count as a human check.

### Field result
- Second sample: a statement is found in all 87 papers that have one, in none of the 36 without (AI as a topic, references to ChatGPT papers); 18 of the 87 say no AI was used. One borderline case: a study of GPT-4o as a meal planner, with no declaration, is reported as having a statement (the model is described in the Methods); its completeness goes to the editor in any case.
- First sample (481 papers): no paper without a statement is reported as having one; the remaining disagreements with the publisher's markup are the markup's (statements it does not tag; "utm_source=chatgpt.com" in a reference link).

## 0.6.13 — 2026-12-05

Found by reading why the engine left cells unevaluated in the 98 field-run workbooks (`docs/field-test/recalcgaps.py`). The verdicts stay 26 reproduced, 64 without formulas, 8 manual, no failures, but each manual verdict now says what stopped the comparison, and two workbooks the engine could not read are now read by it.

### Fixed
- An error result (#DIV/0! from an AVERAGE of empty cells, #REF! from a formula broken in the file) was counted as "not evaluated by the engine". The report now names the error and says whether the file saved the same one. An error where the file saved a number (#NAME? for a function the engine does not know) stays "not evaluated".
- A formula that refers to another workbook (=[1]Completo!$M$2) was "not evaluated"; the report now says that it depends on a file that is not attached.
- A number in scientific notation in a formula (=C40/1E9) made the engine reject the whole workbook. The engine's copy writes such numbers out (1000000000); the value is the same.
- A range on a sheet whose name contains "%" ("EGG PRODUCTION (%)") made the engine fail ("unsupported format character"). In the engine's copy "%" in sheet names is replaced with a look-alike and restored in the results; the % operator in formulas is untouched. Autofilter ranges, which change no result, are left out of the engine's copy.

## 0.6.12 — 2026-12-04

Found by the first field run of the spreadsheet recalculation on real workbooks: 98 open .xlsx datasets from Zenodo (food science, nutrition, biotechnology; `docs/field-test/recalcfield.py fetch`, `recalccheck.py`). Now: 26 reproduced, 64 without formulas, 8 sent to manual check with the reason, no failures. Before: one false failure, one workbook that stopped the whole run, and 480 text formulas counted as not evaluated.

### Fixed
- A false failure: the `formulas` engine returns the standard errors of LINEST (and LOGEST) with statistics in the opposite order to Excel (checked against Excel), so cells that depend on them came out "recalculated values differ from saved ones", accusing a correct file. A difference in a cell that depends, directly or through other cells and ranges, on LINEST or LOGEST now goes to manual check and names the engine as the cause; a stale value elsewhere in the same workbook is still a failure.
- Where Excel is installed (Windows), it settles the remaining differences: a cell whose saved value Excel reproduces is the engine's error, not the file's.
- Cells that depend on RAND, RANDBETWEEN, RANDARRAY, NOW or TODAY are not compared as failures: they change at every recalculation.
- Formulas with a text result (=CONCATENATE("tx",E2), =TEXT(…)) were counted as "not evaluated". Their result is now compared with the saved text; a differing text goes to manual check.
- A workbook of 4781 cells whose sheet was formatted out to XDI17061 was walked as 279 million cells and stopped the run (memory). Workbooks are now read as a stream of the filled cells, and the engine gets a copy without empty formatted cells (no value, no formula; addresses unchanged).
- A workbook without formulas is no longer sent to the engine.
- When the engine fails on a workbook, the report says why (for example "Not a valid formula: =C40/1E9") instead of "no engine available (install formulas)", and asks for a recalculation in Excel.

### Changed
- The engine runs in a separate process with a time limit (300 s, `JVAR_RECALC_TIMEOUT`); a workbook that keeps it busy is reported as not recalculated instead of stopping the report.
- Array formulas are counted as formula cells.

## 0.6.11 — 2026-12-02

Found by a second field run of the activation-energy check: 163 more open-access papers (`python fetch.py 120 xml_kin`; 262 in all, 173 of them report an activation energy). In 44 papers it found 169 series of rate constants (the first 99 papers: 52 series, against 27 before): 77 reproduce the reported value, 3 do not (each read in the paper: disagreements in the papers themselves), 89 go to manual check with the reason.

### Fixed
- A table whose temperatures were all equal stopped the whole run with a division by zero. Such a series is not fitted.
- Samples one under another were mixed into one series when the sample name had a digit in it ("Sample 1", "pH = 6", "10:1", "C3dG5G"), was printed only on its first row, sat under a section heading, or needed two columns ("Sample | Packaging"). A table is now split by a label column (blank cells carry the label above), a pair of them, section headings, or the restart of the temperatures, and a split is taken only if no temperature repeats inside a series; the same across (T in a row, the samples side by side). A series whose temperatures still repeat is not recalculated and is sent to manual check.
- Rows that are labels with numbers in them ("Ea 55.75 ± 6.83 kJ/mol", "Wild-type (Ea = 49.42 kcal mol-1)") were taken for data points, and a range ("160–180 °C") for a temperature.
- "kJ·mol‒1" (figure dash) gave a reported Ea of 1; "Q274N (Ea = 35.64 kcal mol-1)" gave 274. The value after "Ea =" is taken and the unit exponent is left out.
- "kH/kD" (a kinetic isotope effect) was read as a rate constant.
- Each series is compared with the Ea printed for its own group when the group has one.

### Changed
- "Agrees" now means reproduced: the author fitted the same printed constants, so the reported Ea must come out of them within what the rounding of the printed k allows (and 2 %). Before, any value inside the 95 % interval of the fit agreed; with three points that interval can run from −900 to 750 kJ/mol, and a value from elsewhere in the text agreed by chance. A value inside the interval but not reproduced goes to manual check; outside it, a disagreement as before. The common slips (J and kJ, log10, °C, sign) are named when they land inside a meaningful interval.
- When the Ea printed in a table agrees with one series and not with another (zero- and first-order fits of the same data), the other goes to manual check instead of a disagreement.
- Peleg constants (k1, k2, when the text names the Peleg model) are not rate constants and are not recalculated.

### Added
- "Ea/R" in kelvin is read as an activation energy (× 8.314 J/(mol·K)).

## 0.6.10 — 2026-12-02

Found by a second field run of the totals check: 238 more open-access papers chosen for tables with a printed total (formulations, diets, fatty-acid and amino-acid profiles; `python fetch.py 60 xml_tot`, `python run.py xml_tot`). Both samples together: 377 papers, 73 tables with a total, 63 agree, 6 disagree, 4 left for manual check; each disagreement was read in the paper and is a disagreement in the paper itself. On the new sample alone, before the fixes: 48 agree, 5 disagree, 12 manual; after: 56, 5, 3 (one false disagreement gone, one real one found).

### Fixed
- Two tables printed side by side ("Ingredients | % | Nutrients | %"): the total in the first column was also added up for the right half and reported as a disagreement. Columns after a second column of names are not read.
- A total over several sections ("Essential amino acids ... Non-essential ... Total"; "Raw grain ... Pellets ... Total") was compared with the last section only and reported as falling short. The total is now compared with the last section, the sections before it and the whole block, and the reading that agrees is taken; when none agrees, the nearest is reported.
- Group rows without Σ ("SFA", "MUFA", "PUFA", "EAA", "essential amino acids") were added in with the rows they sum. They are left out when their parts are listed too, and kept when only they are.
- A "Total" at the head of its own section ("Relative contribution | Total | Wheat | SBM") was compared with the rows above it; it is not read.
- Tables of scores and indices ("AAS", "PDCAAS", "index", "ratio"): a "Total" score is not a sum and is not read.
- "Not detected", "ND", "<LOD", "below LOQ" are read as zero when that makes the sum agree, as dashes already were.

### Added
- Where the other rows alone exceed the total, a column with dashes or "not detected" is reported as a disagreement instead of being left unchecked: whatever the dash stands for can only add to the sum (found: 730.1 against a printed 646.8; 100.81 against 100 in a formulation).

## 0.6.9 — 2026-12-02

Found by a second field run of the p-value check: 194 more open-access papers chosen for complete test results (consumer, sensory and nutrition studies in Nutrients, Foods, Food Sci Nutr, Front Nutr; `docs/field-test/statfield.py`, which also lists statistic-like strings the check did not read). Both samples together: 363 papers, 62 with complete results, 603 results recalculated, 569 agree, 34 disagree in 17 papers; each disagreement was read in the paper and is a disagreement in the paper itself.

### Fixed
- Notations that were not read: degrees of freedom before the superscript 2 ("χ(1)2 = 194", as χ²₍₁₎ comes out of the publisher's markup), degrees of freedom given apart ("t = 3.242, df = 6, p = 0.0176"), "df =" inside the brackets ("χ2(df=33) = 41.01"), a plus sign ("r(30) = +0.45"). The result is shown as printed.
- A sample-size formula ("95% confidence interval, z = 1.96, p = 0.5": a critical value and an expected proportion) was read as a z-test and reported as a disagreement; z next to sample size, margin of error, confidence level or prevalence is not read.

### Added
- A disagreement that goes away if the reported p was cut off after its last digit instead of rounded ("p = 0.75" for 0.757, "p = 0.01" for 0.019) says so; it stays a disagreement, since rounding is the convention. Found in two papers with several such results each.

## 0.6.8 — 2026-12-01

Found by writing the journal references of 20 published papers (1,356 references with a DOI, every field from the publisher's markup) in five citation styles, Vancouver, APA 7, MDPI/ACS, Harvard and GOST R 7.0.5, and checking each against the registries (`docs/field-test/stylefield.py`). The same facts in every style, so a result that depends on the style is a reading error. Reference checker 0.3.2, the browser copy changed with it.

Before: Vancouver 51 manual checks and GOST 44, against 28 in APA, MDPI and Harvard; 25 references had a result that depended on the style. After: 27 or 28 manual checks and 13 discrepancies in every style; one reference still depends on the style ("Ma Zw", initials garbled in the markup).

### Fixed
- First author: a surname of two or three words also without the comma, as Vancouver and GOST write it ("Nikbakht Nasrabadi M", "Lo Scalzo R."); names of organisations are not taken for a surname with initials ("World Health Organization WHO."). Initials without full stops up to five letters ("Brites LTGF") and with the Portuguese particle as PubMed writes it ("Pereira EdS").
- Year: a year in brackets glued to the word before it is part of the title ("ASTM D1141-98(2013)"), not the year of publication; it was taken and reported as a discrepancy. A year followed by the volume ("Foods 2022, 11, ..." MDPI; "2021;12(3)" Vancouver) is taken as the year of publication; years listed in a title ("in 2014, 2017, and 2021") and an article number ("11, 2010") are not.
- 7 cases added to the control set.

## 0.6.7 — 2026-12-01

Found by checking the reference lists of 25 published papers (1,152 references with a DOI, taken as printed) against the live registries (`docs/field-test/reffield.py`). Reference checker 0.3.1; the browser copy (`refcheck.js`) changed line by line with it. Before: 946 references matched, 52 discrepancies, 154 manual checks; after: 1,071, 32 and 49. The 32 discrepancies are differences between the reference and the registry record (DOIs of other works, misspelled surnames, a wrong year; 3 titles given in English where the registry keeps the Turkish original).

### Fixed
- First author not recognised: surnames with a typeset hyphen (U+2010, "Crowe‐White"), surnames of two words before the comma ("Al Hagbani, T.", "Felix da Silva, D."), a second part in lower case ("Rezagholizade‐shirvan").
- First author reported as different: letters that Unicode decomposition does not reduce (ł, ø, ı, đ, æ, œ, þ: "Golebiewska" = "Gołębiewska"); a compound surname written in part ("de González" / "Núñez De González"); the registry swapping given and family names (given "Saad", family "M.S.") or marking two authors first. When the registry gives only initials for the surname ("C"), the author is not compared.
- Year: a page or article number that looks like a year ("Foods 12, no. 9: 1883") no longer makes the year ambiguous; the year after the author block is taken. A year one off a registry date (online and print years differ) and a year older than the only registry date when the record has no print date (back issues digitised years later) go to manual check instead of a discrepancy; the dates of the journal issue count as registry dates.
- DOI: old Wiley DOIs in SICI form contain "<" and ">" ("10.1002/1521-3803(20000701)44:4<242::AID-FOOD242>3.0.CO;2-1"); they were cut at "<" and reported as not existing in the DOI system.
- 12 cases added to the control set, run by the Python tests and in the browser (`site/tests/`).

## 0.6.6 — 2026-12-01

Found by running the disclosure check on 318 open-access papers, laid out as a .docx gives them, against the publisher's markup of the back matter (`docs/field-test/discfield.py`).

### Fixed
- AI-use statement: 24 papers without one were reported as having it. 16 of them cite the "Codex Alimentarius" (a food standard, read as the AI tool Codex); in 8, "artificial intelligence" stands in the title, the keywords, a reference title or a sentence about AI as a research topic. A statement is now a sentence saying that a named AI tool was used for the work, or that the authors used AI (a language model, generative AI) for it; or a section on the use of AI. Tool names that are also ordinary words need context ("llama milk", "Claude Bernard"). The 8 statements the papers do have are found.
- Funding, data availability, competing interests: a statement is looked for in the back matter, on the title page and in paragraphs that open with a label ("Funding: ..."), not in the body ("financial losses caused by spoilage", "innovative funding models"), and CRediT "Funding acquisition" is not a funding statement. A declaration under its own heading counts whatever its wording ("Data Availability Statement", then "Not applicable."; "Funding", then "The authors have nothing to report."). Funding acknowledged as support from a foundation, ministry or programme, or with a grant number, is found.
- Sections: a heading with its statement on the same line ("Conflicts of Interest: The authors declare no conflicts of interest.") keeps the statement.

## 0.6.5 — 2026-12-01

Found by running section detection and the structure check on 318 open-access papers, laid out as a .docx gives them (`docs/field-test/structfield.py`).

### Fixed
- Structure: section headings common in published papers were not recognised, so the section was reported missing: "Experimental Section", "Experimental", "Experimental Details", "Materials & methods", "Computational Methods (and Models)", "Simulation Details", "Research Design", "Results and Discussions", "Results/Discussions", "Results and Their Discussion", "Discussions", "Conclusions and Future Perspectives" (and other "Conclusions and ..."), "Concluding Remarks", "Экспериментальная часть". Before, 134 sections were reported missing in the 318 papers; after, 87, and each of those is absent from the paper (reviews without Methods and Results, papers that end with the Discussion).
- Structure: back matter headings are recognised ("Funding Statement", "Declaration of competing interest", "Code availability", "Author Contributions", "CRediT authorship contribution statement", "Ethics Statement", "Institutional Review Board Statement", "Supplementary Materials"). Before, their text was counted with the section before them, usually the Conclusions, and in the length of the manuscript.

## 0.6.4 — 2026-12-01

The citation check reads two forms of a .docx it missed. Tried on 318 open-access papers (20,462 references), 34 of them with superscript citation numbers (npj Science of Food, J Sci Food Agric), against the publisher's markup (`docs/field-test/citfield.py xml_sup`).

### Added
- Citations: superscript citation numbers of a .docx ("as reported¹,²", "at 37 °C³⁹", alone in a table cell) are read as citations. A superscript of digits is not taken for one when it is a power of ten (10⁵, 2.1 × 10¹²), the square or cube of a unit or a one-letter variable (m², cm³, R²), or the mass number of an isotope written before its symbol (¹²⁹Xe, ¹³C); signs ("s⁻¹", "Fe³⁺") never match. Superscripts in the title block before the first heading (affiliation marks) are left out. Other checks read the text as before.
- Citations: a reference list numbered by Word's automatic numbering (the number is not in the paragraph text) is read as numbered; before, such a list was taken for an author–year one.
- Citations: numbers in a table column headed "Ref.", "References", "Литература" or "Ссылки" are read as citations to those references.

## 0.6.3 — 2026-12-01

Found by running the citation check on 284 open-access papers (221 with numbered references, 63 author–year; 18,500 references), where the publisher's markup links every in-text citation to its reference (`docs/field-test/citfield.py`).

### Fixed
- Citations, numbered style: square brackets that are not citations were read as citations to non-existent references: degrees of freedom ("F[1, 114] = 4.64"), intervals ("[0, 1]"), crystal directions ("[001]"), grant numbers ("[2021] 002") and other numbers of four digits.
- Citations, numbered style: a short numbered reference ("47. Sorghum 2024.") was dropped from the list, so citations to it were reported as citing nothing.
- Citations, numbered style: the order of first citation is judged from the running text only; a reference also cited in a table (read apart from the paragraphs of a .docx) is left out of it, since its place is unknown. The note now names the first jump ("reference 4 is cited before reference 3 first appears").
- Citations, author–year style: surnames written with a typographic hyphen (U+2010, "Crowe‐White"), with capitals outside A–Z ("Öztürkoğlu", "Ávila-Gámiz", "Çalışkan"), with "ø", "ł" and the like, or with a typographic apostrophe ("O’Brien") were split or lost, so their citations were reported as missing and their references as never cited.
- Citations, author–year style: compound surnames ("Soleymani Majd", "Felix da Silva", "Ladrón de Guevara-Miranda", "Al Hagbani") are matched by any part of the first author's surname; a citation naming another author of the reference ("De La Hera, Oliete, and Gómez 2013") is matched too.
- Citations, author–year style: years with letters ("2021a"), "n.d.-b", and organisations cited by their acronym ("FAO 2003" for "Food and Agriculture Organization (FAO)") are matched; "2023a" in the text is matched to a reference whose year is printed without the letter.
- Citations, author–year style: text that only looks like a citation is not reported: "In 2023", "August and December 2023", "UV 1900i", "Directive 2010/63", "TR 2023 003533", "Version 2025b", "GBD 2015 Obesity Collaborators".
- References: the year of publication is the first year in parentheses or set off by punctuation ("D.. 2020.", "Journal. 2017;52", "Cambridge: 2012."), not a year inside a title ("NRC (2001)"), a name ("GBD 2015") or a standard number ("CXS 210-1999").

## 0.6.2 — 2026-11-30

Found by running the activation energy check on 99 open-access papers that report one (`docs/field-test/`, `xml_kin`).

### Changed
- Activation energy: a long table (Sample | Packaging | T | k, the samples one under another) is split by its label columns, one series per sample; before, all rows made one series of up to 48 "temperatures".
- Activation energy: values printed in any table of the manuscript (a table of rate constants often has its Ea in the next one) are compared as well as those in the text.
- Activation energy: when the only values to compare with come from the text or another table, no common slip explains the difference and none agrees, the result goes to manual check: such values may belong to other data. A disagreement with the same table, or one a common slip explains, remains a warning.
- Activation energy: a negative recalculated Ea is said to come from k decreasing with temperature, and a value that matches with the sign reversed is explained as a column that may hold a time (induction period, half-life) instead of a rate constant.

### Fixed
- Activation energy: the gas constant ("R = 8.314 J/mol·K") was taken for a reported activation energy.
- Totals: tables of statistical output are not read when their headers are abbreviated or in a second header row (Df, SS, MS, F value, Pr(>F)) or come from a regression (standard error, lower and upper 95%, t stat).

## 0.6.1 — 2026-11-30

Found by running the p-value and totals checks on open-access food-science papers from Europe PMC (`docs/field-test/`).

### Fixed
- Totals: a table with several blocks, each closed by its own "Total", added the rows of all earlier blocks to every total; the components of a total are now the rows after the header, the previous total or a section heading.
- Totals: tables with merged cells (rows one cell short, as in ANOVA tables with a spanned first column) were read with shifted columns. A block whose rows differ in length is no longer read.
- Totals: subtotal rows marked "Σ" ("Σ SFA") are treated as parts, like "of which".
- Totals: a "Total" row that is the mean of the rows above it (a percentage of correct answers, for instance) is reported as not checked, not as a disagreement.
- p-values: "p < 0.00" was compared with a bound of zero and always disagreed; it is read as p < 0.005, like "p = 0.000".

### Added
- p-values: degrees of freedom are also read in the forms F(2/15), F[3, 190] and "F 2, 138" (a subscript lost in typesetting), all met in published papers.
- p-values: a disagreement within 10% of the reported p, with no change of conclusion, is described as small, a likely slip in the last digit.
- p-values: when a correction that changes the degrees of freedom (Welch, Brown–Forsythe, Greenhouse–Geisser, Huynh–Feldt, Satterthwaite, Kenward–Roger) is named next to a t or F result that disagrees, the result goes to manual check instead of a warning.
- Totals: header rows are recognised (a table may have two, "Formula 1" over "(g) | (%)"), and the column is named from both; a second label column ("Taste | % of correct answers") restricts the parts to rows with the same label.
- Totals: a section heading merged across the row (the same text in every cell, as python-docx reads it) starts a new block.
- Totals: a dash in a formulation is read as zero only when that makes the sum agree; otherwise the note gives the sum it would make.
- Totals: when the listed rows add up to less than the printed total, the result is a note for manual check (unlisted minor components may make up the rest), not a warning; rows that add up to more than the total remain a warning.

### Fixed (also)
- Totals: ANOVA tables (sum of squares, mean square, source of variation) are not read; their sums are nested.
- Totals: columns of statistics (SEM, SD, p-value, F, CV, LSD) are not added up.
- Numbers with a comma as thousands separator and a decimal point ("22,883.10") were read as 22.883; they are read as 22 883.10 (shared by the kinetics check).

## 0.6.0 — 2026-11-30

### Added
- **Printed totals in tables re-added from their components** (`jvar_verify/totals.py`, check key `totals`). A row or column labelled only as a total ("Total", "Sum", "Итого", "Всего", "Сумма", with at most a unit) is compared, sample by sample, with the sum of the components printed before it, allowing for the rounding of every printed number. Rows in other units (energy, pH, mg and the like) and rows marked as parts of another ("of which", "в т. ч.") are left out; "Total phenolics" and similar quantities are not taken for totals. A sample with a missing or unreadable component is not added up and is named. A disagreement is a warning, never a failure. Compositions without a printed total are not checked against 100 %.
- Tests (`tests/test_totals.py`) on synthetic formulation, composition and nutrition tables.

## 0.5.0 — 2026-11-30

### Added
- **p-values recalculated from the reported test statistics** (`jvar_verify/pvalues.py`, check key `pvalues`), the method of statcheck (Nuijten et al. 2016). Complete results in the text or in .docx tables, such as t(8) = 2.10, p = .03; F(2, 12) = 5,30; р < 0,05; χ2(1, N = 120) = 3.84, p = .050; r(48) = .32, p = .02 or z = 1.96, p < .05, are recalculated: two-tailed for t, r and z, upper tail for F and χ². The statistic and p are both taken with the rounding of their printed digits. A disagreement is a warning, never a failure; the note says when the conclusion at α = 0.05 changes. A result that agrees only as a one-tailed test passes when a one-tailed test is stated next to it, goes to manual check when one-tailed tests are mentioned elsewhere, and is a warning otherwise. p = 0.000 is read as p < 0.0005. Results without a statistic or degrees of freedom are not read, and the check is absent when there are none.
- The t, F, χ² and normal distributions are computed in the package (regularised incomplete beta and gamma functions); no new dependency. Tests (`tests/test_pvalues.py`) compare them with reference values from SciPy 1.18.

## 0.4.0 — 2026-11-30

### Added
- **Activation energy recalculated from the manuscript's rate constants** (`jvar_verify/kinetics.py`, check key `kinetics`). Tables that give a rate constant at two or more temperatures (rows or columns; English or Russian headers; °C or K, inferred from the header or the values) are fitted as ln k against 1/T. The result, with a 95% interval that covers the regression and the rounding of the printed k, is compared with the activation energy reported in the same table or in the text. A disagreement is a warning, never a failure, and the note names the common slip that would explain it (J and kJ swapped, log10 used as ln, temperature left in °C) as a possible explanation only. A reported Ea without a readable table goes to manual check; a temperature whose unit cannot be determined is not guessed.
- Markdown manuscripts: pipe tables are now read (`Manuscript.md_tables`), kept apart from `tables` so their text is not counted twice.
- Tests (`tests/test_kinetics.py`) on the numbers of two published papers rechecked by JVAR (Sun et al. 2020; Soceanu et al. 2021) and on synthetic cases with each slip.

## 0.3.8 — 2026-11-30

### Changed
- Stylesheet: the busy state of the check button is darker, so its white label reads at 5.7:1 instead of 3.7:1. No change to checks or output.

## 0.3.7 — 2026-11-30

### Changed
- The HTML report follows the new look of the JVAR site (Inter, neutral ground, one accent colour, hairlines). Only the stylesheet changed; the report's content and the JSON are the same.
- A self-contained report drops the stylesheet's `@font-face` rules, so it opens offline without requests and uses system fonts. A test checks that the embedded stylesheet contains no URL.

## 0.3.6 — 2026-11-29

Found in an editorial dry run (a synthetic submission built from the author template, with planted errors).

### Fixed
- The pipeline findings given to the AI reviewer were cut at 400 characters per item. A cut could drop a qualifier such as "this does not mean that the DOI does not exist"; findings are now passed whole.
- Reference notes in the report and the JSON ran together ("Discrepancies found: year DOI found in Crossref Co-authors…") because headline messages have no final full stop; each message now ends as a sentence.
- A manuscript that says its data are in an attached spreadsheet ("gab_fit.xlsx, attached") was reported as "no link to data or code". Mentions of attached files and spreadsheet or code file names now count, and the note says what was found: a mention, not checked availability.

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
