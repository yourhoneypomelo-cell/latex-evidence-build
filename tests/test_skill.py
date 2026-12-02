import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from demo import SKILL, environment, make_demo, save, script

sys.path.insert(0, str(SKILL / "scripts"))
from handoff import inspect, locate
from tex_sources import find_main, inventory
sys.path.insert(0, str(SKILL.parent / "ops"))
from package_skill import pack


class TestWritingSkill(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.tmp = Path(sandbox.name).resolve()

    def test_harbor_package(self):
        files = [p for p in SKILL.rglob("*") if p.is_file()]
        self.assertLessEqual(len(files), 50)
        self.assertLessEqual(sum(p.stat().st_size for p in files), 2_000_000)
        self.assertFalse(any(p.is_symlink() for p in SKILL.rglob("*")))
        for path in files:
            self.assertLessEqual(path.stat().st_size, 500_000)
            self.assertNotIn("\0", path.read_text(encoding="utf-8"))
        entry = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertRegex(entry, r"(?s)^---\nname: [a-z0-9-]+\ndescription: \S[^\n]+\n---")
        self.assertTrue((SKILL / "references/evidence.md").is_file())
        blob = pack(SKILL)
        self.assertEqual(blob, pack(SKILL))
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            expected = {p.relative_to(SKILL).as_posix(): p.read_bytes() for p in files}
            self.assertEqual({name: archive.read(name) for name in archive.namelist()}, expected)

    def test_no_orphan_scripts_or_references_and_clean_tocs(self):
        entry = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(entry.splitlines()), 130)
        self.assertIn("/input/case.json", entry)
        self.assertIn("/app/output", entry)
        for py in sorted((SKILL / "scripts").glob("*.py")):
            with self.subTest(script=py.name):
                self.assertIn(py.name, entry)
        for ref in sorted((SKILL / "references").glob("*.md")):
            with self.subTest(reference=ref.name):
                self.assertIn(f"references/{ref.name}", entry)
                text = ref.read_text(encoding="utf-8")
                if len(text.splitlines()) > 80:
                    self.assertIn("## Contents", text)

    def test_unicode_cli_paths_with_a_legacy_output_pipe(self):
        env = dict(environment(), PYTHONIOENCODING="cp1252:strict")
        destination = self.tmp / "光谱"
        destination.mkdir()
        archive = destination / "entry.zip"
        build = destination / "build"
        missing_case = destination / "缺页📄.json"
        commands = [
            ("package", SKILL.parent / "ops/package_skill.py", ["--out", archive], 0),
            ("build", SKILL / "scripts/texbuild.py", ["--project", SKILL / "examples/calibration", "--out", build], 0),
            ("handoff", SKILL / "scripts/handoff.py",
             ["--case", missing_case, "--result", destination / "result.json", "--ledger", destination / "map.json"], 2),
        ]
        for name, program, args, expected in commands:
            with self.subTest(command=name):
                run = subprocess.run([sys.executable, "-B", program, *args], env=env, capture_output=True, timeout=210)
                self.assertEqual(run.returncode, expected, run.stderr.decode("cp1252", "replace"))
                if name == "package":
                    self.assertEqual(archive.read_bytes(), pack(SKILL))
                elif name == "build":
                    self.assertEqual(json.loads((build / "build.json").read_bytes())["status"], "compiled")
                else:
                    diagnostic = json.loads(run.stdout.decode("cp1252"))
                    self.assertEqual(diagnostic["status"], "invalid")
                    self.assertIn(missing_case.name, diagnostic["errors"][0])

    def test_multi_file_typo_repair_and_audit(self):
        output = make_demo(self.tmp)
        before = json.loads((self.tmp / "before-build/build.json").read_text(encoding="utf-8"))
        after = json.loads((output / "build/build.json").read_text(encoding="utf-8"))
        self.assertEqual(before["status"], "needs_review")
        self.assertTrue(any("undefined" in issue.lower() for issue in before["review"]))
        self.assertEqual(after["status"], "compiled")
        self.assertFalse(after["source_index"]["advisory"])
        self.assertFalse(after["review"])
        self.assertEqual(after["source_index"]["definitions"]["label"]["tab:length"],
                         [{"file": "sections/result.tex", "line": 3}])
        self.assertEqual(hashlib.sha256((output / "build/manuscript.pdf").read_bytes()).hexdigest(), after["pdf"]["sha256"])
        self.assertEqual(json.loads((output / "validation.json").read_text())["links"], 4)
        locate(output, {"path": "build/manuscript.pdf", "page": 1, "quote": "signed difference"})
        if after["engine"] != "tectonic":
            self.assertIn("bibtex", [c["argv"][0] for c in after["commands"]])
            self.assertGreaterEqual(after["tex_passes"], 3)
        baseline = subprocess.check_output(["pdftotext", str(self.tmp / "before-build/manuscript.pdf"), "-"])
        self.assertIn(b"??", baseline)

    def test_multiple_roots_and_unloaded_reference_sites(self):
        shutil.copytree(SKILL / "examples/calibration", self.tmp / "paper")
        project = self.tmp / "paper"
        extra = project / "supp.tex"
        extra.write_text(r"\documentclass{article}\label{tab:length}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "supp.tex"):
            find_main(project)
        main = find_main(project, "main.tex")
        with main.open("a", encoding="utf-8") as stream:
            stream.write("\n% " + r"\ref{tab:comment}" + "\n" + r"\verb|\ref{tab:verbatim}|" + "\n")
        report = inventory(project, main, project)
        self.assertNotIn("supp.tex", report["files"])
        self.assertFalse(report["advisory"])
        self.assertEqual(len(report["definitions"]["label"]["tab:length"]), 1)

    def test_missing_input_rejects_stale_pdf(self):
        project = self.tmp / "paper"
        shutil.copytree(SKILL / "examples/calibration", project)
        (project / "sections/result.tex").unlink()
        (project / "main.pdf").write_bytes(b"%PDF-stale fixture")
        proof = self.tmp / "build"
        script("texbuild.py", "--project", project, "--out", proof, expected=2)
        output = json.loads((proof / "build.json").read_text())
        self.assertEqual(output["status"], "failed")
        self.assertIsNone(output["pdf"])
        self.assertFalse((proof / "manuscript.pdf").exists())
        self.assertTrue(any(i.get("key") == "sections/result" for i in output["source_index"]["advisory"]))
        self.assertTrue(output["errors"])

    def test_dotted_file_and_literal_comments(self):
        (self.tmp / "main.tex").write_text(
            r"\documentclass{article}\input{part.v2}\ref{eq:real}", encoding="utf-8")
        (self.tmp / "part.v2.tex").write_text(
            "\\label{eq:real}\n\\% retained % \\label{eq:comment}\n"
            "\\begin{verbatim}\n\\ref{eq:code}\n\\end{verbatim}\n", encoding="utf-8")
        record = inventory(self.tmp, find_main(self.tmp), self.tmp)
        self.assertEqual(set(record["definitions"]["label"]), {"eq:real"})
        self.assertEqual(record["advisory"], [])

    def test_free_form_contract_requires_manual_review(self):
        case, result, ledger = (self.tmp / name for name in ("case.json", "result.json", "map.json"))
        save(case, {"case_id": "example", "output_contract": "Follow the detailed table in task.md."})
        save(result, {"case_id": "example"})
        point = {"path": "case.json", "pointer": "/case_id", "quote": "example"}
        save(ledger, {"artifacts": ["result.json"], "links": [{"source": point, "target": point}]})
        detected = inspect(case, result, self.tmp, ledger)
        self.assertEqual(detected["status"], "manual_review")
        self.assertTrue(detected["manual"])

    def test_explicit_missing_engine_does_not_fall_back(self):
        project = SKILL / "examples/calibration"
        env = dict(os.environ, PATH=str(self.tmp))
        out = self.tmp / "evidence"
        proc = subprocess.run([sys.executable, "-B", str(SKILL / "scripts/texbuild.py"),
                               "--project", str(project), "--out", str(out), "--engine", "xelatex"],
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(proc.returncode, 2)
        data = json.loads((out / "build.json").read_text())
        self.assertIn("xelatex", data["errors"][0])
        self.assertEqual(data["commands"], [])

    def test_bad_result_wrong_id_missing_fields_and_bad_locator(self):
        case = self.tmp / "case.json"
        out = self.tmp / "result.json"
        ledger = self.tmp / "source-map.json"
        save(case, {"case_id": "ours", "output_contract": ["case_id", "finding"]})
        save(out, {"case_id": "unrelated"})
        point = {"path": "result.json", "pointer": "/case_id", "quote": "invented"}
        save(ledger, {"artifacts": ["missing.tex"], "links": [{"source": point, "target": point}]})
        result = inspect(case, out, self.tmp, ledger)
        self.assertEqual(result["status"], "invalid")
        self.assertEqual(len(result["errors"]), 5)
        point.update(path="case.json", pointer="/output_contract/1", quote="finding")
        locate(self.tmp, point)

    def test_contract_only_handoff_without_ledger(self):
        case = self.tmp / "case.json"
        out = self.tmp / "result.json"
        (self.tmp / "paper").mkdir()
        (self.tmp / "paper/main.tex").write_text("\\documentclass{article}\\begin{document}ok\\end{document}", encoding="utf-8")
        save(case, {"case_id": "C1", "output_contract": ["case_id", "status", "editable_project", "main_tex"]})
        save(out, {"case_id": "C1", "status": "completed", "editable_project": "paper", "main_tex": "paper/main.tex"})
        ok = inspect(case, out, self.tmp)
        self.assertEqual(ok["status"], "checked")
        self.assertEqual(ok["mode"], "contract_only")
        save(out, {"case_id": "C1", "status": "completed", "editable_project": "missing_dir", "main_tex": "paper/main.tex"})
        bad = inspect(case, out, self.tmp)
        self.assertEqual(bad["status"], "invalid")
        self.assertTrue(any("missing_dir" in e for e in bad["errors"]))

    def test_unicode_document_with_requested_engine(self):
        env = environment()
        if not shutil.which("xelatex", path=env["PATH"]):
            self.skipTest("XeLaTeX is required for this template-specific test.")
        root = self.tmp / "paper"
        root.mkdir()
        main = root / "article.tex"
        main.write_text("% !TeX program = xelatex\n" +
                        r"\documentclass{article}\usepackage{fontspec}\begin{document}" +
                        r"Température: \(25\,^{\circ}\mathrm{C}\).\end{document}", encoding="utf-8")
        out = self.tmp / "build"
        script("texbuild.py", "--project", root, "--out", out)
        report = json.loads((out / "build.json").read_text())
        self.assertEqual((report["engine"], report["engine_selection"]), ("xelatex", "TeX directive"))
        extracted = subprocess.check_output(["pdftotext", "-enc", "UTF-8", str(out / "manuscript.pdf"), "-"])
        self.assertIn("Température", extracted.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
