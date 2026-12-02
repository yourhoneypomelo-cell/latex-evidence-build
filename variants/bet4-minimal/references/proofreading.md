# Verification, Proofreading and Exact Patching

## Contents
- [1. Run the deterministic pre-delivery linter](#1-run-the-deterministic-pre-delivery-linter)
- [2. Audit scientific claims against original sources](#2-audit-scientific-claims-against-original-sources)
- [3. Apply safe minimal edits with `edit_proof.py`](#3-apply-safe-minimal-edits-with-edit_proofpy)
- [4. Inspect rendered PDF pages](#4-inspect-rendered-pdf-pages)

## 1. Run the deterministic pre-delivery linter

After editing and compiling, run `proof_contract.py` on the edited file (passing `--project`, `--request`, `--log`, and `--pdf` when available):

```sh
python -B /skills/weekly-skill/scripts/proof_contract.py \
  --project /app/work/paper \
  --target sections/results.tex \
  --request /input/task.md \
  --source /input/readings.csv \
  --log /app/work/after/engine.log \
  --pdf /app/work/after/manuscript.pdf
```

`proof_contract.py` deterministically checks:
- **Structure & macros:** duplicate `\section`/`\subsection` headings across parent and included files; zero-argument math-only preamble macros used bare in prose; `\begin{lscape}`/`\begin{pdflscape}` vs `\begin{landscape}`.
- **Tables & floats:** `%` comments swallowing `\\` or `\tabularnewline`; `\footnote` dropped inside `tabular`/`tabularx` or `\footnotetext` swallowed inside floating `table`/`table*`; `\label` placed in repeating `longtable` `\endhead`/`\endfoot`; two-column `table*`/`figure*` using `[h]`/`[b]` without `t`/`p`; bare `tabular{cc}` panel overflow in single-column figures.
- **Equations, typography & literals:** non-exact `=` on literal fractions or `sqrt`/`log10`/`atan`/`atan2` (should be `\approx`, never `=\approx`); bare italic physical units inside `$...$`; bare `\usepackage{hyperref}` without `hidelinks`/`colorlinks` and lowercase `\cref` theorem references without `[capitalise]`; contradictory exact sums; duplicated punctuation around equation `\label`; unescaped `$` inside `\texttt{obj$field}`; required labels, live callouts, `quote`, `verbatim`, and requested table cell markers.
- **PDF layout & logs:** actual printed text of every `Overfull \hbox`/`\vbox` line; severe `Underfull \hbox (badness 10000)` warnings; vertically stacked or reversed side-by-side `(a)`/`(b)` panels; nearly blank non-final orphan pages before `landscape` and sparse trailing spillover final pages.

Resolve every genuine finding, rebuild into a fresh directory, and re-run `proof_contract.py`.

## 2. Audit scientific claims against original sources

Deterministic checks do not verify scientific interpretation. For manuscripts with multiple factual claims, partition the target into addressable excerpts and check every sentence against the raw source:

```sh
python -B /skills/weekly-skill/scripts/claim_spans.py /app/work/paper/sections/results.tex
```

For each excerpt, verify:
1. **Numbers, signs and units:** Re-check operand order (`B - A` for "subtract A from B"), unit conversion, precision, and substitute derived results back into the defining equation.
2. **Identifiers and editions:** Compare specimen IDs, column headings, and `.bib` editions character-by-character against the raw files.
3. **Claims vs. evidence:** Separate directly measured values from model estimates; remove obsolete starter sentences, placeholder notes, or unsupported explanations.
4. **Consistency across locations:** Confirm that abstract/intro summary, table cells, equation values, figure captions, and closing sentence all state the same numbers and signs.

Do not rewrite valid phrasing merely for style; make targeted edits only for genuine factual, structural, or layout defects.

## 3. Apply safe minimal edits with `edit_proof.py`

When revising a pinned file where accidental drift would be risky, compute the file's SHA-256 and apply exact non-overlapping replacements via `edit_proof.py`:

```json
{
  "source_sha256": "<64-hex-sha256>",
  "edits": [
    {"old": "v = -40/3 = -13.33", "new": "v = -40/3 \\approx -13.33"}
  ]
}
```

```sh
python -B /skills/weekly-skill/scripts/edit_proof.py --target sections/results.tex --edits patch.json > sections/results.tex.new
```

If the target file changed since reading, or if an `old` span is ambiguous or overlaps another edit, `edit_proof.py` exits `2` rather than corrupting the file.

## 4. Inspect rendered PDF pages

Always render the final PDF with `render_review.py` and visually inspect every page against the source materials:

- **Typography & margins:** No clipped text, overlapping labels, `??` references, raw citation keys, missing CJK/math glyphs (`Missing character` in log), or margin overflow.
- **Equations & symbols:** Signs (`-` vs `+`), subscripts/superscripts, exponents, `\approx`, and equation numbers are legible and unclipped.
- **Tables:** Column alignment, units in headers, repeated headers on `longtable` continuations, edge rows across page breaks, and printed footnotes are intact.
- **Figures:** Legends match plotted curves/markers, side-by-side `(a)`/`(b)` panels sit on one horizontal band in order, and captions match the artwork.
- **Pagination:** No accidental short orphan continuation page after a figure, and appendices begin on a fresh page when requested.
