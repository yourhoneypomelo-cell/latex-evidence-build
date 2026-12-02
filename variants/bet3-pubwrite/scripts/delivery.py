"""Connect the paths in a case result to the files and hashes actually delivered."""

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def relative(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError(f"Expected a relative path, got {name!r}.")
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Path is outside the declared directory: {name}")
    return path


def member(root, name):
    path = relative(root, name)
    if not path.is_file():
        raise ValueError(f"File missing inside the declared directory: {name}")
    return path


def pointer(data, name):
    if not isinstance(name, str) or (name and not name.startswith("/")) or re.search(r"~(?![01])", name):
        raise ValueError(f"Invalid JSON Pointer: {name!r}")
    for raw in name.split("/")[1:]:
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(data, list):
            if not re.fullmatch(r"0|[1-9][0-9]*", token):
                raise ValueError(f"Invalid array index in {name}.")
            data = data[int(token)]
        else:
            data = data[token]
    return data


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_pdf(path):
    with path.open("rb") as stream:
        if b"%PDF-" not in stream.read(1024):
            raise ValueError(f"The delivered PDF has no PDF header: {path.name}.")
    if shutil.which("pdfinfo"):
        result = subprocess.run(["pdfinfo", str(path)], capture_output=True, timeout=15)
        if result.returncode or not re.search(rb"(?im)^Pages:\s*[1-9]\d*\s*$", result.stdout):
            raise ValueError(f"The delivered PDF could not be opened as a document with pages: {path.name}.")


def check_build(root, report_path, record, project_name, main, pdf, partial, manual):
    if record.get("status") == "failed" and partial and not pdf:
        manual.append("Compilation failed. Inspect the editable partial result and reported dependency.")
        return
    if record.get("status") not in {"compiled", "needs_review"}:
        raise ValueError(f"{report_path.name} does not establish a successful PDF build.")
    if record["status"] == "needs_review":
        manual.append("Inspect the unresolved build diagnostics and document their disposition.")
    relative_main = record.get("main")
    if not isinstance(relative_main, str) or Path(relative_main).is_absolute() or ".." in Path(relative_main).parts:
        raise ValueError("Build record does not identify a relative main file.")
    if project_name is not None:
        project = relative(root, project_name)
    elif main is not None:
        project = main
        for _ in Path(relative_main).parts:
            project = project.parent
    else:
        raise ValueError("Set build.project in the source map to locate the editable tree.")
    if not project.is_relative_to(root) or not project.is_dir():
        raise ValueError("The recorded build cannot be located in the editable delivery.")
    recorded_main = member(project, relative_main)
    if main is not None and recorded_main != main:
        raise ValueError("The delivered main file differs from the entry in the build record.")
    hashes = record.get("input_sha256")
    if not isinstance(hashes, dict) or relative_main not in hashes:
        raise ValueError("The build record lacks the editable main file's input hash.")
    for name, expected in hashes.items():
        if sha(member(project, name)) != expected:
            raise ValueError(f"Source differs from the verified build: {name}. Rebuild the editable project.")
    produced = record.get("pdf")
    if not isinstance(produced, dict) or not produced.get("sha256"):
        raise ValueError("Missing PDF digest in the build record.")
    recorded_pdf = relative(report_path.parent, produced.get("path"))
    targets = {pdf} if pdf else set()
    if recorded_pdf.is_file() or not targets:
        targets.add(recorded_pdf)
    for file in targets:
        if not file.is_file() or file.stat().st_size != produced.get("bytes") or sha(file) != produced["sha256"]:
            raise ValueError(f"The PDF does not match its final build: {file.name}.")


PARTIAL = {"partial", "incomplete", "failed", "blocked", "unavailable", "部分完成", "失败", "无法判断"}


def inspect_delivery(root, result, ledger, artifacts, errors, manual):
    partial = str(result.get("status", "")).strip().casefold() in PARTIAL
    selected = {}
    custom = ledger.get("artifact_fields", [])
    if not isinstance(custom, list) or not all(isinstance(p, str) for p in custom):
        raise ValueError("artifact_fields must be a list of JSON Pointers into result.json.")
    paths = ["/" + name for name in ("main_tex", "pdf") if name in result and
             (result[name] is None or isinstance(result[name], str))]
    editable = result.get("editable_project")
    if isinstance(editable, str) and editable.lower().endswith(".tex"):
        paths.append("/editable_project")
    for key in dict.fromkeys(paths + custom):
        try:
            name = pointer(result, key)
            if partial and (name is None or name == ""):
                continue
            file = member(root, name)
            if file.stat().st_size == 0:
                raise ValueError(f"Empty delivered file: {name}")
            if key == "/main_tex" and file.suffix.lower() != ".tex":
                raise ValueError(f"{key} must identify editable TeX source.")
            if key == "/pdf" or file.suffix.lower() == ".pdf":
                check_pdf(file)
            selected[key] = file
        except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.TimeoutExpired) as exc:
            errors.append(f"Result field {key}: {exc}")

    spec = ledger.get("build")
    if spec is not None:
        if not isinstance(spec, dict) or not isinstance(spec.get("report"), str):
            raise ValueError("build must specify a report path, with an optional project directory.")
        names = [spec["report"]]
    else:
        names = [p for p in artifacts if isinstance(p, str) and Path(p).name == "build.json"]

    def result_file(role, suffix, defaults):
        pointed = (spec or {}).get(role + "_field")
        if pointed is not None:
            if not isinstance(pointed, str):
                raise ValueError(f"build.{role}_field must be a JSON Pointer.")
            value = pointer(result, pointed)
            if partial and value in (None, ""):
                return None
            path = member(root, value)
            if path.suffix.lower() != suffix:
                raise ValueError(f"build.{role}_field must identify a {suffix} file.")
            return path
        for key in defaults:
            if key in selected:
                return selected[key]
        matching = {path for path in selected.values() if path.suffix.lower() == suffix}
        if len(matching) == 1:
            return matching.pop()
        if matching and names:
            manual.append(f"Several {suffix} files were declared. Specify build.{role}_field for the final one.")
        return None

    main = result_file("main", ".tex", ("/main_tex", "/editable_project"))
    pdf = result_file("pdf", ".pdf", ("/pdf",))
    reports = []
    for name in names:
        file = member(root, name)
        record = load(file)
        if isinstance(record, dict) and "input_sha256" in record and "main" in record:
            reports.append((file, record))
        elif spec or "status" in (record if isinstance(record, dict) else {}):
            if partial and isinstance(record, dict) and record.get("status") == "failed":
                manual.append("Inspect the unsuccessful build record and its partial artifacts.")
            else:
                manual.append(f"Build provenance for {name} requires manual verification.")
    if len(reports) > 1:
        manual.append("Several builds are listed. Select the final one with build.report.")
    elif reports:
        file, record = reports[0]
        check_build(root, file, record, (spec or {}).get("project"), main, pdf, partial, manual)
        if pdf is None and record.get("pdf") and record.get("status") in {"compiled", "needs_review"}:
            pdf = member(file.parent, record["pdf"]["path"])
    elif pdf and not partial:
        manual.append("No matching build record was supplied. Check the source and PDF using the template's recipe.")
    return pdf
