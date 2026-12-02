"""Deterministic pre-write source scanner (CSV stats, PDF/OCR, DOCX, BibTeX, cross-file conflicts) and post-write provenance/template auditor."""

import argparse
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
from xml.etree import ElementTree
import zipfile

sys.dont_write_bytecode = True
from tex_sources import SKIP_DIRS, read, visible

INSTRUCTION_NAMES = {"case.json", "task.md"}
NUMBER_WORD = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_docx_text(path: Path) -> dict:
    """Pure-Python DOCX paragraph and table text extractor (no external dependencies)."""
    paragraphs = []
    tables = []
    try:
        with zipfile.ZipFile(path) as zf:
            if "word/document.xml" not in zf.namelist():
                return {"error": "Missing word/document.xml"}
            root = ElementTree.fromstring(zf.read("word/document.xml"))
    except (OSError, zipfile.BadZipFile, ElementTree.ParseError) as exc:
        return {"error": f"DOCX parse error: {exc}"}
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    for p in root.findall(".//w:body/w:p", ns):
        txt = "".join(t.text or "" for t in p.findall(".//w:t", ns)).strip()
        if txt:
            paragraphs.append(txt)
    for tbl in root.findall(".//w:body/w:tbl", ns):
        rows = []
        for tr in tbl.findall(".//w:tr", ns):
            cells = []
            for tc in tr.findall(".//w:tc", ns):
                cells.append(" ".join("".join(t.text or "" for t in p.findall(".//w:t", ns)).strip() for p in tc.findall(".//w:p", ns)).strip())
            if any(cells):
                rows.append(cells)
        if rows:
            tables.append(rows)
    return {"paragraphs": paragraphs[:80], "tables": tables[:10], "paragraph_count": len(paragraphs), "table_count": len(tables)}


def extract_pdf_text_or_ocr(path: Path, work_dir: Path, timeout: int = 30) -> dict:
    """Extract PDF text via pdftotext -layout; if scanned (empty text), run single-pass 250-dpi pdftoppm + tesseract."""
    pdftotext = shutil.which("pdftotext")
    text = ""
    if pdftotext:
        try:
            proc = subprocess.run([pdftotext, "-layout", str(path), "-"], capture_output=True, timeout=timeout, check=False)
            if proc.returncode == 0:
                text = proc.stdout.decode("utf-8", "replace").strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
    if text:
        lines = text.splitlines()
        return {"mode": "pdftotext", "lines": len(lines), "preview": "\n".join(lines[:40])[:2500]}
    # Scanned image PDF -> single-pass 250-dpi OCR
    pdftoppm = shutil.which("pdftoppm")
    tesseract = shutil.which("tesseract")
    if not pdftoppm or not tesseract:
        return {"mode": "image_only_no_ocr", "note": "PDF has no text layer and pdftoppm/tesseract unavailable."}
    ocr_dir = work_dir / "_ocr_scan" / path.stem
    ocr_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run([pdftoppm, "-png", "-r", "250", str(path), str(ocr_dir / "page")],
                       capture_output=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"mode": "ocr_error", "note": f"pdftoppm failed: {exc}"}
    pages = sorted(ocr_dir.glob("page-*.png"))
    ocr_texts = []
    for pg in pages[:8]:
        try:
            p = subprocess.run([tesseract, str(pg), "stdout", "--psm", "6"], capture_output=True, timeout=timeout, check=False)
            if p.returncode == 0:
                ocr_texts.append(f"--- {pg.name} ---\n" + p.stdout.decode("utf-8", "replace").strip())
        except (OSError, subprocess.TimeoutExpired):
            ocr_texts.append(f"--- {pg.name} (OCR timeout/error) ---")
    joined = "\n".join(ocr_texts)
    out_txt = ocr_dir / "ocr.txt"
    out_txt.write_text(joined, encoding="utf-8")
    return {"mode": "tesseract_250dpi", "pages": len(pages), "ocr_file": out_txt.as_posix(), "preview": joined[:2500]}


def extract_xlsx_tables(path: Path) -> dict:
    """Pure-Python OOXML .xlsx reader (sharedStrings + inlineStr + numeric cells) with zero external dependencies."""
    sheets = {}
    try:
        with zipfile.ZipFile(path) as zf:
            names = set(zf.namelist())
            shared = []
            if "xl/sharedStrings.xml" in names:
                sroot = ElementTree.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in sroot.iter():
                    if si.tag.endswith("}si") or si.tag == "si":
                        txt = "".join(el.text or "" for el in si.iter() if el.tag.endswith("}t") or el.tag == "t")
                        shared.append(txt)
            sheet_paths = sorted(n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
            if not sheet_paths:
                return {"error": "No xl/worksheets/sheet*.xml found"}
            for sp in sheet_paths[:6]:
                root = ElementTree.fromstring(zf.read(sp))
                rows = []
                for row_el in root.iter():
                    if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                        continue
                    row_vals = {}
                    max_col = -1
                    for c_el in row_el:
                        if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                            continue
                        ref = c_el.attrib.get("r", "")
                        m_col = re.match(r"([A-Za-z]+)", ref)
                        col_idx = 0
                        if m_col:
                            for ch in m_col[1].upper():
                                col_idx = col_idx * 26 + (ord(ch) - ord("A") + 1)
                            col_idx -= 1
                        else:
                            col_idx = max_col + 1
                        ctype = c_el.attrib.get("t", "")
                        val = ""
                        if ctype == "inlineStr":
                            val = "".join(el.text or "" for el in c_el.iter() if el.tag.endswith("}t") or el.tag == "t")
                        else:
                            v_el = next((el for el in c_el if el.tag.endswith("}v") or el.tag == "v"), None)
                            if v_el is not None and v_el.text is not None:
                                if ctype == "s":
                                    try:
                                        val = shared[int(v_el.text)]
                                    except (ValueError, IndexError):
                                        val = v_el.text
                                else:
                                    val = v_el.text
                        row_vals[col_idx] = val.strip()
                        if col_idx > max_col:
                            max_col = col_idx
                    if max_col >= 0:
                        arr = [row_vals.get(i, "") for i in range(max_col + 1)]
                        if any(arr):
                            rows.append(arr)
                if len(rows) >= 2:
                    headers = [h or f"col_{i+1}" for i, h in enumerate(rows[0])]
                    dict_rows = [{headers[i]: (r[i] if i < len(r) else "") for i in range(len(headers))} for r in rows[1:]]
                    sheets[sp] = summarize_rows(headers, dict_rows)
                else:
                    sheets[sp] = {"rows": rows}
    except (OSError, zipfile.BadZipFile, ElementTree.ParseError) as exc:
        return {"error": f"XLSX parse error: {exc}"}
    return {"sheets": sheets}


def summarize_rows(fields: list, rows: list) -> dict:
    """Compute exact group counts, means, and sample standard deviations (n-1) from tabular row dicts."""
    if not rows:
        return {"columns": fields, "rows": 0}

    # Classify columns: numeric vs categorical
    num_cols = []
    cat_cols = []
    for col in fields:
        vals = [str(r.get(col, "")).strip() for r in rows if str(r.get(col) or "").strip() not in ("", "NA", "N/A", "--", "null", "None")]
        if not vals:
            continue
        for v in vals:
            try:
                Decimal(v)
            except Exception:
                break
        else:
            if re.fullmatch(r"(?:replicate|rep|run|id|index|trial|sample_id)", col.strip(), re.I):
                continue
            num_cols.append(col)
            continue
        uniq = list(dict.fromkeys(vals))
        if 1 < len(uniq) <= max(12, len(rows) // 2):
            cat_cols.append(col)

    group_col = cat_cols[0] if cat_cols else None
    groups = {}
    if group_col:
        for idx, r in enumerate(rows, 2):
            key = str(r.get(group_col) or "").strip()
            groups.setdefault(key, []).append((idx, r))
    else:
        groups["ALL"] = [(idx, r) for idx, r in enumerate(rows, 2)]

    summary = {"columns": fields, "total_rows": len(rows), "group_column": group_col, "groups": {}}
    for gname, items in groups.items():
        ginfo = {"n": len(items), "line_range": f"{items[0][0]}-{items[-1][0]}", "stats": {}}
        for col in num_cols:
            vals = []
            missing = 0
            for _, r in items:
                s = str(r.get(col) or "").strip()
                if s in ("", "NA", "N/A", "--", "null", "None"):
                    missing += 1
                    continue
                try:
                    vals.append(float(Decimal(s)))
                except Exception:
                    missing += 1
            if vals:
                mean_v = statistics.fmean(vals)
                sd_sample = statistics.stdev(vals) if len(vals) >= 2 else None
                ginfo["stats"][col] = {
                    "n": len(vals),
                    "missing": missing,
                    "sum": round(sum(vals), 6),
                    "mean": round(mean_v, 6),
                    "mean_2dp": f"{mean_v:.2f}",
                    "sample_sd_n_minus_1": round(sd_sample, 6) if sd_sample is not None else None,
                    "sample_sd_2dp": f"{sd_sample:.2f}" if sd_sample is not None else None,
                }
        summary["groups"][gname] = ginfo
    return summary


def summarize_csv_tsv(path: Path) -> dict:
    """Compute exact group counts, means, and sample standard deviations (n-1) from CSV/TSV files."""
    delim = "\t" if path.suffix.lower() == ".tsv" else ","
    try:
        raw_lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError as exc:
        return {"error": str(exc)}
    if len(raw_lines) < 2:
        return {"rows": max(0, len(raw_lines) - 1)}
    reader = csv.DictReader(raw_lines, delimiter=delim)
    fields = reader.fieldnames or []
    rows = list(reader)
    return summarize_rows(fields, rows)


def audit_bib_file(path: Path) -> dict:
    """List BibTeX entry keys, years, and flag syntax/field issues."""
    text = read(path)
    entries = []
    issues = []
    seen = {}
    for m in re.finditer(r"(?im)^\s*@([a-z]+)\s*[({]\s*([^,\s{}()]+)\s*,", text):
        etype, key = m[1].lower(), m[2]
        if etype in {"comment", "string", "preamble"}:
            continue
        ln = text.count("\n", 0, m.start()) + 1
        chunk = text[m.end():m.end() + 1200].split("\n@", 1)[0]
        yr = re.search(r"(?i)\byear\s*=\s*[\{\"']?(\d{4})", chunk)
        ti = re.search(r"(?is)\btitle\s*=\s*[\{\"]([^\}\"]+)", chunk)
        entries.append({"key": key, "type": etype, "line": ln, "year": yr[1] if yr else None, "title": (ti[1].strip()[:80] if ti else None)})
        if key in seen:
            issues.append(f"Duplicate BibTeX key '{key}' at line {ln} (first at line {seen[key]})")
        seen[key] = ln
        if not yr:
            issues.append(f"Entry '{key}' (line {ln}) is missing a year field.")
        if re.search(r"(?<!\\)&", chunk):
            issues.append(f"Entry '{key}' (line {ln}) contains an unescaped '&' (use \\&).")
    return {"entries": entries, "issues": issues}


def detect_cross_file_conflicts(notes_texts: dict, csv_summaries: dict) -> list:
    """Flag replicate-count mismatches between prose notes and CSV group counts, plus abstention/hypothesis cues."""
    findings = []
    csv_ns = {}
    for rel, cs in csv_summaries.items():
        for gname, ginfo in (cs.get("groups") or {}).items():
            if gname != "ALL":
                csv_ns.setdefault(rel, set()).add(ginfo["n"])
    for rel, txt in notes_texts.items():
        # Check explicit replicate/trial count claims in notes against actual tabular row counts
        claimed_ns = set()
        for m in re.finditer(r"\bn\s*=\s*(\d+)\b", txt, re.I):
            claimed_ns.add(int(m[1]))
        for m in re.finditer(r"\b(\d+)\s+(?:independent\s+)?(?:replicates?|trials?|measurements?)\b", txt, re.I):
            claimed_ns.add(int(m[1]))
        for m in re.finditer(r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:independent\s+)?(?:replicates?|trials?)\b", txt, re.I):
            claimed_ns.add(NUMBER_WORD[m[1].lower()])
        for crel, actual_set in csv_ns.items():
            for cn in sorted(claimed_ns):
                if actual_set and cn not in actual_set:
                    findings.append({
                        "kind": "replicate_count_conflict",
                        "message": f"{rel} mentions n={cn}, but {crel} supplies group row count(s) {sorted(actual_set)}. Compute strictly from supplied rows and flag for human confirmation.",
                    })
        if re.search(r"\b(?:not determined|not measured|not reported|not part of|unavailable|missing)\b", txt, re.I):
            for ln_no, ln in enumerate(txt.splitlines(), 1):
                if re.search(r"\b(?:not determined|not measured|not reported|not part of|unavailable)\b", ln, re.I):
                    findings.append({"kind": "missing_material_cue", "source": f"{rel}:{ln_no}", "excerpt": ln.strip()[:160]})
        if re.search(r"\b(?:tentative|hypothes|speculat|unverified|not directly measured)\b", txt, re.I):
            for ln_no, ln in enumerate(txt.splitlines(), 1):
                if re.search(r"\b(?:tentative|hypothes|speculat|unverified)\b", ln, re.I):
                    findings.append({"kind": "tentative_hypothesis_cue", "source": f"{rel}:{ln_no}", "excerpt": ln.strip()[:160]})
    return findings


def cmd_scan(args):
    input_root = Path(args.input).resolve()
    work_root = Path(args.work).resolve()
    work_root.mkdir(parents=True, exist_ok=True)

    instructions = {}
    csv_summaries = {}
    xlsx_extracts = {}
    bib_audits = {}
    pdf_extracts = {}
    docx_extracts = {}
    notes_texts = {}
    materials = []

    for p in sorted(input_root.rglob("*")):
        if not p.is_file() or SKIP_DIRS.intersection(p.relative_to(input_root).parts):
            continue
        rel = p.relative_to(input_root).as_posix()
        if rel in INSTRUCTION_NAMES:
            if rel == "case.json":
                try:
                    instructions["case"] = json.loads(p.read_text(encoding="utf-8-sig"))
                except Exception as exc:
                    instructions["case_error"] = str(exc)
            else:
                instructions["task_md_lines"] = len(p.read_text(encoding="utf-8-sig", errors="replace").splitlines())
            continue
        suf = p.suffix.lower()
        if suf in {".csv", ".tsv"}:
            materials.append(rel)
            csv_summaries[rel] = summarize_csv_tsv(p)
        elif suf == ".xlsx":
            materials.append(rel)
            xres = extract_xlsx_tables(p)
            xlsx_extracts[rel] = xres
            for sname, ssum in (xres.get("sheets") or {}).items():
                if isinstance(ssum, dict) and ssum.get("groups"):
                    csv_summaries[f"{rel}#{sname}"] = ssum
        elif suf == ".bib":
            bib_audits[rel] = audit_bib_file(p)
        elif suf == ".pdf":
            materials.append(rel)
            pdf_extracts[rel] = extract_pdf_text_or_ocr(p, work_root, timeout=args.timeout)
        elif suf == ".docx":
            materials.append(rel)
            dx = extract_docx_text(p)
            docx_extracts[rel] = dx
            if dx.get("paragraphs"):
                notes_texts[rel] = "\n".join(dx["paragraphs"])
        elif suf in {".md", ".txt"}:
            materials.append(rel)
            notes_texts[rel] = p.read_text(encoding="utf-8-sig", errors="replace")

    conflicts_and_cues = detect_cross_file_conflicts(notes_texts, csv_summaries)
    payload = {
        "status": "scanned",
        "case_id": (instructions.get("case") or {}).get("case_id"),
        "constraints": (instructions.get("case") or {}).get("constraints"),
        "materials": materials,
        "csv_stats": csv_summaries,
        "xlsx_extracts": xlsx_extracts,
        "bib_audits": bib_audits,
        "pdf_extracts": pdf_extracts,
        "docx_extracts": docx_extracts,
        "conflicts_and_cues": conflicts_and_cues,
    }
    brief_path = work_root / "source-brief.json"
    brief_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_verify(args):
    input_root = Path(args.input).resolve()
    project_root = Path(args.project).resolve()
    result_path = Path(args.result).resolve()

    issues = []
    template_items = []
    # 1. Verify .cls / .sty / .bst files untouched vs /input
    in_proj = None
    cands = [input_root / project_root.name] + [p for p in sorted(input_root.iterdir()) if p.is_dir()] + [input_root]
    for cand in cands:
        if cand.is_dir() and any(cand.rglob("*.cls")):
            in_proj = cand
            break
    if in_proj:
        for orig in sorted(in_proj.rglob("*")):
            if not orig.is_file() or orig.suffix.lower() not in {".cls", ".sty", ".bst"}:
                continue
            rel = orig.relative_to(in_proj).as_posix()
            cur = project_root / rel
            if not cur.is_file():
                issues.append(f"Mandated template file missing from delivered project: {rel}")
            elif sha256_file(orig) != sha256_file(cur):
                issues.append(f"Mandated template file was modified (SHA-256 mismatch): {rel}. Restore untouched original.")
            else:
                template_items.append({"item": rel, "value": "untouched (SHA-256 match)", "locator": f"{project_root.name}/{rel}"})

    # 2. Extract template-required-items dynamically from local .cls/.sty files plus standard document metadata
    tracked_macros = {"documentclass", "keywords", "affil", "bibliographystyle"}
    for cls_f in sorted(list(project_root.rglob("*.cls")) + list(project_root.rglob("*.sty"))):
        ctxt = read(cls_f)
        for m in re.finditer(r"\\ClassError\s*\{[^{}]*\}\s*\{([^{}]*)\}", ctxt):
            for mac in re.findall(r"\\string\\([A-Za-z]+)", m[1]):
                if mac not in {"space", "string", "protect", "relax"}:
                    tracked_macros.add(mac)
        for m in re.finditer(r"\\ifx\\@([A-Za-z]+)\\@empty", ctxt):
            tracked_macros.add(m[1])
    macro_alt = "|".join(sorted(re.escape(x) for x in tracked_macros))
    for tex in sorted(project_root.rglob("*.tex")):
        vis = visible(read(tex))
        rel = tex.relative_to(project_root).as_posix()
        for m in re.finditer(rf"\\({macro_alt})(?:\[[^\]]*\])?\{{([^{{}}]{{0,80}})\}}", vis):
            ln = vis.count("\n", 0, m.start()) + 1
            template_items.append({"item": "\\" + m[1], "value": m[2].strip()[:60], "locator": f"{rel}:{ln}"})

    # 3. Audit result.json sources locators against actual /input files
    checked_sources = 0
    if result_path.is_file():
        try:
            res = json.loads(result_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            issues.append(f"Invalid result.json: {exc}")
            res = {}
        in_index = {p.relative_to(input_root).as_posix(): p for p in input_root.rglob("*") if p.is_file()}
        by_name = {}
        for rel, p in in_index.items():
            by_name.setdefault(p.name, []).append(p)
        sources = res.get("sources")
        if isinstance(sources, list):
            for idx, entry in enumerate(sources, 1):
                if not isinstance(entry, dict):
                    continue
                src_str = str(entry.get("source") or "")
                m_file = re.search(r"([A-Za-z0-9_./-]+\.(?:csv|tsv|md|txt|pdf|bib|tex|docx|xlsx|json|yaml))(?::(\d+)(?:-(\d+))?)?", src_str)
                if not m_file:
                    continue
                checked_sources += 1
                fname, ln1, ln2 = m_file[1], m_file[2], m_file[3]
                matched = in_index.get(fname) or (by_name.get(Path(fname).name) or [None])[0]
                if not matched:
                    issues.append(f"sources[{idx}] cites non-existent input file '{fname}'.")
                elif ln1 and matched.suffix.lower() not in {".pdf", ".docx", ".xlsx"}:
                    total_lines = len(matched.read_text(encoding="utf-8-sig", errors="replace").splitlines())
                    hi = int(ln2 or ln1)
                    if int(ln1) < 1 or hi > total_lines:
                        issues.append(f"sources[{idx}] cites line {ln1}-{hi} of '{fname}', which only has {total_lines} lines.")

    payload = {
        "status": "verified" if not issues else "issues_found",
        "checked_sources": checked_sources,
        "template_required_items": template_items[:20],
        "issues": issues,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if not issues else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    ps = sub.add_parser("scan", help="Extract CSV stats (mean/sample SD n-1), PDF/OCR, DOCX, BibTeX, and cross-file conflicts.")
    ps.add_argument("--input", required=True)
    ps.add_argument("--work", required=True)
    ps.add_argument("--timeout", type=int, default=30)

    pv = sub.add_parser("verify", help="Verify untouched .cls/.sty/.bst SHA-256, template-required items, and result.json source locators.")
    pv.add_argument("--input", required=True)
    pv.add_argument("--project", required=True)
    pv.add_argument("--result", required=True)

    args = parser.parse_args()
    try:
        return cmd_scan(args) if args.cmd == "scan" else cmd_verify(args)
    except PermissionError as exc:
        print(json.dumps({"status": "permission_denied", "issues": [str(exc)]}, ensure_ascii=False, indent=2))
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.exit(main())
