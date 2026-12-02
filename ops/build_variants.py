"""Build orthogonal v6.3 portfolio variants (v6.3 Flagship, v6.3-autopipe, v6.3-visual) from submission/ and package all three ZIPs."""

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

Execute Steps 1 -> 2 -> 3 in order. Do **not** read `/skills/weekly-skill/scripts/*`, `/skills/weekly-skill/examples/*`, `README.md`, `RUBRIC_CHECKLIST.md`, `LICENSE.txt`, or `GITHUB_URL.txt`. **NEVER write scratch counting/patching scripts (`count.py`, `est_*.py`, `fix_*.py`, `try_*.py`)**—draft abstracts ~20% below word/char limits on first write; `texbuild.py` prints exact `abstract_lengths` and `elapsed N/900 s` automatically.

## Step 1 — Initialize partial checkpoint, scan all materials & diagnose starter (Turns 1–2)

Read `/input/case.json`, `/input/task.md`, and starter `.tex`/`.cls`/`.bib` files, and run ONE command:
```sh
python -B /skills/weekly-skill/scripts/deliver.py init --case /input/case.json --input /input --work /app/work --out /app/output && \\
python -B /skills/weekly-skill/scripts/source_audit.py scan --input /input --work /app/work
```
- `deliver.py init` mirrors `/input/<project>` to `/app/work/<project>` AND `/app/output/<project>` (`chmod u+w`), starts the 900 s clock, writes an honest `partial` skeleton `/app/output/result.json`, and prints class-mandated macros & `starter_static_issues`.
- `source_audit.py scan` computes exact CSV/TSV/`.xlsx` group `n`/mean/sample-SD (`n-1`), extracts `.pdf` (auto 250-dpi OCR if scanned) and `.docx`, audits `.bib`, and flags cross-file conflicts, missing-material cues, and tentative hypotheses. **Use these exact computed numbers—never compute means, sample SDs, or quadrature mentally.**
- If the starter does not compile and the task asks to report fixed errors, run `texbuild.py` once first: on failure it runs a non-halting **`root_cause_census`** listing every `file:line -> root cause -> fix`.

## Step 2 — Edit via `write_file`, compile (auto-sync) & pass blocking checks (Turns 3–5)

Write edited `.tex` files with `write_file` ONLY (never inline `python - <<'PY'` or `cat <<'EOF'`). Never edit or swap a mandated `.cls`. Apply these hard rules on first write:
- **Writing & bilingual parity:** Match audience, genre, and English word / Chinese character limits (~20% safety margin); remove all `TODO`/`TBD` placeholders; keep identical numbers and caveats across bilingual abstracts; hedge tentative hypotheses; abstain on unsupported metrics; compute strictly from supplied rows when prose notes conflict with tabular data and flag the conflict in prose AND `result.json`.
- **Equations & units:** Show explicit numeric substitutions before `\\approx` (never `=` before rounded decimal or `=\\approx`); keep units upright (`\\mathrm{...}`); combine independent uncertainties in quadrature (`\\sqrt{\\sum (\\partial f/\\partial x_i\\,\\sigma_i)^2}`); reference every requested `\\label{...}` with `\\eqref`/`\\ref`.
- **Tables, floats & packages:** `booktabs` three-line tables; NEVER wrap tables in `\\resizebox`/`\\scalebox`/`\\adjustbox`; put `\\\\` before `%`; use `\\textsuperscript{a}` + `\\par\\smallskip{\\raggedright\\footnotesize\\textsuperscript{a}\\,Note.\\par}` below `\\end{tabular}` (never `\\footnote` in `tabular` or `\\footnotetext` in floating `table`); `tabularx` with `>{\\raggedright\\arraybackslash}X` (via `array`); `longtable` `\\label` only in `\\endfirsthead`; `amsmath`/`graphicx`/`booktabs` early, `\\usepackage[hidelinks]{hyperref}` near end, bare `\\usepackage{cleveref}` after `hyperref` (`\\Cref{...}`); no `natbib`+`biblatex` mix; static TeX Live `.otf` fonts via `kpsewhich` for XeLaTeX/CJK; side-by-side panels in two `0.47\\linewidth` `minipage` boxes (`\\hfill%`).

Then run ONE combined build + lint command (`texbuild.py` automatically syncs every 0-error PDF, editable project, `changes.diff`, and previews into `/app/output` and prints `abstract_lengths` + `elapsed N/900 s`; `;` ensures `needs_review` exit 1 never blocks `proof_contract.py`):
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

VISUAL_APPEND_MARKER = "Fix any `handoff` error, `provenance_advisory`, or `source_audit` issue in one pass, then STOP."
VISUAL_APPEND_REPLACEMENT = (
    "Fix any `handoff` error, `provenance_advisory`, or `source_audit` issue in one pass.\n"
    "5. **Bounded 1-turn visual polish AFTER safe delivery (only if vision tools exist and elapsed < 450 s):** "
    "Because Step 4 has ALREADY saved a complete verified `/app/output/result.json` and 150-dpi `previews/page-*.png`, "
    "optionally inspect `/app/output/previews/page-1.png` (and `page-2.png` if present) once with your image reader to catch visual collisions, clipped tables/equations, misplaced floats, or broken glyphs. "
    "If visually clean (or no vision tool is exposed), STOP immediately; if a real layout defect appears, make **AT MOST ONE** targeted `write_file` fix, rebuild via Step 3, and re-run `deliver.py finalize` once, then STOP."
)


def build_all():
    sub = ROOT / "submission"
    # 1. Package Flagship v6.3
    z_flag = pack(sub)
    p_flag = ROOT / "dist/latex-evidence-build-6.3.zip"
    p_flag.write_bytes(z_flag)
    print(f"Flagship v6.3: {len(z_flag)} bytes -> {p_flag.name}")

    # 2. Build orthogonal variants under .tmp/variants/
    vroot = ROOT / ".tmp/variants"
    if vroot.exists():
        shutil.rmtree(vroot)
    vroot.mkdir(parents=True)

    # Variant A: autopipe (strict 3-step deterministic pipeline)
    ap = vroot / "autopipe"
    shutil.copytree(sub, ap)
    (ap / "SKILL.md").write_text(AUTOPIPE_SKILL.lstrip("\n"), encoding="utf-8")
    (ap / "GITHUB_URL.txt").write_text(f"{REPO_BASE}/tree/main/variants/autopipe\n", encoding="utf-8")
    z_ap = pack(ap)
    p_ap = ROOT / "dist/latex-evidence-build-6.3-autopipe.zip"
    p_ap.write_bytes(z_ap)
    print(f"Variant autopipe: {len(z_ap)} bytes -> {p_ap.name} ({len(list(ap.rglob('*')))} entries)")

    # Variant B: visual (Flagship + bounded 1-turn post-delivery multimodal visual self-check)
    vis = vroot / "visual"
    shutil.copytree(sub, vis)
    flag_md = (sub / "SKILL.md").read_text(encoding="utf-8")
    assert VISUAL_APPEND_MARKER in flag_md, "Missing visual append marker in submission/SKILL.md"
    vis_md = flag_md.replace(VISUAL_APPEND_MARKER, VISUAL_APPEND_REPLACEMENT, 1)
    vis_md = vis_md.replace("5. **Budget & host interface:**", "6. **Budget & host interface:**", 1)
    (vis / "SKILL.md").write_text(vis_md, encoding="utf-8")
    (vis / "GITHUB_URL.txt").write_text(f"{REPO_BASE}/tree/main/variants/visual\n", encoding="utf-8")
    z_vis = pack(vis)
    p_vis = ROOT / "dist/latex-evidence-build-6.3-visual.zip"
    p_vis.write_bytes(z_vis)
    print(f"Variant visual: {len(z_vis)} bytes -> {p_vis.name} ({len(list(vis.rglob('*')))} entries)")


if __name__ == "__main__":
    build_all()
