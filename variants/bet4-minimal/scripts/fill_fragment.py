"""Fill a case-supplied single-command LaTeX template from supported literal source records."""

import argparse
from decimal import Decimal, DecimalException
import json
from pathlib import Path
import re
import sys

from delivery import member
from measure import RepeatedRow, calculate, discover_table, printed_unit, requested_row
from table_evidence import ManualReview
from tex_sources import visible


LATIN = re.compile(r"[^\W_]+", re.UNICODE)
HAN = re.compile(r"[\u3400-\u9fff]+")
TEMPLATE = re.compile(r"\\([A-Za-z@]+)((?:\s*\{[^{}\n]+\})+)")
CAPTION = re.compile(r"\\caption(?:\[[^\]]*\])?\s*\{([^{}]+)\}\s*\\label\s*\{([^{}]+)\}")
BIB = re.compile(r"(?m)^\s*@[A-Za-z]+\s*\{\s*([^,\s{}]+)\s*,")
STOP = set("a an and as at by cite for from in is of on or reference that the this to use with".split())
ROLE = {
    "key": r"key|label|标签|键",
    "unit": r"unit|单位",
    "id": r"\bid\b|identifier|编号|标识",
    "reason": r"reason|原因",
    "value": r"value|number|数值|读数",
}


def tokens(text):
    text = text.casefold()
    words = set(LATIN.findall(HAN.sub(" ", text))) - STOP
    for word in HAN.findall(text):
        words.update(word[i:i + 2] for i in range(max(1, len(word) - 1)))
    return words


def files(root, pattern):
    return sorted(p for p in root.rglob(pattern) if p.is_file() and p.resolve().is_relative_to(root))


def choose_object(root, task, citation):
    context = tokens(task)
    options = []
    for path in files(root, "*.bib" if citation else "*.tex"):
        raw = path.read_text(encoding="utf-8-sig")
        if citation:
            entries = list(BIB.finditer(raw))
            for n, entry in enumerate(entries):
                block = raw[entry.end():entries[n + 1].start() if n + 1 < len(entries) else len(raw)]
                fields = dict(re.findall(r'(?i)\b(title|author|year)\s*=\s*[{"]([^{}"]+)[}"]', block))
                data = {k.lower(): v for k, v in fields.items()}
                if not all(k in data for k in ("title", "author", "year")):
                    continue
                dates = re.findall(r"\b(?:18|19|20)\d\d\b", task)
                if dates and data["year"] not in dates:
                    continue
                options.append((entry[1], " ".join(data.values()), path, raw.count("\n", 0, entry.start(1)) + 1))
        else:
            content = visible(raw)
            for match in CAPTION.finditer(content):
                options.append((match[2], match[1], path, raw.count("\n", 0, match.start()) + 1))
    ranked = [(len(tokens(desc) & context), key, desc, path, line) for key, desc, path, line in options]
    ranked.sort(key=lambda row: row[0], reverse=True)
    if not ranked or ranked[0][0] == 0 or (len(ranked) > 1 and ranked[0][0] == ranked[1][0]):
        raise ManualReview("No unique literal caption or bibliography record matches the wording. Inspect the candidate objects.")
    _, key, desc, path, line = ranked[0]
    if sum(o[0] == key for o in options) != 1:
        raise ManualReview("The selected object key is repeated. Resolve its actual definition.")
    return key, {"path": path.relative_to(root).as_posix(), "line": line, "key": key, "description": desc}


def choose_columns(task, cells):
    short = {c: re.sub(r"\s*[\[(][^()[\]]+[\])]\s*$", "", c).strip().casefold() for c in cells}
    short = {c: name for c, name in short.items() if name and printed_unit(c)}
    options = sorted(short, key=lambda col: len(short[col]), reverse=True)
    if not options:
        raise ManualReview("No unit-labelled measurement columns. Read the original headers.")
    def terms(col):
        label = re.escape(short[col])
        return (r"(?<![a-z0-9])" + label + r"(?:ing)?(?![a-z0-9])") if short[col].isascii() else label
    line = task.casefold()
    operations = set()
    for left in options:
        for right in options:
            if left == right:
                continue
            a, b = terms(left), terms(right)
            for op, expr in (("difference", a + r"[^.;,\n]{0,45}?\s(?:minus|less)\s+[^.;,\n]{0,22}?" + b),
                             ("difference", a + r"[^。；，\n]{0,12}?减去?\s*" + b),
                             ("difference", r"subtract\s+(?:the\s+)?" + b + r"[^.;,\n]{0,24}?\sfrom\s+(?:the\s+)?" + a),
                             ("difference", r"from\s+(?:the\s+)?" + b + r"[^.;,\n]{0,24}?\sto\s+(?:the\s+)?" + a),
                             ("sum", a + r"\s+(?:plus)\s+" + b)):
                if re.search(expr, line):
                    operations.add((op, left, right))
    if len(operations) == 1:
        op, left, right = operations.pop()
        return op, [left, right]
    if operations:
        raise ManualReview("Multiple operand orders match the request. Specify one calculation explicitly.")
    lookup = [c for c in options if re.search(terms(c), line)]
    if len(lookup) == 1 and not re.search(r"\b(?:minus|less|subtract|difference|sum|plus|change)\b|减去|相减|之差", line):
        return "copy", lookup
    raise ManualReview("The requested operation or its exact heading is unclear. Use the source reader with explicit headings.")


def slot_role(name):
    matches = [key for key, pattern in ROLE.items() if re.search(pattern, name, re.I)]
    if len(matches) != 1:
        raise ManualReview(f"Unrecognized template argument {name!r}. Read its definition and fill the line manually.")
    return matches[0]


def reason_tag(task, issue):
    tags = re.findall(r"(?<![\w-])[a-z]+(?:-[a-z]+)+(?![\w-])", task)
    cue = r"duplicate|ambiguous|repeat|nonunique" if issue == "row" else r"unit"
    compatible = list(dict.fromkeys(tag for tag in tags if re.search(cue, tag)))
    return compatible[0] if len(compatible) == 1 else None


def safe_field(value):
    if re.search(r"[\\{}%#$&_^~\n\r]", value):
        raise ManualReview("A value needs TeX escaping or additional formatting. Inspect it before insertion.")
    return value


def requested_precision(task):
    named = ("zero", "one", "two", "three", "four", "five", "six")
    en = re.search(r"\b(\d+|zero|one|two|three|four|five|six)[ -]+decimal(?:s| places?)?\b", task, re.I)
    zh = re.search(r"([零一二两三四五六七八九\d]+)位小数", task)
    token = en[1].lower() if en else zh[1] if zh else None
    if token is None:
        return None
    if token in named:
        return named.index(token)
    if token.isdecimal():
        return int(token)
    if token == "两":
        return 2
    if len(token) == 1:
        return "零一二三四五六七八九".index(token)
    raise ManualReview("Apply the specified precision to the exact source calculation.")


def fill(root, template_name, table_name, task_name):
    task = member(root, task_name).read_text(encoding="utf-8-sig").strip()
    if template_name is None and not (root / "template.txt").is_file():
        raise ManualReview("Pass --template with the case-supplied one-command interface, or use the full writing procedure.")
    template = member(root, template_name or "template.txt").read_text(encoding="utf-8-sig").strip()
    branches = []
    for part in re.split(r"\s+(?:or|或)\s+", template, flags=re.I):
        match = TEMPLATE.fullmatch(part.strip())
        if not match:
            raise ManualReview("The supplied interface is not a literal macro with described arguments.")
        branches.append((match[1], [slot_role(v) for v in re.findall(r"\{([^{}]+)\}", match[2])]))
    is_numeric = any("value" in roles for _, roles in branches)
    values, result = {}, {"status": "candidate", "inputs": []}
    if is_numeric:
        table = member(root, table_name) if table_name else discover_table(root, task)
        try:
            keycol, (row, lines, cells) = requested_row(table, task, None, None)
        except RepeatedRow as exc:
            values.update(id=exc.key, reason=reason_tag(task, "row"))
            result["warning"] = str(exc)
        else:
            values["id"] = row
            source = {"path": table.relative_to(root).as_posix(), "key": row, "key_column": keycol, "lines": lines}
            op, columns = choose_columns(task, cells)
            if op != "copy" and len({printed_unit(c) for c in columns}) > 1:
                values["reason"] = reason_tag(task, "unit")
                result["warning"] = "The two selected headers have different printed units."
            else:
                claim = calculate(source, cells, columns, op, None, True)
                values.update(value=claim["value"], unit=claim["unit"])
                places = requested_precision(task)
                if places is not None:
                    if places > 50:
                        raise ManualReview("Inspect the specified decimal precision.")
                    amount = Decimal(claim["value"].replace("\N{MINUS SIGN}", "-"))
                    formatted = format(amount, ("+" if claim["value"].startswith("+") else "") + f".{places}f")
                    if amount != Decimal(formatted) or (op == "copy" and formatted != claim["value"]):
                        raise ManualReview("The requested formatting changes the source reading or requires rounding. Record the rule explicitly.")
                    values["value"] = formatted
                result["inputs"] = claim["inputs"]
                result["operation"] = op
    pending = "reason" in values
    forms = [(cmd, roles) for cmd, roles in branches if ("reason" in roles) == pending]
    if len(forms) != 1 or (pending and not values["reason"]):
        raise ManualReview("Map the unresolved reading to the case's permitted status and reason.")
    cmd, roles = forms[0]
    if "key" in roles:
        citation = not is_numeric and (
            bool(re.search(r"cit|bib|引文|文献", cmd, re.I))
            or bool(files(root, "*.bib")) and not files(root, "*.tex")
        )
        values["key"], result["object"] = choose_object(root, task, citation)
    if any(role not in values for role in roles):
        raise ManualReview("One or more template fields lack a supported source.")
    result["tex"] = "\\" + cmd + "".join("{" + safe_field(values[role]) + "}" for role in roles)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default_root = Path("/input") if Path("/input/task.md").is_file() and not Path("task.md").is_file() else Path.cwd()
    parser.add_argument("--sources", type=Path, default=default_root)
    parser.add_argument("--task", default="task.md")
    parser.add_argument("--table")
    parser.add_argument("--template")
    parser.add_argument("--emit", choices=("json", "tex"), default="json",
                        help="emit a single insertable line on success; diagnostics go to stderr in tex mode")
    args = parser.parse_args()
    try:
        result, code = fill(args.sources.resolve(), args.template, args.table, args.task), 0
    except (ManualReview, DecimalException) as exc:
        result, code = {"status": "manual_review", "reason": str(exc)}, 1
    except (OSError, ValueError) as exc:
        result, code = {"status": "invalid", "reason": str(exc)}, 2
    if args.emit == "tex" and code == 0:
        print(result["tex"])
    else:
        stream = sys.stderr if args.emit == "tex" else sys.stdout
        print(json.dumps(result, ensure_ascii=(stream.encoding or "").lower() != "utf-8", indent=2), file=stream)
    return code


if __name__ == "__main__":
    sys.exit(main())
