# Illustrative Example Task (Not a Formal Competition Case)

> This file illustrates the expected `/input/task.md` interface for the self-contained `examples/calibration/` project. It does **not** represent any formal competition test case.

Using `material.txt` (reference length `10.0 mm`, gauge indication `10.2 mm`; signed difference defined as gauge indication minus reference length):

1. Verify that `main.tex` and `sections/result.tex` compile cleanly with `pdflatex` and `bibtex`, resolving `Table~\ref{tab:length}`, `Eq.~(\ref{eq:diff})`, and `\cite{fixture-log}` with zero warnings and zero overfull boxes.
2. Preserve exact units (`mm`), explicit sign (`+0.2 mm`), and editable multi-file structure.
3. Deliver the editable project, reproducible build metadata (`build/build.json`, `build/pdf-fonts.txt`, `build/manuscript.pdf`), `changes.diff`, 150-dpi PNG previews under `previews/`, and a valid `result.json` recording honest `status`, `sources`, `uncertainty` (note that no tolerance or replicate uncertainty budget is supplied in `material.txt`), and `change_records`.
