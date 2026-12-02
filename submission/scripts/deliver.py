"""Initialize safe Harbor workspaces/skeletons and finalize verified deliverables with diff, previews, and reproducibility manifest."""

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time

sys.dont_write_bytecode = True
from handoff import inspect as handoff_inspect
from tex_sources import SKIP_DIRS, find_main, inventory, read, visible

AUX_SUFFIXES = (
    ".aux", ".bcf", ".blg", ".fdb_latexmk", ".fls", ".ilg", ".ind", ".idx",
    ".log", ".lof", ".lot", ".nav", ".out", ".run.xml", ".snm", ".synctex.gz",
    ".toc", ".xdv",
)
TEXT_EXTENSIONS = {
    ".tex", ".bib", ".bst", ".cls", ".sty", ".cfg", ".def", ".dtx", ".ins",
    ".txt", ".md", ".csv", ".tsv", ".json", ".yaml", ".yml", ".py", ".sh",
}
TOOLS_TO_CHECK = (
    "pdflatex", "xelatex", "lualatex", "bibtex", "biber", "makeindex",
    "pdftotext", "pdftoppm", "pdffonts", "pdfimages", "tesseract", "soffice", "kpsewhich",
)


def make_writable(root):
    """Ensure copied working files and directories have user write permission even if /input is read-only."""
    root = Path(root)
    for current, dirs, files in os.walk(root):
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


def detect_project_dir(input_root, explicit=None):
    """Locate the editable LaTeX project directory inside input_root if one exists."""
    input_root = Path(input_root).resolve()
    if explicit:
        cand = (input_root / explicit).resolve()
        if cand.is_dir() and cand.is_relative_to(input_root):
            return cand
        return None
    for child in sorted(input_root.iterdir()):
        if not child.is_dir() or child.name in SKIP_DIRS or child.name.startswith("."):
            continue
        try:
            find_main(child)
            return child
        except ValueError:
            if any(child.rglob("*.tex")):
                return child
    return None


def detect_class_mandatory_macros(project_dir):
    """Inspect local .cls files for mandatory metadata macros checked via \\ClassError."""
    if not project_dir or not Path(project_dir).is_dir():
        return []
    found = []
    for cls_file in sorted(Path(project_dir).rglob("*.cls")):
        txt = read(cls_file)
        rel = cls_file.relative_to(project_dir).as_posix()
        for m in re.finditer(r"\\ClassError\s*\{[^{}]*\}\s*\{([^{}]*)\}", txt):
            msg = m[1]
            for mac in re.findall(r"\\string\\([A-Za-z]+)|\\([A-Za-z]+)\b", msg):
                name = mac[0] or mac[1]
                if name and name not in {"space", "string", "protect", "relax", "emph", "textbf"}:
                    found.append({"class_file": rel, "macro": "\\" + name, "error_text": msg.strip()})
    # Deduplicate by (class_file, macro)
    seen, out = set(), []
    for item in found:
        key = (item["class_file"], item["macro"])
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def required_contract_fields(case_data):
    """Extract required top-level field names from output_contract without failing on free-form schemas."""
    contract = case_data.get("output_contract")
    if isinstance(contract, list):
        fields = []
        for item in contract:
            if isinstance(item, str) and item.strip():
                fields.append(item.strip())
            elif isinstance(item, dict):
                name = item.get("name") or item.get("field") or item.get("key")
                if isinstance(name, str) and name.strip():
                    fields.append(name.strip())
        return fields
    if isinstance(contract, dict):
        if isinstance(contract.get("required"), list):
            return [str(k) for k in contract["required"] if isinstance(k, str)]
        for key in ("required_fields", "fields"):
            if isinstance(contract.get(key), list):
                return [str(k) for k in contract[key] if isinstance(k, str)]
        if isinstance(contract.get("properties"), dict):
            return list(contract["properties"])
        return list(contract)
    return []


def build_skeleton_result(case_data, project_name=None, main_rel=None):
    """Build an honest, contract-compliant partial skeleton result.json for Turn 1-2 safety."""
    contract = case_data.get("output_contract")
    strict_schema = isinstance(contract, dict) and contract.get("additionalProperties") is False
    props = contract.get("properties", {}) if isinstance(contract, dict) and isinstance(contract.get("properties"), dict) else {}
    fields = required_contract_fields(case_data)

    uncertainty_val = {
        "missing_materials": [],
        "conflicts_needing_human_confirmation": [],
        "undeterminable": [],
        "run_failures": ["Partial checkpoint initialized before compilation and verification completed."],
    }
    if isinstance(props.get("uncertainty"), dict) and props["uncertainty"].get("type") == "string":
        uncertainty_val = "Partial checkpoint initialized before compilation and verification completed."

    defaults = {
        "case_id": case_data.get("case_id"),
        "status": "partial",
        "editable_project": project_name or "",
        "main_tex": (f"{project_name}/{main_rel}" if project_name and main_rel else (case_data.get("main_tex") or "")),
        "pdf": "",
        "pdf_path": "",
        "build_report": "",
        "changes_diff": "",
        "previews": [],
        "sources": [],
        "uncertainty": uncertainty_val,
        "change_records": ["Initialized partial working copy and skeleton result before editing."],
        "summary": "Partial checkpoint initialized; editing, compilation, and verification are in progress.",
    }
    result = {}
    if "case_id" in case_data:
        result["case_id"] = case_data["case_id"]
    for key in fields:
        if key in defaults:
            result[key] = defaults[key]
        else:
            ptype = props.get(key, {}).get("type") if isinstance(props.get(key), dict) else None
            if ptype == "array":
                result[key] = []
            elif ptype == "object":
                result[key] = {}
            elif ptype == "boolean":
                result[key] = False
            elif ptype in ("integer", "number"):
                result[key] = 0
            else:
                result[key] = ""
    if not strict_schema:
        for key in ("status", "sources", "uncertainty", "change_records", "summary"):
            if key not in result:
                result[key] = defaults[key]
    return result


def compute_unified_diff(input_proj, output_proj):
    """Compute a deterministic pure-Python unified diff between original and edited project trees."""
    if not input_proj or not input_proj.is_dir() or not output_proj or not output_proj.is_dir():
        return "", 0
    in_files = {
        p.relative_to(input_proj).as_posix(): p
        for p in sorted(input_proj.rglob("*"))
        if p.is_file() and not SKIP_DIRS.intersection(p.relative_to(input_proj).parts)
    }
    out_files = {
        p.relative_to(output_proj).as_posix(): p
        for p in sorted(output_proj.rglob("*"))
        if p.is_file() and not SKIP_DIRS.intersection(p.relative_to(output_proj).parts)
    }
    chunks = []
    changed_count = 0
    for rel in sorted(set(in_files) | set(out_files)):
        a_path = in_files.get(rel)
        b_path = out_files.get(rel)
        a_bytes = a_path.read_bytes() if a_path else b""
        b_bytes = b_path.read_bytes() if b_path else b""
        if a_bytes == b_bytes:
            continue
        changed_count += 1
        if b"\0" in a_bytes or b"\0" in b_bytes:
            chunks.append(f"Binary files a/{rel} and b/{rel} differ\n")
            continue
        try:
            a_lines = a_bytes.decode("utf-8").splitlines(keepends=True) if a_path else []
            b_lines = b_bytes.decode("utf-8").splitlines(keepends=True) if b_path else []
        except UnicodeDecodeError:
            chunks.append(f"Binary files a/{rel} and b/{rel} differ\n")
            continue
        diff = list(difflib.unified_diff(
            a_lines, b_lines,
            fromfile=f"a/{rel}" if a_path else "/dev/null",
            tofile=f"b/{rel}" if b_path else "/dev/null",
        ))
        if diff:
            chunks.append("".join(diff))
            if not chunks[-1].endswith("\n"):
                chunks.append("\n")
    return "".join(chunks), changed_count


def render_previews(pdf_path, preview_dir, dpi=150, timeout=90):
    """Render 150-dpi PNG previews using pdftoppm with an explicit timeout and graceful fallback."""
    if not pdf_path or not pdf_path.is_file():
        return [], "PDF unavailable; previews skipped."
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        return [], "pdftoppm unavailable; previews skipped."
    preview_dir.mkdir(parents=True, exist_ok=True)
    for old in preview_dir.glob("page-*.png"):
        try:
            old.unlink()
        except OSError:
            pass
    try:
        proc = subprocess.run(
            [pdftoppm, "-png", "-r", str(dpi), str(pdf_path), str(preview_dir / "page")],
            capture_output=True, text=True, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        return [], f"pdftoppm exceeded {timeout}s timeout."
    except OSError as exc:
        return [], f"pdftoppm failed: {exc}"
    if proc.returncode != 0:
        return [], f"pdftoppm exited {proc.returncode}: {(proc.stderr or '').strip()[:200]}"
    pngs = sorted(p.name for p in preview_dir.glob("page-*.png"))
    return pngs, None


def write_reproducibility_manifest(build_dir, project_name):
    """Write build/reproducibility.md summarizing exact versions, passes, fonts, and SHA-256 checksums."""
    bjson = build_dir / "build.json"
    if not bjson.is_file():
        return None
    try:
        data = json.loads(bjson.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    lines = [
        "# Build Reproducibility Manifest",
        "",
        f"- **Status**: `{data.get('status', 'unknown')}`",
        f"- **Platform / Python**: `{data.get('platform', 'unknown')}` / `Python {data.get('python', 'unknown')}`",
        f"- **Main TeX**: `{data.get('main', 'unknown')}` (working dir: `{data.get('cwd', '.')}`)",
        f"- **Selected engine**: `{data.get('engine', 'unknown')}` ({data.get('engine_selection', '')})",
        f"- **TeX passes**: `{data.get('tex_passes', 0)}`",
        "",
        "## Tool Versions",
        "",
    ]
    for tool, ver in sorted((data.get("versions") or {}).items()):
        lines.append(f"- `{tool}`: {ver}")
    cmds = data.get("commands") or []
    if cmds:
        lines.extend(["", "## Exact Compilation Sequence", ""])
        for i, c in enumerate(cmds, 1):
            argv = " ".join(c.get("argv") or [])
            lines.append(f"{i}. `{argv}` -> exit `{c.get('exit')}` ({c.get('seconds')}s, log: `{c.get('log')}`)")
    pdf = data.get("pdf") or {}
    if pdf:
        lines.extend([
            "",
            "## Output PDF",
            "",
            f"- Path: `{pdf.get('path')}`",
            f"- Bytes: `{pdf.get('bytes')}`",
            f"- SHA-256: `{pdf.get('sha256')}`",
        ])
    fonts_file = build_dir / "pdf-fonts.txt"
    if fonts_file.is_file():
        font_lines = [ln for ln in fonts_file.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
        if font_lines:
            lines.extend(["", "## Embedded Fonts (`pdf-fonts.txt`)", "", "```text", *font_lines[:40], "```"])
    loaded = data.get("loaded_versions") or []
    if loaded:
        lines.extend(["", "## Loaded Class & Package Versions (from `engine.log`)", ""])
        for item in loaded[:30]:
            lines.append(f"- `{item}`")
    inputs = data.get("input_sha256") or {}
    if inputs:
        lines.extend(["", "## Input File SHA-256 Checksums", ""])
        for rel, digest in sorted(inputs.items()):
            lines.append(f"- `{rel}`: `{digest}`")
    if project_name and data.get("main") and data.get("engine"):
        lines.extend([
            "",
            "## Reproduce Command",
            "",
            "```sh",
            f"python -B /skills/weekly-skill/scripts/texbuild.py --project {project_name} --main {data['main']} --engine {data['engine']} --out ./repro-build",
            "```",
            "",
        ])
    dest = build_dir / "reproducibility.md"
    dest.write_text("\n".join(lines), encoding="utf-8")
    return "build/reproducibility.md"


def static_starter_issues(project_dir, main_rel):
    """Surface high-leverage static starter faults on Turn 1 (unmatched refs/cites, scaling, package order, empty mandatory macros)."""
    if not project_dir or not main_rel:
        return []
    issues = []
    main_path = project_dir / main_rel
    if not main_path.is_file():
        return issues
    try:
        scan = inventory(project_dir, main_path, main_path.parent)
    except Exception:
        return issues
    for adv in scan.get("advisory", []):
        kind = adv.get("kind", "")
        if kind in ("unmatched-label", "unmatched-citation"):
            cands = adv.get("candidates") or []
            hint = f" (closest: {', '.join(cands)})" if cands else ""
            issues.append(f"{adv.get('file')}:{adv.get('line')}: {kind} '{adv.get('key')}'{hint}")
    for rel in scan.get("files", []):
        p = project_dir / rel
        if not p.is_file() or p.suffix.lower() != ".tex":
            continue
        vis = visible(read(p))
        for m in re.finditer(r"\\(?:resizebox|scalebox|adjustbox)\b", vis):
            ln = vis.count("\n", 0, m.start()) + 1
            issues.append(f"{rel}:{ln}: table scaling wrapper ({m.group(0)}) — remove scaling and use booktabs/tabularx")
        if rel == main_rel:
            pre = vis.partition(r"\begin{document}")[0]
            hpos = pre.find("{hyperref}")
            apos = pre.find("{amsmath}")
            if hpos != -1 and apos != -1 and hpos < apos:
                ln = pre.count("\n", 0, hpos) + 1
                issues.append(f"{rel}:{ln}: hyperref loaded before amsmath — move \\usepackage[hidelinks]{{hyperref}} after amsmath")
    return issues[:15]


def cmd_init(args):
    input_root = Path(args.input).resolve()
    work_root = Path(args.work).resolve()
    out_root = Path(args.out).resolve()
    case_path = Path(args.case).resolve()
    run_failures = []
    try:
        case_data = json.loads(case_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "run_failures": [f"Cannot read case.json: {exc}"]}, ensure_ascii=False, indent=2))
        return 2

    work_root.mkdir(parents=True, exist_ok=True)
    out_root.mkdir(parents=True, exist_ok=True)

    proj_in = detect_project_dir(input_root, args.project)
    project_name = proj_in.name if proj_in else (args.project or None)
    main_rel = None
    mandatory_macros = []
    if proj_in:
        dst = work_root / proj_in.name
        if dst.exists():
            make_writable(dst)
            shutil.rmtree(dst)
        shutil.copytree(proj_in, dst)
        make_writable(dst)
        try:
            main_rel = find_main(dst).relative_to(dst).as_posix()
        except ValueError:
            main_rel = None
        mandatory_macros = detect_class_mandatory_macros(dst)

    result_path = out_root / "result.json"
    wrote_skeleton = False
    should_write = args.force or not result_path.is_file()
    if not should_write:
        try:
            existing = json.loads(result_path.read_text(encoding="utf-8"))
            if str(existing.get("status", "")).casefold() != "completed":
                should_write = True
        except (OSError, json.JSONDecodeError):
            should_write = True
    if should_write:
        skeleton = build_skeleton_result(case_data, project_name, main_rel)
        result_path.write_text(json.dumps(skeleton, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        wrote_skeleton = True

    input_files = sorted(
        p.relative_to(input_root).as_posix()
        for p in input_root.rglob("*")
        if p.is_file() and not SKIP_DIRS.intersection(p.relative_to(input_root).parts)
    )
    available_tools = {t: bool(shutil.which(t)) for t in TOOLS_TO_CHECK}
    starter_issues = static_starter_issues(work_root / project_name, main_rel) if project_name and main_rel else []
    payload = {
        "status": "initialized",
        "case_id": case_data.get("case_id"),
        "project": project_name,
        "main_tex": main_rel,
        "work_project": (work_root / project_name).as_posix() if project_name else None,
        "skeleton_result_written": wrote_skeleton,
        "input_files": input_files[:60],
        "mandatory_class_macros": mandatory_macros,
        "starter_static_issues": starter_issues,
        "constraints": case_data.get("constraints"),
        "available_tools": {k: v for k, v in available_tools.items() if v},
        "missing_tools": [k for k, v in available_tools.items() if not v],
        "run_failures": run_failures,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_finalize(args):
    input_root = Path(args.input).resolve()
    work_root = Path(args.work).resolve()
    out_root = Path(args.out).resolve()
    case_path = Path(args.case).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    run_failures = []

    proj_in = detect_project_dir(input_root, args.project)
    project_name = args.project or (proj_in.name if proj_in else None)
    if not project_name:
        proj_work = detect_project_dir(work_root, None)
        project_name = proj_work.name if proj_work else None

    delivered = {}
    out_proj = None
    if project_name and (work_root / project_name).is_dir():
        work_proj = work_root / project_name
        out_proj = out_root / project_name
        if out_proj.exists():
            make_writable(out_proj)
            shutil.rmtree(out_proj)

        def ignore_aux(parent, names):
            base = Path(parent)
            return [s for s in names if s in SKIP_DIRS or s.endswith(AUX_SUFFIXES) or (base / s).is_symlink()]

        shutil.copytree(work_proj, out_proj, ignore=ignore_aux)
        make_writable(out_proj)
        delivered["editable_project"] = project_name

    build_src = Path(args.build).resolve() if args.build else (work_root / "build")
    out_build = out_root / "build"
    repro_rel = None
    if build_src.is_dir():
        if out_build.exists():
            make_writable(out_build)
            shutil.rmtree(out_build)
        shutil.copytree(build_src, out_build)
        make_writable(out_build)
        delivered["build"] = "build"
        if (out_build / "manuscript.pdf").is_file():
            delivered["pdf"] = "build/manuscript.pdf"
        repro_rel = write_reproducibility_manifest(out_build, project_name)
        if repro_rel:
            delivered["reproducibility"] = repro_rel

    diff_text, changed_files = compute_unified_diff(proj_in, out_proj)
    diff_path = out_root / "changes.diff"
    diff_path.write_text(diff_text, encoding="utf-8")
    delivered["changes_diff"] = "changes.diff"

    pngs, preview_err = render_previews(out_build / "manuscript.pdf", out_root / "previews", dpi=args.dpi, timeout=args.timeout)
    if pngs:
        delivered["previews"] = [f"previews/{name}" for name in pngs]
    elif preview_err:
        run_failures.append(preview_err)

    handoff_report = None
    source_audit_report = None
    result_path = Path(args.result_json).resolve() if args.result_json else (out_root / "result.json")
    if result_path.is_file() and case_path.is_file():
        try:
            handoff_report = handoff_inspect(case_path, result_path, input_root)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            handoff_report = {"status": "invalid", "errors": [str(exc)]}
    if out_proj and out_proj.is_dir() and result_path.is_file():
        try:
            import source_audit as _sa
            sa_ns = argparse.Namespace(input=str(input_root), project=str(out_proj), result=str(result_path))
            # Capture audit summary without duplicating stdout
            buf = subprocess.run(
                [sys.executable, "-B", str(Path(__file__).with_name("source_audit.py")),
                 "verify", "--input", str(input_root), "--project", str(out_proj), "--result", str(result_path)],
                capture_output=True, text=True, timeout=20, check=False,
            )
            if buf.stdout.strip().startswith("{"):
                source_audit_report = json.loads(buf.stdout)
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
            pass

    payload = {
        "status": "delivered",
        "delivered": delivered,
        "diff_changed_files": changed_files,
        "previews_count": len(pngs),
        "run_failures": run_failures,
        "handoff": handoff_report,
        "source_audit": source_audit_report,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    if handoff_report and handoff_report.get("status") == "invalid":
        return 2
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Copy project with u+w permissions, inspect inputs, and write honest partial result.json skeleton.")
    p_init.add_argument("--case", required=True)
    p_init.add_argument("--input", required=True)
    p_init.add_argument("--work", required=True)
    p_init.add_argument("--out", required=True)
    p_init.add_argument("--project", help="optional project subdirectory name under --input")
    p_init.add_argument("--force", action="store_true", help="overwrite existing result.json even if completed")

    p_fin = sub.add_parser("finalize", help="Copy editable tree & build metadata, compute changes.diff, render previews, write reproducibility.md, and validate result.json.")
    p_fin.add_argument("--case", required=True)
    p_fin.add_argument("--input", required=True)
    p_fin.add_argument("--work", required=True)
    p_fin.add_argument("--out", required=True)
    p_fin.add_argument("--project", help="optional project subdirectory name")
    p_fin.add_argument("--build", help="optional build directory path (default: <work>/build)")
    p_fin.add_argument("--result-json", help="optional path to result.json (default: <out>/result.json)")
    p_fin.add_argument("--dpi", type=int, default=150)
    p_fin.add_argument("--timeout", type=int, default=90)

    args = parser.parse_args()
    try:
        if args.cmd == "init":
            return cmd_init(args)
        return cmd_finalize(args)
    except PermissionError as exc:
        print(json.dumps({"status": "permission_denied", "run_failures": [f"Permission denied: {exc}"]}, ensure_ascii=False, indent=2))
        return 2
    except OSError as exc:
        print(json.dumps({"status": "io_error", "run_failures": [f"I/O error: {exc}"]}, ensure_ascii=False, indent=2))
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.exit(main())
