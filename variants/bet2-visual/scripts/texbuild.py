"""Build a clean copy of an editable project and save the evidence in one directory."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from xml.etree import ElementTree

sys.dont_write_bytecode = True
from tex_sources import SKIP_DIRS, find_main, inventory, read, visible


ENGINES = ("pdflatex", "xelatex", "lualatex", "tectonic")
AUX_ENDINGS = (".aux", ".bcf", ".blg", ".fdb_latexmk", ".fls", ".log", ".lof",
               ".lot", ".nav", ".out", ".run.xml", ".snm", ".synctex.gz", ".toc", ".xdv")
UNSETTLED = re.compile(
    r"undefined (?:references|citations)|(?:Reference|Citation) .+undefined|"
    r"multiply.defined|multiply-defined|Please .*run (?:Biber|BibTeX)|"
    r"there were undefined|Rerun to get|Label\(s\) may have changed|"
    r"Missing character:|No file .+\.(?:bbl|ind)\b|didn.t find a database entry|"
    r"Overfull \\[hv]box|^WARN - ", re.I
)
FATAL = re.compile(r"^! |^.+?:\d+:\s*(?=\S)(?!warning:|note:)|^error:|^ERROR - |^I couldn't open|"
                   r"\b(?:LuaTeX|XeTeX|pdfTeX) is required to compile", re.I)
OVERFULL_BOX = re.compile(
    r"^Overfull \\(hbox|vbox) \(([0-9]+(?:\.[0-9]+)?)pt too (?:wide|high)\)"
    r"(?:[^\n]*?(?:at lines? ([0-9]+(?:--[0-9]+)?)))?"
)


def extract_overfull_boxes(log_text):
    """Return every Overfull \\hbox/\\vbox with its exact point overflow, line span and printed excerpt."""
    boxes = []
    lines = log_text.splitlines()
    for idx, line in enumerate(lines):
        match = OVERFULL_BOX.match(line.strip())
        if not match:
            continue
        excerpt = ""
        if idx + 1 < len(lines):
            nxt = lines[idx + 1].strip()
            if nxt and not nxt.startswith(("Overfull ", "Underfull ", "LaTeX ", "Package ")):
                excerpt = nxt[:240]
        boxes.append({
            "kind": match[1],
            "pt": float(match[2]),
            "lines": match[3] or "",
            "excerpt": excerpt,
        })
    return boxes


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def select_engine(requested, main, project, sources):
    if requested != "auto":
        return requested, "requested"
    magic = re.search(r"(?im)^\s*%\s*!\s*TeX\s+(?:TS-)?program\s*=\s*([\w-]+)", read(main))
    if magic:
        name = magic[1].lower()
        if name not in ENGINES:
            raise ValueError(f"The source requests {name}. Use the template's documented build command.")
        return name, "TeX directive"
    texts = "\n".join(visible(read(project / p)) for p in sources if not p.lower().endswith(".bib"))
    engine_names = {"LuaTeX": ("lualatex",), "XeTeX": ("xelatex", "tectonic"), "PDFTeX": ("pdflatex",)}
    gates = set(re.findall(r"\\Require(LuaTeX|XeTeX|PDFTeX)\b", texts))
    reason = "available engine suitable for source"
    if len(gates) == 1:
        gate = gates.pop()
        choices, reason = engine_names[gate], f"template requests {gate}"
    elif re.search(r"\\(?:usepackage|RequirePackage)\s*(?:\[[^\]]*\]\s*)?\{[^{}]*\blu(?:acode|atexja)\b", texts):
        choices, reason = ("lualatex",), "Lua-specific package in template"
    elif re.search(r"fontspec|unicode-math|xeCJK|ctex|\\RequireTUTeX\b|[\u3400-\u9fff]", texts, re.I):
        choices = ("xelatex", "lualatex", "tectonic")
    else:
        choices = ENGINES
    for engine in choices:
        if shutil.which(engine):
            return engine, reason
    raise ValueError(f"No suitable engine is available ({', '.join(choices)}). Inspect the source inventory.")


def execute(argv, cwd, out, report, deadline):
    left = deadline - time.monotonic()
    if left <= 0:
        raise ValueError("Build time budget exhausted.")
    dest = out / f"{len(report['commands']) + 1:02}-{Path(argv[0]).stem}.txt"
    begin = time.monotonic()
    env = dict(os.environ, max_print_line="1000")
    with dest.open("wb") as log:
        try:
            run = subprocess.run(argv, cwd=cwd, stdout=log, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, timeout=left, env=env, check=False)
            code = run.returncode
        except subprocess.TimeoutExpired:
            code = 124
            log.write(b"\nBuild command exceeded the time budget.\n")
    report["commands"].append({"argv": argv, "exit": code, "seconds": round(time.monotonic() - begin, 3),
                               "log": dest.name})
    return code, read(dest)


def version(name):
    try:
        result = subprocess.run([name, "--version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                timeout=8, check=False)
        lines = result.stdout.decode("utf-8", "replace").splitlines()
        return lines[0] if result.returncode == 0 and lines else "version unavailable"
    except (OSError, subprocess.TimeoutExpired):
        return "version unavailable"


def bibliography_inputs(bcf, controls):
    if bcf.is_file():
        try:
            nodes = ElementTree.parse(bcf).findall(".//{*}datasource")
        except ElementTree.ParseError:
            return []
        names = [node.text.strip() for node in nodes if node.text]
    else:
        names = [name.strip() for line in controls if line.startswith(r"\bibdata{")
                 for name in line[len(r"\bibdata{"):-1].split(",")]
    if not names or any(not name or any(c in name for c in "\\{}*?") or "://" in name for name in names):
        return []
    return list(dict.fromkeys(name if name.lower().endswith(".bib") else name + ".bib" for name in names))


def absent_databases(cwd, names, deadline):
    """Resolve local and TeX-distribution databases before trusting a supplied bibliography."""
    missing = []
    for name in names:
        if (cwd / name).is_file():
            continue
        kpse = shutil.which("kpsewhich")
        if not kpse:
            return []  # Unknown search path: let the requested backend decide.
        try:
            lookup = subprocess.run([kpse, "-format=bib", name], cwd=cwd, capture_output=True,
                                    timeout=max(0.1, min(4, deadline - time.monotonic())), check=False)
        except (OSError, subprocess.TimeoutExpired):
            return []
        if lookup.returncode == 1 and not lookup.stdout.strip():
            missing.append(name)
        elif lookup.returncode:
            return []
    return missing


def requested_index(cwd, job):
    """A standard index must have been written this pass and requested by this document."""
    idx = cwd / (job + ".idx")
    fls = cwd / (job + ".fls")
    if not idx.is_file() or not fls.is_file():
        return False
    ind = cwd / (job + ".ind")
    wrote = used = False
    for line in read(fls).splitlines():
        action, _, name = line.partition(" ")
        if not name.lower().endswith((".ind", ".idx", '.ind"', '.idx"')):
            continue
        path = (cwd / name.strip('"')).resolve()
        wrote |= action == "OUTPUT" and path == idx
        used |= action == "INPUT" and path == ind
    log = cwd / (job + ".log")
    return wrote and (used or (log.is_file() and f"No file {job}.ind." in read(log)))


def classic_build(engine, cwd, main, out, report, deadline):
    job = main.stem
    prev_aux = None
    last_bib = None
    supplied_bbl = cwd / (job + ".bbl")
    had_bbl = supplied_bbl.is_file() and supplied_bbl.stat().st_size > 0
    last_index = None
    for iteration in range(1, 7):
        code, console = execute([engine, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error",
                                 "-file-line-error", "-recorder", main.relative_to(cwd).as_posix()
                                 if main.is_relative_to(cwd) else os.path.relpath(main, cwd)],
                                cwd, out, report, deadline)
        report["tex_passes"] = iteration
        if code:
            return False, console
        bcf = cwd / (job + ".bcf")
        auxes = sorted(cwd.rglob("*.aux"))
        bib_lines = [line.strip() for aux in auxes for line in read(aux).splitlines()
                     if line.startswith((r"\citation{", r"\bibdata{", r"\bibstyle{"))]
        tool, control = None, None
        if bcf.is_file():
            tool, control = "biber", sha(bcf)
        elif any(line.startswith(r"\bibdata{") for line in bib_lines):
            tool, control = "bibtex", tuple(bib_lines)
        if tool and control != last_bib:
            names = bibliography_inputs(bcf, bib_lines) if had_bbl else []
            missing = absent_databases(cwd, names, deadline)
            last_bib = control
            if missing:
                report["bibliography"] = {"mode": "supplied-bbl", "file": supplied_bbl.name,
                                          "sha256": sha(supplied_bbl), "unavailable_databases": missing}
                if len(missing) < len(names):
                    report["review"].append("Some databases are missing. Compare the supplied bibliography with the available sources.")
            else:
                if not shutil.which(tool):
                    return False, f"error: Required bibliography backend {tool} is unavailable; needed for {job}."
                report["versions"][tool] = version(tool)
                code, console = execute([tool, job], cwd, out, report, deadline)
                if code:
                    return False, console
                had_bbl = False  # The backend's output is no longer the originally supplied file.
                report["bibliography"] = {"mode": "regenerated", "backend": tool}
                prev_aux = None
                continue
        if requested_index(cwd, job):
            idx = cwd / (job + ".idx")
            idx_hash = sha(idx)
            if idx_hash != last_index:
                last_index = idx_hash
                ind = cwd / (job + ".ind")
                if not idx.stat().st_size:
                    if ind.is_file():
                        ind.unlink()  # This is the private build copy of a stale, previously populated index.
                        prev_aux = None
                        continue
                else:
                    if not shutil.which("makeindex"):
                        return False, f"error: Required makeindex is unavailable for {idx.name}."
                    code, console = execute(["makeindex", "-o", ind.name, idx.name], cwd, out, report, deadline)
                    if code or not ind.is_file():
                        return False, "error: makeindex did not produce the requested index.\n" + console
                    banner = next((s for s in console.splitlines() if s.startswith("This is makeindex")), None)
                    report["versions"]["makeindex"] = banner or "version unavailable"
                    if re.search(r"\b[1-9]\d* rejected\b", console):
                        report["review"].append("MakeIndex rejected entries. Inspect engine.ilg.")
                    prev_aux = None
                    continue
        state = {p.relative_to(cwd).as_posix(): sha(p) for p in sorted(cwd.rglob("*"))
                 if p.is_file() and p.suffix in {".aux", ".toc", ".out", ".lof", ".lot", ".bbl", ".nav", ".snm"}}
        if state == prev_aux:
            return True, console
        prev_aux = state
    report["review"].append("Cross-reference state did not converge within six TeX passes.")
    return True, console


def alignment_hint(cwd, project_root, diagnostics, files):
    """Localize a literal row ending hidden inside a comment immediately before the reported row."""
    matches = re.finditer(r"(?im)^\s*(.+?\.tex):(\d+):\s*(?:error:\s*)?Extra alignment tab", diagnostics)
    for match in matches:
        path = (cwd / match[1].strip()).resolve()
        if not path.is_relative_to(project_root):
            continue
        relative = path.relative_to(project_root).as_posix()
        if relative not in files or not path.is_file():
            continue
        raw = read(path).splitlines()
        active = visible("\n".join(raw)).split("\n")
        reported = int(match[2])
        if not 2 <= reported <= len(raw):
            continue
        current = reported - 2
        while current >= 0 and not active[current].strip():
            current -= 1
        if current < 0:
            continue
        code = active[current]
        comment = raw[current][len(code):]
        if ("&" in code and not re.search(r"\\\\(?:\[[^]]*\])?\s*$|\\tabularnewline\s*$", code)
                and comment.startswith("%") and re.search(r"\\\\\s*$|\\tabularnewline\s*$", comment)):
            return {"file": relative, "line": current + 1, "reported_line": reported,
                    "message": r"Check the preceding row. Its \\ is inside a % comment. Put the row ending before % and recompile."}
    return None


def noalign_hint(cwd, project_root, diagnostics, files):
    """Localize a table row or caption missing '\\\\' right before \\hline/\\midrule (Misplaced \\noalign)."""
    for match in re.finditer(r"(?im)^\s*(.+?\.tex):(\d+):\s*(?:error:\s*)?Misplaced \\noalign", diagnostics):
        path = (cwd / match[1].strip()).resolve()
        if not path.is_relative_to(project_root):
            continue
        relative = path.relative_to(project_root).as_posix()
        if relative not in files or not path.is_file():
            continue
        raw = read(path).splitlines()
        active = visible("\n".join(raw)).split("\n")
        reported = int(match[2])
        if not 2 <= reported <= len(raw):
            continue
        current = reported - 2
        while current >= 0 and not active[current].strip():
            current -= 1
        if current < 0:
            continue
        code = active[current].rstrip()
        if (("&" in code or r"\caption" in code or r"\multicolumn" in code)
                and not re.search(r"\\\\(?:\[[^]]*\])?\s*$|\\tabularnewline\s*$|\\(?:hline|toprule|midrule|bottomrule|cline\{[^}]*\})\s*$", code)):
            return {
                "file": relative,
                "line": current + 1,
                "reported_line": reported,
                "message": (
                    r"Preceding table row or caption ends without \\ (for example a single '\ ' or missing row break before "
                    r"\hline/\midrule). Write .tex edits via write_file (not inline shell heredocs) so \\ is preserved, then recompile."
                ),
            }
    return None


def font_hint(cwd, project_root, diagnostics, files):
    """Localize XeLaTeX fontspec missing-font or xdvipdfmx variable-font driver failures."""
    if not re.search(r"Package fontspec Error|Error 1 \(driver return code\)", diagnostics, re.I):
        return None
    relative, line_no = None, 1
    match = re.search(r"(?im)^\s*(.+?\.tex):(\d+):\s*Package fontspec Error", diagnostics)
    if match:
        path = (cwd / match[1].strip()).resolve()
        if path.is_relative_to(project_root):
            cand = path.relative_to(project_root).as_posix()
            if cand in files:
                relative, line_no = cand, int(match[2])
    if relative is None:
        for rel in files:
            p = project_root / rel
            if not p.is_file() or p.suffix.lower() != ".tex":
                continue
            for idx, line in enumerate(read(p).splitlines(), 1):
                if re.search(r"\\set(?:CJK)?(?:main|sans|mono)font\b", line):
                    relative, line_no = rel, idx
                    break
            if relative is not None:
                break
    if relative is None:
        relative = next((rel for rel in files if rel.lower().endswith(".tex")), "main.tex")
    return {
        "file": relative,
        "line": line_no,
        "message": (
            "XeLaTeX/fontspec font lookup or xdvipdfmx embedding failed (system variable fonts often crash xdvipdfmx). "
            "Check `kpsewhich` for static TeX Live .otf fonts first (e.g., `kpsewhich FandolSong-Regular.otf`) "
            r"and load the static .otf filename directly in \setCJKmainfont{...} / \setmainfont{...}."
        ),
    }


def footnotemark_hint(cwd, project_root, diagnostics, files):
    """Localize fragile \\footnotemark inside \\caption{...} (Use of \\@xfootnotemark doesn't match its definition)."""
    match = re.search(r"(?im)^\s*(.+?\.tex):(\d+):\s*Use of \\@xfootnotemark doesn't match its definition", diagnostics)
    if not match:
        return None
    path = (cwd / match[1].strip()).resolve()
    if not path.is_relative_to(project_root):
        return None
    relative = path.relative_to(project_root).as_posix()
    if relative not in files or not path.is_file():
        return None
    return {
        "file": relative,
        "line": int(match[2]),
        "message": (
            r"Unprotected \footnotemark inside \caption{...} crashes TeX's moving argument. "
            r"Remove \footnotemark from \caption{...}; put \textsuperscript{a} in a regular cell and "
            r"\par\smallskip{\raggedright\footnotesize\textsuperscript{a}\,Note.\par} beneath \end{tabular}/\end{tabularx} "
            r"(or \footnote{...} in a regular longtable data row; never \footnotetext inside floating table)."
        ),
    }


def overfull_hint(cwd, project_root, overfull_boxes, files, main_rel):
    """Locate the worst Overfull \\hbox/\\vbox in source lines and emit an actionable layout repair hint."""
    if not overfull_boxes:
        return None
    worst = max(overfull_boxes, key=lambda b: b["pt"])
    span = worst.get("lines") or ""
    excerpt = worst.get("excerpt") or ""
    start_line, end_line = 1, 1
    m = re.match(r"(\d+)(?:--(\d+))?", span)
    if m:
        start_line = int(m[1])
        end_line = int(m[2] or m[1])
    target_rel = main_rel if main_rel in files else next((f for f in files if f.lower().endswith(".tex")), main_rel)
    snippet = ""
    block_text = ""
    src_path = project_root / target_rel
    if src_path.is_file():
        raw_lines = read(src_path).splitlines()
        lo = max(0, start_line - 2)
        hi = min(len(raw_lines), end_line + 2)
        window = raw_lines[lo:hi]
        block_text = "\n".join(window)
        non_empty = [ln.strip() for ln in window if ln.strip()][:2]
        snippet = " | ".join(non_empty)[:180]
    if re.search(r"\\begin\{(?:tabular\*?|tabularx|longtable)\}", block_text):
        advice = (
            r"Wide table overflows margin/column. Use \footnotesize\setlength{\tabcolsep}{3pt} with "
            r"tabularx{\columnwidth} (or \begin{table*}[t] in twocolumn) and >{\raggedright\arraybackslash}X / p{...} "
            r"columns; never wrap tabular in \resizebox/\scalebox."
        )
    elif re.search(r"\\includegraphics|\\begin\{minipage\}", block_text) or "[][]" in excerpt:
        advice = (
            r"Side-by-side panels/graphics overflow column width. In two-column classes wrap dual panels in "
            r"\begin{figure*}[t] (spanning both columns) or shrink minipages to 0.47\linewidth separated by \hfill% "
            r"(no extra spaces between boxes)."
        )
    else:
        advice = (
            r"Break long display equations across multiple lines using \begin{aligned}...\end{aligned}, wrap long "
            r"paths with \path{...}, or shorten/rewrap the offending prose line directly."
        )
    parts = []
    if snippet:
        parts.append(f"near: {snippet}")
    if excerpt:
        parts.append(f"typeset: {excerpt[:90]}")
    detail = f" [{'; '.join(parts)}]" if parts else ""
    return {
        "file": target_rel,
        "line": start_line,
        "message": f"Overfull \\{worst['kind']} ({worst['pt']:.2f}pt too wide, lines {span or '?'}){detail}. {advice}",
    }


def missing_math_hint(cwd, project_root, diagnostics, files):
    """Localize Missing $ inserted caused by unescaped '_' inside \\texttt{...} or prose filenames."""
    for match in re.finditer(r"(?im)^\s*(.+?\.tex):(\d+):\s*(?:LaTeX Error:\s*)?Missing \$ inserted", diagnostics):
        path = (cwd / match[1].strip()).resolve()
        if not path.is_relative_to(project_root):
            continue
        relative = path.relative_to(project_root).as_posix()
        if relative not in files or not path.is_file():
            continue
        reported = int(match[2])
        raw = read(path).splitlines()
        lo, hi = max(0, reported - 2), min(len(raw), reported + 1)
        window = "\n".join(raw[lo:hi])
        m_tt = re.search(r"\\texttt\{([^{}\n]*?(?<!\\)_[^{}\n]*?)\}", window)
        if m_tt:
            bad = m_tt[1]
            fixed = re.sub(r"(?<!\\)_", r"\\_", bad)
            return {
                "file": relative,
                "line": reported,
                "message": (
                    f"Unescaped underscore inside \\texttt{{{bad}}} triggered 'Missing $ inserted'. "
                    f"Replace with \\texttt{{{fixed}}} (or \\path{{{bad}}}) and recompile."
                ),
            }
    return None


def _make_writable(root):
    """Ensure copied temp workspace files are writable even when the source /input mount is read-only."""
    for current, _dirs, files in os.walk(root):
        cpath = Path(current)
        try:
            mode = cpath.stat().st_mode
            if not (mode & stat.S_IWUSR):
                os.chmod(cpath, mode | stat.S_IWUSR | stat.S_IXUSR)
        except OSError:
            pass
        for name in files:
            fpath = cpath / name
            try:
                mode = fpath.stat().st_mode
                if not (mode & stat.S_IWUSR):
                    os.chmod(fpath, mode | stat.S_IWUSR)
            except OSError:
                pass


def hyperref_warning_hint(log_text, main_rel):
    """Surface actionable fixes for hyperref PDF-string and duplicate-destination warnings."""
    hints = []
    if re.search(r"Package hyperref Warning:\s*Token not allowed in a PDF string", log_text):
        hints.append({
            "file": main_rel,
            "line": 1,
            "message": (
                r"hyperref warned 'Token not allowed in a PDF string' (usually math/macros inside \section or \title). "
                r"Wrap math in headings with \texorpdfstring{$...$}{plain text} or ignore benign bookmark warnings once checks_to_resolve is empty."
            ),
        })
    if re.search(r"destination with the same identifier", log_text, re.I):
        hints.append({
            "file": main_rel,
            "line": 1,
            "message": (
                r"hyperref reported duplicate PDF destination identifiers. Load hyperref with "
                r"\usepackage[hidelinks,hypertexnames=false]{hyperref} or ensure unique labels/page anchors."
            ),
        })
    return hints


def _count_colspec_cols(spec):
    """Count declared alignment columns in a tabular/tabularx/longtable column specification."""
    cleaned = re.sub(r"@\{(?:[^{}]|\{[^{}]*\})*\}|!\{(?:[^{}]|\{[^{}]*\})*\}|>\{(?:[^{}]|\{[^{}]*\})*\}|<\{(?:[^{}]|\{[^{}]*\})*\}", "", spec)
    def _expand_star(m):
        return m[2] * min(int(m[1]), 40)
    cleaned = re.sub(r"\*\{(\d+)\}\{([^{}]+)\}", _expand_star, cleaned)
    cleaned = re.sub(r"([pmb])\{[^{}]*\}", r"\1", cleaned)
    return len(re.findall(r"[lcrpmbXSYD]", cleaned))


def _static_preamble_census(project_root, main_rel, files):
    """Detect package load-order / clash bugs and missing local .cls mandatory macros statically."""
    items = []
    main_path = project_root / main_rel
    if not main_path.is_file():
        return items
    raw = read(main_path)
    vis = visible(raw)
    preamble = vis.partition(r"\begin{document}")[0]
    pkgs = []
    for m in re.finditer(r"\\usepackage\s*(?:\[([^\]]*)\])?\s*\{([^{}]+)\}", preamble):
        line_no = preamble.count("\n", 0, m.start()) + 1
        opts = (m[1] or "").strip()
        for name in [p.strip() for p in m[2].split(",") if p.strip()]:
            pkgs.append((name, opts, line_no))
    pos = {name: ln for name, _o, ln in pkgs}
    if "hyperref" in pos:
        for earlier in ("amsmath", "amsthm", "amssymb", "graphicx", "booktabs"):
            if earlier in pos and pos["hyperref"] < pos[earlier]:
                items.append({
                    "location": f"{main_rel}:{pos['hyperref']}",
                    "category": "package_order",
                    "root_cause": f"hyperref (line {pos['hyperref']}) is loaded before {earlier} (line {pos[earlier]}).",
                    "cascades_merged": 1,
                    "raw_messages": [f"hyperref loaded before {earlier}"],
                    "fix": f"Move \\usepackage[hidelinks]{{hyperref}} after {earlier} (near the end of the preamble, before cleveref if used).",
                })
        if "cleveref" in pos and pos["cleveref"] < pos["hyperref"]:
            items.append({
                "location": f"{main_rel}:{pos['cleveref']}",
                "category": "package_order",
                "root_cause": f"cleveref (line {pos['cleveref']}) is loaded before hyperref (line {pos['hyperref']}).",
                "cascades_merged": 1,
                "raw_messages": ["cleveref loaded before hyperref"],
                "fix": r"Load \usepackage{cleveref} after \usepackage[hidelinks]{hyperref}.",
            })
    if "natbib" in pos and "biblatex" in pos:
        items.append({
            "location": f"{main_rel}:{pos['biblatex']}",
            "category": "package_clash",
            "root_cause": "Both natbib and biblatex are loaded in the same preamble.",
            "cascades_merged": 1,
            "raw_messages": ["natbib + biblatex conflict"],
            "fix": "Use only the bibliography package mandated by the template (natbib+bibtex OR biblatex+biber).",
        })
    xcolor_loads = [(opts, ln) for name, opts, ln in pkgs if name == "xcolor"]
    if len(xcolor_loads) > 1 and len({o for o, _ in xcolor_loads}) > 1:
        items.append({
            "location": f"{main_rel}:{xcolor_loads[1][1]}",
            "category": "package_clash",
            "root_cause": f"xcolor loaded multiple times with conflicting options ({xcolor_loads[0][0]!r} vs {xcolor_loads[1][0]!r}).",
            "cascades_merged": 1,
            "raw_messages": ["Option clash for package xcolor"],
            "fix": "Merge xcolor options into one \\usepackage[...]{xcolor} or \\PassOptionsToPackage before the class/packages.",
        })
    return items


def run_diagnostic_census(engine, cwd, main, out, report, project_root, deadline):
    """Run one non-halting diagnostic pass (-interaction=nonstopmode without -halt-on-error) and group cascades by root cause."""
    left = deadline - time.monotonic()
    if left < 4 or engine == "tectonic":
        return []
    rel_main = main.relative_to(cwd).as_posix() if main.is_relative_to(cwd) else os.path.relpath(main, cwd)
    dest = out / "diagnostic-census.txt"
    env = dict(os.environ, max_print_line="1000")
    try:
        with dest.open("wb") as stream:
            subprocess.run(
                [engine, "-no-shell-escape", "-interaction=nonstopmode", "-file-line-error", rel_main],
                cwd=cwd, stdout=stream, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                timeout=min(45, left), env=env, check=False,
            )
    except (OSError, subprocess.TimeoutExpired):
        return []
    text = read(dest)
    files = set(report.get("source_index", {}).get("files", []))
    main_rel = report.get("main", main.name)

    # Parse raw file:line: error lines + Class/Package errors.
    raw_diags = []
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        m = re.match(r"^\s*(.+?\.(?:tex|cls|sty|bbl)):(\d+):\s*(.+)$", line)
        if m:
            raw_path, ln, msg = m[1].strip(), int(m[2]), m[3].strip()
            p = (cwd / raw_path).resolve()
            rel = p.relative_to(project_root).as_posix() if p.is_relative_to(project_root) else raw_path
            ctx = lines[idx + 1].strip() if idx + 1 < len(lines) else ""
            raw_diags.append({"file": rel, "line": ln, "message": msg, "context": ctx})
        elif re.match(r"^\s*!\s*Class\s+(\S+)\s+Error:\s*(.+)$", line):
            mc = re.match(r"^\s*!\s*Class\s+(\S+)\s+Error:\s*(.+)$", line)
            raw_diags.append({"file": main_rel, "line": 1, "message": f"Class {mc[1]} Error: {mc[2].strip()}", "context": ""})

    census = []
    consumed = set()

    # 1. Class mandatory field errors
    for i, d in enumerate(raw_diags):
        if "Class " in d["message"] and "Error:" in d["message"]:
            consumed.add(i)
            census.append({
                "location": f"{d['file']}:{d['line']}",
                "category": "template_mandatory_field",
                "root_cause": d["message"],
                "cascades_merged": 1,
                "raw_messages": [d["message"]],
                "fix": "Populate the mandated template macro/field in the manuscript preamble without editing the .cls file.",
            })

    # 2. Group \resizebox / \scalebox / \adjustbox undefined + cascaded Missing number / Illegal unit at same file:line
    by_loc = {}
    for i, d in enumerate(raw_diags):
        if i in consumed:
            continue
        by_loc.setdefault((d["file"], d["line"]), []).append((i, d))
    for (rel, ln), group in sorted(by_loc.items()):
        src_line = ""
        sp = project_root / rel
        if sp.is_file():
            raw_lines = read(sp).splitlines()
            if 1 <= ln <= len(raw_lines):
                src_line = raw_lines[ln - 1]
        if re.search(r"\\(?:resizebox|scalebox|adjustbox)\b", src_line):
            msgs = [d["message"] for _, d in group]
            for i, _ in group:
                consumed.add(i)
            census.append({
                "location": f"{rel}:{ln}",
                "category": "scaled_table_or_missing_graphics",
                "root_cause": r"\resizebox/\scalebox/\adjustbox triggered undefined/cascaded dimension errors.",
                "cascades_merged": len(group),
                "raw_messages": msgs,
                "fix": r"Remove the scaling wrapper around the table; use booktabs + \footnotesize\setlength{\tabcolsep}{3pt} or tabularx instead.",
            })

    # 3. Group Extra alignment tab errors per file into table column-count mismatch (or %-swallowed \\)
    extra_by_file = {}
    for i, d in enumerate(raw_diags):
        if i in consumed:
            continue
        if "extra alignment tab" in d["message"].lower():
            extra_by_file.setdefault(d["file"], []).append((i, d))
    for rel, group in extra_by_file.items():
        for i, _ in group:
            consumed.add(i)
        line_list = sorted({d["line"] for _, d in group})
        sp = project_root / rel
        fix_msg = "Check the column specification against the number of '&' cells per row (and verify no row's '\\\\' is hidden after '%')."
        root_msg = f"Extra alignment tab on line(s) {','.join(map(str, line_list))}."
        if sp.is_file():
            txt = visible(read(sp))
            raw_lines = txt.splitlines()
            first_ln = line_list[0]
            # Look backwards for nearest \begin{tabular/tabularx/longtable}
            for back in range(first_ln - 1, max(-1, first_ln - 25), -1):
                mt = re.search(r"\\begin\{(tabular\*?|tabularx|longtable)\}(?:\{[^{}]*\})?\{([^{}]+)\}", raw_lines[back])
                if mt:
                    declared = _count_colspec_cols(mt[2])
                    row_cells = max((raw_lines[ln - 1].count("&") + 1 for ln in line_list if 1 <= ln <= len(raw_lines)), default=0)
                    if declared and row_cells > declared:
                        root_msg = f"Column spec '{{{mt[2]}}}' at {rel}:{back + 1} declares {declared} columns, but row(s) {','.join(map(str, line_list))} have {row_cells} cells."
                        fix_msg = f"Update the column specification at {rel}:{back + 1} to declare {row_cells} columns (or align row cell counts)."
                    break
        census.append({
            "location": f"{rel}:{','.join(map(str, line_list[:4]))}",
            "category": "table_column_mismatch",
            "root_cause": root_msg,
            "cascades_merged": len(group),
            "raw_messages": [d["message"] for _, d in group[:4]],
            "fix": fix_msg,
        })

    # 4. Remaining unique fatal diagnostics
    seen_remaining = set()
    for i, d in enumerate(raw_diags):
        if i in consumed:
            continue
        key = (d["file"], d["line"], d["message"])
        if key in seen_remaining:
            continue
        seen_remaining.add(key)
        census.append({
            "location": f"{d['file']}:{d['line']}",
            "category": "tex_error",
            "root_cause": d["message"],
            "cascades_merged": 1,
            "raw_messages": [d["message"]],
            "fix": "Inspect the cited file and line, repair the syntax/macro/environment error, and recompile.",
        })

    # 5. Unmatched references and citations from source_index advisory (with fuzzy/case-insensitive suggestions)
    for adv in report.get("source_index", {}).get("advisory", []):
        kind = adv.get("kind", "")
        if kind in ("unmatched-label", "unmatched-citation"):
            cands = adv.get("candidates") or []
            hint = f" Closest defined key(s): {', '.join(cands)}." if cands else " Check defined labels/.bib keys."
            census.append({
                "location": f"{adv.get('file')}:{adv.get('line')}",
                "category": "undefined_reference" if kind == "unmatched-label" else "undefined_citation",
                "root_cause": f"Unmatched {kind.split('-')[1]} '{adv.get('key')}' in \\{adv.get('command', '')}.",
                "cascades_merged": 1,
                "raw_messages": [f"{kind}: {adv.get('key')}"],
                "fix": f"Replace '{adv.get('key')}' with the exact defined key.{hint}",
            })

    # 6. Static preamble package order / clash checks
    census.extend(_static_preamble_census(project_root, main_rel, files))
    return census


def control_char_hint(cwd, project_root, diagnostics, files):
    """Localize ASCII control bytes (e.g., ^^H / U+0008 from non-raw Python '\\begin') in TeX source."""
    match = re.search(
        r"(?im)^\s*(.+?\.tex):(\d+):\s*(?:LaTeX Error:\s*)?(?:Unicode character \^\^[A-Z@\[\\\]\^_]|Invalid UTF-8|Text line contains an invalid character)",
        diagnostics,
    )
    if not match:
        return None
    path = (cwd / match[1].strip()).resolve()
    if not path.is_relative_to(project_root):
        return None
    relative = path.relative_to(project_root).as_posix()
    if relative not in files or not path.is_file():
        return None
    reported = int(match[2])
    raw = read(path).split("\n")
    codes = []
    if 1 <= reported <= len(raw):
        codes = sorted({ord(ch) for ch in raw[reported - 1].rstrip("\r") if (ord(ch) < 32 and ch not in "\t\n\r") or ord(ch) == 127})
    code_str = ", ".join(f"U+{c:04X}" for c in codes) if codes else "control byte"
    return {
        "file": relative,
        "line": reported,
        "message": (
            f"Source contains non-printable control character ({code_str}), typically from writing \\begin, \\footnote, "
            "or \\frac in a non-raw Python string. Regenerate cleanly via write_file using BS = chr(92) and recompile."
        ),
    }


def examine(cwd, job, out, report, console, ran_ok, project_root=None):
    files = {}
    for ext in (".log", ".blg", ".fls", ".ilg"):
        p = cwd / (job + ext)
        if p.is_file():
            files[ext] = read(p)
            shutil.copyfile(p, out / ("engine" + ext))
    log = files.get(".log", "")
    if ran_ok and not log:
        report["review"].append("Final TeX log unavailable. Verify the rendered output and references manually.")
    final = (log or console) + "\n" + files.get(".blg", "")
    report["review"] += list(dict.fromkeys(line.strip() for line in final.splitlines()
                                          if UNSETTLED.search(line)))
    overfull = extract_overfull_boxes(log or console)
    if overfull:
        report["overfull_boxes"] = overfull
        if ran_ok and project_root is not None:
            ohint = overfull_hint(cwd, project_root, overfull, report["source_index"]["files"], report.get("main", "main.tex"))
            if ohint:
                report.setdefault("repair_hints", []).append(ohint)
    hhints = hyperref_warning_hint(log or console, report.get("main", "main.tex"))
    if hhints:
        report.setdefault("repair_hints", []).extend(hhints)
    if re.search(r"(?:maximum|limit|still changing).{0,65}(?:reruns|passes)|stopping after \d+ passes",
                 console, re.I):
        report["review"].append("Engine reached its internal rerun limit. Inspect the command log.")
    report["loaded_versions"] = list(dict.fromkeys(line.strip() for line in log.splitlines()
                                                    if line.startswith(("Document Class:", "Package:", "LaTeX2e <"))))
    if not ran_ok:
        lines = [s.strip() for s in console.splitlines() if s.strip()]
        details = lines + [s.strip() for s in final.splitlines() if s.strip()]
        errors = list(dict.fromkeys(s for s in details if FATAL.search(s)))
        report["errors"].extend(errors[:8] or lines[-3:] or ["No compiler diagnostic was available."])
        if project_root is not None:
            hints = []
            diag_text = console + "\n" + log
            if "extra alignment tab" in diag_text.lower():
                hint = alignment_hint(cwd, project_root, diag_text, report["source_index"]["files"])
                if hint:
                    hints.append(hint)
            if "misplaced \\noalign" in diag_text.lower():
                nhint = noalign_hint(cwd, project_root, diag_text, report["source_index"]["files"])
                if nhint:
                    hints.append(nhint)
            if "@xfootnotemark" in diag_text.lower():
                fhint = footnotemark_hint(cwd, project_root, diag_text, report["source_index"]["files"])
                if fhint:
                    hints.append(fhint)
            fnthint = font_hint(cwd, project_root, diag_text, report["source_index"]["files"])
            if fnthint:
                hints.append(fnthint)
            chint = control_char_hint(cwd, project_root, diag_text, report["source_index"]["files"])
            if chint:
                hints.append(chint)
            mhint = missing_math_hint(cwd, project_root, diag_text, report["source_index"]["files"])
            if mhint:
                hints.append(mhint)
            if hints:
                report["repair_hints"] = hints
    pdf = cwd / (job + ".pdf")
    if ran_ok and pdf.is_file() and pdf.stat().st_size > 5:
        with pdf.open("rb") as stream:
            if stream.read(5) != b"%PDF-":
                report["errors"].append("The output does not have a PDF header.")
                return
        shutil.copyfile(pdf, out / "manuscript.pdf")
        report["pdf"] = {"path": "manuscript.pdf", "sha256": sha(pdf), "bytes": pdf.stat().st_size}
        if shutil.which("pdffonts"):
            try:
                proc = subprocess.run(["pdffonts", str(pdf)], capture_output=True, timeout=10, check=False)
                if proc.returncode == 0:
                    (out / "pdf-fonts.txt").write_bytes(proc.stdout)
                    report["pdf"]["fonts"] = "pdf-fonts.txt"
            except (OSError, subprocess.TimeoutExpired):
                pass
    elif ran_ok:
        report["errors"].append("The engine finished without producing a new PDF.")


def build(args, out, report):
    project = Path(args.project).resolve()
    if not project.is_dir():
        raise ValueError("The editable project directory is missing.")
    main = find_main(project, args.main)
    cwd = (project / args.cwd).resolve() if args.cwd is not None else main.parent
    if not cwd.is_dir() or not cwd.is_relative_to(project):
        raise ValueError("--cwd must name a directory inside the project.")
    scan = inventory(project, main, cwd)
    report.update(main=main.relative_to(project).as_posix(), cwd=cwd.relative_to(project).as_posix(),
                  source_index=scan)
    engine, reason = select_engine(args.engine, main, project, scan["files"])
    report.update(engine=engine, engine_selection=reason)
    if not shutil.which(engine):
        raise ValueError(f"Required TeX engine {engine} is unavailable.")
    report["versions"][engine] = version(engine)
    deadline = time.monotonic() + args.timeout
    with tempfile.TemporaryDirectory(prefix="tex-build-") as temp:
        root = Path(temp) / "project"
        job_pdf = cwd / (main.stem + ".pdf")
        old_products = {job_pdf}
        if getattr(args, "require_bib_sources", False):
            old_products.add(cwd / (main.stem + ".bbl"))

        def ignore(parent, names):
            base = Path(parent)
            return [s for s in names if s in SKIP_DIRS or s.endswith(AUX_ENDINGS) or
                    (base / s).is_symlink() or base / s in old_products]

        shutil.copytree(project, root, ignore=ignore)
        _make_writable(root)
        report["input_sha256"] = {p.relative_to(root).as_posix(): sha(p)
                                  for p in sorted(root.rglob("*")) if p.is_file()}
        work = root / cwd.relative_to(project)
        entry = root / main.relative_to(project)
        if engine == "tectonic":
            options = ["tectonic", "--untrusted", "--keep-logs", "--keep-intermediates", "--only-cached"]
            if args.bundle:
                bundle = Path(args.bundle).resolve()
                if not bundle.exists():
                    raise ValueError("The selected local Tectonic bundle is missing.")
                options += ["--bundle", str(bundle)]
            code, console = execute(options + ["--outdir", ".", os.path.relpath(entry, work)], work, out, report, deadline)
            report["tex_passes"] = len(re.findall(r"(?im)^\s*(?:note:\s*)?(?:Running|Rerunning) TeX\b", console)) or None
            ran_ok = code == 0
        else:
            ran_ok, console = classic_build(engine, work, entry, out, report, deadline)
            if report.get("bibliography", {}).get("mode") == "supplied-bbl":
                report["source_index"] = inventory(project, main, cwd, cwd / (main.stem + ".bbl"))
        examine(work, main.stem, out, report, console, ran_ok, root)
        if (not ran_ok or getattr(args, "diagnose", False)) and engine != "tectonic":
            census = run_diagnostic_census(engine, work, entry, out, report, root, deadline)
            if census:
                report["root_cause_census"] = census
    if report.get("pdf") and not report.get("errors"):
        report["status"] = "needs_review" if report.get("review") else "compiled"
    status = report.get("status", "failed")
    if status == "failed":
        hints = report.get("repair_hints") or []
        if hints:
            first = hints[0]
            report["resume"] = f"{first['file']}:{first['line']}: {first['message']}"
        elif report.get("errors"):
            report["resume"] = f"Fix first root error and rebuild: {report['errors'][0]}"
    elif status == "needs_review":
        boxes = report.get("overfull_boxes") or []
        if boxes:
            worst = max(boxes, key=lambda b: b["pt"])
            summary = f"{len(boxes)} overfull box(es), max {worst['pt']:.2f}pt (lines {worst['lines'] or '?'})"
            other = [r for r in report.get("review", []) if not r.startswith("Overfull ")]
            report["resume"] = "; ".join([summary] + other[:2])
        elif report.get("review"):
            report["resume"] = "; ".join(report["review"][:3])


def _extract_braced_span(text, open_idx):
    """Return (inner, end_idx) for a balanced {...} span starting at open_idx, or (None, open_idx)."""
    if open_idx >= len(text) or text[open_idx] != "{":
        return None, open_idx
    depth = 0
    for i in range(open_idx, len(text)):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            continue
        if ch == "{" and (i == 0 or text[i - 1] != "\\"):
            depth += 1
        elif ch == "}" and (i == 0 or text[i - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return text[open_idx + 1:i], i + 1
    return None, open_idx


def _clean_abstract_visible(fragment):
    """Strip TeX commands/comments while preserving visible words, numbers, and CJK glyphs."""
    s = re.sub(r"(?<!\\)%[^\n]*", "", fragment)
    s = re.sub(r"\\(?:cite[pt]?|parencite|textcite|ref|eqref|Cref|cref|label)\*?(?:\[[^\]]*\])?\{[^{}]*\}", " ", s)
    s = re.sub(r"\$_\{?([A-Za-z0-9]+)\}?\$\s*", r"\1", s)
    s = re.sub(r"_\{?([A-Za-z0-9]+)\}?", r"\1", s)
    for _ in range(4):
        s = re.sub(r"\\(?:textbf|textit|emph|mathrm|text|texttt|underline|textrm)\s*\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\(?:pm|approx|times|cdot|circ|%|,|;|!|~)", " ", s)
    s = re.sub(r"\\[A-Za-z]+\*?", " ", s)
    s = re.sub(r"[{}$~\\]", "", s)
    return " ".join(s.split())


def summarize_abstract_lengths(project_root):
    """Dynamically measure visible lengths of every abstract environment or *abstract* macro in the project."""
    parts = []
    seen = set()
    tex_blob = "\n".join(read(p) for p in sorted(project_root.rglob("*.tex")) if p.is_file())
    tex_vis = re.sub(r"(?<!\\)%[^\n]*", "", tex_blob)
    for m in re.finditer(r"\\begin\{([A-Za-z]*abstract[A-Za-z]*)\}(.*?)\\end\{\1\}", tex_vis, re.S | re.I):
        name = m[1]
        if name in seen:
            continue
        seen.add(name)
        cleaned = _clean_abstract_visible(m[2])
        if not cleaned:
            continue
        has_cjk = bool(re.search(r"[\u4e00-\u9fff]", cleaned))
        non_ws = len(re.sub(r"\s+", "", cleaned))
        words = len(cleaned.split())
        parts.append(f"{name}={non_ws} non-ws chars" if has_cjk else f"{name}={words} words ({non_ws} chars)")
    for m in re.finditer(r"(?<!\\renewcommand\{)(?<!\\newcommand\{)(?<!\\def)\\([A-Za-z]*abstract[A-Za-z]*)\s*\{", tex_vis, re.I):
        name = m[1]
        if name.lower() in {"abstractname", "abstract"} or name in seen:
            continue
        inner, _ = _extract_braced_span(tex_vis, m.end() - 1)
        if not inner or not inner.strip():
            continue
        seen.add(name)
        cleaned = _clean_abstract_visible(inner)
        if not cleaned:
            continue
        has_cjk = bool(re.search(r"[\u4e00-\u9fff]", cleaned))
        non_ws = len(re.sub(r"\s+", "", cleaned))
        words = len(cleaned.split())
        parts.append(f"\\{name}={non_ws} non-ws chars" if has_cjk else f"\\{name}={words} words ({non_ws} chars)")
    return parts


def _resolve_harbor_sync(args, project):
    """Resolve explicit --sync-out or auto-detect Harbor /input + /app/work -> /app/output layout."""
    if getattr(args, "sync_out", None):
        in_dir = Path(args.input).resolve() if getattr(args, "input", None) else project.parent
        return Path(args.sync_out).resolve(), in_dir
    if project.parent.name == "work" and project.parent.parent.name == "app":
        cand_out = project.parent.parent / "output"
        for cand_in in (project.parent.parent.parent / "input", Path("/input")):
            if (cand_in / "case.json").is_file() and cand_out.parent.is_dir():
                return cand_out.resolve(), cand_in.resolve()
    return None, None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--main", help="main .tex path relative to project")
    parser.add_argument("--cwd", help="TeX working directory relative to project (default: main's folder)")
    parser.add_argument("--out", required=True, help="fresh evidence directory outside the editable project")
    parser.add_argument("--engine", choices=("auto",) + ENGINES, default="auto")
    parser.add_argument("--require-bib-sources", action="store_true",
                        help="require bibliography regeneration from databases for a reference-editing task")
    parser.add_argument("--bundle", help="optional local Tectonic bundle")
    parser.add_argument("--diagnose", action="store_true",
                        help="run a non-halting multi-error root-cause census (also runs automatically on build failure)")
    parser.add_argument("--sync-out", help="optional /app/output directory for automatic 0-error safety snapshot")
    parser.add_argument("--input", help="optional /input directory used by --sync-out to emit changes.diff")
    parser.add_argument("--timeout", type=int, default=180, help="total compiler budget in seconds")
    args = parser.parse_args()
    out, project = Path(args.out).resolve(), Path(args.project).resolve()
    if out.is_relative_to(project) or (out.exists() and (not out.is_dir() or any(out.iterdir()))):
        parser.error("--out must be a fresh or empty directory outside --project.")
    if args.timeout < 1:
        parser.error("The timeout must be positive.")
    try:
        out.mkdir(parents=True, exist_ok=True)
    except PermissionError as exc:
        print(f"failed: permission denied creating --out {out}: {exc}")
        return 2
    report = {"status": "failed", "platform": platform.system(), "python": platform.python_version(),
              "versions": {}, "commands": [], "tex_passes": 0, "errors": [], "review": [], "pdf": None}
    try:
        build(args, out, report)
    except PermissionError as exc:
        report["errors"].append(f"Permission denied: {exc}")
    except (ValueError, OSError) as exc:
        report["errors"].append(str(exc))
    try:
        (out / "build.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except PermissionError as exc:
        print(f"failed: permission denied writing build.json in {out}: {exc}")
        return 2
    census = report.get("root_cause_census") or []
    summary = (
        f" (passes={report['tex_passes']}, errors={len(report['errors'])}, "
        f"review={len(report['review'])}, overfull={len(report.get('overfull_boxes', []))}"
        + (f", root_causes={len(census)}" if census else "")
        + ")"
    )
    print(f"{report['status']}: {out / 'build.json'}{summary}")
    for item in (report["errors"] + report["review"])[:5]:
        print(item)
    for hint in report.get("repair_hints", []):
        print(f"{hint['file']}:{hint['line']}: {hint['message']}")
    if census and report["status"] == "failed":
        print(f"Root-cause census ({len(census)} distinct root cause(s)):")
        for idx, c in enumerate(census[:10], 1):
            print(f"  [{idx}] {c['location']} ({c['category']}, {c['cascades_merged']} diag): {c['root_cause']} -> {c['fix']}")
    abs_lengths = summarize_abstract_lengths(project)
    if abs_lengths:
        print("abstract_lengths: " + "; ".join(abs_lengths))
    sync_out, sync_in = _resolve_harbor_sync(args, project)
    if sync_out and report.get("pdf") and not report.get("errors"):
        try:
            sync_cmd = [
                sys.executable, "-B", str(Path(__file__).with_name("deliver.py")), "sync",
                "--input", str(sync_in),
                "--work", str(project.parent),
                "--project", project.name,
                "--build", str(out),
                "--out", str(sync_out),
            ]
            sp = subprocess.run(sync_cmd, capture_output=True, text=True, timeout=60, check=False)
            raw_s = sp.stdout.strip()
            if raw_s.startswith("{"):
                so = json.loads(raw_s)
                if so.get("summary"):
                    print(so["summary"])
                clk = so.get("clock") or {}
                if clk.get("notice"):
                    print(clk["notice"])
            elif raw_s:
                print(raw_s)
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
            pass
    else:
        marker = project.parent / ".session_start"
        if marker.is_file():
            try:
                elapsed = max(0, int(round(time.time() - float(marker.read_text(encoding="utf-8").strip()))))
                print(f"clock: elapsed {elapsed}/900 s")
                if elapsed >= 450:
                    print(
                        f"TIME BUDGET >50% USED ({elapsed}/900 s): stop polishing and finalize now: "
                        "python -B /skills/weekly-skill/scripts/deliver.py finalize --case /input/case.json --input /input --work /app/work --out /app/output"
                    )
            except (OSError, ValueError):
                pass
    return {"compiled": 0, "needs_review": 1, "failed": 2}[report["status"]]


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.exit(main())
