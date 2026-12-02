"""Locate literal reference sites in the reachable TeX files (Python 3.9+)."""

import difflib
import re
from collections import defaultdict
from pathlib import Path


SKIP_DIRS = {".git", ".svn", "__pycache__", ".venv", "node_modules"}
VERBATIM = re.compile(
    r"\\begin\{(verbatim\*?|Verbatim|lstlisting|minted|comment)\}.*?\\end\{\1\}"
    r"|\\verb\*?([^\sA-Za-z])[^\n]*?\2", re.DOTALL
)
CLASS = re.compile(r"\\documentclass\s*(?:\[[^\]]*\]\s*)?\{([^{}]+)\}")
TEMPLATE_COMMANDS = {"documentclass": ".cls", "LoadClass": ".cls", "LoadClassWithOptions": ".cls",
                     "usepackage": ".sty", "RequirePackage": ".sty", "RequirePackageWithOptions": ".sty"}
COMMAND = re.compile(
    r"\\(" + "|".join(TEMPLATE_COMMANDS) + r"|input|include|subfile|bibliography|addbibresource|bibitem|label|"
    r"ref|pageref|eqref|autoref|nameref|[cC]ref|vref|nocite|cite[pt]?|"
    r"[pP]arencite|[tT]extcite|[aA]utocite|footcite|supercite)"
    r"\*?\s*(?:\[[^\]]*\]\s*){0,2}\{([^{}]*)\}"
)
BIB_ENTRY = re.compile(r"(?im)^\s*@([a-z]+)\s*[({]\s*([^,\s{}()]+)\s*,")
IMPORT = re.compile(r"\\((?:sub)?(?:import|inputfrom|includefrom))\*?\s*\{([^{}]*)\}\s*\{([^{}]+)\}")
BBL_KEY = re.compile(r"\\(?:bibitem\s*(?:\[[^\]]*\]\s*)?|entry\s*)\{([^{}]+)\}")
HEADING = re.compile(r"\\(section|subsection|subsubsection)\*?\s*(?:\[[^\]]*\]\s*)?\{([^{}\n]+)\}")


def read(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def visible(text):
    """Mask comments and literal examples without moving source line numbers."""
    text = VERBATIM.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), text)
    return re.sub(r"(?<!\\)((?:\\\\)*)%[^\n]*", r"\1", text)


def find_main(project, explicit=None):
    if explicit:
        main = (project / explicit).resolve()
        if not main.is_relative_to(project) or not main.is_file() or main.suffix.lower() != ".tex":
            raise ValueError("The selected main file must be a .tex file inside the project.")
        return main
    candidates = []
    for path in sorted(project.rglob("*.tex")):
        if SKIP_DIRS.intersection(path.relative_to(project).parts) or not path.resolve().is_relative_to(project):
            continue
        match = CLASS.search(visible(read(path)))
        if match and match[1].strip() != "subfiles":
            candidates.append(path)
    if len(candidates) != 1:
        names = ", ".join(p.relative_to(project).as_posix() for p in candidates)
        raise ValueError(f"Select the entry with --main. Document roots found: {names or '(none)'}.")
    return candidates[0]


def inventory(project, main, cwd, supplied_bbl=None):
    definitions = {"label": defaultdict(list), "citation": defaultdict(list)}
    uses, issues, visited, sources = [], [], set(), []

    def site(path, text, offset):
        return {"file": path.relative_to(project).as_posix(), "line": text.count("\n", 0, offset) + 1}

    def resolve(name, suffix, folders):
        path = Path(name.strip('"'))
        variants = [path] if path.suffix else []
        if path.suffix.lower() != suffix:
            variants.append(Path(str(path) + suffix))
        for folder in folders:
            for name in variants:
                target = (folder / name).resolve()
                if target.is_relative_to(project) and target.is_file():
                    return target
        return None

    def visit(path, import_dirs=()):
        state = (path, import_dirs)
        if state in visited:
            return
        visited.add(state)
        relative = path.relative_to(project).as_posix()
        new_file = relative not in sources
        if new_file:
            sources.append(relative)
        text = read(path)
        if path.suffix.lower() == ".bib":
            for m in BIB_ENTRY.finditer(text):
                if new_file and m[1].lower() not in {"comment", "string", "preamble"}:
                    definitions["citation"][m[2]].append(site(path, text, m.start(2)))
            return
        text = visible(text)
        for m in IMPORT.finditer(text):
            command, directory, filename = (value.strip() for value in m.groups())
            if any(char in directory + filename for char in "\\#"):
                continue
            parent = import_dirs[0] if import_dirs and command.startswith("sub") else cwd
            base = (parent / directory).resolve()
            target = resolve(filename, ".tex", (base,))
            if target:
                visit(target, (base,) + tuple(d for d in import_dirs if d != base))
            else:
                issues.append(dict(site(path, text, m.start()), kind="input-not-located", key=directory + "/" + filename))
        folders = (*import_dirs, cwd, path.parent)
        for m in COMMAND.finditer(text):
            cmd = m[1]
            location = site(path, text, m.start())
            for key in map(str.strip, m[2].split(",")):
                if not key or key == "*" or any(c in key for c in "\\#{}"):
                    continue
                if cmd in TEMPLATE_COMMANDS:
                    # System classes and packages are installed dependencies, not missing project inputs.
                    target = resolve(key, TEMPLATE_COMMANDS[cmd], folders)
                    if target:
                        visit(target, import_dirs)
                elif cmd in {"input", "include", "subfile", "addbibresource", "bibliography"}:
                    suffix = ".bib" if cmd in {"addbibresource", "bibliography"} else ".tex"
                    target = resolve(key, suffix, folders)
                    if target:
                        visit(target, import_dirs)
                    else:
                        issues.append(dict(location, kind="input-not-located", key=key))
                elif cmd in {"label", "bibitem"}:
                    if new_file:
                        definitions["label" if cmd == "label" else "citation"][key].append(location)
                elif new_file:
                    kind = "citation" if "cite" in cmd.lower() else "label"
                    uses.append(dict(location, kind=kind, key=key, command=cmd))

    visit(main)
    if supplied_bbl:
        text = visible(read(supplied_bbl))
        sources.append(supplied_bbl.relative_to(project).as_posix())
        for entry in BBL_KEY.finditer(text):
            key = entry[1].strip()
            if key not in definitions["citation"]:
                definitions["citation"][key].append(site(supplied_bbl, text, entry.start()))
    for item in uses:
        group = definitions[item["kind"]]
        if item["key"] not in group:
            key_low = item["key"].casefold()
            keys = list(group)
            ci_hits = [k for k in keys if k.casefold() == key_low]
            prefix_hits = [k for k in keys if k not in ci_hits and (k.casefold().startswith(key_low) or key_low.startswith(k.casefold()))]
            fuzzy = difflib.get_close_matches(item["key"], keys, n=3, cutoff=0.55)
            low_map = {k.casefold(): k for k in keys}
            ci_fuzzy = [low_map[m] for m in difflib.get_close_matches(key_low, list(low_map), n=3, cutoff=0.55)]
            suggestions = list(dict.fromkeys(ci_hits + prefix_hits + fuzzy + ci_fuzzy))[:3]
            issues.append(dict(item, kind="unmatched-" + item["kind"], candidates=suggestions))
    for kind, values in definitions.items():
        for key, sites in values.items():
            if len(sites) > 1:
                issues.append({"kind": "duplicate-" + kind, "key": key, "sites": sites})
    return {"files": sources, "definitions": definitions, "uses": uses, "advisory": issues}


def parse_headings(text, relative_path):
    """Extract sectioning headings from visible TeX text with 1-based line numbers."""
    clean = visible(text)
    rows = []
    for match in HEADING.finditer(clean):
        rows.append({
            "level": match[1],
            "title": " ".join(match[2].split()),
            "file": relative_path,
            "line": clean.count("\n", 0, match.start()) + 1,
        })
    return rows


def section_headings(project, main, cwd):
    """Collect section headings across all reachable .tex files in include order."""
    headings = []
    for relative in inventory(project, main, cwd)["files"]:
        path = project / relative
        if path.suffix.lower() != ".tex" or not path.is_file():
            continue
        headings.extend(parse_headings(read(path), relative))
    return headings


def preamble_text(main):
    """Return the visible preamble of main before \\begin{document}."""
    text = visible(read(main))
    return text.partition(r"\begin{document}")[0]
