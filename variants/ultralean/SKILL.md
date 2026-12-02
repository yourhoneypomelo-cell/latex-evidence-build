---
name: latex-evidence-build
description: Lean high-autonomy scientific LaTeX authoring, bilingual academic writing, multi-error compilation diagnosis, and reproducible Harbor /input to /app/output verification.
---

# Scientific LaTeX Authoring, Compilation and Verification (UltraLean)

Solve the task cleanly in minimal turns, verify once deterministically, and deliver `/app/output/result.json` early. Never read `/skills/weekly-skill/scripts/*`, `/skills/weekly-skill/examples/*`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`.

## Core Workflow

1. **Read actual inputs & save early safety checkpoint (Turns 1–2):** Read `/input/case.json`, `/input/task.md`, data files, and starter `.tex`/`.cls`/`.bib` files. Extract source `.pdf` with `pdftotext -layout` (if scanned/empty, run ONE `pdftoppm -png -r 250` + `tesseract --psm 6` pass). Copy `/input/<project>` to `/app/work/<project>` with `chmod -R u+w /app/work/<project>`, and write an honest `status: "partial"` skeleton `/app/output/result.json` with exact `case_id` and all `output_contract` keys so timeouts never leave `/app/output` empty.
2. **Diagnose & compute with Python, edit with `write_file` (Turns 3–4):** If a broken starter has multiple errors, run `texbuild.py` once—on failure it automatically runs a non-halting **`root_cause_census`** grouping cascades to `file:line -> root cause -> fix`. Compute all means, sample SDs (`n - 1`), quadrature (`sqrt(sum((df/dx_i * sigma_i)^2))`), and relative changes (`(B-A)/A`) with Python/`measure.py` (never mentally). Write `.tex` files via `write_file` (never inline `python - <<'PY'` or shell heredocs).
3. **One-shot build + deterministic verification (Turns 5–6):**
   ```sh
   rm -rf /app/work/build && \
   python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build && \
   python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf
   ```
   Fix reported issues via `write_file` (cap 2–3 passes). **The first time `texbuild.py` exits `0` and `checks_to_resolve` is `[]`, stop tweaking and immediately run Step 4.**
4. **Deliver verifiable artifacts & validate contract (Turns 7–8):** Copy `/app/work/<project>` -> `/app/output/<project>` and `/app/work/build` -> `/app/output/build`, render 150-dpi `previews/page-*.png` via `pdftoppm`, and save `changes.diff` (`diff -ruN /input/<project> /app/output/<project>`). Write final `/app/output/result.json` with `case_id`, all `output_contract` fields, `status`, structured `sources` (`file:line/row/page`), **4-part `uncertainty`** (`missing_materials`, `conflicts_needing_human_confirmation`, `undeterminable`, `run_failures`), itemized `change_records`, and `compile_diagnostics` (plain ASCII strings). Validate and STOP:
   ```sh
   python -B /skills/weekly-skill/scripts/handoff.py --case /input/case.json --result /app/output/result.json
   ```

## High-Leverage Rules (Apply on First Write)

- **Academic writing, bilingual parity & honesty:** Respect audience, genre, page limits, and English word / Chinese character limits (`writing_metrics`); keep EN/ZH facts and numbers identical; hedge tentative source hypotheses; abstain on unsupported metrics (e.g. missing density/inputs); when notes conflict with data rows (e.g. `n=5` vs 4 rows), compute from actual data and flag the conflict in both text and `uncertainty.conflicts_needing_human_confirmation`.
- **Template & package hygiene:** Never edit or substitute a mandated `.cls`; populate every mandatory macro (`\keywords`, `\cnabstract`, `\affil`); keep `amsmath`/`graphicx`/`booktabs` early, `\usepackage[hidelinks]{hyperref}` near end, bare `\usepackage{cleveref}` after `hyperref` (`\Cref{...}`); wrap heading math with `\texorpdfstring`; never mix `natbib`+`biblatex` or duplicate conflicting `xcolor` options; prefer static TeX Live `.otf` fonts (`kpsewhich`) under XeLaTeX/CJK.
- **Equations, tables & floats:** Show explicit numeric substitutions before `\approx` (never `=` before rounded decimals or `=\approx`); keep units upright (`\mathrm{...}`); reference every `\label{eq:/tab:/fig:...}`; use `booktabs` three-line tables and NEVER wrap tables in `\resizebox`/`\scalebox`/`\adjustbox`; put `\\` before `%`; use `\textsuperscript{a}` + linked `\footnotesize` note beneath `\end{tabular}` (never `\footnote` in `tabular` or `\footnotetext` in floating `table`); `tabularx` uses `>{\raggedright\arraybackslash}X` (via `array`); `longtable` puts `\label` only in `\endfirsthead`; `twocolumn` uses `[htbp]` inside body sections and `0.47\linewidth` `minipage` boxes for side-by-side panels.
- **Missing class/engine/font:** Never fabricate data or swap `.cls`; deliver honest `status: "partial"` editable sources and record gaps in `uncertainty`.
- **Non-Harbor shortcuts:** Whole table -> raw `.tex` starting at `\begin{table}` (`\\` before `%`); single-command line -> `fill_fragment.py --emit tex` verbatim.
- Extended guides (open only if needed): [workflow.md](references/workflow.md), [complete-project.md](references/complete-project.md), [proofreading.md](references/proofreading.md), [repairs.md](references/repairs.md), [evidence.md](references/evidence.md).
