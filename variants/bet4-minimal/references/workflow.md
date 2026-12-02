# Harbor Workflow: `/input` to `/app/output`

## Contents
- [1. Inspect the case and contract](#1-inspect-the-case-and-contract)
- [2. Edit and verify in one tight loop](#2-edit-and-verify-in-one-tight-loop)
- [3. Deliver `/app/output` and `result.json` first](#3-deliver-appoutput-and-resultjson-first)
- [4. Optional provenance ledger and visual sign-off](#4-optional-provenance-ledger-and-visual-sign-off)
- [5. Graceful partial delivery](#5-graceful-partial-delivery)
- [6. Local calibration example](#6-local-calibration-example)

## 1. Inspect the case, initialize checkpoint, and read contract

Read `/input/case.json`, `/input/task.md`, source tables/notes, and starter `.tex`/`.cls`/`.bib` files in 1–2 parallel calls while running `deliver.py init` (copies `/input/<project>` -> `/app/work/<project>` with `chmod u+w` for read-only mounts, inspects tools & local `.cls` mandatory macros, and writes an honest `status: "partial"` skeleton `/app/output/result.json` so timeouts never produce a zero-output failure):
```sh
python -B /skills/weekly-skill/scripts/deliver.py init --case /input/case.json --input /input --work /app/work --out /app/output
```
When `/input` includes source `.pdf` papers, inspect actual text via `pdftotext -layout` (or render **once** at `250 dpi` via `pdftoppm -png -r 250` and run `tesseract --psm 6` if scanned); for `.docx` materials use `soffice --headless --convert-to txt` or Python `zipfile` XML extraction. Treat actual input files and original papers as ground truth—never infer or fabricate data from filenames or misleading domain labels. Record:
- Exact `case_id`, every required key in `output_contract`, allowed `status` values, audience, genre, and word/character limits.
- Every requested number (subject, operand order `LEFT minus RIGHT`, relative change `(B - A)/A`, unit, precision, sign, sample SD `n - 1`), label, citation edition, bilingual parity requirement, and layout constraint.
- Required TeX engine (`pdflatex`, `xelatex`, `lualatex`) and local `.cls`/`.sty`/`.bib`/figure files.

## 2. Edit, diagnose all root causes, and verify in one tight loop

If the starter project has multiple faults or the task asks for a list of fixed errors, run `texbuild.py` once first: on failure it automatically runs a non-halting **`root_cause_census`** grouping cascades into `file:line -> root cause -> fix`, enabling a single-pass repair.

Run **one combined build + safety-snapshot + lint + writing/PDF verification command** (`--sync-out /app/output` snapshots any 0-error build immediately, and `;` ensures `needs_review` exit 1 never blocks `proof_contract.py` from reporting all writing/proof checks in the same turn):

```sh
rm -rf /app/work/build && \
python -B /skills/weekly-skill/scripts/texbuild.py --project /app/work/<project> --out /app/work/build --sync-out /app/output --input /input; \
if [ -f /app/work/build/manuscript.pdf ]; then \
  python -B /skills/weekly-skill/scripts/proof_contract.py --project /app/work/<project> --target sections/results.tex --request /input/task.md --case /input/case.json --log /app/work/build/engine.log --pdf /app/work/build/manuscript.pdf && \
  pdftotext -layout /app/work/build/manuscript.pdf - | head -n 80; \
fi
```

Pass `--main FILE.tex`, `--cwd SUBDIR`, or `--engine xelatex` when required. Act immediately on `build.json` (`resume`, `errors`, `repair_hints`, `root_cause_census`, `overfull_boxes`, `review`) and `proof_contract.py` (`checks_to_resolve`, `writing_metrics`, `pdf_summary`), ignoring minor `< 6pt` overfulls and capping post-compile polish at **at most 2** focused passes (see [repairs.md](repairs.md)).

## 3. Deliver complete verifiable outputs to `/app/output`

As soon as `texbuild.py` reports `compiled` (exit `0`, zero warnings/overfulls) and `proof_contract.py` returns `checks_to_resolve: []`, write the final `/app/output/result.json` via `write_file` (with exact `case_id`, every field listed in `output_contract`, honest `status`, structured `sources`, **4-part `uncertainty`** `{missing_materials, conflicts_needing_human_confirmation, undeterminable, run_failures}`, itemized `change_records`, and optional `compile_diagnostics`), then run **ONE** command to copy the editable tree & build metadata, compute pure-Python `changes.diff`, render 150-dpi PNG previews, write `build/reproducibility.md`, and run `handoff.py`:

```sh
python -B /skills/weekly-skill/scripts/deliver.py finalize --case /input/case.json --input /input --work /app/work --out /app/output
```

Fix any `handoff` error or `provenance_advisory` right away.

## 4. Optional provenance ledger and visual sign-off

Only when `/input/case.json` or `/input/task.md` explicitly asks for `source-map.json`, cell-level provenance, or a visual review JSON (or when verifying subtle multi-panel/chart graphics after `result.json` is already safely written):

```sh
python -B /skills/weekly-skill/scripts/render_review.py --pdf /app/output/build/manuscript.pdf --out /app/output/visual --sources /input --source readings.csv
python -B /skills/weekly-skill/scripts/handoff.py --case /input/case.json --result /app/output/result.json --ledger /app/output/source-map.json --require-visual --require-cells
```

See [evidence.md](evidence.md) for full `source-map.json` and `visual/review.json` schemas.

## 5. Graceful partial delivery

If a mandated TeX engine, `.cls`, font, or source file is missing—or if authoritative sources irreconcilably conflict without a tie-breaking rule—stop retrying after confirming the failure once:
1. Preserve the mandated `\documentclass` and deliver the clean editable `.tex` tree under `/app/output/<project>` documenting all conflicting readings transparently.
2. Write `/app/output/result.json` with `status: "partial"` (or the contract's allowed partial vocabulary) and an explicit `uncertainty` field naming every missing dependency and conflicting source.
3. Verify `/app/output/result.json` with `handoff.py --case /input/case.json --result /app/output/result.json`.

## 6. Local calibration example

From the Skill directory:
```sh
python -B scripts/texbuild.py --project examples/calibration --main main.tex --out ../calibration-build
```
Expect exit `0`, numbered table, equation, BibTeX citation, and `+0.2 mm`. Dependencies: Python 3.9+ stdlib, case-prescribed TeX distribution, and Poppler (`pdftotext`, `pdftoppm`, `pdfinfo`, `pdffonts`).
