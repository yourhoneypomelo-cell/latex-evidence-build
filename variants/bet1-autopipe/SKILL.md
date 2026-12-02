---
name: latex-evidence-build
description: Strict 3-step deterministic LaTeX authoring, bilingual academic writing, multi-error root-cause diagnosis, and zero-fail Harbor /input to /app/output delivery.
---

# Deterministic 3-Step Scientific LaTeX Pipeline

Execute Steps 1 -> 2 -> 3 in order. Do **not** read `/skills/weekly-skill/scripts/*`, `/skills/weekly-skill/examples/*`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`. **NEVER write scratch counting/patching scripts (`count.py`, `est_*.py`, `fix_*.py`, `try_*.py`)** — draft abstracts ~20% below word/char limits on first write; `texbuild.py` prints exact `abstract_lengths` and `elapsed N/900 s` automatically.

## Step 1 — Initialize checkpoint, scan all materials & diagnose starter (Turns 1–2)

Read `/input/case.json`, `/input/task.md`, and starter `.tex`/`.cls`/`.bib` files, and run ONE command:
```sh
python -B /skills/weekly-skill/scripts/deliver.py init --case /input/case.json --input /input --work /app/work --out /app/output && \
python -B /skills/weekly-skill/scripts/source_audit.py scan --input /input --work /app/work
```
- `deliver.py init` mirrors `/input/<project>` to `/app/work/<project>` AND `/app/output/<project>` (`chmod u+w`), starts the 900 s clock, writes an honest `partial` skeleton `/app/output/result.json`, and prints class-mandated macros, `starter_static_issues` (including duplicate parent/child `\section` headings — keep parent, delete ONLY child!), and `compile_diagnostics_seed` (`file:line`).
- `source_audit.py scan` computes exact CSV/TSV/`.xlsx` group `n`/mean/sample-SD (`n-1`), extracts `.pdf` (auto 250-dpi OCR if scanned) and `.docx`, audits `.bib`, and flags cross-file conflicts, missing-material cues, and tentative hypotheses. **Use these exact computed numbers — never compute means, sample SDs, or quadrature mentally.**
- If the starter fails to compile and the task asks to list fixed errors, run `texbuild.py` once first: on failure it runs a non-halting **`root_cause_census`** listing every `file:line -> root cause -> fix`.

## Step 2 — Edit via `write_file`, compile (auto-sync) & pass blocking checks (Turns 3–5)

Write edited `.tex` files via `write_file` ONLY (**1–2 files per turn** to avoid output truncation; never inline `python - <<'PY'` or `cat <<'EOF'`). Never edit or swap a mandated `.cls`. Apply these hard rules on first write:
- **Writing, bilingual parity & cross-section sync:** Match audience, genre, and English word / Chinese character limits (~20% safety margin); remove all `TODO`/`TBD` placeholders; keep identical numbers, units, sample sizes, and caveats across bilingual abstracts and across ALL `.tex` sections (Abstract, Results, Tables, Discussion, Conclusion); hedge tentative hypotheses; abstain on unsupported metrics; compute strictly from supplied rows when prose notes conflict with tabular data and flag the conflict in prose AND `result.json`.
- **Equations & units:** Show explicit numeric substitutions before `\approx` (never `=` before rounded decimal or `=\approx`); keep units upright (`\mathrm{...}`); combine independent uncertainties in quadrature (`\sqrt{\sum (\partial f/\partial x_i\,\sigma_i)^2}`); reference every requested `\label{...}` with `\eqref`/`\ref`.
- **Tables, floats, BibTeX & packages:** `booktabs` three-line tables; NEVER wrap tables in `\resizebox`/`\scalebox`/`\adjustbox`; put `\\` before `%`; escape `&` as `\&` inside `.bib`; use `\textsuperscript{a}` + `\par\smallskip{\raggedright\footnotesize\textsuperscript{a}\,Note.\par}` below `\end{tabular}` (never `\footnote` in `tabular` or `\footnotetext` in floating `table`); `tabularx` with `>{\raggedright\arraybackslash}X` (via `array`); `longtable` `\label` only in `\endfirsthead`; `amsmath`/`graphicx`/`booktabs` early, `\usepackage[hidelinks]{hyperref}` near end, bare `\usepackage{cleveref}` after `hyperref` (`\Cref{...}`); no `natbib`+`biblatex` mix; static TeX Live `.otf` fonts via `kpsewhich` for XeLaTeX/CJK; two-column multi-panel figures in `\begin{figure*}[t]` with two `0.47\linewidth` `minipage` boxes (`\hfill%`).

Then run ONE combined build + lint command (`texbuild.py` automatically syncs every 0-error PDF, editable project, `changes.diff`, and previews into `/app/output` and prints `abstract_lengths` + `elapsed N/900 s`):
```sh
rm -rf /app/work/build && \
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build; \
if [ -f /app/work/build/manuscript.pdf ]; then \
  python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf; \
fi
```
Fix ONLY blocking `checks_to_resolve` in ONE `write_file` pass (ignore non-blocking `advisories`; cap at **2** polish passes). **The very first time `errors=0` and `checks_to_resolve` is `[]` (or whenever `elapsed >= 450 s`), STOP editing and immediately execute Step 3.**

## Step 3 — Write final `result.json` & finalize delivery (Turns 6–7)

Write `/app/output/result.json` via `write_file` with exact `case_id`, all `output_contract` fields, `status`, structured `sources` (`[{"claim","source","target"}]`), **4-part `uncertainty`** (`{"missing_materials":[],"conflicts_needing_human_confirmation":[],"undeterminable":[],"run_failures":[]}`), itemized `change_records`, and `compile_diagnostics` (plain ASCII strings, no raw LaTeX backslashes). Then run ONE finalize command and STOP:
```sh
python -B /skills/weekly-skill/scripts/deliver.py finalize --case /input/case.json --input /input --work /app/work --out /app/output
```

## Non-Harbor shortcuts & extended guides
- **Whole data table (raw output):** Compute in one batch and output ONLY raw `.tex` starting at `\begin{table}` (`\\` before `%`).
- **One editable line:** Run `fill_fragment.py --emit tex` and output ONLY that single raw LaTeX line verbatim.
- Extended references (open only if needed): [workflow.md](references/workflow.md), [complete-project.md](references/complete-project.md), [proofreading.md](references/proofreading.md), [repairs.md](references/repairs.md), [evidence.md](references/evidence.md).
