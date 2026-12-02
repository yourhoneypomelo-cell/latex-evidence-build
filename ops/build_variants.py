"""Build orthogonal portfolio variants (v6.0-autopipe and v6.0-ultralean) from submission/ and package all three ZIPs."""

from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops"))
from package_skill import pack

REPO_BASE = "https://github.com/yourhoneypomelo-cell/latex-evidence-build"

AUTOPIPE_SKILL = """---
name: latex-evidence-build
description: Strict 3-step deterministic LaTeX authoring, bilingual academic writing, multi-error root-cause diagnosis, and zero-fail Harbor /input to /app/output delivery.
---

# Deterministic 3-Step Scientific LaTeX Pipeline

Execute Steps 1 -> 2 -> 3 in order. Do **not** read `/skills/weekly-skill/scripts/*`, `/skills/weekly-skill/examples/*`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`.

## Step 1 — Initialize partial checkpoint, scan all materials & diagnose starter (Turns 1–2)

Read `/input/case.json`, `/input/task.md`, and starter `.tex`/`.cls`/`.bib` files, and run ONE command:
```sh
python -B /skills/weekly-skill/scripts/deliver.py init --case /input/case.json --input /input --work /app/work --out /app/output && \\
python -B /skills/weekly-skill/scripts/source_audit.py scan --input /input --work /app/work
```
- `deliver.py init` copies `/input/<project>` -> `/app/work/<project>` (`chmod u+w`), writes an honest `partial` skeleton `/app/output/result.json`, and prints mandatory `.cls` macros & `starter_static_issues`.
- `source_audit.py scan` computes exact CSV/TSV group `n`/mean/sample-SD (`n-1`), extracts `.pdf` (auto 250-dpi OCR if scanned) and `.docx`, audits `.bib`, and flags cross-file `n` conflicts, missing-material cues, and tentative hypotheses. **Use these exact computed numbers—never compute means, sample SDs, or quadrature mentally.**
- If the starter does not compile and the task asks to report fixed errors, run `texbuild.py` once first: on failure it runs a non-halting **`root_cause_census`** listing every `file:line -> root cause -> fix`.

## Step 2 — Edit via `write_file`, compile & pass all checks (Turns 3–5)

Write edited `.tex` files with `write_file` ONLY (never inline `python - <<'PY'` or `cat <<'EOF'`). Never edit or swap a mandated `.cls`. Apply these hard rules on first write:
- **Writing & bilingual parity:** Match audience, genre, and English word / Chinese character limits; keep identical numbers and caveats in EN and ZH; hedge tentative hypotheses; abstain on unsupported metrics; compute strictly from supplied rows when notes conflict with data and flag the conflict in prose AND `result.json`.
- **Equations & units:** Show substituted values before `\\approx` (never `=` before rounded decimal or `=\\approx`); keep units upright (`\\mathrm{...}`); combine independent uncertainties in quadrature (`\\sqrt{\\sum (\\partial f/\\partial x_i\\,\\sigma_i)^2}`); reference every defined `\\label{eq:/tab:/fig:...}` with `\\eqref`/`\\ref`.
- **Tables, floats & packages:** `booktabs` three-line tables; NEVER wrap tables in `\\resizebox`/`\\scalebox`/`\\adjustbox`; put `\\\\` before `%`; use `\\textsuperscript{a}` + `\\par\\smallskip{\\raggedright\\footnotesize\\textsuperscript{a}\\,Note.\\par}` below `\\end{tabular}` (never `\\footnote` in `tabular` or `\\footnotetext` in floating `table`); `tabularx` with `>{\\raggedright\\arraybackslash}X` (via `array`); `longtable` `\\label` only in `\\endfirsthead`; `amsmath`/`graphicx`/`booktabs` early, `\\usepackage[hidelinks]{hyperref}` near end, bare `\\usepackage{cleveref}` after `hyperref` (`\\Cref{...}`); no `natbib`+`biblatex` mix; static TeX Live `.otf` fonts via `kpsewhich` for XeLaTeX/CJK; side-by-side panels in two `0.47\\linewidth` `minipage` boxes (`\\hfill%`).

Then run ONE combined build + lint command:
```sh
rm -rf /app/work/build && \\
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build && \\
python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf
```
Fix any reported finding via `write_file` (max 2–3 repair passes). **The very first time `texbuild.py` exits `0` and `checks_to_resolve` is `[]`, STOP editing and immediately execute Step 3.**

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

ULTRALEAN_SKILL = """---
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
   rm -rf /app/work/build && \\
   python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build && \\
   python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target <edited.tex> --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf
   ```
   Fix reported issues via `write_file` (cap 2–3 passes). **The first time `texbuild.py` exits `0` and `checks_to_resolve` is `[]`, stop tweaking and immediately run Step 4.**
4. **Deliver verifiable artifacts & validate contract (Turns 7–8):** Copy `/app/work/<project>` -> `/app/output/<project>` and `/app/work/build` -> `/app/output/build`, render 150-dpi `previews/page-*.png` via `pdftoppm`, and save `changes.diff` (`diff -ruN /input/<project> /app/output/<project>`). Write final `/app/output/result.json` with `case_id`, all `output_contract` fields, `status`, structured `sources` (`file:line/row/page`), **4-part `uncertainty`** (`missing_materials`, `conflicts_needing_human_confirmation`, `undeterminable`, `run_failures`), itemized `change_records`, and `compile_diagnostics` (plain ASCII strings). Validate and STOP:
   ```sh
   python -B /skills/weekly-skill/scripts/handoff.py --case /input/case.json --result /app/output/result.json
   ```

## High-Leverage Rules (Apply on First Write)

- **Academic writing, bilingual parity & honesty:** Respect audience, genre, page limits, and English word / Chinese character limits (`writing_metrics`); keep EN/ZH facts and numbers identical; hedge tentative source hypotheses; abstain on unsupported metrics (e.g. missing density/inputs); when notes conflict with data rows (e.g. `n=5` vs 4 rows), compute from actual data and flag the conflict in both text and `uncertainty.conflicts_needing_human_confirmation`.
- **Template & package hygiene:** Never edit or substitute a mandated `.cls`; populate every mandatory macro (`\\keywords`, `\\cnabstract`, `\\affil`); keep `amsmath`/`graphicx`/`booktabs` early, `\\usepackage[hidelinks]{hyperref}` near end, bare `\\usepackage{cleveref}` after `hyperref` (`\\Cref{...}`); wrap heading math with `\\texorpdfstring`; never mix `natbib`+`biblatex` or duplicate conflicting `xcolor` options; prefer static TeX Live `.otf` fonts (`kpsewhich`) under XeLaTeX/CJK.
- **Equations, tables & floats:** Show explicit numeric substitutions before `\\approx` (never `=` before rounded decimals or `=\\approx`); keep units upright (`\\mathrm{...}`); reference every `\\label{eq:/tab:/fig:...}`; use `booktabs` three-line tables and NEVER wrap tables in `\\resizebox`/`\\scalebox`/`\\adjustbox`; put `\\\\` before `%`; use `\\textsuperscript{a}` + linked `\\footnotesize` note beneath `\\end{tabular}` (never `\\footnote` in `tabular` or `\\footnotetext` in floating `table`); `tabularx` uses `>{\\raggedright\\arraybackslash}X` (via `array`); `longtable` puts `\\label` only in `\\endfirsthead`; `twocolumn` uses `[htbp]` inside body sections and `0.47\\linewidth` `minipage` boxes for side-by-side panels.
- **Missing class/engine/font:** Never fabricate data or swap `.cls`; deliver honest `status: "partial"` editable sources and record gaps in `uncertainty`.
- **Non-Harbor shortcuts:** Whole table -> raw `.tex` starting at `\\begin{table}` (`\\\\` before `%`); single-command line -> `fill_fragment.py --emit tex` verbatim.
- Extended guides (open only if needed): [workflow.md](references/workflow.md), [complete-project.md](references/complete-project.md), [proofreading.md](references/proofreading.md), [repairs.md](references/repairs.md), [evidence.md](references/evidence.md).
"""


def build_all():
    sub = ROOT / "submission"
    # 1. Package Flagship v6.0
    z_flag = pack(sub)
    p_flag = ROOT / "dist/latex-evidence-build-6.0.zip"
    p_flag.write_bytes(z_flag)
    print(f"Flagship v6.0: {len(z_flag)} bytes -> {p_flag.name}")

    # 2. Build variants under .tmp/variants/
    vroot = ROOT / ".tmp/variants"
    if vroot.exists():
        shutil.rmtree(vroot)
    vroot.mkdir(parents=True)

    # Variant A: autopipe
    ap = vroot / "autopipe"
    shutil.copytree(sub, ap)
    (ap / "SKILL.md").write_text(AUTOPIPE_SKILL.lstrip("\n"), encoding="utf-8")
    (ap / "GITHUB_URL.txt").write_text(f"{REPO_BASE}/tree/main/variants/autopipe\nSKILL.md\n", encoding="utf-8")
    z_ap = pack(ap)
    p_ap = ROOT / "dist/latex-evidence-build-6.0-autopipe.zip"
    p_ap.write_bytes(z_ap)
    print(f"Variant autopipe: {len(z_ap)} bytes -> {p_ap.name} ({len(list(ap.rglob('*')))} entries)")

    # Variant B: ultralean (drops deliver.py and source_audit.py for minimalist autonomy hedge)
    ul = vroot / "ultralean"
    shutil.copytree(sub, ul)
    for drop in ("scripts/deliver.py", "scripts/source_audit.py"):
        dp = ul / drop
        if dp.is_file():
            dp.unlink()
    (ul / "SKILL.md").write_text(ULTRALEAN_SKILL.lstrip("\n"), encoding="utf-8")
    (ul / "GITHUB_URL.txt").write_text(f"{REPO_BASE}/tree/main/variants/ultralean\nSKILL.md\n", encoding="utf-8")
    z_ul = pack(ul)
    p_ul = ROOT / "dist/latex-evidence-build-6.0-ultralean.zip"
    p_ul.write_bytes(z_ul)
    print(f"Variant ultralean: {len(z_ul)} bytes -> {p_ul.name} ({len(list(ul.rglob('*')))} entries)")


if __name__ == "__main__":
    build_all()
