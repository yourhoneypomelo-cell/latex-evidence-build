"""Read general manuscript project metadata: math-only preamble macros and keyed tabular records."""

import csv
from pathlib import Path
import re


def keyed_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t" if path.suffix.lower() == ".tsv" else ",")
        rows = list(reader)
    return reader.fieldnames or [], rows


def literal_key(needle, text):
    return bool(needle and re.search(r"(?<![\w-])" + re.escape(needle) + r"(?![\w-])", text))


def math_notation(root):
    """Expose unambiguous zero-argument math-only notation from reachable TeX declarations."""
    from tex_sources import find_main, inventory, visible

    try:
        main = find_main(root)
    except ValueError:
        return {}
    declaration = re.compile(r'\\(?:newcommand|renewcommand|providecommand)\*?\s*\{(\\[A-Za-z]+)\}')
    expansion = re.compile(r'\s*\{((?:[^{}%\n]|\{(?:[^{}%\n]|\{[^{}%\n]*\})*\}){1,100})\}')
    atom = r'(?:[A-Za-z0-9]+|\\(?:alpha|beta|gamma|delta|theta|tau|mu|sigma|omega))'
    script = r'(?:[A-Za-z0-9]|\{(?:[A-Za-z0-9]+|\\mathrm\s*\{[A-Za-z0-9 ]+\}|\\mathrm\s+[A-Za-z0-9]+)\})'
    only_math = re.compile(
        r'(?:' + atom + r'(?:[_^]' + script + r')+|'
        r'\\(?:alpha|beta|gamma|delta|theta|tau|mu|sigma|omega)|'
        r'\\(?:mathrm|mathbf|mathit)\{[A-Za-z0-9 ]+\})'
    )
    declarations = {}
    for relative in inventory(root, main, main.parent)['files']:
        path = root / relative
        if path.suffix.casefold() != '.tex' or path.stat().st_size > 1_000_000:
            continue
        text = visible(path.read_text(encoding='utf-8-sig', errors='replace'))
        for match in declaration.finditer(text):
            # Skip macros that declare mandatory arguments like [1]
            tail = text[match.end():match.end() + 8].lstrip()
            if tail.startswith('['):
                continue
            body = expansion.match(text, match.end())
            declarations.setdefault(match[1], []).append((relative, body[1].strip() if body else ''))
    found = {}
    for name, entries in declarations.items():
        if len(entries) == 1:
            relative, body = entries[0]
            if only_math.fullmatch(body):
                found.setdefault(relative, []).append(dict(command=name, expansion=body, in_prose=r'\(' + name + r'\)'))
    return found


def evidence(project):
    """Summarize reachable math-only macros and structured CSV/TSV source tables in a project."""
    from measure import reviewed_ledger
    root = Path(project).resolve()
    records, notes, tables = {}, {}, {}
    for rel, macros in math_notation(root).items():
        records[rel] = {'math_only_macros': macros}
    for path in sorted(root.rglob("*")):
        if (not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root)
                or any(part.startswith(".") for part in path.relative_to(root).parts)
                or path.stat().st_size > 1_000_000):
            continue
        rel = path.relative_to(root).as_posix()
        if path.suffix.lower() in {".txt", ".md"}:
            notes[rel] = path.read_text(encoding="utf-8-sig", errors="replace")
        elif path.suffix.lower() in {".csv", ".tsv"}:
            tables[rel] = keyed_rows(path)
    authority = "\n".join(notes.values())
    for rel, (headers, rows) in tables.items():
        if not headers or not rows or any(None in row or None in row.values() for row in rows):
            continue
        entry = {"columns": headers, "row_count": len(rows)}
        key = headers[0]
        selected = [r for r in rows if literal_key(r[key], authority)]
        status = next((c for c in headers if c.lower() in {"state", "status"}), None)
        approved = [r for r in rows if status and r[status].casefold() == "approved"]
        if approved:
            entry["approved_rows"] = approved[:32]
        if selected:
            entry["rows_named_in_notes"] = selected[:24]
        if len(rows) <= 16:
            entry["table"] = rows
        lower = {h.lower(): h for h in headers}
        axes = [next((lower[c] for c in names if c in lower), None)
                for names in (("atlas", "truth", "actual"), ("pipeline", "predicted", "output"))]
        if all(axes) and ("block" in lower or "batch" in lower):
            labels = sorted({r[h] for r in rows for h in axes})
            try:
                entry["approved_matrix_with_named_axes"] = reviewed_ledger(root, labels)
            except (ValueError, OSError) as exc:
                entry["matrix_needs_review"] = str(exc)
        records[rel] = entry
    return {
        "sources": records,
        "use": "Use the exact column headers, named rows and math-only macro wrappers in the paper. Read image-only facts directly from the original images.",
    }
