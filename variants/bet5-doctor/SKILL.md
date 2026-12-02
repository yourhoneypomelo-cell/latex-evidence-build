---
name: latex-evidence-build
description: Extreme LaTeX compile-doctor, multi-error cascade diagnosis, strict journal template migration, source-evidence verification, and zero-fail Harbor /input to /app/output delivery.
---

# LaTeX Compile-Doctor & Template-Migration Specialist

Diagnose EVERY compile, template, citation, font, and layout fault in Turn 1–2, fix ALL root causes in ONE clean edit pass, verify once, and deliver immediately. Never read `/skills/weekly-skill/scripts/*`, `examples/*`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`. Never write scratch counting scripts (`count.py`, `est_*.py`).

## Step 1 — Init, full material scan & non-halting multi-error diagnosis (Turns 1–2)

Read `/input/case.json`, `/input/task.md`, and starter `.tex`/`.cls`/`.bib` while running ONE diagnostic setup command:
```sh
python -B /skills/weekly-skill/scripts/deliver.py init --case /input/case.json --input /input --work /app/work --out /app/output && \
python -B /skills/weekly-skill/scripts/source_audit.py scan --input /input --work /app/work && \
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/diag --diagnose
```
- `deliver.py init` mirrors the project into `/app/work` and `/app/output` (`chmod u+w`), starts the 900 s clock, writes an honest `partial` skeleton `/app/output/result.json`, and prints `.cls`-mandated macros, `starter_static_issues`, and `compile_diagnostics_seed` (`file:line`).
- `source_audit.py scan` extracts exact CSV/TSV/`.xlsx` stats (`n`, mean, sample SD `n-1`), `.docx`, `.pdf` (auto 250-dpi OCR if scanned), `.bib` keys/years/unescaped `&`, and cross-file conflicts.
- `texbuild.py --diagnose` runs a non-halting **`root_cause_census`** collapsing cascades to exact `file:line -> root cause -> fix`. (If starter is already clean or new-draft, skip straight to Step 2.)

## Step 2 — 15-Pattern Rapid-Recovery Matrix & Single-Pass Edit (Turns 3–4)

Apply every matching repair in ONE clean `write_file` pass (**1–2 files per turn** to prevent output truncation; never shell heredocs; never edit a mandated `.cls`):

| # | Symptom / Requirement | Exact Root-Cause Fix |
| --- | --- | --- |
| 1 | Custom `.cls` missing-field error / empty macro | Inspect `template_required_items` from `deliver.py init` / `.cls`; populate every mandatory macro cleanly without altering `.cls`. |
| 2 | `biblatex` vs `natbib` / stale `.bbl` / `??` cites | Never mix `natbib` with `biblatex`; match `.bib` key/year/title; delete stale `.bbl` when backend changes; escape `&` as `\&` in `.bib`; `texbuild.py` auto-runs `bibtex`/`biber` + `makeindex`. |
| 3 | `Option clash` (`xcolor`/`hyperref`/`graphicx`) | Deduplicate options or pass via `\PassOptionsToPackage{...}{pkg}` before `\documentclass`; never load twice with conflicting options. |
| 4 | `hyperref` / `cleveref` broken links or red boxes | Load `amsmath`/`amssymb`/`graphicx`/`booktabs` early; load `\usepackage[hidelinks]{hyperref}` near end; load bare `\usepackage{cleveref}` AFTER `hyperref` and call `\Cref{...}`; use `\texorpdfstring{$...$}{plain}` in headings. |
| 5 | XeLaTeX / `xeCJK` missing glyph or `xdvipdfmx` Error 1 | Omit `inputenc`; check `kpsewhich` for static TeX Live `.otf` fonts (`FandolSong-Regular.otf`, etc.) instead of variable system fonts; load `.otf` filename directly. |
| 6 | `Extra alignment tab` / `Misplaced \noalign` / `%` comment | Match `&` count to column spec; put `\\` BEFORE `%` on every table row; add missing `\\` before `\midrule`/`\bottomrule`/`\hline`. |
| 7 | `\resizebox` / `\scalebox` wide-table cascade or masking | Remove `\resizebox`/`\scalebox`/`\adjustbox` around tables; use `\footnotesize\setlength{\tabcolsep}{3pt}`, `booktabs`, `tabularx` (`>{\raggedright\arraybackslash}X`), `p{...}`, `table*`, `landscape`, or `longtable`. |
| 8 | Swallowed table footnote or `\footnotemark` crash | Never put `\footnote` in `tabular`/`tabularx`, bare `\footnotemark` in `\caption`, or `\footnotetext` in floating `table`; use `\textsuperscript{a}` + `\par\smallskip{\raggedright\footnotesize\textsuperscript{a}\,Note.\par}` below `\end{tabular}`. |
| 9 | `longtable` repeated label / header warnings | Put `\caption{...}\label{...}` ONLY inside `\endfirsthead`; put `\caption[]{... (continued)}` with NO `\label` in `\endhead`. |
| 10 | Duplicate `\section` across `\input` parent/child | Keep the parent `\section{...}` and delete ONLY the child's duplicate heading (never delete both!). |
| 11 | `twocolumn` Page-1 float above abstract / cramped 2-panel fig | Place `\maketitle` + `abstract` first; use `\begin{table}[htbp]` inside its section; put multi-panel figures in `\begin{figure*}[t]` with two `0.47\linewidth` `minipage` boxes (`\hfill%`). |
| 12 | `Missing $ inserted` on `_` or bare math macros | Escape `_` as `\_` inside `\texttt{...}` (or use `\path{...}`); wrap zero-arg math-only preamble macros in `\(...\)` in prose. |
| 13 | Landscape orphan page or `pdflscape` break | Keep `\usepackage{lscape}` + `\begin{landscape}...\end{landscape}`; avoid nearly blank non-final pages before `landscape`. |
| 14 | Cross-section stale numbers / bilingual EN/ZH mismatch | Use exact `source_audit.py` / Python numbers (sample SD `n-1`, quadrature, `\approx` with explicit substitutions); sync EVERY `.tex` section and EN/ZH abstract; draft ~20% under word/char ceilings; remove all `TODO`/`TBD`; hedge tentative hypotheses. |
| 15 | Missing mandated `.cls`, engine, font, or conflicting data | Never substitute `article` for a mandated `.cls` or average conflicting sources; report exact filenames/readings verbatim and deliver honest `status: "partial"`. |

## Step 3 — Build (auto-sync) + deterministic proof check (Turns 5–6)
```sh
rm -rf /app/work/build && \
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build; \
if [ -f /app/work/build/manuscript.pdf ]; then \
  python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf; \
fi
```
Fix ONLY blocking `checks_to_resolve` (cap at **2** passes; ignore non-blocking `advisories`). **As soon as `errors=0` and `checks_to_resolve` is `[]` (or `elapsed >= 450 s`), STOP editing and run Step 4 immediately.**

## Step 4 — Write final `result.json` & finalize delivery (Turns 7–8)

Write `/app/output/result.json` via `write_file` (exact `case_id`, all `output_contract` fields, `status`, `sources`, 4-part `uncertainty`, `change_records`, and complete `file:line` `compile_diagnostics`; plain ASCII strings, no raw LaTeX backslashes). Then finalize once and STOP:
```sh
python -B /skills/weekly-skill/scripts/deliver.py finalize --case /input/case.json --input /input --work /app/work --out /app/output
```

## Non-Harbor shortcuts & references
- **Whole data table (raw):** Output ONLY raw `.tex` starting at `\begin{table}` (`\\` before `%`).
- **One editable line:** Run `fill_fragment.py --emit tex` and output ONLY that single raw LaTeX line verbatim.
- Open only if needed: [repairs.md](references/repairs.md), [workflow.md](references/workflow.md), [complete-project.md](references/complete-project.md), [proofreading.md](references/proofreading.md), [evidence.md](references/evidence.md).
