"""Render a final PDF with Poppler and record the pages awaiting a reviewer's observations."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
from delivery import load, member, sha


def page_count(pdf):
    result = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, timeout=15)
    match = re.search(rb"(?im)^Pages:\s*([1-9]\d*)\s*$", result.stdout)
    if result.returncode or not match:
        raise ValueError("Cannot establish the final PDF page count with pdfinfo.")
    return int(match[1])


def page_png(pdf, number, timeout):
    cmd = ["pdftoppm", "-f", str(number), "-l", str(number), "-singlefile", "-cropbox", "-r", "135", "-png", str(pdf)]
    result = subprocess.run(cmd, capture_output=True, timeout=timeout)
    if result.returncode or not result.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"Could not render PDF page {number}: " + result.stderr.decode("utf-8", "replace")[:250])
    return result.stdout


def render(pdf, out, timeout, sources=None, source_names=()):
    if not shutil.which("pdfinfo") or not shutil.which("pdftoppm"):
        raise ValueError("Rendering needs Poppler pdfinfo and pdftoppm. Review availability must remain pending.")
    if timeout <= 0:
        raise ValueError("The rendering time budget must be positive.")
    count = page_count(pdf)
    refs = [{"path": name, "sha256": sha(member(sources, name)), "location": ""}
            for name in dict.fromkeys(source_names)]
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Use a fresh or empty directory to preserve existing observations.")
    digest = sha(pdf)
    record = {"pdf_sha256": digest, "page_count": count, "dpi": 135, "pages": []}
    report = out / "review.json"
    def save():
        temp = out / "review.json.tmp"
        temp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        temp.replace(report)
    save()
    deadline = time.monotonic() + timeout
    for number in range(1, count + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError("Rendering budget expired. Completed previews remain available.")
        image = out / f"page-{number}.png"
        image.write_bytes(page_png(pdf, number, remaining))
        record["pages"].append({"page": number, "image": image.name, "image_sha256": sha(image),
                                "outcome": "pending", "sources": refs, "observation": ""})
        save()
    if sha(pdf) != digest:
        raise ValueError("The PDF changed while it was being rendered. Generate a fresh review.")
    return report


def check_visual(root, sources, pdf, path, required, errors, manual):
    if path is None:
        if required:
            manual.append("Rendered-page review is missing. Open the final page images against the original sources.")
        return {"status": "not_recorded"}
    if pdf is None:
        manual.append("Identify the delivered PDF before accepting its page review.")
        return {"status": "incomplete"}
    report_path = member(root, path)
    record = load(report_path)
    if not isinstance(record, dict) or record.get("pdf_sha256") != sha(pdf):
        raise ValueError("The page review does not match the delivered PDF.")
    if not shutil.which("pdfinfo"):
        manual.append("The final page count needs independent verification because pdfinfo is unavailable.")
        return {"status": "incomplete"}
    total = page_count(pdf)
    if type(record.get("page_count")) is not int or record["page_count"] != total or not isinstance(record.get("pages"), list):
        raise ValueError("The review page count or page list differs from the final PDF.")
    if record.get("dpi") != 135:
        raise ValueError("Regenerate the review at the documented resolution.")
    seen, failures, pending = set(), [], []
    renderer = shutil.which("pdftoppm")
    deadline = time.monotonic() + 120
    render_incomplete = False
    for row in record["pages"]:
        if not isinstance(row, dict):
            raise ValueError("Invalid page review row.")
        n = row.get("page")
        if type(n) is not int or not 1 <= n <= total or n in seen:
            raise ValueError(f"Duplicate or out-of-range reviewed page: {n!r}.")
        seen.add(n)
        if row.get("image") != f"page-{n}.png":
            raise ValueError(f"The image name does not identify page {n}.")
        image = member(report_path.parent, row["image"])
        with image.open("rb") as stream:
            if stream.read(8) != b"\x89PNG\r\n\x1a\n" or row.get("image_sha256") != sha(image):
                raise ValueError(f"The reviewed PNG has changed or is invalid for page {n}.")
        outcome = row.get("outcome")
        if outcome not in ("pass", "fail", "pending", "uncertain"):
            raise ValueError(f"Invalid outcome for page {n}.")
        if outcome == "fail":
            failures.append(n)
        if outcome in ("pending", "uncertain"):
            pending.append(n)
        refs = row.get("sources")
        note = row.get("observation")
        if outcome == "pass" and (not isinstance(refs, list) or not refs or not isinstance(note, str) or not note.strip()):
            pending.append(n)
        for ref in refs or []:
            if not isinstance(ref, dict):
                raise ValueError(f"Page {n} has an invalid source reference.")
            source = member(sources, ref.get("path"))
            if ref.get("sha256") and ref["sha256"] != sha(source):
                raise ValueError(f"The source of the visual review changed for page {n}.")
            if outcome == "pass" and (not ref.get("sha256") or not isinstance(ref.get("location"), str) or not ref["location"].strip()):
                pending.append(n)
        if outcome == "pass" and n not in pending:
            remaining = deadline - time.monotonic()
            if not renderer or remaining <= 0:
                render_incomplete = True
                pending.append(n)
                continue
            try:
                rendered = page_png(pdf, n, remaining)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                render_incomplete = True
                pending.append(n)
                continue
            if hashlib.sha256(rendered).hexdigest() != row["image_sha256"]:
                raise ValueError(f"Preview differs from a fresh render of final PDF page {n}. Regenerate the review with the current Poppler.")
    missing = sorted((set(range(1, total + 1)) - seen) | set(pending))
    if failures:
        errors.append(f"Visual reviewer reported a defect on pages {failures}.")
    if missing:
        manual.append(f"Visual source comparison remains open on pages {missing}.")
    if render_incomplete:
        manual.append("A fresh comparison to the final PDF could not finish with the available renderer and time budget.")
    state = "rejected" if failures else "incomplete" if missing else "reviewed"
    return {"status": state, "page_count": total, "failed_pages": failures, "open_pages": missing}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--timeout", type=int, default=120, help="rendering budget in seconds")
    parser.add_argument("--sources", type=Path, default=Path.cwd(), help="root of the original case materials")
    parser.add_argument("--source", action="append", default=[], help="one original file relative to --sources; repeat as needed")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")
    try:
        print(render(args.pdf.resolve(), args.out.resolve(), args.timeout, args.sources.resolve(), args.source))
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.exit(2, f"Page previews incomplete: {exc}\n")
