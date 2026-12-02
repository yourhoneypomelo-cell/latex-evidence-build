"""Run the illustrative broken-to-repaired manuscript, separate from competition inputs."""

import argparse
import difflib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "submission"


def environment():
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    # The local Windows checkout may have a portable TeX installation for this project.
    locator = ROOT / ".tmp/tex-bin.txt"
    if os.name == "nt" and locator.is_file() and not shutil.which("pdflatex"):
        directory = Path(locator.read_text(encoding="utf-8").strip())
        if (directory / "pdflatex.exe").is_file():
            env["PATH"] = str(directory) + os.pathsep + env.get("PATH", "")
    return env


def script(name, *arguments, expected=0):
    proc = subprocess.run([sys.executable, "-B", str(SKILL / "scripts" / name), *map(str, arguments)],
                          env=environment(), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=210)
    if proc.returncode != expected:
        raise RuntimeError(f"{name}: expected exit {expected}, got {proc.returncode}\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_demo(root, engine="auto"):
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("Use a new or empty demo directory.")
    inp, output = root / "input", root / "output"
    inp.mkdir()
    output.mkdir()
    before, after = inp / "paper", output / "paper"
    shutil.copytree(SKILL / "examples/calibration", before)
    original = (before / "main.tex").read_text(encoding="utf-8")
    typo = original.replace(r"\ref{tab:length}", r"\ref{tab:lenght}")
    assert typo != original
    (before / "main.tex").write_text(typo, encoding="utf-8")
    case = {"case_id": "local-calibration-demo", "task": "Restore the table reference. Keep the readings and equation.",
            "output_contract": {"required_fields": ["case_id", "status", "editable_project", "pdf", "sources",
                                                     "changes", "uncertainty"]}}
    save(inp / "case.json", case)
    script("texbuild.py", "--project", before, "--main", "main.tex", "--engine", engine,
           "--out", root / "before-build", expected=1)
    baseline = json.loads((root / "before-build/build.json").read_text(encoding="utf-8"))
    candidates = [issue for issue in baseline["source_index"]["advisory"]
                  if issue.get("key") == "tab:lenght" and issue.get("kind") == "unmatched-label"]
    if not candidates or "tab:length" not in candidates[0]["candidates"]:
        raise RuntimeError("The baseline did not locate the deliberate broken reference.")
    # This example has exactly one caption for the comparison and one matching table definition.
    shutil.copytree(before, after)
    (after / "main.tex").write_text(original, encoding="utf-8")
    delta = difflib.unified_diff(typo.splitlines(True), original.splitlines(True),
                                 fromfile="original/main.tex", tofile="paper/main.tex")
    (output / "changes.diff").write_text("".join(delta), encoding="utf-8")
    script("texbuild.py", "--project", after, "--main", "main.tex", "--engine", engine, "--out", output / "build")
    pdf_path = output / "build/manuscript.pdf"
    probe = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf_path), "-"],
                           capture_output=True, check=True, timeout=30)
    text = " ".join(probe.stdout.decode("utf-8").split())
    for token in ("Table 1", "10.0", "10.2", "+0.2", "Equation (1)", "[1]", "Example Laboratory"):
        if token not in text:
            raise RuntimeError(f"Missing rendered output: {token}")
    if "??" in text or "[?]" in text:
        raise RuntimeError("Unresolved reference in the rendered PDF.")

    def mark(path, start, stop, quote):
        return {"path": path, "lines": [start, stop], "quote": quote}

    note, section = "paper/material.txt", "paper/sections/result.tex"
    links = [
        {"change": "Resolve the table reference using the caption and its attached label.",
         "source": mark(section, 3, 3, r"\label{tab:length}"),
         "target": mark("paper/main.tex", 8, 8, r"\ref{tab:length}")},
        {"change": "Keep reference precision and units.", "source": mark(note, 2, 2, "10.0 mm"),
         "target": mark(section, 8, 8, "10.0")},
        {"change": "Keep the gauge indication.", "source": mark(note, 3, 3, "10.2 mm"),
         "target": mark(section, 9, 9, "10.2")},
        {"change": "Compute 10.2 minus 10.0 mm with one decimal place.",
         "source": mark(note, 2, 4, "gauge indication minus reference length"),
         "target": mark(section, 16, 16, r"+0.2\,\mathrm{mm}")},
    ]
    ledger = {"artifacts": ["paper/main.tex", section, "paper/sources.bib", "build/manuscript.pdf",
                            "build/build.json", "changes.diff"], "links": links}
    save(output / "source-map.json", ledger)
    save(output / "result.json", {"case_id": case["case_id"], "status": "complete", "editable_project": "paper/main.tex",
                                  "pdf": "build/manuscript.pdf", "changes": "changes.diff", "sources": "source-map.json",
                                  "uncertainty": ["The illustrative input gives no tolerance or uncertainty budget."]})
    proof = json.loads(script("handoff.py", "--case", inp / "case.json", "--result", output / "result.json",
                              "--ledger", output / "source-map.json"))
    save(output / "validation.json", proof)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--engine", default="auto")
    args = parser.parse_args()
    print(make_demo(args.out.resolve(), args.engine))
