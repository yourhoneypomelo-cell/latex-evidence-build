"""Build and audit the complete 7-submission pre-midnight portfolio (v6.4, v6.5 Flagship, and 5 orthogonal bets).

Preserves the frozen sniper-verified .tmp/variants/v64-deep snapshot intact!
"""

import hashlib
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops"))
from package_skill import pack

REPO_BASE = "https://github.com/yourhoneypomelo-cell/latex-evidence-build"

FORBIDDEN_OVERFIT = re.compile(
    r"cnabstract|\bn\s*=\s*5\b|MOCK-W13|mock-case|jcr\.cls|Li2024ceria",
    re.I,
)
SECRET_LIKE = re.compile(
    r"cpk_[A-Za-z0-9_-]{16,}|user_[A-Za-z0-9]{20,}|agt_codex_[A-Za-z0-9]{16,}|"
    r"gh[opusr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)

# ---------------------------------------------------------------------------
# Bet 1: Ultra-crisp 65-line linear 3-step deterministic pipeline (v6.5 scripts)
# ---------------------------------------------------------------------------
BET1_AUTOPIPE_SKILL = """---
name: latex-evidence-build
description: Strict 3-step deterministic LaTeX authoring, bilingual academic writing, multi-error root-cause diagnosis, and zero-fail Harbor /input to /app/output delivery.
---

# Deterministic 3-Step Scientific LaTeX Pipeline

Execute Steps 1 -> 2 -> 3 in order. Do **not** read `/skills/weekly-skill/scripts/*`, `/skills/weekly-skill/examples/*`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`. **NEVER write scratch counting/patching scripts (`count.py`, `est_*.py`, `fix_*.py`, `try_*.py`)** — draft abstracts ~20% below word/char limits on first write; `texbuild.py` prints exact `abstract_lengths` and `elapsed N/900 s` automatically.

## Step 1 — Initialize checkpoint, scan all materials & diagnose starter (Turns 1–2)

Read `/input/case.json`, `/input/task.md`, and starter `.tex`/`.cls`/`.bib` files, and run ONE command:
```sh
python -B /skills/weekly-skill/scripts/deliver.py init --case /input/case.json --input /input --work /app/work --out /app/output && \\
python -B /skills/weekly-skill/scripts/source_audit.py scan --input /input --work /app/work
```
- `deliver.py init` mirrors `/input/<project>` to `/app/work/<project>` AND `/app/output/<project>` (`chmod u+w`), starts the 900 s clock, writes an honest `partial` skeleton `/app/output/result.json`, and prints class-mandated macros, `starter_static_issues` (including duplicate parent/child `\\section` headings — keep parent, delete ONLY child!), and `compile_diagnostics_seed` (`file:line`).
- `source_audit.py scan` computes exact CSV/TSV/`.xlsx` group `n`/mean/sample-SD (`n-1`), extracts `.pdf` (auto 250-dpi OCR if scanned) and `.docx`, audits `.bib`, and flags cross-file conflicts, missing-material cues, and tentative hypotheses. **Use these exact computed numbers — never compute means, sample SDs, or quadrature mentally.**
- If the starter fails to compile and the task asks to list fixed errors, run `texbuild.py` once first: on failure it runs a non-halting **`root_cause_census`** listing every `file:line -> root cause -> fix`.

## Step 2 — Edit via `write_file`, compile (auto-sync) & pass blocking checks (Turns 3–5)

Write edited `.tex` files via `write_file` ONLY (**1–2 files per turn** to avoid output truncation; never inline `python - <<'PY'` or `cat <<'EOF'`). Never edit or swap a mandated `.cls`. Apply these hard rules on first write:
- **Writing, bilingual parity & cross-section sync:** Match audience, genre, and English word / Chinese character limits (~20% safety margin); remove all `TODO`/`TBD` placeholders; keep identical numbers, units, sample sizes, and caveats across bilingual abstracts and across ALL `.tex` sections (Abstract, Results, Tables, Discussion, Conclusion); hedge tentative hypotheses; abstain on unsupported metrics; compute strictly from supplied rows when prose notes conflict with tabular data and flag the conflict in prose AND `result.json`.
- **Equations & units:** Show explicit numeric substitutions before `\\approx` (never `=` before rounded decimal or `=\\approx`); keep units upright (`\\mathrm{...}`); combine independent uncertainties in quadrature (`\\sqrt{\\sum (\\partial f/\\partial x_i\\,\\sigma_i)^2}`); reference every requested `\\label{...}` with `\\eqref`/`\\ref`.
- **Tables, floats, BibTeX & packages:** `booktabs` three-line tables; NEVER wrap tables in `\\resizebox`/`\\scalebox`/`\\adjustbox`; put `\\\\` before `%`; escape `&` as `\\&` inside `.bib`; use `\\textsuperscript{a}` + `\\par\\smallskip{\\raggedright\\footnotesize\\textsuperscript{a}\\,Note.\\par}` below `\\end{tabular}` (never `\\footnote` in `tabular` or `\\footnotetext` in floating `table`); `tabularx` with `>{\\raggedright\\arraybackslash}X` (via `array`); `longtable` `\\label` only in `\\endfirsthead`; `amsmath`/`graphicx`/`booktabs` early, `\\usepackage[hidelinks]{hyperref}` near end, bare `\\usepackage{cleveref}` after `hyperref` (`\\Cref{...}`); no `natbib`+`biblatex` mix; static TeX Live `.otf` fonts via `kpsewhich` for XeLaTeX/CJK; two-column multi-panel figures in `\\begin{figure*}[t]` with two `0.47\\linewidth` `minipage` boxes (`\\hfill%`).

Then run ONE combined build + lint command (`texbuild.py` automatically syncs every 0-error PDF, editable project, `changes.diff`, and previews into `/app/output` and prints `abstract_lengths` + `elapsed N/900 s`):
```sh
rm -rf /app/work/build && \\
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build; \\
if [ -f /app/work/build/manuscript.pdf ]; then \\
  python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf; \\
fi
```
Fix ONLY blocking `checks_to_resolve` in ONE `write_file` pass (ignore non-blocking `advisories`; cap at **2** polish passes). **The very first time `errors=0` and `checks_to_resolve` is `[]` (or whenever `elapsed >= 450 s`), STOP editing and immediately execute Step 3.**

## Step 3 — Write final `result.json` & finalize delivery (Turns 6–7)

Write `/app/output/result.json` via `write_file` with exact `case_id`, all `output_contract` fields, `status`, structured `sources` (`[{"claim","source","target"}]`), **4-part `uncertainty`** (`{"missing_materials":[],"conflicts_needing_human_confirmation":[],"undeterminable":[],"run_failures":[]}`), itemized `change_records`, and `compile_diagnostics` (plain ASCII strings, no raw LaTeX backslashes). Then run ONE finalize command and STOP:
```sh
python -B /skills/weekly-skill/scripts/deliver.py finalize --case /input/case.json --input /input --work /app/work --out /app/output
```

## Non-Harbor shortcuts & extended guides
- **Whole data table (raw output):** Compute in one batch and output ONLY raw `.tex` starting at `\\begin{table}` (`\\\\` before `%`).
- **One editable line:** Run `fill_fragment.py --emit tex` and output ONLY that single raw LaTeX line verbatim.
- Extended references (open only if needed): [workflow.md](references/workflow.md), [complete-project.md](references/complete-project.md), [proofreading.md](references/proofreading.md), [repairs.md](references/repairs.md), [evidence.md](references/evidence.md).
"""

# ---------------------------------------------------------------------------
# Bet 2: Safe-Delivery-First + Bounded 1-Turn Post-Finalize Multimodal Visual Audit
# ---------------------------------------------------------------------------
VISUAL_APPEND_MARKER = "Fix any `handoff` error, `provenance_advisory`, or `source_audit` issue in one pass, then STOP."
VISUAL_APPEND_REPLACEMENT = (
    "Fix any `handoff` error, `provenance_advisory`, or `source_audit` issue in one pass.\n"
    "5. **Bounded 1-turn multimodal visual audit AFTER safe delivery (only if vision tools exist and `elapsed < 450 s`):** "
    "Step 4 has ALREADY persisted a complete verified `/app/output/result.json`, editable project, `changes.diff`, and 150-dpi `/app/output/previews/page-*.png`. "
    "If you have an image-inspection tool and `elapsed < 450 s`, inspect `page-1.png` (and `page-2.png` / last page if multi-page) ONCE specifically for visual defects that static log checks miss: "
    "(a) overlapping text/floats or clipped table/equation margins, (b) misplaced page-1 `twocolumn` float above abstract, (c) squashed or vertically stacked multi-panel figures that should span `figure*`, (d) missing/garbled CJK or math glyphs, or (e) nearly empty trailing/orphan pages. "
    "If visually clean (or no vision tool is exposed), **STOP immediately**. If a genuine visual defect appears, apply **AT MOST ONE** targeted `write_file` repair, rebuild once via Step 3, re-run `deliver.py finalize` once, and **STOP**."
)

# ---------------------------------------------------------------------------
# Bet 3: Publication-Grade Academic Writing, Bilingual Parity & Deep Provenance Specialist
# ---------------------------------------------------------------------------
BET3_PUBWRITE_SKILL = """---
name: latex-evidence-build
description: Publication-grade scientific LaTeX authoring, bilingual EN/ZH fidelity, rigorous uncertainty and provenance attribution, deterministic multi-error compilation, and zero-fail Harbor delivery.
---

# Publication-Grade Scientific LaTeX Authoring & Provenance Skill

Optimize simultaneously for **editorial publication quality**, **source-faithful quantitative precision**, **bilingual EN/ZH parity**, **honest uncertainty calibration**, and **zero-fail reproducible LaTeX builds**. Never read `/skills/weekly-skill/scripts/*`, `examples/*`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`. Never write scratch word-counting scripts (`count.py`, `est_*.py`) — `texbuild.py` prints `abstract_lengths` and `elapsed N/900 s` automatically.

## Phase 1 — Evidence Inventory & Pre-Write Editorial Contract (Turns 1–2)

Read `/input/case.json`, `/input/task.md`, and starter `.tex`/`.cls`/`.bib` while running ONE init + source audit command:
```sh
python -B /skills/weekly-skill/scripts/deliver.py init --case /input/case.json --input /input --work /app/work --out /app/output && \\
python -B /skills/weekly-skill/scripts/source_audit.py scan --input /input --work /app/work
```
Before writing a single line of prose, lock these five **Editorial Contract** invariants from the actual materials:
1. **Audience, genre & register:** Match the exact venue (journal article, conference paper, point-by-point rebuttal, technical brief, bilingual abstract) with objective, concise, publication-ready academic prose; eliminate every `TODO`/`TBD`/placeholder.
2. **Word/character budget:** Draft abstracts and constrained sections **~15–20% below** stated English word or Chinese character ceilings on the first pass (verify via `texbuild.py` `abstract_lengths`).
3. **Quantitative ground truth & conflict honesty:** Use ONLY exact `source_audit.py` / `measure.py` statistics (`n`, mean, sample SD `n-1`, quadrature `\\sqrt{\\sum (\\partial f/\\partial x_i\\,\\sigma_i)^2}`, relative change `(B-A)/A` with explicit signs and trailing zeros). Never average conflicting sources; when prose notes contradict supplied table rows, compute from actual rows AND explicitly document the discrepancy in the manuscript AND `uncertainty.conflicts_needing_human_confirmation`.
4. **Epistemic hedging & abstention:** Distinguish measured outcomes from tentative mechanisms/hypotheses (keep tentative hypotheses explicitly hedged: "may reflect", "is consistent with", "preliminary"). Abstain cleanly on any metric lacking required source data (never fabricate numbers) and record it under `uncertainty.missing_materials` / `uncertainty.undeterminable`.
5. **Bilingual EN/ZH & cross-section mirror:** Every revised number, sample size (`n=...`), unit, confidence/SD interval, and methodological caveat must match identically between English and Chinese text AND across **every** `.tex` file (Abstract, Introduction, Results, Tables, Captions, Discussion, Conclusion).

## Phase 2 — Surgical LaTeX Authoring & Compilation (Turns 3–5)

- If the starter project is broken and errors must be reported, run `texbuild.py` once first for its non-halting **`root_cause_census`** (`file:line -> root cause -> fix`) and use `deliver.py init`'s `compile_diagnostics_seed`.
- Write edited `.tex`/`.bib` files via `write_file` (**1–2 files per turn** to prevent reply truncation; never shell heredocs). Never alter a mandated `.cls`. Keep parent `\\section{...}` and delete ONLY duplicate child `\\section{...}` in `\\input` files.
- **Typographic & structural standards:**
  - `booktabs` three-line tables; NEVER wrap tables in `\\resizebox`/`\\scalebox`/`\\adjustbox`; `\\\\` before `%`; escape `&` as `\\&` in `.bib`; `tabularx` with `>{\\raggedright\\arraybackslash}X`; `longtable` `\\caption`/`\\label` ONLY in `\\endfirsthead`; table notes via `\\textsuperscript{a}` + `\\par\\smallskip{\\raggedright\\footnotesize\\textsuperscript{a}\\,Note.\\par}` below `\\end{tabular}`.
  - Upright units (`\\mathrm{...}`); explicit numeric substitutions before `\\approx` (never `=` before rounded decimal or `=\\approx`); reference every requested `\\label{...}`; `twocolumn` multi-panel figures in `\\begin{figure*}[t]` with two `0.47\\linewidth` `minipage` boxes (`\\hfill%`); `\\usepackage[hidelinks]{hyperref}` near end + bare `\\usepackage{cleveref}` after (`\\Cref{...}`); static TeX Live `.otf` fonts via `kpsewhich` for XeLaTeX/CJK.
- Build + verify in ONE shell call (`texbuild.py` auto-syncs every 0-error PDF, editable tree, `changes.diff`, and previews to `/app/output`):
```sh
rm -rf /app/work/build && \\
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build; \\
if [ -f /app/work/build/manuscript.pdf ]; then \\
  python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf && \\
  pdftotext -layout /app/work/build/manuscript.pdf - | head -n 80; \\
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
- **Whole data table (raw):** Output ONLY raw `.tex` starting at `\\begin{table}` (`\\\\` before `%`).
- **One editable line:** Run `fill_fragment.py --emit tex` and output ONLY that single raw LaTeX line verbatim.
- Open only if needed: [workflow.md](references/workflow.md), [complete-project.md](references/complete-project.md), [proofreading.md](references/proofreading.md), [repairs.md](references/repairs.md), [evidence.md](references/evidence.md).
"""

# ---------------------------------------------------------------------------
# Bet 4: Frontier-Model High-Autonomy Minimalist (~65 lines, zero wrapper ceremony)
# ---------------------------------------------------------------------------
BET4_MINIMAL_SKILL = """---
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
Treat actual source files as ground truth: compute means, sample SDs (`n-1`), relative changes `(B-A)/A`, and quadrature (`\\sqrt{\\sum (\\partial f/\\partial x_i\\,\\sigma_i)^2}`) in Python rather than mentally; abstain honestly on missing data and explicitly flag conflicts between prose notes and tabular rows.

## 2. Edit cleanly via `write_file` (Turns 2–4)
Edit `.tex`/`.bib` via `write_file` (**1–2 files per turn** to avoid output truncation; never shell heredocs). Core high-impact rules:
- **Writing & sync:** Match audience, genre, and ~20% margin under English word / Chinese char limits; delete all `TODO`/`TBD` placeholders; keep identical numbers, sample sizes, units, and caveats in EN/ZH text and across EVERY `.tex` section; hedge tentative hypotheses; delete ONLY duplicate child `\\section{...}` (keep parent).
- **Math, tables & floats:** Show explicit substitutions before `\\approx` (never `=` before rounded decimal or `=\\approx`); upright units (`\\mathrm{...}`); `booktabs` tables without `\\resizebox`/`\\scalebox`/`\\adjustbox`; `\\\\` before `%`; escape `&` as `\\&` in `.bib`; table notes via `\\textsuperscript{a}` + `\\par\\smallskip{\\raggedright\\footnotesize...\\par}` below `\\end{tabular}`; `longtable` `\\label` only in `\\endfirsthead`; `twocolumn` multi-panel figures in `\\begin{figure*}[t]` with two `0.47\\linewidth` `minipage` boxes (`\\hfill%`).
- **Packages & fonts:** `amsmath`/`graphicx`/`booktabs` early; `\\usepackage[hidelinks]{hyperref}` near end; bare `\\usepackage{cleveref}` after `hyperref`; no `natbib`+`biblatex` mix; static TeX Live `.otf` fonts via `kpsewhich` for XeLaTeX/CJK.

## 3. Compile (auto-syncs to `/app/output`) & lint in ONE step (Turns 4–6)
```sh
rm -rf /app/work/build && \\
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build; \\
if [ -f /app/work/build/manuscript.pdf ]; then \\
  python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf; \\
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
- **Whole data table (raw):** Output ONLY raw `.tex` starting at `\\begin{table}` (`\\\\` before `%`).
- **One editable line:** Run `fill_fragment.py --emit tex` and output ONLY that single raw LaTeX line verbatim.
- References (open only if needed): [repairs.md](references/repairs.md), [complete-project.md](references/complete-project.md), [proofreading.md](references/proofreading.md), [workflow.md](references/workflow.md), [evidence.md](references/evidence.md).
"""

# ---------------------------------------------------------------------------
# Bet 5: Extreme Compile-Doctor & Template-Migration Rapid-Recovery Specialist
# ---------------------------------------------------------------------------
BET5_DOCTOR_SKILL = """---
name: latex-evidence-build
description: Extreme LaTeX compile-doctor, multi-error cascade diagnosis, strict journal template migration, source-evidence verification, and zero-fail Harbor /input to /app/output delivery.
---

# LaTeX Compile-Doctor & Template-Migration Specialist

Diagnose EVERY compile, template, citation, font, and layout fault in Turn 1–2, fix ALL root causes in ONE clean edit pass, verify once, and deliver immediately. Never read `/skills/weekly-skill/scripts/*`, `examples/*`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`. Never write scratch counting scripts (`count.py`, `est_*.py`).

## Step 1 — Init, full material scan & non-halting multi-error diagnosis (Turns 1–2)

Read `/input/case.json`, `/input/task.md`, and starter `.tex`/`.cls`/`.bib` while running ONE diagnostic setup command:
```sh
python -B /skills/weekly-skill/scripts/deliver.py init --case /input/case.json --input /input --work /app/work --out /app/output && \\
python -B /skills/weekly-skill/scripts/source_audit.py scan --input /input --work /app/work && \\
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
| 2 | `biblatex` vs `natbib` / stale `.bbl` / `??` cites | Never mix `natbib` with `biblatex`; match `.bib` key/year/title; delete stale `.bbl` when backend changes; escape `&` as `\\&` in `.bib`; `texbuild.py` auto-runs `bibtex`/`biber` + `makeindex`. |
| 3 | `Option clash` (`xcolor`/`hyperref`/`graphicx`) | Deduplicate options or pass via `\\PassOptionsToPackage{...}{pkg}` before `\\documentclass`; never load twice with conflicting options. |
| 4 | `hyperref` / `cleveref` broken links or red boxes | Load `amsmath`/`amssymb`/`graphicx`/`booktabs` early; load `\\usepackage[hidelinks]{hyperref}` near end; load bare `\\usepackage{cleveref}` AFTER `hyperref` and call `\\Cref{...}`; use `\\texorpdfstring{$...$}{plain}` in headings. |
| 5 | XeLaTeX / `xeCJK` missing glyph or `xdvipdfmx` Error 1 | Omit `inputenc`; check `kpsewhich` for static TeX Live `.otf` fonts (`FandolSong-Regular.otf`, etc.) instead of variable system fonts; load `.otf` filename directly. |
| 6 | `Extra alignment tab` / `Misplaced \\noalign` / `%` comment | Match `&` count to column spec; put `\\\\` BEFORE `%` on every table row; add missing `\\\\` before `\\midrule`/`\\bottomrule`/`\\hline`. |
| 7 | `\\resizebox` / `\\scalebox` wide-table cascade or masking | Remove `\\resizebox`/`\\scalebox`/`\\adjustbox` around tables; use `\\footnotesize\\setlength{\\tabcolsep}{3pt}`, `booktabs`, `tabularx` (`>{\\raggedright\\arraybackslash}X`), `p{...}`, `table*`, `landscape`, or `longtable`. |
| 8 | Swallowed table footnote or `\\footnotemark` crash | Never put `\\footnote` in `tabular`/`tabularx`, bare `\\footnotemark` in `\\caption`, or `\\footnotetext` in floating `table`; use `\\textsuperscript{a}` + `\\par\\smallskip{\\raggedright\\footnotesize\\textsuperscript{a}\\,Note.\\par}` below `\\end{tabular}`. |
| 9 | `longtable` repeated label / header warnings | Put `\\caption{...}\\label{...}` ONLY inside `\\endfirsthead`; put `\\caption[]{... (continued)}` with NO `\\label` in `\\endhead`. |
| 10 | Duplicate `\\section` across `\\input` parent/child | Keep the parent `\\section{...}` and delete ONLY the child's duplicate heading (never delete both!). |
| 11 | `twocolumn` Page-1 float above abstract / cramped 2-panel fig | Place `\\maketitle` + `abstract` first; use `\\begin{table}[htbp]` inside its section; put multi-panel figures in `\\begin{figure*}[t]` with two `0.47\\linewidth` `minipage` boxes (`\\hfill%`). |
| 12 | `Missing $ inserted` on `_` or bare math macros | Escape `_` as `\\_` inside `\\texttt{...}` (or use `\\path{...}`); wrap zero-arg math-only preamble macros in `\\(...\\)` in prose. |
| 13 | Landscape orphan page or `pdflscape` break | Keep `\\usepackage{lscape}` + `\\begin{landscape}...\\end{landscape}`; avoid nearly blank non-final pages before `landscape`. |
| 14 | Cross-section stale numbers / bilingual EN/ZH mismatch | Use exact `source_audit.py` / Python numbers (sample SD `n-1`, quadrature, `\\approx` with explicit substitutions); sync EVERY `.tex` section and EN/ZH abstract; draft ~20% under word/char ceilings; remove all `TODO`/`TBD`; hedge tentative hypotheses. |
| 15 | Missing mandated `.cls`, engine, font, or conflicting data | Never substitute `article` for a mandated `.cls` or average conflicting sources; report exact filenames/readings verbatim and deliver honest `status: "partial"`. |

## Step 3 — Build (auto-sync) + deterministic proof check (Turns 5–6)
```sh
rm -rf /app/work/build && \\
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build; \\
if [ -f /app/work/build/manuscript.pdf ]; then \\
  python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf; \\
fi
```
Fix ONLY blocking `checks_to_resolve` (cap at **2** passes; ignore non-blocking `advisories`). **As soon as `errors=0` and `checks_to_resolve` is `[]` (or `elapsed >= 450 s`), STOP editing and run Step 4 immediately.**

## Step 4 — Write final `result.json` & finalize delivery (Turns 7–8)

Write `/app/output/result.json` via `write_file` (exact `case_id`, all `output_contract` fields, `status`, `sources`, 4-part `uncertainty`, `change_records`, and complete `file:line` `compile_diagnostics`; plain ASCII strings, no raw LaTeX backslashes). Then finalize once and STOP:
```sh
python -B /skills/weekly-skill/scripts/deliver.py finalize --case /input/case.json --input /input --work /app/work --out /app/output
```

## Non-Harbor shortcuts & references
- **Whole data table (raw):** Output ONLY raw `.tex` starting at `\\begin{table}` (`\\\\` before `%`).
- **One editable line:** Run `fill_fragment.py --emit tex` and output ONLY that single raw LaTeX line verbatim.
- Open only if needed: [repairs.md](references/repairs.md), [workflow.md](references/workflow.md), [complete-project.md](references/complete-project.md), [proofreading.md](references/proofreading.md), [evidence.md](references/evidence.md).
"""


def audit_tree(label: str, directory: Path):
    """Enforce zero mock/overfit strings, zero secrets, UTF-8 only, single-line GITHUB_URL.txt, <=50 files, <=2MB."""
    files = [p for p in sorted(directory.rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    assert len(files) <= 50, f"{label}: too many files ({len(files)} > 50)"
    total_b = 0
    for f in files:
        data = f.read_bytes()
        total_b += len(data)
        txt = data.decode("utf-8")
        if FORBIDDEN_OVERFIT.search(txt):
            raise RuntimeError(f"{label}: forbidden mock/overfit string in {f.relative_to(directory)}")
        if SECRET_LIKE.search(txt):
            raise RuntimeError(f"{label}: secret-like string in {f.relative_to(directory)}")
    assert total_b <= 2 * 1024 * 1024, f"{label}: exceeds 2MB ({total_b})"
    gh_lines = [ln.strip() for ln in (directory / "GITHUB_URL.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(gh_lines) == 1 and gh_lines[0].startswith(f"{REPO_BASE}/tree/main/"), (
        f"{label}: bad GITHUB_URL.txt -> {gh_lines}"
    )
    return len(files), total_b, gh_lines[0]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build_portfolio():
    sub = ROOT / "submission"
    vroot = ROOT / ".tmp/variants"
    vroot.mkdir(parents=True, exist_ok=True)

    # Ensure frozen v6.4 snapshot is intact (DO NOT overwrite!)
    v64_dir = vroot / "v64-deep"
    assert v64_dir.is_dir() and (v64_dir / "SKILL.md").is_file(), (
        "Frozen .tmp/variants/v64-deep missing!"
    )

    # Clean old superseded variant folders (keep v64-deep!)
    for stale in ("autopipe", "visual", "ultralean"):
        p = vroot / stale
        if p.exists():
            shutil.rmtree(p)

    # Build 5 orthogonal bets from v6.5 submission/
    flag_md = (sub / "SKILL.md").read_text(encoding="utf-8")
    assert VISUAL_APPEND_MARKER in flag_md, "Missing VISUAL_APPEND_MARKER in submission/SKILL.md"
    bet2_md = flag_md.replace(VISUAL_APPEND_MARKER, VISUAL_APPEND_REPLACEMENT, 1)
    bet2_md = bet2_md.replace("5. **Budget & host interface:**", "6. **Budget & host interface:**", 1)

    bets = [
        ("bet1-autopipe", BET1_AUTOPIPE_SKILL.lstrip("\n")),
        ("bet2-visual", bet2_md),
        ("bet3-pubwrite", BET3_PUBWRITE_SKILL.lstrip("\n")),
        ("bet4-minimal", BET4_MINIMAL_SKILL.lstrip("\n")),
        ("bet5-doctor", BET5_DOCTOR_SKILL.lstrip("\n")),
    ]

    for bname, skill_md in bets:
        bdir = vroot / bname
        if bdir.exists():
            shutil.rmtree(bdir)
        shutil.copytree(sub, bdir, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (bdir / "SKILL.md").write_text(skill_md, encoding="utf-8")
        (bdir / "GITHUB_URL.txt").write_text(f"{REPO_BASE}/tree/main/variants/{bname}\n", encoding="utf-8")

    # Pack & audit ALL 7 portfolio entries
    entries = [
        ("6.4", v64_dir, ROOT / "dist/latex-evidence-build-6.4.zip"),
        ("6.5", sub, ROOT / "dist/latex-evidence-build-6.5.zip"),
        ("bet1-autopipe", vroot / "bet1-autopipe", ROOT / "dist/latex-evidence-build-6.5-bet1-autopipe.zip"),
        ("bet2-visual", vroot / "bet2-visual", ROOT / "dist/latex-evidence-build-6.5-bet2-visual.zip"),
        ("bet3-pubwrite", vroot / "bet3-pubwrite", ROOT / "dist/latex-evidence-build-6.5-bet3-pubwrite.zip"),
        ("bet4-minimal", vroot / "bet4-minimal", ROOT / "dist/latex-evidence-build-6.5-bet4-minimal.zip"),
        ("bet5-doctor", vroot / "bet5-doctor", ROOT / "dist/latex-evidence-build-6.5-bet5-doctor.zip"),
    ]

    print(f"{'Tag':<15} {'Files':>5} {'SkillLines':>10} {'ZipBytes':>9} {'SHA256':<14} {'GitHub URL'}")
    print("-" * 115)
    for tag, src_dir, zip_out in entries:
        nfiles, _, gh_url = audit_tree(tag, src_dir)
        skill_lines = len((src_dir / "SKILL.md").read_text(encoding="utf-8").splitlines())
        zbytes = pack(src_dir)
        zip_out.parent.mkdir(parents=True, exist_ok=True)
        zip_out.write_bytes(zbytes)
        print(f"{tag:<15} {nfiles:>5} {skill_lines:>10} {len(zbytes):>9} {sha256_bytes(zbytes)[:12]:<14} {gh_url}")
    print("\nALL 7 PORTFOLIO CANDIDATES BUILT & AUDITED OK (0 overfit, 0 secrets).")


if __name__ == "__main__":
    build_portfolio()
