# LaTeX Patterns and Scientific Authoring

## Contents
- [1. Multi-file projects and preamble hygiene](#1-multi-file-projects-and-preamble-hygiene)
- [2. Equations and narrow-column math](#2-equations-and-narrow-column-math)
- [3. Tables, multipage `longtable` and table footnotes](#3-tables-multipage-longtable-and-table-footnotes)
- [4. Figures, two-column floats and side-by-side panels](#4-figures-two-column-floats-and-side-by-side-panels)
- [5. Appendices, quotes, verbatim and template migration](#5-appendices-quotes-verbatim-and-template-migration)
- [6. Bibliography, archival `.bbl` and bilingual builds](#6-bibliography-archival-bbl-and-bilingual-builds)
- [7. Calculations and uncertainty propagation with `measure.py`](#7-calculations-and-uncertainty-propagation-with-measurepy)

## 1. Multi-file projects and preamble hygiene

- **Preserve parent structure:** Inspect `main.tex` before editing an included file. Do not repeat a `\section{...}` heading inside an included file when `main.tex` already prints that heading right before `\input{...}` (checked by `proof_contract.py --project`).
- **Math-only preamble macros:** If the preamble defines a zero-argument math macro such as `\newcommand{\Tref}{T_{\mathrm{ref}}}`, wrap it in math mode (`\(\Tref\)` or `$\Tref$`) whenever used in prose. Run `measure.py --sources DIR --emit evidence` or `proof_contract.py --project DIR` to detect these automatically.
- **No preamble commands in body files:** Never put `\usepackage{...}` inside an `\input`ted body file; use already-loaded packages or portable standard equivalents (e.g., `$\mu\mathrm{m}$` if `siunitx`/`upgreek` is absent).
- **Exact identifiers and paths:** Copy source IDs verbatim in text (`\texttt{Za}`, never `$Z_a$` unless algebraic). Resolve `\includegraphics` paths relative to the main build directory (and `\graphicspath`). For long file paths in prose, use `\path{dir/file.ext}` (when `url`/`hyperref` is loaded) so lines break cleanly.

## 2. Equations and narrow-column math

- **Numbering and references:** Put `\label{eq:...}` inside `\begin{equation}...\end{equation}` (or `align`), never inside unnumbered `\[...\]`. Use `\eqref{eq:...}` only if `amsmath` is loaded; otherwise use `Eq.~(\ref{eq:...})`. Do not duplicate trailing punctuation on both sides of `\label{...}`.
- **Exact vs. rounded equality:** Keep full precision for intermediate steps; round only the final displayed value, and always use `\approx` (never `=`) before a rounded decimal (`\frac{-40}{3} \approx -13.33`, `\sqrt{2} \approx 1.414`).
- **Breaking wide equations (especially in two-column classes like `IEEEtran`):** Wrap multi-step equations in `aligned` or `split` inside `equation` so lines stay well inside `\columnwidth`:

```tex
\begin{equation}\label{eq:gain}
\begin{aligned}
  G_{\mathrm{dB}} &= 20\log_{10}\!\left(\frac{V_{\mathrm{out}}}{V_{\mathrm{in}}}\right) \\
                  &\approx 6.02\,\mathrm{dB}.
\end{aligned}
\end{equation}
```

## 3. Tables, multipage `longtable` and table footnotes

- **Row terminators and column counts:** Put `\\` (or `\tabularnewline`) **before** any `%` comment. Count unescaped `&` on every row against the column spec (`N` columns = `N - 1` ampersands).
- **Wrapped text columns and no table scaling:** Never wrap a wide `tabular`/`tabularx` in `\resizebox`, `\scalebox`, or `\adjustbox` to mask `Overfull \hbox`—shrink-to-fit degrades legibility and fails typography review. Switch wide text columns from `l`/`c` to `p{...}` (or `>{\raggedright\arraybackslash}p{...}` with `array`, or `tabularx` `X` columns), use `booktabs` (`\toprule`/`\midrule`/`\bottomrule`) and clean `\multicolumn`/`\multirow`, or move to `landscape`/`longtable`. In a raggedright last paragraph column without `\arraybackslash`, terminate rows with `\tabularnewline` instead of `\\`.
- **Table footnotes:** Standard LaTeX drops `\footnote{...}` inside `tabular`/`tabularx` and silently swallows `\footnotetext{...}` placed inside a floating `table`/`table*`. For linked table notes that work reliably in every `table`, `table*`, `tabularx`, and `landscape` environment without extra packages, place `\textsuperscript{a}` in the cell/header and place the matching note directly beneath `\end{tabular}`/`\end{tabularx}`:

```tex
\begin{table}[t]
  \centering
  \caption{Calibration summary.}\label{tab:cal}
  \begin{tabularx}{\linewidth}{l >{\raggedright\arraybackslash}X}
    \toprule
    Sample & Drift (mV)\textsuperscript{a} \\
    \midrule
    S-1 & $+0.15$ \\
    \bottomrule
  \end{tabularx}
  \par\smallskip{\raggedright\footnotesize\textsuperscript{a}\,Measured relative to the zero-point baseline.\par}
\end{table}
```

(In a multipage `longtable`, `\footnote{...}` is also valid inside a regular data row, never in `\caption` or `\endfirsthead`.)

- **Multipage `longtable`:** Put `\caption{...}\label{tab:...}` **only** inside `\endfirsthead`. In `\endhead`, use `\caption[]{... (continued)}` with **no** `\label` so the label is never multiply defined. Declare `\endfoot`/`\endlastfoot` before the first data row:

```tex
\begin{longtable}{llr}
  \caption{Full inventory.}\label{tab:inv} \\
  \hline
  ID & Condition & Value (mm) \\
  \hline
  \endfirsthead
  \caption[]{Full inventory (continued).} \\
  \hline
  ID & Condition & Value (mm) \\
  \hline
  \endhead
  \hline
  \endfoot
  \hline
  \endlastfoot
  A-1 & dry & 10.00 \\
\end{longtable}
```

- **Landscape tables:** When the preamble loads `lscape` or `pdflscape`, wrap the wide table in `\begin{landscape}...\end{landscape}` (never `\begin{lscape}` or `\begin{pdflscape}`).

## 4. Figures, two-column floats and side-by-side panels

- **Captions before labels:** Always place `\caption{...}` before `\label{fig:...}` (and before `\label{tab:...}`) so `\ref` binds to the float number rather than the section number.
- **Two-column starred floats:** In two-column classes, `table*` and `figure*` only support `[t]` and `[p]` in standard LaTeX (`[h]`/`[b]` are ignored and often push the float to the end of the paper). Use `\begin{figure*}[t]` or `\begin{table*}[t]`.
- **Side-by-side panels without overflow:** Never put two wide panels with multi-word captions into an unwrapped `\begin{tabular}{cc}` inside a single-column figure—`tabular{cc}` does not wrap text and causes large overfull boxes. Use two bottom-aligned `minipage` boxes sized to `\linewidth` in the **same paragraph** (no blank line between them):

```tex
\begin{figure}[t]
  \centering
  \begin{minipage}[b]{0.47\linewidth}
    \centering
    \includegraphics[width=\linewidth]{fig_a.pdf}
    \par\smallskip\small (a) Baseline response.
  \end{minipage}\hfill
  \begin{minipage}[b]{0.47\linewidth}
    \centering
    \includegraphics[width=\linewidth]{fig_b.pdf}
    \par\smallskip\small (b) Calibrated response.
  \end{minipage}
  \caption{Comparison of (a) baseline and (b) calibrated curves.}\label{fig:pair}
\end{figure}
```

## 5. Appendices, quotes, verbatim and template migration

- **Appendices:** Start appendices on a clean page with `\clearpage\appendix` before `\section{...}` so floating tables/figures from the main text finish first and appendix numbering resets cleanly (`A`, `B`, ...).
- **Quotations, verbatim and descriptions:** Use `\begin{quote}...\end{quote}` for literal quoted statements, `\begin{verbatim}...\end{verbatim}` for exact multi-line literal code or character sequences (placing commentary outside the block), and `\begin{description}\item[Term] ...\end{description}` for keyed definitions.
- **Template migration and package order:** Read the target `.cls`/`.sty` and starter preamble first. Populate all mandatory metadata macros (`\title`, `\author`, `\affil`/`\IEEEauthorblockN`, `\begin{abstract}`, `\keywords`, `\bibliographystyle`), keep `amsmath`/`amssymb` early, load `hyperref` near the end of the preamble and `cleveref` *after* `hyperref`, never mix `natbib` with `biblatex`, and avoid duplicate conflicting `xcolor` option loads. Map section levels cleanly, migrate citations/figures intact, and verify with `texbuild.py` before tuning layout.

## 6. Bibliography, archival `.bbl` and bilingual builds

- **Edition fidelity:** Before writing `\cite{key}`, inspect the `.bib` file for title, authors, year, and revision; never guess a key from its prefix.
- **Backend and archival `.bbl`:** `texbuild.py` runs `bibtex` or `biber` automatically and preserves a supplied `.bbl` when `.bib` databases are absent (reporting missing databases). Pass `--require-bib-sources` when editing references so stale `.bbl` files are rejected.
- **Bilingual / Unicode manuscripts:** Use `xelatex` or `lualatex` when `fontspec`, `xeCJK`, `ctex`, or CJK characters appear. Verify every non-ASCII glyph and math symbol on the rendered PDF pages; never silently drop missing characters.

## 7. Calculations and uncertainty propagation with `measure.py`

Batch independent calculations into one call rather than spending one turn per number:

```sh
python -B /skills/weekly-skill/scripts/measure.py --expression "(4.35 - 4.10)" --expression "20*log10(1.25)" --expression "atan_deg(4/3)"
```

Supported functions: `+ - * / ^`, `sqrt`, `sq`, `hypot`, `abs`, `log10`, `log2`, `ln`, `exp`, `pow10`, `sin_deg`, `cos_deg`, `asin_deg`, `atan_deg`, `atan2_deg`, `mean`, `median`, `sample_sd`, `min`, `max`, `wrap`, `fold`. For error propagation with independent readings, pass `--vary NAME VALUE STD` with `--expression`, `--ratio NUM DEN`, or `--corrected-ratio SAMPLE REF BG`. For reconciled contingency tables with ticketed revisions, use `--matrix` or `--review-counts`.
