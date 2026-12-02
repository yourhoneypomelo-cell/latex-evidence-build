# `latex-evidence-build` (v6.5) — Scientific LaTeX Authoring, Compilation & Verification Skill

A portable, model-agnostic Harbor Skill for scientific LaTeX authoring, bilingual academic writing, template migration, multi-error root-cause compilation diagnosis, typography & numerical verification, and zero-fail reproducible provenance delivery (`Writing 13 · LaTeX writing and compilation`).

- **Public repository (Skill root)**: `https://github.com/yourhoneypomelo-cell/latex-evidence-build/tree/main/submission`
- **License**: MIT (see [`LICENSE.txt`](LICENSE.txt))
- **Self-audit rubric & benchmark summary**: see [`RUBRIC_CHECKLIST.md`](RUBRIC_CHECKLIST.md)

> Note for automated agents: do **not** read `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt` during task execution—`SKILL.md` already contains all runtime instructions and CLI invocations.

## 1. Scope and Six Core Capabilities

1. **Multi-file source structure, package hygiene & multi-error diagnosis**: Project-wide `\input`/`\include`/`\import` traversal, duplicate-heading & math-macro prose guards, static preamble checks (`hyperref`/`amsmath`/`cleveref` order, `natbib` vs `biblatex`, `xcolor` option clashes), mandatory `.cls` macro inspection, and automatic non-halting multi-error **`root_cause_census`** grouping cascades into `file:line -> root cause -> fix`.
2. **Academic writing, bilingual parity & evidence grounding**: Audience/genre compliance, English abstract word count & Chinese abstract character count verification (`writing_metrics`), EN/ZH numeric fact parity checks, hedging of tentative hypotheses, explicit abstention on missing source inputs, and 4-part `uncertainty` (`missing_materials`, `conflicts_needing_human_confirmation`, `undeterminable`, `run_failures`).
3. **Equations, quadrature & theorems**: Aligned/split multi-line breaking, AST-verified quadrature `\sqrt{...}` and relative percentage-change arithmetic self-checks, exact-vs-rounded (`\approx`) numerical verification, upright physical units (`\mathrm`/`\text`), and `amsthm` theorem/proof environments.
4. **Tables, multipage `longtable` & floats**: Automated detection of `%`-swallowed `\\`, `Misplaced \noalign`, column-count mismatches, dropped `\footnote` / swallowed `\footnotetext`, repeated `longtable` labels, `\resizebox`/`\scalebox`/`\adjustbox` wide-table masking, `Underfull \hbox (badness 10000)`, blank orphan / sparse trailing pages, and side-by-side `minipage` panels.
5. **Citations, template compliance & bilingual builds**: Multi-pass `bibtex`/`biber`/`makeindex` convergence, case-insensitive/fuzzy `.bib` & `\label` suggestions, archival `.bbl` preservation, mandated `.cls` compliance without class substitution, XeLaTeX/LuaLaTeX selection, and static TeX Live `.otf` font fallback.
6. **Zero-fail early checkpoint & reproducible delivery (`deliver.py`)**: Turn 1–2 `deliver.py init` (`chmod u+w` for read-only `/input` mounts + honest `status: "partial"` skeleton `result.json`), Step 4 `deliver.py finalize` (editable tree, `build.json`, `pdf-fonts.txt`, **`build/reproducibility.md`**, pure-Python `changes.diff`, 150-dpi `previews/page-*.png`, and `handoff.py` validation).

## 2. Environment Dependencies, Versions & Installation

| Dependency | Version / Role | Required |
| --- | --- | --- |
| Python | 3.9+ standard library (`ast`, `decimal`, `difflib`, `json`, `re`, `subprocess`, `hashlib`, `csv`) | Required |
| TeX distribution | TeX Live (2022–2026) or MiKTeX (`pdflatex`, `xelatex`, `lualatex`, `bibtex`, `biber`, `makeindex`) | Required for compilation |
| Poppler utilities | `pdftotext`, `pdftoppm`, `pdfinfo`, `pdffonts` (Poppler 22+) | Recommended (PDF text, fonts, PNG previews) |
| Font discovery | `kpsewhich`, `fc-list` | Recommended (XeLaTeX/CJK font lookup) |
| PyMuPDF (`fitz`) | Optional Python package for exact PDF bounding-box, image-embedding & `(a)`/`(b)` panel geometry checks | Optional (graceful fallback) |
| OCR / Office tools | Optional `tesseract` (scanned image PDFs) and `soffice` (`.docx` conversion) | Optional |

**Installation (Harbor / Local):**
Copy this directory to `/skills/weekly-skill` (or any agent skills root) so `/skills/weekly-skill/SKILL.md` is the entry point. All scripts run standalone with zero third-party pip installation (`python -B /skills/weekly-skill/scripts/<script>.py`).

## 3. Package Layout

| Path | Role |
| --- | --- |
| `SKILL.md` | Concise Harbor-native entry point (routing table, black-box CLI discipline, 4-step fast-path, writing/bilingual & LaTeX rules) |
| `README.md` / `RUBRIC_CHECKLIST.md` / `LICENSE.txt` / `GITHUB_URL.txt` | Human-facing architecture guide, reusable 100-point audit rubric & local benchmark summary, MIT license, and public repo link (excluded from agent runtime reads) |
| `references/workflow.md`, `complete-project.md`, `proofreading.md`, `repairs.md`, `evidence.md` | TOC-indexed deep guides for Harbor workflow, authoring patterns, proofreading, error recovery, and optional `source-map.json` |
| `scripts/deliver.py` | Zero-fail `init` (read-only `u+w` copy + partial skeleton `result.json` + input/tool/.cls/starter-issue scan), `sync` (0-error live safety snapshot invoked directly by `texbuild.py --sync-out`), and `finalize` (pure-Python `changes.diff`, 150-dpi previews, `build/reproducibility.md`, `source_audit` & `handoff.py` checks) |
| `scripts/source_audit.py` | Deterministic `scan` (exact CSV/TSV/`.xlsx` group `n`/mean/sample-SD `n-1`, `.pdf`/auto-250-dpi OCR, pure-Python `.docx`, `.bib` audit, cross-file conflict/abstention cues) and `verify` (untouched `.cls`/`.sty` SHA-256, `template_required_items`, `result.json` `sources` locator verification) |
| `scripts/texbuild.py` | Isolated multi-pass compiler (`build.json`, `pdf-fonts.txt`, `overfull_boxes`, `repair_hints`, `--sync-out` safety snapshot, automatic non-halting multi-error `root_cause_census` on failure or `--diagnose`) |
| `scripts/proof_contract.py` | Deterministic linter (`checks_to_resolve`, `writing_metrics`, `pdf_summary`, `TODO`/`TBD` placeholder check, PyMuPDF clipping/blank-page/overlap geometry, package order, mandatory `.cls` macros, EN/ZH bounds & numeric/`n=` parity, scaled quadrature & percentage arithmetic, PDF integrity) |
| `scripts/handoff.py` | Fast `case.json` + `result.json` contract validator + 4-part `uncertainty` & provenance advisory (`--ledger` optional) |
| `scripts/measure.py` / `fill_fragment.py` / `edit_proof.py` / `render_review.py` / `claim_spans.py` | Exact decimal CSV/TSV & `--vary` calculator, single-command template filler, SHA-256 patcher, 135-dpi visual review scaffolder, and claim span extractor |
| `scripts/tex_sources.py` / `public_objects.py` / `delivery.py` / `manuscript_evidence.py` / `table_evidence.py` | Shared internal libraries imported automatically by CLI scripts |
| `examples/calibration/` & `examples/calibration-io/` | Self-contained runnable calibration project and explicitly labeled **illustrative** Harbor I/O example |

## 4. Minimal Runnable Quickstart (Illustrative Example Only)

```sh
# 1. Compile the self-contained calibration project (from this Skill directory)
python -B scripts/texbuild.py --project examples/calibration --main main.tex --out ../calibration-build

# 2. Run deterministic source + PDF checks
python -B scripts/proof_contract.py --project examples/calibration --target sections/result.tex \
  --log ../calibration-build/engine.log --pdf ../calibration-build/manuscript.pdf

# 3. Inspect illustrative Harbor contract files (clearly marked as example only)
cat examples/calibration-io/example-case.json
cat examples/calibration-io/example-result.json
```

Expected calibration build output: exit code `0`, `compiled` status (`passes=3, errors=0, review=0, overfull=0`), one-page PDF with resolved Table 1, Equation (1), BibTeX reference `[1]`, and `+0.2 mm`.

## 5. Measured Local Proxy Evaluation (Base vs. Skill)

> **Conservative note:** Metrics below come solely from **local** synthetic proxy suites under our isolated Harbor runner (never official hidden platform cases). Official platform scores are evaluated independently.

| Local Proxy Suite | Model Family | Base (Deliv. / Turns / Score) | Skill (Deliv. / Turns / Score) |
| --- | --- | --- | --- |
| Tier-1 Harbor Floor (`H01–H06`) | `qwen3.8-27b` | `4/6` / `14.2t` / `66.7` | `6/6` / `9.0t` / `100.0` |
| Tier-1 Harbor Floor (`H01–H06`) | `hy4-flash` | `5/6` / `13.5t` / `83.3` | `6/6` / `10.0t` / `100.0` |
| Tier-1 Harbor Floor (`H01–H06`) | `deepseek-v4.1-flash` | `3/6` / `15.8t` / `50.0` | `6/6` / `13.3t` / `100.0` |
| Tier-1 Harbor Floor (`H01–H06`) | `gpt-6-luna` | `6/6` / `11.0t` / `92.8` | `6/6` / `9.5t` / `100.0` |
| Tier-2 Brutal Stress (`H07–H12`) | 4-family mean | `2.3/6` / `16.4t` / `31.6` | `5.8/6` / `11.5t` / `99.1` |
| Tier-3 Dense / OCR / Quadrature / Conf. (`H13–H16`) | `gpt-6-luna` (3-rep) | `2/4` / `14.0t` / `48.0` | `4/4` / `11.8t` / `99.2` (`0` layout deductions) |

## 6. Known Limitations & Maintenance

- **Missing proprietary assets or permission-blocked mounts**: The Skill intentionally refuses to substitute a publisher-mandated `\documentclass` or fabricate missing data; when a class, font, source datum, or writable target is unavailable, it records the gap under the 4-part `uncertainty` schema (`missing_materials` / `conflicts_needing_human_confirmation` / `undeterminable` / `run_failures`) and delivers an honest `status: "partial"` result.
- **Scanned PDFs & visual semantics**: Text extraction (`pdftotext`) cannot read rasterized scans without OCR (`pdftoppm -r 250` + `tesseract --psm 6`) or multimodal inspection; 150-dpi `previews/page-*.png` are always emitted for visual review.
- **Maintenance**: Version `6.5` (UTF-8 text-only bundle, zero symlinks, zero credentials, MIT licensed). See [`RUBRIC_CHECKLIST.md`](RUBRIC_CHECKLIST.md) for the full 100-point self-audit rubric, root-cause taxonomy, and local multi-model benchmark summary.
