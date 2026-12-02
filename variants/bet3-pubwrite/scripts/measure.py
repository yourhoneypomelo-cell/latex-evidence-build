"""Read the row named in a task and perform explicitly labelled decimal arithmetic."""

import argparse
import ast
import csv
from decimal import Decimal, DecimalException, Inexact, localcontext
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import re
import statistics
import sys
import tempfile

from delivery import member
from table_evidence import ManualReview, NUMBER, check_scalar_text, column_index, open_table
from tex_sources import visible


class RepeatedRow(ManualReview):
    def __init__(self, key):
        self.key = key
        super().__init__(f"Duplicate row for {key}. Identify the requested run or report the conflict.")


def scientific_expression(text):
    """Scalar elementary functions for manuscript checks, using a bounded arithmetic tree."""
    if not (1 <= len(text) <= 384):
        raise ValueError("Split the calculation into shorter expressions.")
    try:
        tree = ast.parse(text.replace("^", "**"), mode="eval")
    except SyntaxError as exc:
        raise ValueError("Invalid numerical expression.") from exc
    if sum(1 for _ in ast.walk(tree)) > 100:
        raise ValueError("Split the calculation into shorter expressions.")
    def positive_period(value, period):
        if period <= 0:
            raise ValueError("A period must be strictly positive.")
        return value % period

    def folded(value, period):
        distance = positive_period(value, period)
        return min(distance, period - distance)

    def symmetric_root(a, b, d, sign):
        # [[a,b],[b,d]] has center trace/2 and radius hypot((a-d)/2,b).
        return (a + d) / 2 + sign * math.hypot((a - d) / 2, b)

    def segment_radius(chord, sagitta):
        if not 0 < sagitta <= chord / 2:
            raise ValueError("For the minor circular segment, use positive lengths with sagitta at most half the chord.")
        return sagitta / 2 + chord * chord / (8 * sagitta)

    functions = {"sqrt": (1, math.sqrt), "log10": (1, math.log10), "abs": (1, abs),
                 "log2": (1, math.log2), "ln": (1, math.log), "exp": (1, math.exp),
                 "sin_deg": (1, lambda x: math.sin(math.radians(x))),
                 "cos_deg": (1, lambda x: math.cos(math.radians(x))),
                 "asin_deg": (1, lambda x: math.degrees(math.asin(x))),
                 "atan2_deg": (2, lambda y,x: math.degrees(math.atan2(y,x))),
                 "segment_radius": (2, segment_radius),
                 "segment_angle_deg": (2, lambda c,s: 2*math.degrees(math.asin(min(1,c/(2*segment_radius(c,s)))))),
                 "sample_sd": (None, lambda *xs: statistics.stdev(xs)),
                 "sq": (1, lambda x: x*x), "pow10": (1, lambda x: 10.0**x),
                 "min": (None, lambda *xs: min(xs)), "max": (None, lambda *xs: max(xs)),
                 "eigmax": (3, lambda a,b,d: symmetric_root(a,b,d,1)),
                 "eigmin": (3, lambda a,b,d: symmetric_root(a,b,d,-1)),
                 "atan_deg": (1, lambda x: math.degrees(math.atan(x))), "hypot": (2, math.hypot),
                 "wrap": (2, positive_period), "fold": (2, folded),
                 "inside": (3, lambda value, start, end: int(start <= value < end)),
                 "mean": (None, lambda *xs: statistics.mean(xs)), "median": (None, lambda *xs: statistics.median(xs))}

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            n = float(node.value)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            n = evaluate(node.operand)
            if isinstance(node.op, ast.USub):
                n = -n
        elif isinstance(node, ast.BinOp):
            a, b = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Add): n = a + b
            elif isinstance(node.op, ast.Sub): n = a - b
            elif isinstance(node.op, ast.Mult): n = a * b
            elif isinstance(node.op, ast.Div): n = a / b
            elif isinstance(node.op, ast.Pow) and abs(b) <= 64: n = math.pow(a, b)
            else: raise ValueError("Use addition, subtraction, multiplication or division.")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in functions:
            arity, fn = functions[node.func.id]
            if node.keywords or not node.args or (arity is not None and len(node.args) != arity):
                raise ValueError("Wrong number of scalar arguments.")
            n = fn(*(evaluate(x) for x in node.args))
        else:
            raise ValueError("Use numeric literals and a supported scalar function.")
        if not math.isfinite(n):
            raise ValueError("The calculation exceeds the supported finite range.")
        return n

    try:
        number = evaluate(tree.body)
    except (ArithmeticError, ValueError) as exc:
        raise ValueError("Undefined scalar result or unsupported expression. Check inputs and units.") from exc
    return {"expression":text, "decimal":format(number, ".15g"), "precision":"floating-point approximation"}


def arithmetic(text, variations=()):
    """Evaluate a rational expression and its first derivatives at the supplied readings."""
    text = text.strip().translate(str.maketrans({"−": "-", "×": "*", "÷": "/"}))
    if not variations and ("^" in text or re.search(r"\b[A-Za-z_]\w*\s*\(", text)):
        return scientific_expression(text)
    variables = {}
    for name, estimate, uncertainty in variations:
        if not re.fullmatch(r"[A-Za-z][A-Za-z_0-9]{0,24}", name) or name in variables:
            raise ValueError("Give each independent reading one distinct variable name.")
        if not all(re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", n) and len(n) <= 64
                   for n in (estimate, uncertainty)):
            raise ValueError("Each reading needs a finite decimal estimate and standard uncertainty.")
        if Fraction(uncertainty) < 0:
            raise ValueError("A standard uncertainty must be nonnegative.")
        variables[name] = Fraction(estimate), Fraction(uncertainty)
    if len(variables) > 24 or not 0 < len(text) <= 384 or not re.fullmatch(r"[A-Za-z_0-9.+*/()\s-]+", text):
        raise ValueError("Use short variable names, decimal literals, parentheses and the four arithmetic operators.")
    try:
        tree = ast.parse(text, mode="eval").body
    except SyntaxError as exc:
        raise ValueError("Invalid arithmetic expression.") from exc
    def value(node, active=None):
        if isinstance(node, ast.Constant):
            literal = ast.get_source_segment(text, node)
            if literal and re.fullmatch(r"(?:\d+(?:\.\d*)?|\.\d+)", literal):
                return Fraction(literal), 0
        if isinstance(node, ast.Name) and node.id in variables:
            return variables[node.id][0], int(node.id == active)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            x, dx = value(node.operand, active)
            return (-x, -dx) if isinstance(node.op, ast.USub) else (x, dx)
        if isinstance(node, ast.BinOp):
            x, dx = value(node.left, active)
            y, dy = value(node.right, active)
            if isinstance(node.op, ast.Add):
                return x + y, dx + dy
            if isinstance(node.op, ast.Sub):
                return x - y, dx - dy
            if isinstance(node.op, ast.Mult):
                return x*y, dx*y + x*dy
            if isinstance(node.op, ast.Div):
                return x/y, (dx*y - x*dy)/(y*y)
        raise ValueError("Use declared variables, decimal literals, parentheses and + - * /.")

    if sum(1 for _ in ast.walk(tree)) > 100:
        raise ValueError("Break the calculation into shorter expressions.")
    if {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} != set(variables):
        raise ValueError("Supply one --vary NAME VALUE STANDARD_UNCERTAINTY for each variable used.")
    try:
        result, _ = value(tree)
        slopes = {name: value(tree, name)[1] for name in variables}
    except ZeroDivisionError as exc:
        raise ValueError("Division by zero. Recheck the source and units.") from exc
    with localcontext() as ctx:
        ctx.prec = 36
        def as_decimal(number):
            return Decimal(number.numerator) / Decimal(number.denominator)
        decimal = as_decimal(result)
        answer = {"expression": text, "exact": str(result), "decimal": str(decimal),
                  "decimal_rounded": bool(ctx.flags[Inexact])}
        if variables:
            variance = sum((slope * variables[name][1]) ** 2 for name, slope in slopes.items())
            answer.update(sensitivities={name: str(as_decimal(slope)) for name, slope in slopes.items()},
                          variance=str(as_decimal(variance)), standard_uncertainty=str(as_decimal(variance).sqrt()))
        return answer


def revised_matrix(text, moves, drops):
    """Reassign or exclude disjoint counts from the original matrix, using one-based cell coordinates."""
    original = [[int(n) for n in row.split(",")] for row in text.split(";")]
    if not original[0] or any(len(row) != len(original[0]) or any(n < 0 for n in row) for row in original):
        raise ValueError("Provide a rectangular matrix of nonnegative integer counts.")
    available = [row.copy() for row in original]
    matrix = [row.copy() for row in original]
    excluded = {}

    def cell(row, col):
        row, col = int(row), int(col)
        if not (1 <= row <= len(matrix) and 1 <= col <= len(matrix[0])):
            raise ValueError("A cell is outside the supplied matrix. Coordinates start at one.")
        return row - 1, col - 1

    def take(row, col, count):
        r, c = cell(row, col)
        if count <= 0 or count > available[r][c]:
            raise ValueError("A revision exceeds the unused original count or has a nonpositive size.")
        available[r][c] -= count
        matrix[r][c] -= count

    for row, col, new_row, new_col, count in moves:
        r, c = cell(new_row, new_col)
        take(row, col, count)
        matrix[r][c] += count
    for row, col, raw_count, reason in drops:
        count = int(raw_count)
        take(row, col, count)
        excluded[reason] = excluded.get(reason, 0) + count
    rows = [sum(row) for row in matrix]
    return {"matrix": matrix, "row_totals": rows, "column_totals": [sum(col) for col in zip(*matrix)],
            "grand_total": sum(rows), "original_total": sum(map(sum, original)), "excluded": excluded}


def ratio_latex(result, symbol, names, digits):
    """Return editable equations for a dimensionless ratio of background-corrected readings."""
    if not 1 <= digits <= 6 or not all(re.fullmatch(r"[A-Za-z]", n) for n in [symbol, *names]):
        raise ValueError("For TeX use single-letter symbols and one to six uncertainty digits.")
    x, y, b = names
    estimate = Decimal(result["percent_estimate"])
    uncertainty = Decimal(result["standard_uncertainty_percentage_points"])
    if uncertainty:
        place = Decimal(1).scaleb(uncertainty.adjusted() - digits + 1)
        uncertainty = uncertainty.quantize(place)
        place = Decimal(1).scaleb(uncertainty.adjusted() - digits + 1)
        estimate, uncertainty = estimate.quantize(place), uncertainty.quantize(place)
    den = y + "-" + b
    ratio = rf"{symbol}=\frac{{{x}-{b}}}{{{den}}}"
    slopes = [rf"\frac{{1}}{{{den}}}", rf"-\frac{{{symbol}}}{{{den}}}", rf"\frac{{{symbol}-1}}{{{den}}}"]
    terms = []
    for name, slope in zip(names, slopes):
        value = Decimal(result["sensitivities"][name])
        terms.append(rf"\frac{{\partial {symbol}}}{{\partial {name}}}={slope}={value:+f}")
    variance = "+".join(rf"\left(\frac{{\partial {symbol}}}{{\partial {n}}}u({n})\right)^2" for n in names)
    return (rf"The same background reading \({b}\) is subtracted from both measurements. "
            rf"The dimensionless ratio is \({ratio}\). Its signed sensitivities are " + ", ".join(r"\(" + t + r"\)" for t in terms) + ".\n"
            "Because the raw readings are independent, first-order propagation gives\n"
            + "\\begin{equation}\n" + rf"u^2({symbol})={variance}." + "\n\\end{equation}\n"
            + rf"For \(k=1\), \({symbol}=({estimate:f}\pm {uncertainty:f})\,\%\), "
              rf"with an absolute standard uncertainty of {uncertainty:f} percentage points.")


def bind_ratio_section(draft, root, method, equation=None, run=None):
    """Attach a unique live equation reference and an independently locatable method card."""
    if not method or not re.fullmatch(r"[\w.-]+", method):
        raise ValueError("Supply the method identifier from the source material.")
    if run and not re.fullmatch(r"[A-Za-z0-9.-]+", run):
        raise ValueError("Use the literal run ID using letters, digits, periods or hyphens.")
    documents = [visible(p.read_text(encoding="utf-8-sig")) for p in sorted(root.rglob("*.tex"))
                 if p.is_file() and p.resolve().is_relative_to(root)]
    labels, references, methods = set(), set(), set()
    for doc in documents:
        for _, body in re.findall(r"\\begin\{(equation|align|gather)\}(.*?)\\end\{\1\}", doc, re.S):
            labels.update(re.findall(r"\\label\{([\w:.-]+)\}", body))
        references.update(re.findall(r"\\(?:eqref|ref)\{([\w:.-]+)\}", doc))
        for key, body in re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([\w:.-]+)\}(.*?)(?=\\bibitem|\\end\{thebibliography\}|$)", doc, re.S):
            if re.search(r"(?<![\w.-])" + re.escape(method) + r"(?![\w-])", body):
                locators = set(re.findall(r"\b(?:eq(?:uation)?\.?)\s*\(?([0-9]+[a-z]?)\)?", body, re.I))
                if len(locators) == 1:
                    methods.add((key, locators.pop()))
    eligible = labels & references
    if equation:
        eligible = {n for n in eligible if n == equation or n.rsplit(":", 1)[-1] == equation}
    if len(eligible) != 1 or len(methods) != 1:
        raise ValueError("Select a unique referenced equation and a bibliography item containing the method and equation locator.")
    label = eligible.pop()
    key, locator = methods.pop()
    source_note = rf"Method {method}, Eq.~({locator}) of \cite{{{key}}}, gives the single-background correction."
    prefix = f"For run {run}, " + source_note[0].lower() + source_note[1:] if run else source_note
    return prefix + "\n" + draft.replace(r"\begin{equation}", r"\begin{equation}\label{" + label + "}")


def write_section(source, target):
    """Replace a requested editable section only after its complete UTF-8 contents exist."""
    if target.suffix.lower() != ".tex" or not target.parent.is_dir():
        raise ValueError("Select a .tex file in the prepared editable output directory.")
    data = (source.rstrip("\n") + "\n").encode("utf-8")
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_bytes(data)
        if target.exists():
            temporary.chmod(target.stat().st_mode)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def columns_for(header, aliases):
    names = {name.casefold().strip(): name for name in header}
    if len(names) != len(header) or "" in names:
        raise ValueError("A delimited source has a duplicate or empty heading.")
    fields = []
    for group in aliases:
        hits = [names[s] for s in group.split() if s in names]
        if len(hits) != 1:
            return None
        fields.append(hits[0])
    return fields


def reviewed_ledger(root, labels):
    """Apply the latest approved per-ticket changes to disjoint original blocks."""
    if len(labels) != len(set(labels)) or not 1 < len(labels) <= 40:
        raise ValueError("Supply distinct category labels in display order.")
    block_fields = ["block batch block_id batch_id", "atlas truth actual reference",
                    "pipeline predicted output", "frames count quantity"]
    ticket_fields = ["ticket ticket_id", "revision version", "status", block_fields[0],
                     block_fields[3], "change action"]
    tables = {}
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in {".csv", ".tsv"} or not path.is_file() or not path.resolve().is_relative_to(root):
            continue
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, delimiter="\t" if path.suffix.lower() == ".tsv" else ",")
            for kind, roles in (("blocks", block_fields), ("tickets", ticket_fields)):
                fields = columns_for(reader.fieldnames or [], roles)
                if fields:
                    if kind in tables:
                        raise ValueError(f"Multiple {kind} tables match. Select sources manually.")
                    records = list(reader)
                    if any(None in row or any(row.get(f) is None or not row[f].strip() for f in fields) for row in records):
                        raise ValueError(f"Incomplete data row in {path.name}.")
                    tables[kind] = (fields, records, path.relative_to(root).as_posix())
                    break
    if tables.keys() != {"blocks", "tickets"}:
        raise ValueError("A disjoint block ledger and a versioned change ledger with recognizable headers are required.")
    fields, blocks, block_name = tables["blocks"]
    matrix = [[0] * len(labels) for _ in labels]
    coords = {name: i for i, name in enumerate(labels)}
    original = {}
    for entry in blocks:
        key, a, b, n = (entry[f].strip() for f in fields)
        if key in original or a not in coords or b not in coords or int(n) < 0:
            raise ValueError("Check original block IDs, category names and counts.")
        row, col = coords[a], coords[b]
        original[key] = [row, col, int(n)]
        matrix[row][col] += int(n)
    axes = {fields[1].casefold(): 0, fields[2].casefold(): 1}
    keys, tickets, change_name = tables["tickets"]
    latest = {}
    approved = set()
    for entry in tickets:
        ticket, revision, status, key, count, action = (entry[f].strip() for f in keys)
        if status.casefold() != "approved":
            continue
        rev = int(revision)
        if (ticket, rev) in approved:
            raise ValueError("Duplicate approved revision. Check the source records.")
        approved.add((ticket, rev))
        if ticket not in latest or rev > latest[ticket][0]:
            latest[ticket] = rev, key, int(count), action
    moves, drops = [], []
    for ticket, (rev, key, count, action) in latest.items():
        if key not in original or not 0 < count <= original[key][2]:
            raise ValueError(f"Invalid original block or quantity in {ticket}.")
        row, col, _ = original[key]
        original[key][2] -= count
        axis_change = re.fullmatch(r"set\s+(.+?)\s+to\s+(.+)", action, re.I)
        exclusion = re.fullmatch(r"exclude\s+(?:for\s+)?(.+)", action, re.I)
        if axis_change and axis_change[1].casefold() in axes and axis_change[2] in coords:
            target = [row, col]
            target[axes[axis_change[1].casefold()]] = coords[axis_change[2]]
            moves.append((row + 1, col + 1, target[0] + 1, target[1] + 1, count))
        elif exclusion:
            drops.append((row + 1, col + 1, count, exclusion[1]))
        else:
            raise ValueError(f"Interpret the operation in {ticket} manually.")
    raw = ";".join(",".join(map(str, row)) for row in matrix)
    result = revised_matrix(raw, moves, drops)
    off = [(v, labels[i], labels[j]) for i, row in enumerate(result["matrix"]) for j, v in enumerate(row) if i != j]
    largest = max(v for v, _, _ in off)
    result.update(labels=labels, active_versions={ticket: info[0] for ticket, info in latest.items()},
                  sources=[block_name, change_name], largest_errors=[{"row": a, "column": b, "count": v}
                  for v, a, b in off if v == largest and v > 0])
    return result


def requested_row(table, task, key_column, anchor):
    clause = task
    if anchor is not None:
        if not anchor.strip() or task.count(anchor) != 1:
            raise ManualReview("The quoted task clause must occur exactly once. Read the request again.")
        clause = anchor
    selected = None
    with open_table(table) as (header, records):
        if not header or any(not h.strip() for h in header) or len(set(header)) != len(header):
            raise ManualReview("Empty or repeated headings. Inspect the original header.")
        key_column = header[0] if key_column is None else key_column
        index = column_index(header, key_column, table.name)
        for fields, lines in records:
            key = fields[index]
            if not key.strip():
                continue
            pattern = rf"(?<![A-Za-z0-9_-]){re.escape(key)}(?![A-Za-z0-9_-]|\.\d)"
            if not re.search(pattern, clause):
                continue
            if selected is not None:
                if selected[0] == key:
                    raise RepeatedRow(key)
                raise ManualReview("Several row identifiers occur in the request. Use --anchor with its exact target clause.")
            selected = key, lines, {col: value for col, value in zip(header, fields) if col != key_column}
    if selected is None:
        raise ManualReview("No row identifier from the key column occurs in the task clause. Check the requested subject and key column.")
    return key_column, selected


def printed_unit(header):
    match = re.search(r"(?:\(([^()[\]]+)\)|\[([^()[\]]+)\])\s*$", header)
    return (match[1] or match[2]).strip() if match else None


def calculate(source, cells, columns, operation, unit, include_inputs):
    inputs, values, units = [], [], []
    for column in columns:
        if column not in cells:
            raise ManualReview(f"No field named {column!r} in the selected row. Use the printed heading.")
        quote = cells[column].strip()
        scalar = quote.replace("\N{MINUS SIGN}", "-")
        check_scalar_text(scalar, source["path"])
        if not NUMBER.fullmatch(scalar):
            raise ManualReview(f"The field {column!r} needs interpretation. Read its sign, units and full printed value.")
        values.append(Decimal(scalar))
        units.append(printed_unit(column))
        inputs.append({"path": source["path"], "lines": source["lines"],
                       "cell": {"key_column": source["key_column"], "key": source["key"], "column": column},
                       "quote": quote})
    if not units[0] or len(set(units)) != 1 or (unit is not None and unit != units[0]):
        raise ManualReview("Unit conflict or unspecified unit in the column headings. Resolve the units using the case.")
    if operation == "copy":
        result = {"operation": operation, "column": columns[0], "value": inputs[0]["quote"], "unit": units[0]}
    else:
        if columns[0] == columns[1]:
            raise ManualReview("Both operands name the same column. Check the requested comparison.")
        with localcontext() as context:
            context.traps[Inexact] = True
            value = values[0] - values[1] if operation == "difference" else values[0] + values[1]
        signed = str(value) if value.is_signed() else "+" + str(value)
        result = {"operation": operation, "left": columns[0], "right": columns[1], "value": signed, "unit": units[0]}
    if include_inputs:
        result["inputs"] = inputs
    return result


def discover_table(root, task):
    candidates = [p for p in sorted(root.rglob("*")) if p.suffix.lower() in {".csv", ".tsv"}
                  and p.is_file() and p.resolve().is_relative_to(root)]
    if len(candidates) == 1:
        return candidates[0]
    def named(path):
        alternatives = {path.name, path.relative_to(root).as_posix()}
        return any(re.search(r"(?<![\w./-])" + re.escape(s) + r"(?![\w/-])", task) for s in alternatives)
    named_paths = [p for p in candidates if named(p)]
    if len(named_paths) == 1:
        return named_paths[0]
    available = ", ".join(p.relative_to(root).as_posix() for p in candidates[:12])
    raise ManualReview("Identify the source table and pass its relative path. Available tables: " + (available or "none"))


def read_card(args):
    root = args.sources.resolve()
    task_path = member(root, args.task)
    task = task_path.read_text(encoding="utf-8-sig")
    table = member(root, args.table) if args.table else discover_table(root, task)
    key_column, (key, lines, cells) = requested_row(table, task, args.key_column, args.anchor)
    source = {"path": table.relative_to(root).as_posix(), "key_column": key_column, "key": key, "lines": lines}
    card = {"status": "row_selected", "source": source, "cells": cells, "calculations": []}
    for operation, fields in (("copy", [args.copy] if args.copy else None),
                              ("difference", args.difference), ("sum", args.sum)):
        if fields:
            card["calculations"].append(calculate(source, cells, fields, operation, args.unit, True))
            return card
    measures = [c for c in cells if printed_unit(c)]
    if len(measures) == 2:
        try:
            card["calculations"] = [calculate(source, cells, order, "difference", args.unit, False)
                                    for order in (measures, measures[::-1])]
        except (ManualReview, DecimalException) as exc:
            card["review"] = str(exc)
    else:
        card["review"] = "For a calculation, select the literal heading(s) using --copy, --difference or --sum."
    return card


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", nargs="?", help="CSV or TSV path relative to the case source directory")
    default_root = Path("/input") if Path("/input/task.md").is_file() and not Path("task.md").is_file() else Path.cwd()
    parser.add_argument("--sources", type=Path, default=default_root)
    parser.add_argument("--task", default="task.md", help="text request relative to --sources")
    parser.add_argument("--key-column", help="row identifier column, default: first header")
    parser.add_argument("--anchor", help="unique verbatim clause specifying the requested subject")
    parser.add_argument("--unit", help="require this exact parenthesized or bracketed unit in the headings")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--emit", choices=["evidence"], help="summarize keyed public manuscript records and supported calculations")
    group.add_argument("--copy", metavar="COLUMN")
    group.add_argument("--difference", nargs=2, metavar=("LEFT", "RIGHT"), help="first column minus second column")
    group.add_argument("--sum", nargs=2, metavar=("LEFT", "RIGHT"))
    group.add_argument("--expression", action="append",
                       help="check a literal expression; repeat for independent values in one response")
    group.add_argument("--ratio", nargs=2, metavar=("NUMERATOR", "DENOMINATOR"),
                       help="evaluate a quotient given its two expressions as separate arguments")
    group.add_argument("--corrected-ratio", nargs=3, metavar=("SAMPLE", "REFERENCE", "BACKGROUND"),
                       help="ratio after subtracting one shared background from sample and reference")
    parser.add_argument("--quantity", metavar="SYMBOL", help="include editable TeX equations for a corrected ratio")
    parser.add_argument("--section-tex", action="store_true", help="emit the source-bound corrected ratio section as literal TeX")
    parser.add_argument("--write-tex", type=Path, help="atomically save that finished section in an editable output tree")
    parser.add_argument("--method", help="source method ID in the supplied bibliography item, for --section-tex")
    parser.add_argument("--equation", help="existing referenced equation label or unique suffix, for --section-tex")
    parser.add_argument("--run", help="run identifier for the output sentence, for --section-tex")
    parser.add_argument("--unc-digits", type=int, default=2, help="significant digits in the uncertainty when emitting TeX")
    parser.add_argument("--vary", nargs=3, action="append", default=[], metavar=("NAME", "VALUE", "STD"),
                        help="one independent raw measurement and its standard uncertainty, in expression units")
    group.add_argument("--matrix", help="original counts, columns separated by commas and rows by semicolons")
    group.add_argument("--review-counts", nargs="+", metavar="LABEL",
                       help="disjoint-block count table with latest approved ticket revisions; supply category order")
    parser.add_argument("--move", nargs=5, type=int, action="append", default=[],
                        metavar=("ROW", "COL", "NEW_ROW", "NEW_COL", "N"))
    parser.add_argument("--drop", nargs=4, action="append", default=[], metavar=("ROW", "COL", "N", "REASON"))
    args = parser.parse_args()
    try:
        if args.write_tex and not args.section_tex:
            raise ValueError("Use --write-tex with --section-tex after preparing the editable output tree.")
        if (args.section_tex and not (args.corrected_ratio and args.quantity and args.method)
                or (args.method or args.equation or args.run) and not args.section_tex):
            raise ValueError("A literal section needs --corrected-ratio, --quantity, --method and --section-tex.")
        if args.quantity and not args.corrected_ratio:
            raise ValueError("Use --quantity with --corrected-ratio for the editable equation draft.")
        if args.vary and args.expression is None and args.ratio is None and args.corrected_ratio is None:
            raise ValueError("Use --vary with --expression, --ratio or --corrected-ratio.")
        if (args.move or args.drop) and args.matrix is None:
            raise ValueError("Use --move and --drop with --matrix.")
        if args.emit == "evidence":
            from manuscript_evidence import evidence
            result, code = evidence(args.sources.resolve()), 0
        elif args.review_counts is not None:
            result, code = reviewed_ledger(args.sources.resolve(), args.review_counts), 0
        elif args.matrix is not None:
            if args.table or args.unit:
                raise ValueError("The matrix input is a literal table of counts.")
            result, code = revised_matrix(args.matrix, args.move, args.drop), 0
        elif args.expression is not None or args.ratio is not None or args.corrected_ratio is not None:
            if args.table or args.unit:
                raise ValueError("Use the row operations for a table. The expression takes raw quantities in compatible units.")
            expressions = [f"({args.ratio[0]}) / ({args.ratio[1]})"] if args.ratio else args.expression
            if args.corrected_ratio:
                x, y, b = args.corrected_ratio
                if len(set((x, y, b))) != 3 or any(not name.isidentifier() for name in (x, y, b)):
                    raise ValueError("Give the three distinct raw variable names, then their readings with --vary.")
                expressions = [f"({x}-{b}) / ({y}-{b})"]
            if len(expressions)>20 or len(expressions)>1 and args.vary:
                raise ValueError("Use at most twenty scalar expressions or one expression with named measurements.")
            evaluated = [arithmetic(expression, args.vary) for expression in expressions]
            result, code = (evaluated[0] if len(evaluated)==1 else {"results":evaluated}), 0
            if args.corrected_ratio:
                with localcontext() as context:
                    context.prec = 36
                    result["percent_estimate"] = str(Decimal(result["decimal"]) * 100)
                    result["standard_uncertainty_percentage_points"] = str(Decimal(result["standard_uncertainty"]) * 100)
                if args.quantity:
                    with localcontext() as context:
                        context.prec = 100
                        result["latex"] = ratio_latex(result, args.quantity, args.corrected_ratio, args.unc_digits)
                        result["completion"] = ("Use these equations now in the editable section. Put the actual "
                                                "cross-reference label inside the numbered equation and cite the "
                                                "method and equation locator from the supplied sources.")
                    if args.section_tex:
                        result = bind_ratio_section(result["latex"], args.sources.resolve(), args.method, args.equation, args.run)
                        if args.write_tex:
                            write_section(result, args.write_tex)
        else:
            result, code = read_card(args), 0
    except (ManualReview, DecimalException) as exc:
        result, code = {"status": "manual_review", "reason": str(exc)}, 1
    except (ValueError, OSError) as exc:
        result, code = {"status": "invalid", "reason": str(exc)}, 2
    if isinstance(result, str):
        print(result)
    else:
        print(json.dumps(result, ensure_ascii=(sys.stdout.encoding or "").lower() != "utf-8", indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
