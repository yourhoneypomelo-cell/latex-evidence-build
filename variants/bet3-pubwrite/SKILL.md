---
name: latex-evidence-build
description: Publication-grade scientific LaTeX authoring, bilingual EN/ZH fidelity, rigorous uncertainty and provenance attribution, deterministic multi-error compilation, and zero-fail Harbor delivery.
---

# Publication-Grade Scientific LaTeX Authoring & Provenance Skill

Optimize simultaneously for **editorial publication quality**, **source-faithful quantitative precision**, **bilingual EN/ZH parity**, **honest uncertainty calibration**, and **zero-fail reproducible LaTeX builds**. Never read `/skills/weekly-skill/scripts/*`, `examples/*`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`. Never write scratch word-counting scripts (`count.py`, `est_*.py`) — `texbuild.py` prints `abstract_lengths` and `elapsed N/900 s` automatically.

## Phase 1 — Evidence Inventory & Pre-Write Editorial Contract (Turns 1–2)

Read `/input/case.json`, `/input/task.md`, and starter `.tex`/`.cls`/`.bib` while running ONE init + source audit command:
```sh
python -B /skills/weekly-skill/scripts/deliver.py init --case /input/case.json --input /input --work /app/work --out /app/output && \
python -B /skills/weekly-skill/scripts/source_audit.py scan --input /input --work /app/work
```
Before writing a single line of prose, lock these five **Editorial Contract** invariants from the actual materials:
1. **Audience, genre & register:** Match the exact venue (journal article, conference paper, point-by-point rebuttal, technical brief, bilingual abstract) with objective, concise, publication-ready academic prose; eliminate every `TODO`/`TBD`/placeholder.
2. **Word/character budget:** Draft abstracts and constrained sections **~15–20% below** stated English word or Chinese character ceilings on the first pass (verify via `texbuild.py` `abstract_lengths`).
3. **Quantitative ground truth & conflict honesty:** Use ONLY exact `source_audit.py` / `measure.py` statistics (`n`, mean, sample SD `n-1`, quadrature `\sqrt{\sum (\partial f/\partial x_i\,\sigma_i)^2}`, relative change `(B-A)/A` with explicit signs and trailing zeros). Never average conflicting sources; when prose notes contradict supplied table rows, compute from actual rows AND explicitly document the discrepancy in the manuscript AND `uncertainty.conflicts_needing_human_confirmation`.
4. **Epistemic hedging & abstention:** Distinguish measured outcomes from tentative mechanisms/hypotheses (keep tentative hypotheses explicitly hedged: "may reflect", "is consistent with", "preliminary"). Abstain cleanly on any metric lacking required source data (never fabricate numbers) and record it under `uncertainty.missing_materials` / `uncertainty.undeterminable`.
5. **Bilingual EN/ZH & cross-section mirror:** Every revised number, sample size (`n=...`), unit, confidence/SD interval, and methodological caveat must match identically between English and Chinese text AND across **every** `.tex` file (Abstract, Introduction, Results, Tables, Captions, Discussion, Conclusion).

## Phase 2 — Surgical LaTeX Authoring & Compilation (Turns 3–5)

- If the starter project is broken and errors must be reported, run `texbuild.py` once first for its non-halting **`root_cause_census`** (`file:line -> root cause -> fix`) and use `deliver.py init`'s `compile_diagnostics_seed`.
- Write edited `.tex`/`.bib` files via `write_file` (**1–2 files per turn** to prevent reply truncation; never shell heredocs). Never alter a mandated `.cls`. Keep parent `\section{...}` and delete ONLY duplicate child `\section{...}` in `\input` files.
- **Typographic & structural standards:**
  - `booktabs` three-line tables; NEVER wrap tables in `\resizebox`/`\scalebox`/`\adjustbox`; `\\` before `%`; escape `&` as `\&` in `.bib`; `tabularx` with `>{\raggedright\arraybackslash}X`; `longtable` `\caption`/`\label` ONLY in `\endfirsthead`; table notes via `\textsuperscript{a}` + `\par\smallskip{\raggedright\footnotesize\textsuperscript{a}\,Note.\par}` below `\end{tabular}`.
  - Upright units (`\mathrm{...}`); explicit numeric substitutions before `\approx` (never `=` before rounded decimal or `=\approx`); reference every requested `\label{...}`; `twocolumn` multi-panel figures in `\begin{figure*}[t]` with two `0.47\linewidth` `minipage` boxes (`\hfill%`); `\usepackage[hidelinks]{hyperref}` near end + bare `\usepackage{cleveref}` after (`\Cref{...}`); static TeX Live `.otf` fonts via `kpsewhich` for XeLaTeX/CJK.
- Build + verify in ONE shell call (`texbuild.py` auto-syncs every 0-error PDF, editable tree, `changes.diff`, and previews to `/app/output`):
```sh
rm -rf /app/work/build && \
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build; \
if [ -f /app/work/build/manuscript.pdf ]; then \
  python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf && \
  pdftotext -layout /app/work/build/manuscript.pdf - | head -n 80; \
fi
```
Resolve ONLY blocking `checks_to_resolve` (cap at **2** repair passes; ignore non-blocking `< 6pt` advisories). **As soon as `errors=0` and `checks_to_resolve` is `[]` (or `elapsed >= 450 s`), STOP editing and run Phase 3 immediately.**

## Phase 3 — Auditable Provenance `result.json` & Finalize (Turns 6–8)

Write `/app/output/result.json` via `write_file` (plain ASCII JSON strings, no raw LaTeX backslashes) with:
- Exact `case_id`, all `output_contract` fields, and honest `status` (`"completed"` or `"partial"` when a mandated class/engine/datum is genuinely missing).
- Dense, human-auditable `"sources"`: every key quantitative claim and editorial decision mapped as `{"claim": "...", "source": "<exact-file>:<line/page/row>", "target": "<tex-file>:<line/section>"}`.
- Itemized `"change_records"`: explicit before -> after summary per edited file/section (plus `"compile_diagnostics"` with exact `file:line` when fixing broken builds).
- Structured 4-part `"uncertainty"`: `{"missing_materials": [], "conflicts_needing_human_confirmation": [], "undeterminable": [], "run_failures": []}`.

Then run ONE finalize command (verifies untouched `.cls` SHA-256, `sources` file/line existence, `changes.diff`, 150-dpi previews, `build/reproducibility.md`, and `handoff.py`) and STOP:
```sh
python -B /skills/weekly-skill/scripts/deliver.py finalize --case /input/case.json --input /input --work /app/work --out /app/output
```

## Non-Harbor shortcuts & references
- **Whole data table (raw):** Output ONLY raw `.tex` starting at `\begin{table}` (`\\` before `%`).
- **One editable line:** Run `fill_fragment.py --emit tex` and output ONLY that single raw LaTeX line verbatim.
- Open only if needed: [workflow.md](references/workflow.md), [complete-project.md](references/complete-project.md), [proofreading.md](references/proofreading.md), [repairs.md](references/repairs.md), [evidence.md](references/evidence.md).
