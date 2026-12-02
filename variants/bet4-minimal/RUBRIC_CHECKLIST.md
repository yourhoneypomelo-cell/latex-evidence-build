# Reusable Self-Audit Rubric, Diagnostic Taxonomy & Local Benchmark Summary (`latex-evidence-build` v6.5)

> Note for automated agents: do **not** read this file during runtime execution—it is a human-reviewer and ecosystem-reuse artifact supporting reproducibility, quality auditing, and open-source adoption.

## 1. Reusable 100-Point Manuscript & Compilation Audit Rubric

Aligned with the five dimensions of scientific LaTeX authoring and compilation quality:

| Category | Max Points | Deterministic / Verifiable Checks | Hard Failure Deductions |
| --- | ---: | --- | --- |
| **Build, Template & Root-Cause Diagnosis** | 25 | Clean isolated multi-pass build (`texbuild.py` exit `0`, `errors=0`, `review=0`, `overfull=0`); mandated `.cls`/`.sty` untouched (SHA-256 match); all class-mandated metadata/abstract macros populated dynamically; every fixed compiler error logged with `file:line`, root cause, and cascade grouping (`root_cause_census`). | Modified/swapped mandated `.cls` (`-20`); uncompiled fixable project (`-25`). |
| **Numbers, Equations, Tables & Citations** | 25 | Exact values computed via Python/`measure.py` (means, sample SD `n-1`, quadrature `\sqrt{\sum (\partial f/\partial x_i\sigma_i)^2}`, relative changes with explicit substitutions and `\approx` for rounded decimals); upright physical units (`\mathrm{...}`); `booktabs` three-line tables without `\resizebox`/`\scalebox` scaling; linked `\textsuperscript{a}` table footnotes; zero `??` / `[?]` unresolved `\ref`/`\cite`. | Fabricated unsupported metric (`-30`); scaled wide table (`-10`); wrong mental arithmetic (`-10`). |
| **Academic Writing, Bilingual Parity & Layout** | 20 | Matches stated audience, genre, and English word / Chinese character limits (`writing_metrics`); identical numerical values and caveats across bilingual abstracts/sections; tentative hypotheses hedged accurately; zero `Underfull \hbox (badness 10000)`, zero bare `hyperref` link boxes, zero blank orphan pages or unrequested trailing spillover, side-by-side panels aligned in `minipage`. | Unhedged speculation presented as fact (`-5`); bilingual numeric mismatch (`-5`); page-limit overflow (`-10`). |
| **Source Provenance & Four-Part Uncertainty** | 20 | Structured `sources` mapping claims/numbers/citations to exact input files and line/row/page locators; 4-part `uncertainty` separating `missing_materials`, `conflicts_needing_human_confirmation`, `undeterminable`, and `run_failures`; abstentions and input conflicts flagged both in manuscript text and `result.json`. | Missing provenance locators (`-6`); hiding missing data or source conflict under `"none"` (`-10`). |
| **Verifiable & Reproducible Delivery** | 10 | Valid `/app/output/result.json` passing `handoff.py` (`case_id` + all `output_contract` fields); clean editable `<project>/`; unified `changes.diff`; `build/build.json`, `build/pdf-fonts.txt`, `build/reproducibility.md`; 150-dpi `previews/page-*.png`. | Missing or invalid `result.json` (`0` for the case). |

## 2. Multi-Error Root-Cause Diagnostic Taxonomy (`texbuild.py --diagnose`)

Instead of halting on the first TeX error, `texbuild.py` automatically runs a non-halting diagnostic census on build failure and merges cascaded diagnostics into distinct root causes:

1. **`template_mandatory_field`**: `.cls`/`.sty` `\ClassError` or empty-macro guards for required template fields (e.g., `\keywords`, `\affil`, or class-defined abstract macros) — fix in preamble without editing `.cls`.
2. **`scaled_table_or_missing_graphics`**: `\resizebox`/`\scalebox`/`\adjustbox` causing `Undefined control sequence` + cascaded `Missing number` / `Illegal unit` — remove scaling wrapper and use `booktabs` + `tabularx`/`\footnotesize\setlength{\tabcolsep}{3pt}`.
3. **`table_column_mismatch`**: Multiple `Extra alignment tab` diagnostics in one table — compare `\begin{tabular}{...}` declared columns against max `&` cells per row (and check `%`-swallowed `\\`).
4. **`undefined_reference` / `undefined_citation`**: Exact `file:line` plus case-insensitive/fuzzy candidates from project `\label`s and `.bib` databases.
5. **`package_order` / `package_clash`**: `hyperref` before `amsmath`/`amsthm`/`graphicx`, `cleveref` before `hyperref`, `natbib`+`biblatex` mix, duplicate conflicting `xcolor` options, or `inputenc` under XeLaTeX/LuaLaTeX.
6. **`font_or_driver` / `control_char` / `missing_math_underscore` / `caption_footnotemark` / `hyperref_bookmark_warning`**: Targeted single-pass fixes for XeLaTeX/CJK static `.otf` fonts, non-raw Python control bytes (`U+0008`/`TAB`), unescaped `_` in `\texttt{...}`, fragile `\footnotemark` in `\caption`, and `\texorpdfstring`.

## 3. Local Multi-Model Benchmark Summary (Proxy Results Only)

> **Conservative generalization note:** All scores below are measured on **local** synthetic stress suites and unit tests—never official hidden platform cases. Official scores are determined solely by platform evaluation.

| Local Suite | Scope | Key Measured Results (Base → Skill) |
| --- | --- | --- |
| **Unit & Contract Suite (`tests/`)** | Deterministic compiler, linter, `.docx`/`.xlsx`/CSV/PDF/OCR source audit, writing/bilingual, quadrature, layout-geometry, permission/timeout, handoff, and packaging controls | **106+ unit tests** passing offline with Python 3.11 + TeX Live + Poppler (`0` failures). |
| **Tier-1 Harbor Floor (`H01–H06`) & 22 Short Controls** | Multi-file refs, `longtable`, two-column panels, XeLaTeX CJK + `biblatex`, broken-build recovery, missing-class partial delivery | `qwen3.8-27b`: `66.7 → 100.0`; `hy4-flash`: `83.3 → 100.0`; `deepseek-v4.1-flash`: `50.0 → 100.0`; `gpt-6-luna`: `92.8 → 100.0` (plus `22/22` short controls across core tiers). |
| **Tier-2 Brutal v2 (`H07–H12`)** | Complex templates, package clashes, PDF extraction, wide tables, `biblatex+biber+makeindex`, rasterized scans, strict publication-quality penalties | `qwen3.8-27b`: `49.6 → 100.0` (`5/5`); `hy4-flash`: `15.5 → 99.3` (`5/6`); `deepseek-v4.1-flash`: `3.2 → 98.3` (`5/6`); `gpt-6-luna`: `58.2 → 98.7`. |
| **Tier-3 Dense / OCR / Quadrature / Conference (`H13–H16`)** | Dense multi-page reports, scanned OCR + quadrature + abstention, strict 2-page conference template migration, 3-rep stability & blind multimodal review | `gpt-6-luna` 3-rep stability: `99.17/100` (`11/12` strict, `0` typographic deductions); blind multimodal judge gain `+18.8` to `+22.8` points vs baseline; autopsies of remaining edge cases directly drove `v5.0` early-partial `deliver.py`, quadrature math checks, and multi-error root-cause census. |
| **Reproduce locally** | Self-contained calibration example inside this Skill | `python -B scripts/texbuild.py --project examples/calibration --main main.tex --out ../calibration-build` |
