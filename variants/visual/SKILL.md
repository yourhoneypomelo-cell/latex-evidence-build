---
name: latex-evidence-build
description: Author, rewrite, migrate, compile, and verify scientific LaTeX manuscripts (.tex, .bib, pdfLaTeX, XeLaTeX, LuaLaTeX) with multi-error root-cause diagnosis, bilingual and academic-writing checks, zero-fail Harbor /input to /app/output delivery, deterministic pre-delivery checks, and structured provenance handoff.
---

# Scientific LaTeX Authoring, Compilation and Verification

Follow the first matching branch below. Stay lean and high-velocity: initialize a safe partial checkpoint early, fix all root causes in one pass, verify once cleanly, and finalize `/app/output/result.json`.

| Task shape | Action |
| --- | --- |
| **Harbor / multi-file project** (`/input/case.json`, `task.md`) | Follow **Harbor fast-path** below (extended details in [workflow.md](references/workflow.md)). |
| **Academic writing, bilingual abstract, or template migration** | Follow **Harbor fast-path** + **Academic writing & bilingual rules** below (check audience, genre, word/char limits, EN/ZH fact parity, and hedging of tentative hypotheses). |
| **Complex layout, equation, table, or template pattern** | Consult [complete-project.md](references/complete-project.md) only if a pattern is not covered below. |
| **Proofreading, exact patching, or claim audit** | Consult [proofreading.md](references/proofreading.md) (`proof_contract.py`, `edit_proof.py`, `claim_spans.py`). |
| **Multi-error compile recovery, refs/cites, font, or overflow** | Consult [repairs.md](references/repairs.md); use `texbuild.py`'s `root_cause_census` (`file:line -> root cause -> fix`, cascades merged) to fix all root causes in one edit. |
| **Whole data table replacement (raw file output)** | Compute values in one batch, then save or output **ONLY** the raw `.tex` file starting at `\begin{table}` (no fences or prose); put `\\` before `%`. See **Whole data table** below. |
| **Single-command template line** (`template` / `answer.tex`) | Run `fill_fragment.py --emit tex` first, then reply with **ONLY** that single raw LaTeX line — **NO** backticks, **NO** ```` ``` ```` fences, **NO** prose before or after (first char `\`, last char `}`). See **One editable line** below. |

For optional `source-map.json` / visual-review provenance schemas (only when explicitly requested by `case.json` or `task.md`), see [evidence.md](references/evidence.md).

## Execution discipline (critical for every task)

- **Treat `/skills/weekly-skill/scripts/*.py` as black-box CLIs:** Never `read_file`, `cat`, `sed`, `grep`, or `list_files` inside `/skills/weekly-skill/scripts/`, `/skills/weekly-skill/examples/`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`, and never re-read `SKILL.md`. All CLI commands you need are shown verbatim below.
- **HARD DELIVER-FIRST GATE (critical):** Run `deliver.py init` on Turn 1–2 (mirrors starter project to `/app/output` and writes an honest `partial` skeleton `result.json` + 900 s clock). Start editing `/app/work` by Turn 3–4 (draft abstracts ~20% below word/char limits on first write). **NEVER write scratch counting/patching scripts (`count.py`, `est_*.py`, `fix_*.py`, `try_*.py`)** — `texbuild.py` prints exact `abstract_lengths` and `elapsed N/900 s`, and automatically syncs every 0-error PDF + project + `changes.diff` + previews into `/app/output`. `proof_contract.py` separates blocking **`checks_to_resolve`** from non-blocking **`advisories`**. Cap post-compile polish at **at most 2 passes**. The **very first** time `texbuild.py` has `errors=0` and `checks_to_resolve` is `[]` (or whenever `elapsed >= 450 s`), **IMMEDIATELY execute Step 4 on the very next turn** to write final `/app/output/result.json` and run `deliver.py finalize` — **STOP!** Never tweak layout for non-blocking `advisories` (`< 6pt` overfulls, optional unreferenced labels) or run scratch width-probing / pixel-scanning loops. Use `status: "partial"` only when a mandated class, engine, font, or source datum is genuinely missing, conflicting, or permission-blocked.

## Harbor fast-path (target 6–10 turns)

1. **Initialize checkpoint, scan materials & read inputs in parallel (Turns 1–2):** Read `/input/case.json`, `/input/task.md`, and starter `.tex`/`.cls`/`.bib` files while running **ONE** setup + deterministic material scan command (copies `/input/<project>` -> `/app/work/<project>` with `chmod u+w`, writes an honest `status: "partial"` skeleton `/app/output/result.json`, lists `.cls` mandatory macros & starter static issues including empty mandatory macros and table column mismatches, computes exact CSV/TSV/`.xlsx` group `n`/mean/sample-SD `n-1`, extracts `.pdf` [auto single-pass `pdftoppm -png -r 250` + `tesseract --psm 6` OCR if scanned] & `.docx`, audits `.bib`, and flags cross-file `n` conflicts / abstention / hypothesis cues):
   ```sh
   python -B /skills/weekly-skill/scripts/deliver.py init --case /input/case.json --input /input --work /app/work --out /app/output && \
   python -B /skills/weekly-skill/scripts/source_audit.py scan --input /input --work /app/work
   ```
   Treat actual input files and original papers as ground truth—never compute sample SDs/means/quadrature mentally and never fabricate data from misleading filenames or domain labels. Do **not** open `references/*.md` preemptively.
2. **Diagnose broken starters (if needed) & edit directly in `/app/work` (Turns 3–4):** If the starter project is broken and the task asks to list fixed errors (or has multiple faults), run `texbuild.py` once first: on failure it automatically runs a non-halting multi-error **`root_cause_census`** grouping cascades to `file:line -> root cause -> fix`, letting you fix all root causes in ONE pass and record `compile_diagnostics`. Write all edited `.tex` files via `write_file` (NEVER inline `python - <<'PY'` or `cat <<'EOF'` in `run_shell`, which mangles `\\` and corrupts files; escape `_` as `\_` inside `\texttt{...}` or use `\path{...}`). For multi-row data tables (10+ rows) or custom arithmetic, save a tiny `.py` script via `write_file` (`decimal.Decimal`, `BS = chr(92)`) and run it once.
3. **One-shot build + safety snapshot + lint + writing/geometry/PDF check (Turns 5–6):** Run in **ONE** combined shell command (`--sync-out /app/output` snapshots any 0-error PDF immediately, and `;` ensures `needs_review` exit 1 never blocks `proof_contract.py` from reporting all writing/proof issues in the same turn):
   ```sh
   rm -rf /app/work/build && \
   python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build --sync-out /app/output --input /input; \
   if [ -f /app/work/build/manuscript.pdf ]; then \
     python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf && \
     pdftotext -layout /app/work/build/manuscript.pdf - | head -n 80; \
   fi
   ```
   `proof_contract.py` returns `checks_to_resolve`, `writing_metrics` (EN word / ZH char counts), and `pdf_summary`. Fix all reported defects in ONE `write_file` pass and re-run (cap at **2** repair passes; ignore minor `< 6pt` overfulls). **As soon as `errors=0` and `checks_to_resolve` is `[]` (or by Turn 12 with a 0-error PDF), STOP editing `/app/work` and IMMEDIATELY run Step 4!**
4. **Zero-fail verified delivery to `/app/output` (Turns 7–8):** Immediately write final `/app/output/result.json` via `write_file` with exact `case_id`, every required `output_contract` field, and (unless a strict JSON Schema sets `additionalProperties: false`) top-level `"status"`, structured `"sources": [{"claim": "...", "source": "file:line/page/row", "target": "tex:line/section"}]`, **4-part `"uncertainty"`** (`{"missing_materials": [...], "conflicts_needing_human_confirmation": [...], "undeterminable": [...], "run_failures": [...]}`), itemized `"change_records"` (plus `"compile_diagnostics"` when compiler errors were fixed), and plain-ASCII JSON strings (no raw LaTeX `\...` backslashes). Then run **ONE** command to copy editable tree & build metadata, compute pure-Python `changes.diff`, render 150-dpi `previews/page-*.png`, generate `build/reproducibility.md`, verify untouched `.cls` SHA-256 & source locators, and run `handoff.py`:
   ```sh
   python -B /skills/weekly-skill/scripts/deliver.py finalize --case /input/case.json --input /input --work /app/work --out /app/output
   ```
   Fix any `handoff` error, `provenance_advisory`, or `source_audit` issue in one pass.
5. **Bounded 1-turn visual polish AFTER safe delivery (only if vision tools exist and elapsed < 450 s):** Because Step 4 has ALREADY saved a complete verified `/app/output/result.json` and 150-dpi `previews/page-*.png`, optionally inspect `/app/output/previews/page-1.png` (and `page-2.png` if present) once with your image reader to catch visual collisions, clipped tables/equations, misplaced floats, or broken glyphs. If visually clean (or no vision tool is exposed), STOP immediately; if a real layout defect appears, make **AT MOST ONE** targeted `write_file` fix, rebuild via Step 3, and re-run `deliver.py finalize` once, then STOP.
6. **Budget & host interface:** Stay well within 64 requests / 900 s / 16,384 tokens per reply. Invoke scripts via shell by default; if the host exposes structured helper actions (`run_helper`), call the same script and arguments.

## Academic writing, bilingual parity & high-leverage LaTeX rules

- **Audience, genre, length & bilingual parity:** Match the stated readership, genre, and word/character ceilings (verify via `texbuild.py` `abstract_lengths` and `proof_contract.py` `writing_metrics`). When producing bilingual abstracts or sections (using the template's defined abstract environments/macros), state identical numerical values, units, sample sizes, and caveats in both languages. Preserve tentative source hypotheses as hedged hypotheses (never promote speculation to proven mechanism). When materials conflict (e.g., prose notes state a different replicate count than the supplied table rows), compute strictly from the actual supplied data, note the discrepancy explicitly in the manuscript AND under `uncertainty.conflicts_needing_human_confirmation`, and abstain from any metric lacking required input data under `uncertainty.missing_materials`.
- **Headings, math macros & cross-section sync:** Never duplicate a parent `\section{...}` inside an `\input` child file—delete the duplicate from the child; wrap zero-arg math-only preamble macros in `\(...\)` in prose; propagate revised values consistently across abstract, body, and tables.
- **Equations, derivations, units & quadrature:** Break wide/two-column equations with `\begin{equation}\label{...}\begin{aligned}...\end{aligned}\end{equation}`; compute **every** intermediate squared/sum/mean/SD/relative-change term with Python/`measure.py` (never mentally) and show explicit substitutions before `\approx` rounded output (never `=` before a rounded decimal and never `=\approx`); keep physical units upright (`\mathrm{...}` or outside `$...$`); use `amsthm` for theorems/proofs; combine independent uncertainties in quadrature (`\sqrt{\sum (\partial f/\partial x_i\,\sigma_i)^2}`).
- **Multipage `longtable` & table footnotes:** Put `\caption{...}\label{...}` **only** inside `\endfirsthead`; put `\caption[]{... (continued)}` with **no** `\label` in `\endhead`. Never put `\footnote` inside `tabular`/`tabularx`, unprotected `\footnotemark` inside `\caption`, or `\footnotetext` inside floating `table`/`table*` (silently swallowed); use `\textsuperscript{a}` in the cell and `\par\smallskip{\raggedright\footnotesize\textsuperscript{a}\,Note.\par}` directly beneath `\end{tabular}`/`\end{tabularx}` (or `\footnote{...}` in a regular `longtable` data row). Always put `\\` before `%`. Never replace `\usepackage{lscape}` with `\usepackage{pdflscape}`; keep `\begin{landscape}...\end{landscape}`. Never wrap tables in `\resizebox`/`\scalebox`/`\adjustbox`—use `\footnotesize\setlength{\tabcolsep}{3pt}`, `booktabs`, `tabularx` with `>{\raggedright\arraybackslash}X` (via `array`, avoiding `Underfull \hbox (badness 10000)`), `p{...}`, `table*`, `landscape`, or `longtable`.
- **Page balance, two-column floats & side-by-side panels:** Avoid nearly blank non-final orphan pages before `landscape` and sparse 3–5 line trailing spillover pages (keep intentional `\printindex`/`\appendix` pages). In `twocolumn`, place `\maketitle` + `abstract` first and use `\begin{table}[htbp]` inside its section (never `[t]` above `abstract` on page 1); starred `table*`/`figure*` use `[t]`/`[tp]`; place side-by-side `(a)`/`(b)` panels in two `\begin{minipage}[b]{0.47\linewidth}...\end{minipage}\hfill%` boxes in ONE paragraph (never bare `tabular{cc}`).
- **Template compliance, `hyperref` & package order:** Inspect supplied `.cls`/`.sty` mandatory macros discovered dynamically from class error/empty guards (such as `\keywords`, `\affil`, or template-specific abstract macros) and never edit/replace a mandated `.cls`; keep `amsmath`/`amssymb`/`graphicx`/`booktabs` early, load `\usepackage[hidelinks]{hyperref}` (never bare `hyperref`) near the end, keep bare `\usepackage{cleveref}` after `hyperref` and call `\Cref{...}` (avoid `\usepackage[capitalise]{cleveref}` last before `\begin{document}`); wrap math in headings with `\texorpdfstring{$...$}{plain}` if `hyperref` warns; never mix `natbib` with `biblatex` or duplicate conflicting `xcolor` options; omit `inputenc` under XeLaTeX/LuaLaTeX.
- **Citations, XeLaTeX/CJK fonts & missing assets:** Match `.bib` title, year, and edition before citing; for `xeCJK`/`fontspec` check `kpsewhich` for static TeX Live `.otf` fonts first (avoid system variable fonts that crash `xdvipdfmx`) and load the `.otf` filename directly (`\setCJKmainfont{FandolSong-Regular.otf}[BoldFont=FandolSong-Bold.otf]`). Never swap a mandated `\documentclass`, compile surrogate `article` copies when a mandated `.cls`/engine is missing, or invent an average for conflicting sources—transcribe original readings/filenames verbatim and deliver `status: "partial"` via `deliver.py finalize`.

## Operands, units, signs and precision

| Property | Rule |
| --- | --- |
| **Operand order** | "Subtract A from B" / "change from A to B" mean `B - A`. "Relative change of B with respect to A" is `(B - A) / A`. Match column headers literally. |
| **Units & sign** | Convert/compare units before arithmetic; preserve exact units, explicit signs (`+`/`-`), decimal places, trailing zeros, and sample SD (`n - 1`) vs population SD (`n`). |
| **Precision & gaps** | Use `\approx` (never `=\approx`) for rounded results; use declared missing markers (`NA`, `--`) and never fabricate data. |

## Whole data table & one editable line

- **Whole data table:** Compute differences in one batch, then output ONLY raw `.tex` starting at `\begin{table}` (no fences/prose); put `\\` before `%` (`Sample & Change & Status \\ % readings.tsv:4`).
- **One editable line:** Run `fill_fragment.py --emit tex` first (adding `--template FILE` if not `template.txt`), resolve any `manual_review`/`invalid` item from source without guessing, and emit ONLY that single raw LaTeX line verbatim (no fences/prose).

## Installed scripts (`/skills/weekly-skill/scripts/` — black-box CLIs)

| CLI script | Purpose |
| --- | --- |
| `deliver.py` | `init` (copy project with `u+w`, inspect tools/mandatory `.cls` macros & starter static issues, write honest partial `result.json`), `sync` (fast 0-error safety snapshot to `/app/output`), and `finalize` (copy outputs/build, pure-Python `changes.diff`, 150-dpi PNG previews, `build/reproducibility.md`, `source_audit` & `handoff.py` checks). |
| `source_audit.py` | `scan` (exact CSV/TSV/`.xlsx` group `n`/mean/sample-SD `n-1`, `.pdf`/auto-250-dpi OCR, pure-Python `.docx`, `.bib` audit, cross-file conflict/abstention cues) and `verify` (untouched `.cls`/`.sty` SHA-256, `template_required_items`, and `result.json` `sources` file/line check). |
| `texbuild.py` | Isolated multi-pass TeX compiler (`pdflatex`/`xelatex`/`lualatex`/`tectonic`, BibTeX/Biber/MakeIndex, archival `.bbl`, `overfull_boxes`, `repair_hints`, `--sync-out` safety snapshot, automatic non-halting multi-error **`root_cause_census`** on failure or `--diagnose`). |
| `proof_contract.py` | Deterministic linter + `writing_metrics` + `pdf_summary` (leftover `TODO`/`TBD` placeholders, unreferenced labels, page limits, PyMuPDF margin-clipping/blank-page/text-overlap & `twocolumn` Page-1 float order, package order/clashes, `biblatex`/`natbib` hygiene, mandatory `.cls` macros, EN/ZH bounds & numeric/`n=` parity, quadrature & `%`-change math check, PDF `??`/image integrity, `overfull`/`underfull_10000`, page balance, `hyperref`/`cleveref`, table footnotes, scaled tables, control chars). |
| `handoff.py` | Fast `case.json` + `result.json` contract validator + 4-part `uncertainty` & provenance advisory (`--ledger` optional). |
| `measure.py` / `fill_fragment.py` / `render_review.py` / `edit_proof.py` / `claim_spans.py` | Exact decimal CSV/TSV calculator (`--vary`), single-command template filler, 135-dpi visual review scaffolder, SHA-256 patcher, and claim span extractor. |

Internal libraries imported automatically (do not read or run directly): `tex_sources.py`, `public_objects.py`, `delivery.py`, `manuscript_evidence.py`, `table_evidence.py`.
