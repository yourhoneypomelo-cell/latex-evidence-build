---
name: latex-evidence-build
description: Lean, high-autonomy scientific LaTeX authoring, isolated multi-pass compilation with automatic Harbor output sync, deterministic proof linting, and contract verification.
---

# Lean High-Autonomy Scientific LaTeX Workflow

Work directly and fast. Do **not** read `/skills/weekly-skill/scripts/*`, `examples/*`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`. Never write scratch counting scripts (`count.py`, `est_*.py`).

## 1. Inspect inputs & copy writable working tree (Turns 1–2)
Read `/input/case.json`, `/input/task.md`, source data files (`.csv`/`.tsv`/`.xlsx`/`.docx`/`.pdf`/`.bib`), and starter `.tex`/`.cls` files directly. Copy the starter project to `/app/work/<project>` with `chmod -R u+w /app/work/<project>` (never modify `/input` or a mandated `.cls`). If `.xlsx`/`.docx`/scanned `.pdf` or multi-group CSV stats are present, optionally run ONE read-only scan:
```sh
python -B /skills/weekly-skill/scripts/source_audit.py scan --input /input --work /app/work
```
Treat actual source files as ground truth: compute means, sample SDs (`n-1`), relative changes `(B-A)/A`, and quadrature (`\sqrt{\sum (\partial f/\partial x_i\,\sigma_i)^2}`) in Python rather than mentally; abstain honestly on missing data and explicitly flag conflicts between prose notes and tabular rows.

## 2. Edit cleanly via `write_file` (Turns 2–4)
Edit `.tex`/`.bib` via `write_file` (**1–2 files per turn** to avoid output truncation; never shell heredocs). Core high-impact rules:
- **Writing & sync:** Match audience, genre, and ~20% margin under English word / Chinese char limits; delete all `TODO`/`TBD` placeholders; keep identical numbers, sample sizes, units, and caveats in EN/ZH text and across EVERY `.tex` section; hedge tentative hypotheses; delete ONLY duplicate child `\section{...}` (keep parent).
- **Math, tables & floats:** Show explicit substitutions before `\approx` (never `=` before rounded decimal or `=\approx`); upright units (`\mathrm{...}`); `booktabs` tables without `\resizebox`/`\scalebox`/`\adjustbox`; `\\` before `%`; escape `&` as `\&` in `.bib`; table notes via `\textsuperscript{a}` + `\par\smallskip{\raggedright\footnotesize...\par}` below `\end{tabular}`; `longtable` `\label` only in `\endfirsthead`; `twocolumn` multi-panel figures in `\begin{figure*}[t]` with two `0.47\linewidth` `minipage` boxes (`\hfill%`).
- **Packages & fonts:** `amsmath`/`graphicx`/`booktabs` early; `\usepackage[hidelinks]{hyperref}` near end; bare `\usepackage{cleveref}` after `hyperref`; no `natbib`+`biblatex` mix; static TeX Live `.otf` fonts via `kpsewhich` for XeLaTeX/CJK.

## 3. Compile (auto-syncs to `/app/output`) & lint in ONE step (Turns 4–6)
```sh
rm -rf /app/work/build && \
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build; \
if [ -f /app/work/build/manuscript.pdf ]; then \
  python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf; \
fi
```
- On failure, `texbuild.py` automatically runs a non-halting **`root_cause_census`** (`file:line -> root cause -> fix`).
- On every 0-error build, `texbuild.py` automatically prints `abstract_lengths` + `elapsed N/900 s` AND **auto-syncs** the compiled PDF, editable project, `changes.diff`, `build.json`, `pdf-fonts.txt`, and 150-dpi PNG previews directly into `/app/output`.
- Fix ONLY blocking `checks_to_resolve` (cap at **2** passes; ignore non-blocking `advisories`). **As soon as `errors=0` and `checks_to_resolve` is `[]` (or `elapsed >= 450 s`), STOP editing and write `/app/output/result.json` immediately.**

## 4. Write `/app/output/result.json` & validate (Turns 6–7)
Write `/app/output/result.json` via `write_file` (exact `case_id`, all `output_contract` fields, `status`, `sources` with `file:line/page/row`, 4-part `uncertainty` `{missing_materials, conflicts_needing_human_confirmation, undeterminable, run_failures}`, `change_records`, `compile_diagnostics`; plain ASCII strings, no raw LaTeX backslashes). Validate once and STOP:
```sh
python -B /skills/weekly-skill/scripts/deliver.py finalize --case /input/case.json --input /input --work /app/work --out /app/output
```

## Non-Harbor shortcuts
- **Whole data table (raw):** Output ONLY raw `.tex` starting at `\begin{table}` (`\\` before `%`).
- **One editable line:** Run `fill_fragment.py --emit tex` and output ONLY that single raw LaTeX line verbatim.
- References (open only if needed): [repairs.md](references/repairs.md), [complete-project.md](references/complete-project.md), [proofreading.md](references/proofreading.md), [workflow.md](references/workflow.md), [evidence.md](references/evidence.md).
