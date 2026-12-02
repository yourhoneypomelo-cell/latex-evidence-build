"""Check general LaTeX structural, typographic and numerical invariants before accepting a proof."""

import argparse
import ast
import csv
from decimal import Decimal
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
from functools import lru_cache
import importlib.util


def strip_comments(tex):
    return re.sub(r"(?<!\\)(?:\\\\)*%[^\n]*", "", tex)


# Limit the check to literal quantities on both sides of a printed equality. A
# number at the end of a longer expression is insufficient evidence on its own.
NUMBER = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)"
QUOTIENT_EQUALITY = re.compile(
    rf"(?:^|=)\s*(?:({NUMBER})\s*/\s*({NUMBER})|"
    rf"\\(?:d?frac|tfrac)\s*\{{\s*({NUMBER})\s*\}}\s*\{{\s*({NUMBER})\s*\}})"
    rf"\s*=\s*({NUMBER})\s*(?=$|[.,;:]\s*$|\\(?:quad|qquad|label)\b|(?:\\,|~)?\\(?:mathrm|text)\s*\{{)"
)
MATH = re.compile(
    r"\\\((.*?)\\\)|\\\[(.*?)\\\]|\$\$(.*?)\$\$|(?<!\\)\$(.*?)(?<!\\)\$|"
    r"\\begin\{(equation\*?|align\*?|gather\*?)\}(.*?)\\end\{\5\}",
    re.S,
)

# Bounded decimal literals make the sum exact at standard Decimal precision.
ADDEND = r"[0-9]{1,12}(?:\.[0-9]{1,8})?"
SUM_EQUALITY = re.compile(
    rf"(?:^|=)\s*(?P<terms>[+-]?{ADDEND}(?:\s*\+\s*{ADDEND}){{1,15}})"
    rf"\s*=\s*(?P<shown>[+-]?{ADDEND})"
    r"(?:\s*(?:\\,|~)?\s*\\(?:mathrm|text)\{[A-Za-z]+\})?\s*[.,;:]?\s*$"
)
# Require a closed list and an immediately attributed total in the same unit.
LIST_TOTAL = re.compile(
    rf"\(\s*(?P<terms>{ADDEND}(?:\s*,\s*{ADDEND}){{0,14}}(?:\s*,)?\s+and\s+{ADDEND})"
    r"\s+(?P<unit>seconds?|minutes?|hours?|days?)(?:,\s*respectively)?\s*\)\s*,?\s*"
    r"for\s+a\s+total(?:\s+(?:(?:public|summary|recording|recorded|elapsed)\s+){0,3}duration)?"
    rf"\s+of\s+(?P<shown>{ADDEND})\s+(?P=unit)\b",
    re.I,
)


def total_disagreements(commands):
    def finding(terms, shown, unit=""):
        expected = sum(map(Decimal, terms), Decimal(0))
        if expected != Decimal(shown):
            return (f"The listed values {' + '.join(terms)} sum to {expected}{unit}. "
                    f"The target prints {shown}{unit}. Recheck the stated total against the "
                    "original records and update every result or decision that depends on it.")
        return None

    for block in MATH.finditer(commands):
        body = next(part for part in (block[1], block[2], block[3], block[4], block[6]) if part is not None)
        match = SUM_EQUALITY.search(body)
        if match:
            note = finding([n.strip() for n in match["terms"].split("+") if n.strip()], match["shown"])
            if note:
                yield note
    for match in LIST_TOTAL.finditer(commands):
        note = finding(re.findall(ADDEND, match["terms"]), match["shown"], " " + match["unit"])
        if note:
            yield note


# Only read complete numerical substitutions.
LITERAL_FUNCTION = re.compile(
    rf"(?:^|=)\s*(?P<expr>"
    rf"\\sqrt\s*\{{\s*(?P<rad>{NUMBER})(?:\s*\\(?:times|cdot)\s*10\s*\^\{{(?P<exp>[+-]?\d{{1,2}})\}})?\s*\}}"
    rf"|(?P<scale>{NUMBER})?\s*\\log_\{{10\}}\s*(?:\\!)?\s*(?:\\left)?\(\s*(?P<arg>{NUMBER})\s*(?:\\right)?\)"
    rf"|\\operatorname\{{atan2\}}\s*(?:\\left)?\(\s*(?P<y>{NUMBER})\s*,\s*(?P<x>{NUMBER})\s*(?:\\right)?\)"
    rf"|(?:\\arctan|\\operatorname\{{arctan\}})\s*(?:\\!\s*)?(?:\\left)?\(\s*"
    rf"(?:(?P<num>{NUMBER})\s*/\s*(?P<den>{NUMBER})|"
    rf"\\(?:frac|dfrac|tfrac)\s*\{{\s*(?P<frac_num>{NUMBER})\s*\}}\s*\{{\s*(?P<frac_den>{NUMBER})\s*\}})"
    rf"\s*(?:\\right)?\)"
    rf")\s*=\s*(?P<shown>{NUMBER})(?P<degrees>\s*\^(?:\{{\\circ\}}|\\circ))?"
    r"\s*[.,;:]?\s*$"
)


def function_mismatch(match):
    if len(match['expr']) > 240 or len(match['shown']) > 80:
        return False
    shown = Fraction(match['shown'])
    if match['rad'] is not None:
        if match['degrees']:
            return False
        radicand = Fraction(match['rad']) * Fraction(10) ** int(match['exp'] or 0)
        return radicand >= 0 and (shown < 0 or shown ** 2 != radicand)
    if match['num'] is not None or match['frac_num'] is not None:
        numerator = Fraction(match['num'] or match['frac_num'])
        denominator = Fraction(match['den'] or match['frac_den'])
        if not denominator or not match['degrees']:
            return False
        value = math.degrees(math.atan(numerator / denominator))
    elif match['y'] is not None:
        if not match['degrees']:
            return False
        y, x = float(match['y']), float(match['x'])
        if (x == 0 and y == 0) or not all(map(math.isfinite, (x, y))):
            return False
        value = math.degrees(math.atan2(y, x))
    else:
        arg, scale = float(match['arg']), float(match['scale'] or 1)
        if arg <= 0 or match['degrees'] or not all(map(math.isfinite, (arg, scale))):
            return False
        value = scale * math.log10(arg)
    printed = float(match['shown'])
    return math.isfinite(value) and math.isfinite(printed) and not math.isclose(
        value, printed, rel_tol=1e-13, abs_tol=1e-13
    )


def rounded_equalities(commands):
    for block in MATH.finditer(commands):
        expr = next(part for part in (block[1], block[2], block[3], block[4], block[6]) if part is not None)
        for match in QUOTIENT_EQUALITY.finditer(expr):
            numerator, denominator = match.groups()[:2] if match[1] else match.groups()[2:4]
            divisor = Fraction(denominator)
            if divisor and Fraction(numerator) / divisor != Fraction(match[5]):
                yield (f"The printed equality {numerator}/{denominator} = {match[5]} is not exact. "
                       r"Recompute it, keep the exact value for later steps and mark a rounded result with \approx.")
        for match in LITERAL_FUNCTION.finditer(expr):
            if function_mismatch(match):
                yield (f"The printed expression {match['expr']} differs from the stated exact value {match['shown']}. "
                       r"Recompute the operands at full precision. If the displayed number rounds correctly, replace "
                       r"only that equals sign with \approx. Otherwise correct the numerical value as well.")


CELL_MARKER = re.compile(
    r"\b(?:[Pp]rint|[Ww]rite|[Dd]isplay)\s+(?:the literal\s+)?"
    r"(?:`([^`\n]{1,24})`|[\"“]([^\"”\n]{1,24})[\"”]|([A-Za-z][\w/-]{0,15}))"
    r"\s+(?:for|after|when)\b"
)


def table_markers(request, commands):
    if not re.search(r"\btable\b", request, re.I):
        return
    blocks = re.findall(r"\\begin\{(tabular\*?|tabularx|longtable)\}(.*?)\\end\{\1\}", commands, re.S)
    for match in CELL_MARKER.finditer(request):
        token = next(group for group in match.groups() if group is not None)
        if match[3] and not (token.isupper() or token in {'out', 'gap', 'empty', 'missing', 'unknown'}):
            continue
        literal = re.escape(token)
        cell = rf"\s*(?:\$\s*)?(?:\\(?:texttt|text|mathrm|emph|textit|textbf)\s*\{{\s*)?{literal}(?:\s*\}})?(?:\s*\$)?\s*"
        if not any(re.search(rf"(?:^|(?<!\\)&|\\\\){cell}(?=(?<!\\)&|\\\\|$)", body, re.M) for _, body in blocks):
            yield (f"The assignment says '{match[0]} ...'. If that condition occurs, put the exact marker "
                   f"'{token}' in its table cells. Read each affected row; a dash or a caption is insufficient.")


@lru_cache(maxsize=6)
def installed_checks(name):
    spec = importlib.util.spec_from_file_location('proof_' + name, Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def literal_field_findings(body):
    visible = installed_checks('tex_sources').visible(body)
    for m in re.finditer(r"(?<!\\)\\texttt\s*\{([A-Za-z][A-Za-z0-9.]*)\$([A-Za-z][A-Za-z0-9.]*)\}", visible):
        name = m[1] + '$' + m[2]
        replacement = r'\texttt{' + m[1] + r'\$' + m[2] + '}'
        yield (f"The fixed-width field expression {name} opens math mode inside its text group. "
               f"Write {replacement} to print the literal dollar sign. Preserve raw code in verbatim blocks.")
    for m in re.finditer(r"(?<!\\)\\texttt\s*\{([^{}\n]*?(?<!\\)_[^{}\n]*?)\}", visible):
        raw = m[1]
        if "$" in raw or r"\(" in raw:
            continue
        fixed = re.sub(r"(?<!\\)_", r"\\_", raw)
        yield (f"Unescaped underscore inside \\texttt{{{raw}}} triggers 'Missing $ inserted' in LaTeX. "
               f"Escape it as \\texttt{{{fixed}}} (or use \\path{{{raw}}} with url/hyperref).")


def label_punctuation_findings(body):
    visible = installed_checks('tex_sources').visible(body)
    equations = re.finditer(r"\\begin\{(equation\*?)\}(.*?)\\end\{\1\}", visible, re.S)
    for equation in equations:
        duplicate = re.search(r"(?<!\\)([,;])\s*\\label\s*\{([^{}\s]+)\}\s*\1\s*$", equation[2])
        if duplicate:
            mark, label = duplicate.groups()
            yield (f"Equation {label} ends with '{mark}' on both sides of its silent label. "
                   f"Remove the repeated '{mark}' after the label. Keep the original mark, "
                   "equation number, formula and live reference. Read the rebuilt sentence.")


def longtable_label_findings(body):
    visible = installed_checks('tex_sources').visible(body)
    for table in re.finditer(r"\\begin\{longtable\}(.*?)\\end\{longtable\}", visible, re.S):
        for chunk, end in re.findall(r"(.*?)\\(endfirsthead|endhead|endfoot|endlastfoot)\b", table[1], re.S):
            if end not in ('endhead', 'endfoot'):
                continue
            for label in re.findall(r"\\label\s*\{([^{}\s]+)\}", chunk):
                yield (f"The longtable label {label} sits in the {end} block, which repeats on every page, so "
                       "the label is defined more than once. Put the caption and label in a first head ended by "
                       r"\endfirsthead. Repeat the column headings in the \endhead block with \caption[]{... "
                       "(continued)} and no label. Keep every row, the live reference and the page break. "
                       "Rebuild and check that the label warning is gone.")


def derived_display_findings(request, body):
    assignment = re.compile(
        r"\bin\s+(?:(?:the|labelled|labeled|numbered|equation)\s+)*(eq:[A-Za-z][\w:-]*)"
        r"\s*[,;:]?\s+(?:derive|solve\s+for|isolate)\b", re.I
    )
    visible = installed_checks('tex_sources').visible(body)
    equation = re.compile(r"\\begin\{equation\}(.*?)\\end\{equation\}", re.S)
    for label in dict.fromkeys(assignment.findall(request)):
        hits = [m for m in equation.finditer(visible) if re.search(r'\\label\s*\{' + re.escape(label) + r'\}', m[1])]
        if len(hits) != 1:
            continue
        display = hits[0]
        continuation = re.match(
            r"\s*(?:[Ss]olving|[Rr]earranging)\s+(?:(?:Eq(?:uation)?\.?)\s*~?\s*)?"
            r"\\(?:eqref|ref)\{" + re.escape(label) + r"\}\s+for\s+\$([A-Za-z])\$\s+"
            r"(?:gives|yields)\s*[:,]?\s*\\\[\s*\1\s*=", visible[display.end():]
        )
        if not continuation:
            continue
        variable = continuation[1]
        inside = re.sub(r'\\label\s*\{[^{}]*\}', '', display[1])
        if re.search(r'(?:^|[,;]|\\\\|\\quad\b|\\qquad\b)\s*' + variable + r'\s*&?\s*=', inside):
            continue
        yield (f"The request places the derivation in {label}. In this manuscript the numbered equation "
               f"is followed by a separate unnumbered formula solving for {variable}. Put the solved "
               f"expression in the numbered display carrying {label} and keep its live reference.")


def table_comment_findings(body):
    """Catch table rows whose \\\\ or \\tabularnewline is swallowed by a % comment before compiling."""
    masked = installed_checks('tex_sources').VERBATIM.sub(
        lambda m: re.sub(r"[^\n]", " ", m.group()), body
    )
    comment_split = re.compile(r"(?<!\\)((?:\\\\)*)(%[^\n]*)")
    for table in re.finditer(r"\\begin\{(tabular\*?|tabularx|longtable)\}(.*?)\\end\{\1\}", masked, re.S):
        start_line = masked.count("\n", 0, table.start(2)) + 1
        for offset, line in enumerate(table[2].splitlines()):
            match = comment_split.search(line)
            if not match:
                continue
            code = line[:match.start(2)]
            comment = match.group(2)
            if (re.search(r"(?<!\\)&", code)
                    and not re.search(r"(?:\\\\(?:\[[^]]*\])?|\\tabularnewline)\s*$", code)
                    and re.search(r"\\\\|\\tabularnewline\b", comment)):
                line_no = start_line + offset
                yield (f"Line {line_no} inside {table[1]} places its row terminator inside a % comment. "
                       r"Move \\ (or \tabularnewline) before % so TeX closes the row cleanly.")


def landscape_env_findings(body):
    """Flag common package-name confusion: \\begin{lscape} or \\begin{pdflscape} instead of landscape."""
    visible = installed_checks('tex_sources').visible(body)
    for match in re.finditer(r"\\begin\{(lscape|pdflscape)\}", visible):
        yield (f"Environment '{match[1]}' is not defined by the {match[1]} package. "
               r"Keep \usepackage{" + match[1] + r"} in the preamble and use \begin{landscape}...\end{landscape}.")


def table_footnote_findings(body):
    """Flag dropped \\footnote in tabular/tabularx, swallowed \\footnotetext in table floats, and fragile caption marks."""
    visible = installed_checks('tex_sources').visible(body)
    for table in re.finditer(r"\\begin\{(tabular\*?|tabularx)\}(.*?)\\end\{\1\}", visible, re.S):
        inner = re.sub(r"\\begin\{minipage\}.*?\\end\{minipage\}", "", table[2], flags=re.S)
        if re.search(r"\\footnote\s*(?:\[[^\]]*\]\s*)?\{", inner):
            yield (r"Standard LaTeX drops \footnote inside tabular/tabularx. "
                   r"Put \textsuperscript{a} in the cell and \par\smallskip{\raggedright\footnotesize\textsuperscript{a}\,Note.\par} "
                   r"directly beneath \end{tabular}/\end{tabularx} (or use \footnote only in a regular longtable data row).")
    for flt in re.finditer(r"\\begin\{(table\*?)\}(.*?)\\end\{\1\}", visible, re.S):
        if re.search(r"\\footnotetext\s*(?:\[[^\]]*\]\s*)?\{", flt[2]):
            yield (rf"LaTeX floating {flt[1]} swallows \footnotetext placed inside \begin{{{flt[1]}}}...\end{{{flt[1]}}}. "
                   r"Remove \footnotemark/\footnotetext inside the float; place \textsuperscript{a} in the cell and "
                   r"\par\smallskip{\raggedright\footnotesize\textsuperscript{a}\,Note.\par} directly beneath \end{tabular}/\end{tabularx}.")
    for lt in re.finditer(r"\\begin\{longtable\}(.*?)\\end\{longtable\}", visible, re.S):
        for chunk, end in re.findall(r"(.*?)\\(endfirsthead|endhead|endfoot|endlastfoot)\b", lt[1], re.S):
            if re.search(r"\\footnote\s*(?:\[[^\]]*\]\s*)?\{", chunk):
                yield (rf"In longtable, \footnote inside \{end} (or \caption) raises a TeX error. "
                       r"Put \footnote only in a regular longtable data row, or use \textsuperscript{a} with a linked note below the table.")
    for cap in re.finditer(r"\\caption(?:\[[^\]]*\])?\s*\{((?:[^{}]|\{[^{}]*\})*)\}", visible):
        if re.search(r"(?<!\\protect\s)(?<!\\protect)\\footnotemark\b", cap[1]):
            yield (r"Unprotected \footnotemark inside \caption{...} breaks TeX's moving argument with "
                   r"'Use of \@xfootnotemark doesn't match its definition'. Move the callout into a table cell "
                   r"using \textsuperscript{a} + a linked note beneath the table (or \footnote in a longtable data row).")


def redundant_approx_findings(commands):
    """Flag redundant '=' combined directly with '\\approx' (e.g., '=\\approx' or '\\approx=')."""
    for block in MATH.finditer(commands):
        expr = next(part for part in (block[1], block[2], block[3], block[4], block[6]) if part is not None)
        if re.search(r"=\s*\\approx\b|\\approx\s*=", expr):
            yield (r"Avoid combining '=' and '\approx' together (e.g., '=\approx'); use a single '\approx' before a rounded decimal.")
            return


def italic_math_unit_findings(commands):
    """Flag bare italic physical units inside inline math mode (e.g., $12.50 mg$ or $+4.35 K$)."""
    bad = []
    for m in re.finditer(r"(?<!\\)\$([^$\n]{2,90})(?<!\\)\$|\\\(([^\n]{2,90})\\\)", commands):
        expr = m[1] if m[1] is not None else m[2]
        multi = re.search(
            r"\d\s*(?:\\[,; ]\s*)?(?:mg|kg|kPa|MPa|GPa|mm|cm|nm|mV|kV|mW|kW|ms|ns|Hz|kHz|MHz|AU|bar|mol)\b(?!\s*\})",
            expr,
        )
        single = re.search(r"\d+\.\d+\s+(?:K|W|g|V|A)\b(?!\s*\})", expr)
        if (multi or single) and not re.search(
            r"\\(?:mathrm|text|operatorname|si|unit)\s*\{[^}]*(?:mg|kg|kPa|MPa|GPa|mm|cm|nm|mV|kV|mW|kW|ms|ns|Hz|kHz|MHz|AU|bar|mol|K|W|g|V|A)",
            expr,
        ):
            bad.append(expr.strip()[:50])
    if bad:
        yield (f"Physical unit(s) typeset in italic math mode ({'; '.join(bad[:3])}). "
               r"Wrap units with \mathrm{...} (e.g., 12.50\,\mathrm{mg}) or place them outside $...$.")


def hyperref_style_findings(project_commands):
    """Flag bare \\usepackage{hyperref} lacking hidelinks/colorlinks (causes raw red/green PDF link boxes)."""
    if not re.search(r"\\usepackage(?:\[[^\]]*\])?\{hyperref\}", project_commands):
        return
    clean = bool(
        re.search(r"\\usepackage\[[^\]]*(?:hidelinks|colorlinks)[^\]]*\]\{hyperref\}", project_commands)
        or re.search(r"\\hypersetup\{[^}]*(?:hidelinks|colorlinks\s*=\s*true)", project_commands, re.S)
        or re.search(r"\\PassOptionsToPackage\{[^}]*(?:hidelinks|colorlinks)[^}]*\}\{hyperref\}", project_commands)
    )
    if not clean:
        yield (r"hyperref is loaded without hidelinks or colorlinks, producing raw red/green PDF link boxes. "
               r"Use \usepackage[hidelinks]{hyperref} (or \usepackage[colorlinks=true]{hyperref}).")


def cleveref_cap_findings(project_commands):
    """Flag lowercase \\cref to theorems/lemmas when cleveref lacks [capitalise], recommending safe \\Cref."""
    m = re.search(r"\\usepackage(?:\[([^\]]*)\])?\{cleveref\}", project_commands)
    if not m:
        return
    opts = m[1] or ""
    if re.search(r"capitali[sz]e", opts, re.I):
        return
    if re.search(r"\\cref\{[^}]*\b(?:thm|lem|cor|prop):", project_commands):
        yield (r"Lowercase \cref on a theorem/lemma label prints lowercase 'theorem 1'. "
               r"Replace \cref{...} with capitalized \Cref{...} while keeping bare \usepackage{cleveref} "
               r"(avoid \usepackage[capitalise]{cleveref} last before \begin{document}, which can trigger grfext.sty errors in minimal TeX Live).")


def two_column_float_findings(body, preamble=""):
    """Flag LaTeX2e two-column float placement traps and unwrapped side-by-side tabular panels."""
    visible = installed_checks('tex_sources').visible(body)
    for match in re.finditer(r"\\begin\{(table\*|figure\*)\}\s*\[([^\]]+)\]", visible):
        spec = re.sub(r"[!\s]", "", match[2])
        if spec and not any(ch in spec for ch in ("t", "p")):
            yield (f"Starred two-column float \\begin{{{match[1]}}}[{match[2]}] omits 't' and 'p'. "
                   f"Standard LaTeX ignores [{match[2]}] on {match[1]} and can defer it to the end of the paper; "
                   f"use [t] or [tp].")
    for fig in re.finditer(r"\\begin\{figure\}(?!\*)(.*?)\\end\{figure\}", visible, re.S):
        for tab in re.finditer(r"\\begin\{tabular\}\s*\{([^{}]+)\}(.*?)\\end\{tabular\}", fig[1], re.S):
            colspec, tab_body = tab[1], tab[2]
            if len(re.findall(r"\\includegraphics\b", tab_body)) < 2:
                continue
            if re.search(r"[pmb]\s*\{|X", colspec):
                continue
            plain_cells = [
                re.sub(r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?(?:\{[^{}]*\})?", "", cell).strip()
                for row in re.split(r"\\\\|\\tabularnewline", tab_body)
                for cell in re.split(r"(?<!\\)&", row)
            ]
            if any(len(cell) > 45 for cell in plain_cells):
                yield (r"A single-column figure uses an unwrapped tabular to hold side-by-side panels with long text, "
                       r"which overflows narrow columns. Use two \begin{minipage}[b]{0.47\linewidth} boxes separated "
                       r"by \hfill instead of bare tabular{cc}.")


def duplicate_heading_findings(project_root, target_path, body):
    """Detect duplicate identical section headings between parent TeX and an included target file."""
    if not project_root:
        return
    tex_sources = installed_checks('tex_sources')
    root = Path(project_root).resolve()
    try:
        main = tex_sources.find_main(root)
    except ValueError:
        return
    headings = tex_sources.section_headings(root, main, main.parent)
    if target_path:
        tpath = Path(target_path)
        tpath = (root / tpath).resolve() if not tpath.is_absolute() else tpath.resolve()
        if tpath.is_relative_to(root):
            rel = tpath.relative_to(root).as_posix()
            headings = [h for h in headings if h["file"] != rel]
            headings.extend(tex_sources.parse_headings(body, rel))
    seen = {}
    for h in headings:
        key = (h["level"], h["title"].casefold())
        if key in seen:
            first = seen[key]
            if first["file"] != h["file"]:
                yield (f"Duplicate \\{h['level']}{{{h['title']}}} heading appears in both "
                       f"{first['file']}:{first['line']} and {h['file']}:{h['line']}. "
                       "Remove the duplicate heading from the included section so it does not print twice.")
        else:
            seen[key] = h


def math_macro_prose_findings(project_root, body):
    """Flag preamble-defined zero-arg math-only macros invoked bare outside math mode in prose."""
    if not project_root:
        return
    root = Path(project_root).resolve()
    ev = installed_checks('manuscript_evidence')
    found = ev.math_notation(root)
    if not found:
        return
    tex_sources = installed_checks('tex_sources')
    prose = tex_sources.visible(body)
    # Remove macro declarations and all math environments/inline math spans before scanning prose.
    prose = re.sub(
        r"\\(?:newcommand|renewcommand|providecommand)\*?\s*\{\\[A-Za-z]+\}\s*(?:\[\d+\])?\s*\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}",
        " ",
        prose,
    )
    prose = re.sub(
        r"\\begin\{(equation\*?|align\*?|gather\*?|multline\*?|eqnarray\*?|math|displaymath)\}.*?\\end\{\1\}",
        " ",
        prose,
        flags=re.S,
    )
    prose = re.sub(r"\\\[.*?\\\]|\$\$.*?\$\$|\\\(.*?\\\)|(?<!\\)\$.*?(?<!\\)\$", " ", prose, flags=re.S)
    for entries in found.values():
        for entry in entries:
            cmd = entry["command"]
            if re.search(re.escape(cmd) + r"(?![A-Za-z])", prose):
                yield (f"Macro {cmd} expands to math ({entry['expansion']}) and appears outside math mode in prose. "
                       f"Wrap it in inline math as {entry['in_prose']} to avoid missing-$ errors.")


def scaled_table_findings(body):
    """Flag \\resizebox/\\scalebox/\\adjustbox wrapping tabular environments to mask wide-table overflow."""
    active = strip_comments(re.sub(r"\\begin\{(verbatim\*?|lstlisting|minted)\}.*?\\end\{\1\}", "", body, flags=re.S))
    pattern = re.compile(
        r"\\(?:resizebox\*?\s*\{[^{}]*\}\s*\{[^{}]*\}|scalebox\s*\{[^{}]*\}(?:\s*\[[^\]]*\])?|adjustbox\s*\{[^{}]*\})\s*\{[^{}]{0,160}\\begin\{(?:tabular\*?|tabularx|tabulary|longtable)\}",
        re.S,
    )
    if pattern.search(active):
        yield (
            "Avoid masking wide-table overflow with \\resizebox, \\scalebox, or \\adjustbox around a tabular environment. "
            "Fix column widths properly using p{...}/tabularx X columns, booktabs, concise headers, landscape, or longtable."
        )


def _extract_braced(text, start_idx):
    """Extract balanced {...} group starting at start_idx (pointing to '{'); returns (inner, end_idx) or (None, start_idx)."""
    if start_idx >= len(text) or text[start_idx] != "{":
        return None, start_idx
    depth = 0
    for i in range(start_idx, len(text)):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            continue
        if ch == "{" and (i == 0 or text[i - 1] != "\\"):
            depth += 1
        elif ch == "}" and (i == 0 or text[i - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return text[start_idx + 1:i], i + 1
    return None, start_idx


def _safe_eval_ast(node):
    """Evaluate a pure numeric AST node without eval()."""
    if isinstance(node, ast.Expression):
        return _safe_eval_ast(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = _safe_eval_ast(node.operand)
        return +v if isinstance(node.op, ast.UAdd) else -v
    if isinstance(node, ast.BinOp):
        a = _safe_eval_ast(node.left)
        b = _safe_eval_ast(node.right)
        if isinstance(node.op, ast.Add):
            return a + b
        if isinstance(node.op, ast.Sub):
            return a - b
        if isinstance(node.op, ast.Mult):
            return a * b
        if isinstance(node.op, ast.Div):
            if b == 0:
                raise ZeroDivisionError()
            return a / b
        if isinstance(node.op, ast.Pow):
            if abs(b) > 12:
                raise ValueError("exponent too large")
            return a ** b
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sqrt" and len(node.args) == 1:
        v = _safe_eval_ast(node.args[0])
        if v < 0:
            raise ValueError("negative sqrt")
        return math.sqrt(v)
    raise ValueError("unsupported AST node")


def _tex_numeric_to_float(tex_expr):
    """Convert a literal numeric LaTeX expression (fractions, powers, sqrt, units) to float, or None if symbolic."""
    s = tex_expr.strip()
    if not s or len(s) > 400:
        return None
    # Strip formatting/spacing and upright unit wrappers
    s = re.sub(r"\\(?:mathrm|text|operatorname|si|unit)\s*\{[^{}]*\}", " ", s)
    s = re.sub(r"\\(?:left|right|big[glr]?|Big[glr]?|quad|qquad|displaystyle|textstyle)\b", " ", s)
    s = re.sub(r"\\[,;:! ]|~", " ", s)
    s = re.sub(r"\^\{?\\circ\}?\s*C?\b", " ", s)
    s = s.replace(r"\%", " ").replace("%", " ")
    s = re.sub(r"\\(?:cdot|times)\b", " * ", s)
    # Replace nested \frac{a}{b} iteratively
    for _ in range(8):
        m = re.search(r"\\(?:d?frac|tfrac)\s*\{", s)
        if not m:
            break
        num, pos1 = _extract_braced(s, m.end() - 1)
        if num is None:
            return None
        while pos1 < len(s) and s[pos1].isspace():
            pos1 += 1
        den, pos2 = _extract_braced(s, pos1)
        if den is None:
            return None
        s = s[:m.start()] + f"(({num})/({den}))" + s[pos2:]
    # Replace \sqrt{x} iteratively
    for _ in range(4):
        m = re.search(r"\\sqrt\s*\{", s)
        if not m:
            break
        inner, pos1 = _extract_braced(s, m.end() - 1)
        if inner is None:
            return None
        s = s[:m.start()] + f"sqrt({inner})" + s[pos1:]
    # Convert exponents ^{n} and ^n
    s = re.sub(r"\^\s*\{\s*([+-]?\d+)\s*\}", r"**(\1)", s)
    s = re.sub(r"\^\s*([+-]?\d+)", r"**(\1)", s)
    # Remove any remaining curly braces used solely for grouping
    s = s.replace("{", "(").replace("}", ")")
    # Strip trailing isolated unit words like K, W, K/W, V, A, mV, ms, %
    s = re.sub(r"\b(?:mg|kg|kPa|MPa|GPa|mm|cm|nm|mV|kV|mW|kW|ms|ns|Hz|kHz|MHz|mol|bar|K/W|K|W|V|A|g|s)\b", " ", s)
    # Implicit multiplication between ")(", "number (", "number sqrt(", or ") sqrt("
    s = re.sub(r"\)\s*\(", ")*(", s)
    s = re.sub(r"(\d)\s*\(", r"\1*(", s)
    s = re.sub(r"(\d|\))\s*sqrt\(", r"\1*sqrt(", s)
    # Must only contain digits, arithmetic ops, parens, whitespace, decimal point, and 'sqrt'
    check_only = s.replace("sqrt", "")
    if re.search(r"[^0-9.+\-*/()\s]", check_only):
        return None
    try:
        tree = ast.parse(s, mode="eval")
        val = _safe_eval_ast(tree)
        return val if math.isfinite(val) else None
    except Exception:
        return None


def _decimals_in(num_str):
    s = num_str.strip()
    return len(s.split(".", 1)[1]) if "." in s else 0


def quadrature_and_pct_findings(commands):
    """Catch false numerical evaluations in literal \\sqrt{...} quadrature sums and relative percentage changes."""
    for block in MATH.finditer(commands):
        body = next(part for part in (block[1], block[2], block[3], block[4], block[6]) if part is not None)
        # 1. Literal \sqrt{...} followed by = or \approx (possibly across an align line break \\ &) and a printed number
        idx = 0
        while True:
            m = re.search(r"\\sqrt\s*\{", body[idx:])
            if not m:
                break
            abs_start = idx + m.start()
            inner, after = _extract_braced(body, idx + m.end() - 1)
            if inner is None:
                break
            idx = after
            # Require at least one operator (+, -, *, /, ^, \frac) inside sqrt so simple \sqrt{2} stays in LITERAL_FUNCTION
            if not re.search(r"[+\-*/^]|\\(?:d?frac|tfrac|cdot|times)", inner):
                continue
            # Capture any leading factor immediately before \sqrt{...} (e.g., 1.1487 \sqrt{...} or \frac{a}{b}\sqrt{...} or R\sqrt{...})
            before = body[:abs_start]
            delim = None
            for dm in re.finditer(r"(?:=|\\approx|\\simeq|\\sim|\\pm|\\mp|\\le|\\ge|\\\\|[;,+&<>]|\s-\s)", before):
                delim = dm
            prefix = before[delim.end():].strip() if delim else before.strip()
            # Drop leading relational/alignment noise like '&' or '(' only if unbalanced
            if prefix.count("(") > prefix.count(")") or prefix.count("{") > prefix.count("}"):
                continue
            tail = body[after:after + 220]
            # Capture optional trailing multiplicative factor before = or \approx (e.g., \times 100\%)
            m_eq = re.match(
                r"(\s*(?:(?:\\times|\\cdot|\*|/)\s*(?:" + NUMBER + r"|\\(?:d?frac|tfrac)\{[^{}]*\}\{[^{}]*\}))?)?"
                r"(?:\s*(?:\\,|~)?(?:\\(?:mathrm|text)\{[^{}]*\}|\\%))?\s*(?:\\\\(?:\[[^\]]*\])?\s*&?\s*)?(?:=|\\approx)\s*(" + NUMBER + r")",
                tail,
            )
            if not m_eq:
                continue
            suffix = (m_eq[1] or "").strip()
            full_expr = f"{prefix} \\sqrt{{{inner}}} {suffix}".strip()
            val = _tex_numeric_to_float(full_expr)
            if val is None:
                continue
            shown_str = m_eq[2]
            shown = float(shown_str)
            dp = _decimals_in(shown_str)
            tol = max(0.55 * (10 ** (-dp)), 0.03 * abs(val), 1e-6)
            if abs(val - shown) > tol:
                yield (
                    f"Numerical mismatch in literal square-root expression: evaluates to {val:.4g}, "
                    f"but manuscript prints {shown_str}. Recompute with Python/measure.py and correct the printed value."
                )
        # 2. Literal relative/percentage change \frac{B - A}{A} (=|\approx) P\%
        for mf in re.finditer(
            rf"\\(?:d?frac|tfrac)\s*\{{\s*({NUMBER})\s*-\s*({NUMBER})\s*\}}\s*\{{\s*({NUMBER})\s*\}}"
            rf"(?:\s*\\(?:times|cdot)\s*100\s*(?:\\\%)?)?"
            rf"(?:\s*(?:\\\\(?:\[[^\]]*\])?\s*&?\s*)?(?:=|\\approx)\s*(?:{NUMBER}\s*/\s*{NUMBER}|\\(?:d?frac|tfrac)\s*\{{[^{{}}]*\}}\s*\{{[^{{}}]*\}}))?"
            rf"\s*(?:\\\\(?:\[[^\]]*\])?\s*&?\s*)?(?:=|\\approx)\s*({NUMBER})\s*(?:\\,|~)?\\%",
            body,
        ):
            b, a, den, shown_str = float(mf[1]), float(mf[2]), float(mf[3]), mf[4]
            if den == 0:
                continue
            expected_pct = 100.0 * (b - a) / den
            shown = float(shown_str)
            dp = _decimals_in(shown_str)
            tol = max(0.55 * (10 ** (-dp)), 1e-6)
            if abs(expected_pct - shown) > tol:
                yield (
                    f"Relative percentage change ({mf[1]} - {mf[2]}) / {mf[3]} evaluates to {expected_pct:.3f}%, "
                    f"but manuscript prints {shown_str}%. Recompute with Python/measure.py."
                )


def package_order_findings(project_commands, project_root=None):
    """Detect high-frequency preamble package load-order and option-clash errors."""
    preamble = ""
    if project_root:
        tex_sources = installed_checks('tex_sources')
        try:
            main = tex_sources.find_main(Path(project_root).resolve())
            preamble = tex_sources.preamble_text(main)
        except ValueError:
            preamble = project_commands.partition(r"\begin{document}")[0]
    else:
        preamble = project_commands.partition(r"\begin{document}")[0]
    if not preamble:
        return
    pkgs = []
    for m in re.finditer(r"\\usepackage\s*(?:\[([^\]]*)\])?\s*\{([^{}]+)\}", preamble):
        opts = (m[1] or "").strip()
        for name in [p.strip() for p in m[2].split(",") if p.strip()]:
            pkgs.append((name, opts, m.start()))
    first_pos = {}
    for name, _o, pos in pkgs:
        first_pos.setdefault(name, pos)
    if "hyperref" in first_pos:
        for earlier in ("amsmath", "amsthm", "amssymb", "graphicx", "booktabs"):
            if earlier in first_pos and first_pos["hyperref"] < first_pos[earlier]:
                yield (
                    f"Package order error: hyperref is loaded before {earlier}. "
                    r"Move \usepackage[hidelinks]{hyperref} near the end of the preamble (after amsmath/amsthm/graphicx, before cleveref)."
                )
                break
        if "cleveref" in first_pos and first_pos["cleveref"] < first_pos["hyperref"]:
            yield r"Package order error: cleveref is loaded before hyperref. Load \usepackage{cleveref} after hyperref."
    if "natbib" in first_pos and "biblatex" in first_pos:
        yield "Package clash: both natbib and biblatex are loaded. Keep only the bibliography package required by the template."
    xcolor_opts = [o for name, o, _ in pkgs if name == "xcolor"]
    if len(xcolor_opts) > 1 and len(set(xcolor_opts)) > 1:
        yield "Option clash: xcolor is loaded multiple times with conflicting options. Consolidate into one \\usepackage[...]{xcolor}."
    if "inputenc" in first_pos and any(k in first_pos for k in ("fontspec", "xeCJK", "ctex")):
        yield "Do not load inputenc alongside fontspec/xeCJK/ctex under XeLaTeX/LuaLaTeX (they are natively UTF-8)."


def mandatory_class_macro_findings(project_root, project_commands):
    """Check local .cls/.sty files dynamically for mandatory metadata macros left empty or absent."""
    if not project_root:
        return
    root = Path(project_root).resolve()
    if not root.is_dir():
        return
    tex_sources = installed_checks('tex_sources')
    macros = []
    ignore = {"space", "string", "protect", "relax", "empty", "title", "author", "date"}
    for cls_path in sorted(list(root.rglob("*.cls")) + list(root.rglob("*.sty"))):
        txt = tex_sources.read(cls_path)
        rel = cls_path.relative_to(root).as_posix()
        for m in re.finditer(r"\\ClassError\s*\{[^{}]*\}\s*\{([^{}]*)\}", txt):
            for mac in re.findall(r"\\string\\([A-Za-z]+)", m[1]):
                if mac not in ignore:
                    macros.append((rel, mac))
        for m in re.finditer(r"\\ifx\\@([A-Za-z]+)\\@empty", txt):
            mac = m[1]
            if mac not in ignore and re.search(rf"\\(?:newcommand|renewcommand|def)\s*\{{?\\{mac}\b", txt):
                macros.append((rel, mac))
    seen = set()
    for rel, mac in macros:
        if mac in seen:
            continue
        seen.add(mac)
        m = re.search(rf"\\{mac}\s*\{{", project_commands)
        if not m:
            yield f"Mandated template class {rel} requires \\{mac}{{...}}, which is missing from the manuscript."
            continue
        inner, _ = _extract_braced(project_commands, m.end() - 1)
        if inner is not None and not inner.strip():
            yield f"Mandated template class {rel} requires non-empty \\{mac}{{...}}, which is currently empty."


def _clean_tex_for_counting(tex_fragment):
    """Strip common LaTeX formatting commands while keeping visible prose words, numbers, and CJK characters."""
    s = strip_comments(tex_fragment)
    s = re.sub(r"\\(?:cite[pt]?|parencite|textcite|ref|eqref|Cref|cref|label)\*?(?:\[[^\]]*\])?\{[^{}]*\}", " ", s)
    # Keep chemical subscripts attached to tokens (e.g. CO$_2$ -> CO2) so word counts match rendered prose
    s = re.sub(r"\$_\{?([A-Za-z0-9]+)\}?\$\s*", r"\1", s)
    s = re.sub(r"_\{?([A-Za-z0-9]+)\}?", r"\1", s)
    for _ in range(4):
        s = re.sub(r"\\(?:textbf|textit|emph|mathrm|text|texttt|underline|textrm)\s*\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\(?:pm|approx|times|cdot|circ|%|,|;|!|~)", " ", s)
    s = re.sub(r"\\[A-Za-z]+\*?", " ", s)
    s = re.sub(r"[{}$~\\]", "", s)
    return " ".join(s.split())


def _extract_key_numbers(text):
    """Extract normalized decimal/percentage numbers from prose for EN/ZH factual parity checks."""
    nums = set()
    for m in re.finditer(r"(?<![A-Za-z0-9])(\d+\.\d+)(?!\d)", text):
        try:
            nums.add(str(Decimal(m[1]).normalize()))
        except Exception:
            nums.add(m[1])
    return nums


def writing_and_bilingual_findings(request, project_commands, case_data=None):
    """Check abstract word/character bounds and bilingual EN/ZH numeric fact parity generically across template macros."""
    findings = []
    metrics = {}
    en_abs = ""
    cn_abs = ""
    for m_env in re.finditer(r"\\begin\{([A-Za-z]*abstract[A-Za-z]*)\}(.*?)\\end\{\1\}", project_commands, re.S | re.I):
        cleaned = _clean_tex_for_counting(m_env[2])
        if not cleaned:
            continue
        if re.search(r"[\u4e00-\u9fff]", cleaned):
            if not cn_abs:
                cn_abs = cleaned
        elif not en_abs:
            en_abs = cleaned
    for m_mac in re.finditer(r"(?<!\\renewcommand\{)(?<!\\newcommand\{)(?<!\\def)\\([A-Za-z]*abstract[A-Za-z]*)\s*\{", project_commands, re.I):
        if m_mac[1].lower() in {"abstractname", "abstract"}:
            continue
        inner, _ = _extract_braced(project_commands, m_mac.end() - 1)
        if not inner:
            continue
        cleaned = _clean_tex_for_counting(inner)
        if not cleaned:
            continue
        if re.search(r"[\u4e00-\u9fff]", cleaned):
            if not cn_abs:
                cn_abs = cleaned
        elif not en_abs:
            en_abs = cleaned

    en_limit = None
    cn_limit = None
    constraints = (case_data or {}).get("constraints") if isinstance(case_data, dict) else None
    if isinstance(constraints, dict):
        if isinstance(constraints.get("english_abstract_max_words"), int):
            en_limit = constraints["english_abstract_max_words"]
        if isinstance(constraints.get("chinese_abstract_max_chars"), int):
            cn_limit = constraints["chinese_abstract_max_chars"]
    if en_limit is None and request:
        m_lim = re.search(r"English\s+abstract[^.\n]{0,60}?(?:at\s+most|<=|max(?:imum)?|under)\s*(\d+)\s*words?", request, re.I)
        if m_lim:
            en_limit = int(m_lim[1])
    if cn_limit is None and request:
        m_clim = re.search(r"(?:Chinese\s+abstract|中文摘要)[^.\n]{0,60}?(?:at\s+most|<=|max(?:imum)?|不超过)\s*(\d+)\s*(?:characters?|chars?|字)", request, re.I)
        if m_clim:
            cn_limit = int(m_clim[1])

    if en_abs:
        words = len(en_abs.split())
        metrics["english_abstract_words"] = words
        if en_limit is not None and words > en_limit:
            target_safe = max(20, int(en_limit * 0.85))
            cut = words - target_safe
            findings.append(
                f"English abstract has ~{words} words (limit {en_limit}; cut ~{cut} words to sit safely under {target_safe}). "
                "Rewrite concisely in ONE write_file edit — do NOT write custom word-counting scripts."
            )
    if cn_abs:
        chars = len(re.sub(r"\s+", "", cn_abs))
        metrics["chinese_abstract_chars"] = chars
        if cn_limit is not None and chars > cn_limit:
            target_safe = max(30, int(cn_limit * 0.85))
            cut = chars - target_safe
            findings.append(
                f"Chinese abstract has ~{chars} non-whitespace characters (limit {cn_limit}; cut ~{cut} chars to sit safely under {target_safe}). "
                "Rewrite concisely in ONE write_file edit — do NOT write custom character-counting scripts."
            )
    if en_abs and cn_abs:
        en_nums = _extract_key_numbers(en_abs)
        cn_nums = _extract_key_numbers(cn_abs)
        only_en = sorted(en_nums - cn_nums)
        only_cn = sorted(cn_nums - en_nums)
        if only_en or only_cn:
            parts = []
            if only_en:
                parts.append(f"in English only: {', '.join(only_en[:6])}")
            if only_cn:
                parts.append(f"in Chinese only: {', '.join(only_cn[:6])}")
            findings.append(
                "Bilingual EN/ZH abstract numeric parity mismatch (" + "; ".join(parts) + "). "
                "Ensure both abstracts report the same numerical values and units."
            )
        en_ns = set(re.findall(r"(?<![A-Za-z])n\s*=\s*(\d+)(?!\d)", en_abs, re.I))
        cn_ns = set(re.findall(r"(?<![A-Za-z])n\s*=\s*(\d+)(?!\d)", cn_abs, re.I))
        if en_ns and cn_ns and en_ns != cn_ns:
            findings.append(
                f"Bilingual EN/ZH abstract sample-size mismatch (English n={sorted(en_ns)} vs Chinese n={sorted(cn_ns)})."
            )
    return findings, metrics


def placeholder_findings(project_commands):
    """Flag leftover draft placeholders (TODO/TBD/FIXME/XXX/[INSERT...]/待补充) in active LaTeX prose."""
    hits = []
    for pat, label in (
        (r"\b(?:TODO|TBD|FIXME|XXX)\b", "TODO/TBD/FIXME/XXX"),
        (r"\[INSERT[^\]]{0,40}\]", "[INSERT ...]"),
        (r"\blorem\s+ipsum\b", "lorem ipsum"),
        (r"待补充|待填写|此处填写", "Chinese placeholder"),
    ):
        m = re.search(pat, project_commands, re.I)
        if m:
            hits.append(f"{label} ('{m.group(0)[:30]}')")
    if hits:
        yield (
            f"Leftover draft placeholder(s) found in active TeX source: {', '.join(hits[:4])}. "
            "Replace every placeholder with verified source content or an explicit abstention before final delivery."
        )


def unreferenced_label_findings(project_commands):
    """Flag defined eq:/tab:/fig: labels that have zero live cross-references anywhere in the project."""
    # Only fire on full documents or multi-section projects (not tiny single-line fragments without \begin{document})
    if r"\begin{document}" not in project_commands and r"\section" not in project_commands:
        return
    defined = list(dict.fromkeys(re.findall(r"\\label\s*\{((?:eq|tab|fig):[A-Za-z0-9_:-]+)\}", project_commands)))
    for lbl in defined:
        pat = r"\\(?:eqref|ref|autoref|[Cc]ref|pageref|hyperref)\s*(?:\{|\[)(?:[^\]}]*,\s*)?" + re.escape(lbl) + r"(?:\s*,[^\]}]*)?[\]}]"
        if not re.search(pat, project_commands):
            cmd = r"\eqref" if lbl.startswith("eq:") else r"\ref"
            yield f"Label '{lbl}' is defined but never referenced in prose. Add a live callout such as {cmd}{{{lbl}}} and rebuild."


def natbib_biblatex_hygiene_findings(project_commands):
    """Catch mismatched bibliography commands (\\bibliographystyle with biblatex or \\printbibliography without biblatex)."""
    has_biblatex = bool(re.search(r"\\usepackage(?:\[[^\]]*\])?\{biblatex\}", project_commands))
    if has_biblatex and re.search(r"\\bibliographystyle\s*\{", project_commands):
        yield r"Do not use \bibliographystyle{...} together with biblatex; set style=... in \usepackage[...]{biblatex} and use \printbibliography."
    if not has_biblatex and re.search(r"\\printbibliography\b", project_commands):
        yield r"\printbibliography requires \usepackage[...]{biblatex} (for BibTeX/natbib use \bibliographystyle + \bibliography)."


def page_limit_findings(request, case_data, pdf_path):
    """Enforce explicit page-count limits declared in task.md or case.json constraints."""
    if not pdf_path or not Path(pdf_path).is_file():
        return []
    limit = None
    constraints = (case_data or {}).get("constraints") if isinstance(case_data, dict) else None
    if isinstance(constraints, dict):
        for k in ("max_pages", "page_limit", "pages_max"):
            if isinstance(constraints.get(k), int) and constraints[k] > 0:
                limit = constraints[k]
                break
    if limit is None and request:
        m = re.search(
            r"(?:at\s+most|strictly|within|<=|no\s+more\s+than|maximum(?:\s+of)?|不超过)\s*(\d+)\s*(?:pages?|页)\b|"
            r"\b(\d+)-page\s+(?:limit|maximum|cap|conference|paper)\b",
            request, re.I,
        )
        if m:
            limit = int(m[1] or m[2])
    if limit is None:
        return []
    pages = None
    try:
        import fitz
        with fitz.open(pdf_path) as doc:
            pages = len(doc)
    except Exception:
        if shutil.which("pdfinfo"):
            try:
                p = subprocess.run(["pdfinfo", str(pdf_path)], capture_output=True, timeout=15, check=False)
                m = re.search(rb"(?im)^Pages:\s*(\d+)", p.stdout)
                if m:
                    pages = int(m[1])
            except (OSError, subprocess.TimeoutExpired):
                pass
    if pages is not None and pages > limit:
        return [
            f"Compiled PDF has {pages} page(s), exceeding the stated {limit}-page limit. "
            "Tighten wording, table spacing (\\footnotesize\\setlength{\\tabcolsep}{3pt}), or figure heights without scaling tables."
        ]
    return []


def pdf_layout_geometry_findings(pdf_path, project_commands):
    """Use PyMuPDF word/block bounding boxes to catch margin clipping, blank interior pages, block collisions, and twocolumn Page-1 float order."""
    if not pdf_path or not Path(pdf_path).is_file():
        return []
    findings = []
    try:
        import fitz
        with fitz.open(pdf_path) as doc:
            n_pages = len(doc)
            is_twocol = bool(re.search(r"\\documentclass\[[^\]]*twocolumn[^\]]*\]|\\twocolumn\b", project_commands))
            for idx, page in enumerate(doc, 1):
                w, h = page.rect.width, page.rect.height
                words = page.get_text("words")
                blocks = [b for b in page.get_text("blocks") if b[6] == 0 and b[4].strip()]
                imgs = page.get_images()
                if idx < n_pages and not blocks and not imgs:
                    findings.append(
                        f"Page {idx} is completely blank inside the PDF (likely accidental \\cleardoublepage or oversized float)."
                    )
                clipped = [wd[4] for wd in words if wd[0] < 5.0 or wd[2] > w - 5.0 or wd[3] > h - 5.0]
                if clipped:
                    findings.append(
                        f"Page {idx} has text clipping near the physical page edge ({', '.join(clipped[:4])}). "
                        "Reduce column/equation width or adjust margins/wrapping so no text bleeds past the printable boundary."
                    )
                # Detect severe text-block bounding-box collisions (>45% overlap of the smaller block)
                collided = False
                for i in range(len(blocks)):
                    ax0, ay0, ax1, ay1 = blocks[i][:4]
                    a_area = max(1.0, (ax1 - ax0) * (ay1 - ay0))
                    if a_area < 200.0:
                        continue
                    for j in range(i + 1, len(blocks)):
                        bx0, by0, bx1, by1 = blocks[j][:4]
                        b_area = max(1.0, (bx1 - bx0) * (by1 - by0))
                        if b_area < 200.0:
                            continue
                        ix = max(0.0, min(ax1, bx1) - max(ax0, bx0))
                        iy = max(0.0, min(ay1, by1) - max(ay0, by0))
                        if ix * iy > 0.45 * min(a_area, b_area):
                            findings.append(
                                f"Page {idx} shows overlapping text blocks ('{blocks[i][4].strip()[:35]}' vs '{blocks[j][4].strip()[:35]}'). "
                                "Fix float placement, negative vertical skips, or box widths so elements do not collide."
                            )
                            collided = True
                            break
                    if collided:
                        break
                if idx == 1 and is_twocol:
                    abs_y = min((wd[1] for wd in words if wd[4].rstrip(".:").casefold() == "abstract"), default=None)
                    tab_y = min((wd[1] for wd in words if wd[4].casefold() == "table" and wd[0] < w * 0.55), default=None)
                    if abs_y is not None and tab_y is not None and tab_y + 15 < abs_y:
                        findings.append(
                            "On page 1 of a two-column paper, a Table floats above the Abstract. "
                            "Use \\begin{table}[htbp] inside its body section (never [t] before/above Abstract)."
                        )
    except Exception:
        pass
    return findings


def pdf_integrity_findings(pdf_path, project_commands):
    """Inspect compiled PDF text and embedded images for unresolved '??'/'[?]' markers or missing/draft raster graphics."""
    if not pdf_path or not Path(pdf_path).is_file():
        return []
    findings = []
    pdf_text = ""
    n_images = None
    try:
        import fitz
        with fitz.open(pdf_path) as doc:
            pdf_text = "\n".join(page.get_text("text") for page in doc)
            n_images = sum(len(page.get_images()) for page in doc)
    except Exception:
        if shutil.which("pdftotext"):
            try:
                proc = subprocess.run(["pdftotext", "-layout", str(pdf_path), "-"], capture_output=True, timeout=15, check=False)
                if proc.returncode == 0:
                    pdf_text = proc.stdout.decode("utf-8", "replace")
            except (OSError, subprocess.TimeoutExpired):
                pass
    if pdf_text:
        # Ignore if literal '??' appears inside verbatim blocks in source
        verb_text = " ".join(re.findall(r"\\begin\{verbatim\*?\}(.*?)\\end\{verbatim\*?\}", project_commands, re.S))
        if ("??" in pdf_text and "??" not in verb_text) or re.search(r"\[[?]+\]|\(\?\)", pdf_text):
            findings.append(
                "Compiled PDF contains literal unresolved reference/citation marker ('??' or '[?]'). "
                "Fix the unmatched \\ref/\\cite key and rerun enough compilation passes."
            )
    raster_includes = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^{}]+\.(?:png|jpe?g))\}", project_commands, re.I)
    if raster_includes and n_images == 0:
        findings.append(
            f"Source includes {len(raster_includes)} raster graphic(s) ({', '.join(raster_includes[:3])}), "
            "but the compiled PDF embeds 0 raster images (check for [draft] class/graphicx option or broken image paths)."
        )
    return findings


def control_char_findings(body):
    """Flag ASCII control bytes or tab-corrupted LaTeX commands emitted by non-raw Python/JSON escapes."""
    bad = []
    tab_cmd = re.compile(r"\t(?:ext[a-z]+|abular|oprule|itle|hanks|oday|frac|heta|imes|au)\b")
    for lineno, line in enumerate(body.split("\n"), 1):
        line = line.rstrip("\r")
        found = sorted({ord(ch) for ch in line if (ord(ch) < 32 and ch not in "\t\n\r") or ord(ch) == 127})
        if found:
            codes = ", ".join(f"U+{c:04X}" for c in found)
            bad.append(f"line {lineno} ({codes})")
        elif tab_cmd.search(line):
            m = tab_cmd.search(line)
            bad.append(f"line {lineno} (TAB+'{m.group(0)[1:]}', likely corrupted \\t{m.group(0)[1:]})")
    if not bad:
        return
    sample = "; ".join(bad[:4])
    yield (
        f"Unexpected ASCII control character(s) or tab-corrupted command(s) in TeX source at {sample} "
        "(often caused by writing \\begin, \\footnote, \\frac, or \\textsuperscript in a non-raw Python string). "
        "Rewrite cleanly via write_file using BS = chr(92) or raw strings and recompile."
    )


def inspect(request, body, sources, diagnostics=(), *, pdf=None, images=(), project=None, target=None):
    notes = []
    notes.extend(control_char_findings(body))
    commands = strip_comments(re.sub(r"\\begin\{(verbatim\*?|lstlisting|minted)\}.*?\\end\{\1\}", "", body, flags=re.S))
    if not strip_comments(body).strip():
        notes.append("Write the full editable target; the surrounding project can compile with an empty section.")
    notes.extend(rounded_equalities(commands))
    notes.extend(quadrature_and_pct_findings(commands))
    notes.extend(redundant_approx_findings(commands))
    notes.extend(italic_math_unit_findings(commands))
    notes.extend(total_disagreements(commands))
    notes.extend(literal_field_findings(body))
    notes.extend(label_punctuation_findings(body))
    notes.extend(longtable_label_findings(body))
    notes.extend(table_comment_findings(body))
    notes.extend(landscape_env_findings(body))
    notes.extend(table_footnote_findings(body))
    notes.extend(scaled_table_findings(body))
    notes.extend(two_column_float_findings(body))
    notes.extend(duplicate_heading_findings(project, target, body))
    notes.extend(math_macro_prose_findings(project, body))
    notes.extend(derived_display_findings(request, body))
    notes.extend(table_markers(request, commands))
    objects = installed_checks('public_objects')
    notes.extend(objects.literal_findings(request, commands, sources))
    notes.extend(objects.panel_findings(request, commands, pdf))
    notes.extend(objects.diagram_findings(request, commands, sources, pdf))
    notes.extend(objects.trailing_prose_findings(request, commands, pdf))
    project_commands = commands
    if project:
        tex_sources = installed_checks('tex_sources')
        root = Path(project).resolve()
        try:
            main = tex_sources.find_main(root)
            target_rel = None
            if target:
                tp = Path(target)
                tp = (root / tp).resolve() if not tp.is_absolute() else tp.resolve()
                if tp.is_relative_to(root):
                    target_rel = tp.relative_to(root).as_posix()
            parts = [commands]
            for rel in tex_sources.inventory(root, main, main.parent)['files']:
                if rel == target_rel or not rel.lower().endswith('.tex'):
                    continue
                p = root / rel
                if p.is_file():
                    parts.append(strip_comments(tex_sources.visible(tex_sources.read(p))))
            project_commands = "\n".join(parts)
        except ValueError:
            pass
    notes.extend(hyperref_style_findings(project_commands))
    notes.extend(cleveref_cap_findings(project_commands))
    notes.extend(package_order_findings(project_commands, project))
    notes.extend(natbib_biblatex_hygiene_findings(project_commands))
    notes.extend(mandatory_class_macro_findings(project, project_commands))
    notes.extend(bib_syntax_findings(project))
    notes.extend(placeholder_findings(project_commands))
    for label in dict.fromkeys(re.findall(r"\b(?:eq|fig|tab|lem|cor|app):[A-Za-z][\w:-]*", request)):
        if not re.search(r"\\label\s*\{" + re.escape(label) + r"\}", project_commands):
            notes.append("Place the requested label " + label + " inside its numbered object.")
        if re.search(r"\b(?:refer|reference[ds]?|cite|live (?:equation|callout))\b", request, re.I) and not re.search(
                r"\\(?:eqref|autoref|[Cc]ref|ref|hyperref)\s*(?:\{|\[)(?:[^\]}]*,\s*)?" + re.escape(label) + r"(?:\s*,[^\]}]*)?[\]}]",
                project_commands):
            notes.append("Add a live callout to " + label + " in the surrounding text, then check that it resolves.")
    if re.search(r"\b(?:in|inside) (?:a |an |the )?(?:native )?quote\b", request, re.I) and not re.search(r"\\begin\s*\{quote\}", commands):
        notes.append("The request places the original assertion inside a quote. Use the native quote environment and preserve the source assertion exactly once.")
    if re.search(r"\bverbatim\b", request, re.I) and re.search(r"code.point sequences", request, re.I):
        for name, text in sources.items():
            if Path(name).suffix.lower() not in ('.tsv', '.csv'):
                continue
            rows = csv.DictReader(text.splitlines(), delimiter='\t' if name.lower().endswith('.tsv') else ',')
            fields = [f for f in (rows.fieldnames or []) if re.sub(r'[-_ ]', '', f.lower()) in ('codepoints', 'codepointsequence')]
            if len(fields) != 1:
                continue
            literal = [row[fields[0]].strip() for row in rows]
            if not literal or not all(re.fullmatch(r'U\+[\dA-Fa-f]{4,6}(?:\s+U\+[\dA-Fa-f]{4,6})*', s) for s in literal):
                continue
            blocks = re.findall(r'\\begin\{verbatim\}[^\S\r\n]*\r?\n(.*?)^[ \t]*\\end\{verbatim\}', body, re.M | re.S)
            if not any(b.strip('\r\n').splitlines() == literal for b in blocks):
                notes.append(name + " supplies the exact lines in column " + fields[0] + ". Place them together in one native verbatim block in their original order. Put witness names outside it. Required lines: " + repr(literal))
    for line in diagnostics:
        if line.strip():
            notes.append('Current build: ' + line)
        if re.search(r'overfull horizontal|Overfull \\hbox', line, re.I):
            notes.append(r'Locate the overflowing object in the actual log. Break long equality chains using aligned rows with \\ or separate displays; abbreviate column headings only if the task permits. Rebuild and recheck.')
    return list(dict.fromkeys(notes))


def typeset_line_findings(log):
    """Report which unbreakable material TeX actually printed in each overfull line."""
    findings = []
    lines = log.splitlines()
    for number, line in enumerate(lines[:-1]):
        if not line.startswith('Overfull '):
            continue
        printed = lines[number + 1].strip()
        if not printed:
            continue
        note = 'TeX reports ' + line + ' Physical line contents: ' + printed[:360]
        if re.search(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.[A-Za-z0-9]{1,8}\b', printed):
            note += r' Split the sentence before the second path. If url or hyperref supplies \path, use \path{directory/file.ext} so TeX can break at separators. Preserve every file name and identifier.'
        findings.append(note)
    return findings


def underfull_10000_findings(log_text):
    """Flag severe Underfull \\hbox (badness 10000) warnings caused by narrow justified columns or stray \\\\."""
    hits = re.findall(r"Underfull \\hbox \(badness 10000\)[^\n]*", log_text)
    if not hits:
        return []
    return [
        f"Engine log reports {len(hits)} severe Underfull \\hbox (badness 10000) warning(s) (first: {hits[0][:120]}). "
        r"Use >{\raggedright\arraybackslash}X (with \usepackage{array}) in narrow tabularx/p{...} columns and remove stray \\ on empty lines."
    ]


def page_balance_findings(pdf_path, existing_notes=(), project_commands=""):
    """Flag nearly blank non-final orphan pages (e.g. before landscape) and sparse trailing spillover final pages."""
    if not pdf_path or not Path(pdf_path).is_file():
        return []
    findings = []
    has_longtable = bool(re.search(r"\\begin\{longtable\}", project_commands))
    try:
        import fitz
        with fitz.open(pdf_path) as doc:
            n_pages = len(doc)
            if n_pages < 2:
                return []
            for pno in range(n_pages - 1):
                page = doc[pno]
                h = page.rect.height or 1.0
                blocks = [b for b in page.get_text("blocks") if b[4].strip() and not re.fullmatch(r"\d+", b[4].strip())]
                if not page.get_images() and blocks:
                    covered = sum(max(0.0, b[3] - b[1]) for b in blocks)
                    frac = covered / h
                    words = sum(len(b[4].split()) for b in blocks)
                    if frac < 0.17 and words < 35:
                        findings.append(
                            f"Page {pno + 1} is nearly blank ({words} words, {frac * 100:.1f}% height) before a page break or landscape float. "
                            r"Keep wide tables in portrait \footnotesize\setlength{\tabcolsep}{3pt} tabularx when they fit cleanly, "
                            f"or place substantive text on page {pno + 1} before \\begin{{landscape}}."
                        )
            last = doc[n_pages - 1]
            h = last.rect.height or 1.0
            blocks = [b for b in last.get_text("blocks") if b[4].strip() and not re.fullmatch(r"\d+", b[4].strip())]
            if not last.get_images() and blocks:
                first_line = blocks[0][4].strip().splitlines()[0].strip() if blocks[0][4].strip() else ""
                last_full = "\n".join(b[4] for b in blocks)
                is_backmatter = bool(re.search(
                    r"(?im)^(?:[A-Z0-9.]+\s+)?(?:Index|References|Bibliography|Appendix|Acknowledgm?ents?|Glossary|Nomenclature|索引|参考文献|附录)\b",
                    last_full,
                ))
                is_longtable_cont = has_longtable or bool(re.search(r"\(\s*continued\s*\)", last_full, re.I))
                covered = sum(max(0.0, b[3] - b[1]) for b in blocks)
                frac = covered / h
                words = sum(len(b[4].split()) for b in blocks)
                already_trailing = any("trailing" in n.lower() or "final page" in n.lower() for n in existing_notes)
                if frac < 0.10 and words < 45 and not is_backmatter and not is_longtable_cont and not already_trailing:
                    findings.append(
                        f"Final page {n_pages} is a sparse trailing spillover ({words} words, {frac * 100:.1f}% height). "
                        f"Tighten spacing (concise wording, compact table/float padding, or tight vertical skips) so the paper finishes cleanly on page {n_pages - 1}."
                    )
    except Exception:
        pass
    return findings


def pdf_summary(pdf_path, log_text=""):
    """Emit a compact deterministic layout/text summary so the agent does not need ad-hoc PIL/bbox loops."""
    summary = {}
    if log_text:
        summary["overfull_boxes"] = sum(1 for ln in log_text.splitlines() if ln.strip().startswith("Overfull "))
        uf = len(re.findall(r"Underfull \\hbox \(badness 10000\)", log_text))
        if uf:
            summary["underfull_10000"] = uf
    if not pdf_path or not Path(pdf_path).is_file():
        return summary
    try:
        import fitz
        with fitz.open(pdf_path) as doc:
            summary["pages"] = len(doc)
            page_heads = []
            panels = {}
            for idx, page in enumerate(doc, 1):
                txt = [ln.strip() for ln in page.get_text("text").splitlines() if ln.strip()]
                if txt:
                    page_heads.append({"page": idx, "first": txt[0][:100], "last": txt[-1][:100]})
                words = page.get_text("words")
                pa = [w for w in words if w[4] == "(a)"]
                pb = [w for w in words if w[4] == "(b)"]
                if pa and pb and "side_by_side" not in panels:
                    for wa in pa:
                        for wb in pb:
                            if abs(wa[1] - wb[1]) < 25 and wb[0] - wa[0] > 40:
                                panels = {
                                    "page": idx,
                                    "(a)_xy": [round((wa[0] + wa[2]) / 2, 1), round((wa[1] + wa[3]) / 2, 1)],
                                    "(b)_xy": [round((wb[0] + wb[2]) / 2, 1), round((wb[1] + wb[3]) / 2, 1)],
                                    "side_by_side": True,
                                }
                                break
            if page_heads:
                summary["page_edges"] = page_heads[:6]
            if panels:
                summary["panel_layout"] = panels
    except Exception:
        pass
    return summary


def bib_syntax_findings(project_root):
    """Check project .bib files for unescaped '&' and duplicate entry keys (blocking BibTeX/Biber hazards)."""
    if not project_root:
        return
    root = Path(project_root).resolve()
    if not root.is_dir():
        return
    tex_sources = installed_checks('tex_sources')
    for bib in sorted(root.rglob("*.bib")):
        if not bib.is_file():
            continue
        rel = bib.relative_to(root).as_posix()
        txt = tex_sources.read(bib)
        seen = {}
        for m in re.finditer(r"(?im)^\s*@([a-z]+)\s*[({]\s*([^,\s{}()]+)\s*,", txt):
            etype, key = m[1].lower(), m[2]
            if etype in {"comment", "string", "preamble"}:
                continue
            ln = txt.count("\n", 0, m.start()) + 1
            if key in seen:
                yield f"BibTeX database {rel}:{ln} defines duplicate key '{key}' (first at line {seen[key]}). Remove or rename the duplicate entry."
            seen[key] = ln
            chunk = txt[m.end():m.end() + 1200].split("\n@", 1)[0]
            if re.search(r"(?<!\\)&", chunk):
                yield f"BibTeX entry '{key}' in {rel}:{ln} contains an unescaped '&'. Escape it as '\\&' so BibTeX/TeX renders cleanly."


def two_column_dual_panel_findings(project_commands):
    """In twocolumn documents, warn when a single-column figure holds two side-by-side graphics/minipages instead of figure*."""
    if not re.search(r"\\documentclass\[[^\]]*twocolumn[^\]]*\]|\\twocolumn\b", project_commands):
        return
    for m in re.finditer(r"\\begin\{figure\}(?:\[[^\]]*\])?(.*?)\\end\{figure\}", project_commands, re.S):
        blk = m[1]
        n_inc = len(re.findall(r"\\includegraphics\b", blk))
        n_mp = len(re.findall(r"\\begin\{(?:minipage|subfigure)\}", blk))
        if n_inc >= 2 or n_mp >= 2:
            yield (
                "Two-column document places a multi-panel figure inside single-column \\begin{figure}. "
                "Use \\begin{figure*}[t] so side-by-side panels span both columns cleanly without cramping."
            )
            break


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, help='Optional UTF-8 request text (e.g. task.md)')
    parser.add_argument('--case', type=Path, help='Optional case.json for constraints (e.g. abstract word/char limits)')
    parser.add_argument('--project', type=Path, help='Optional LaTeX project root for duplicate-heading and math-macro checks')
    parser.add_argument('--target', type=Path, required=True, help='Edited TeX file (absolute or relative to --project)')
    parser.add_argument('--source', type=Path, action='append', default=[], help='Original CSV, TSV or text convention file (repeatable)')
    parser.add_argument('--image', type=Path, action='append', default=[], help='Original PNG evidence (repeatable)')
    parser.add_argument('--diagnostic', action='append', default=[])
    parser.add_argument('--log', type=Path, help='Optional real TeX engine log for inspecting the printed material on overfull lines')
    parser.add_argument('--pdf', type=Path, help='Actual built PDF for layout and panel checks with PyMuPDF')
    args = parser.parse_args()
    target_path = args.target
    if args.project and not target_path.is_absolute() and not target_path.is_file():
        candidate = args.project / target_path
        if candidate.is_file():
            target_path = candidate
    if not target_path.is_file():
        print(json.dumps({'checks_to_resolve': [f'Target file not found: {target_path}'], 'status': 'invalid'}, ensure_ascii=False, indent=2))
        raise SystemExit(2)
    try:
        request_text = args.request.read_text(encoding='utf-8-sig') if args.request and args.request.is_file() else ''
        case_data = json.loads(args.case.read_text(encoding='utf-8-sig')) if args.case and args.case.is_file() else None
        sources = {p.as_posix(): p.read_text(encoding='utf-8-sig') for p in args.source if p.is_file()}
        target_body = target_path.read_text(encoding='utf-8-sig')
    except PermissionError as exc:
        print(json.dumps({'checks_to_resolve': [f'Permission denied reading input: {exc}'], 'status': 'permission_denied'}, ensure_ascii=False, indent=2))
        raise SystemExit(2)
    rows = inspect(
        request_text,
        target_body,
        sources,
        args.diagnostic,
        pdf=args.pdf,
        images=args.image,
        project=args.project,
        target=target_path,
    )
    proj_tex = target_body
    if args.project and args.project.is_dir():
        proj_tex = "\n".join(p.read_text(encoding='utf-8-sig', errors='replace') for p in sorted(args.project.rglob('*.tex')))
    w_notes, w_metrics = writing_and_bilingual_findings(request_text, proj_tex, case_data)
    rows.extend(w_notes)
    log_text = args.log.read_text(encoding='utf8', errors='replace') if args.log and args.log.is_file() else ''
    advisories = []
    # Optional unreferenced labels (labels explicitly requested in task.md are already blocking in inspect())
    advisories.extend(unreferenced_label_findings(proj_tex))
    advisories.extend(two_column_dual_panel_findings(proj_tex))
    # Auto-detect cross-section stale numbers against /input/<project> when running in Harbor layout
    if args.project and args.project.is_dir():
        proj_res = args.project.resolve()
        for cand_in in (proj_res.parent.parent.parent / "input" / proj_res.name, Path("/input") / proj_res.name):
            if cand_in.is_dir():
                try:
                    import deliver as _deliv
                    advisories.extend(_deliv.detect_cross_section_stale_numbers(cand_in, proj_res))
                except Exception:
                    pass
                break
    if log_text:
        for line_note in typeset_line_findings(log_text):
            m_pt = re.search(r"\(([0-9.]+)pt too wide", line_note)
            if m_pt and float(m_pt[1]) < 6.0:
                advisories.append(line_note)
            else:
                rows.append(line_note)
        rows.extend(underfull_10000_findings(log_text))
    if args.pdf:
        rows.extend(page_balance_findings(args.pdf, rows, proj_tex))
        rows.extend(pdf_integrity_findings(args.pdf, proj_tex))
        rows.extend(page_limit_findings(request_text, case_data, args.pdf))
        rows.extend(pdf_layout_geometry_findings(args.pdf, proj_tex))
    checks = list(dict.fromkeys(rows))
    advisories = list(dict.fromkeys(a for a in advisories if a not in checks))
    payload = {
        'checks_to_resolve': checks,
        'advisories': advisories,
        'scope': 'Blocking correctness/layout defects are in checks_to_resolve; non-blocking polish hints are in advisories.',
    }
    if w_metrics:
        payload['writing_metrics'] = w_metrics
    if args.pdf or log_text:
        ps = pdf_summary(args.pdf, log_text)
        payload['pdf_summary'] = ps
    if not checks:
        payload['next_action'] = 'No blocking items: finalize now. Proceed immediately to Step 4 (write final /app/output/result.json and run deliver.py finalize).'
    # Attach wall-clock status if .session_start exists in the working parent directory
    if args.project:
        marker = Path(args.project).resolve().parent / '.session_start'
        if marker.is_file():
            try:
                import time as _time
                elapsed = max(0, int(round(_time.time() - float(marker.read_text(encoding='utf-8').strip()))))
                clk = {'elapsed_s': elapsed, 'budget_s': 900, 'remaining_s': max(0, 900 - elapsed)}
                if elapsed >= 450:
                    clk['notice'] = (
                        f'TIME BUDGET >50% USED ({elapsed}/900 s): stop polishing and run '
                        'python -B /skills/weekly-skill/scripts/deliver.py finalize --case /input/case.json --input /input --work /app/work --out /app/output'
                    )
                payload['clock'] = clk
            except (OSError, ValueError):
                pass
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
