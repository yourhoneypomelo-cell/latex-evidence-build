import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from demo import SKILL, environment, script


class TestEditableDelivery(unittest.TestCase):
    def test_alignment_error_points_to_previous_commented_terminator(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "paper"
            (project / "sections").mkdir(parents=True)
            (project / "main.tex").write_text(
                "\\documentclass{article}\n\\begin{document}\n\\input{sections/data}\n\\end{document}\n",
                encoding="utf-8")
            rows = project / "sections/data.tex"
            rows.write_text("\\begin{tabular}{ll}\nA & 30\\% % source line 4 \\\\\n"
                            "B & 12\\% \\\\ % source line 5\n\\end{tabular}\n", encoding="utf-8")
            proof = root / "bad"
            script("texbuild.py", "--project", project, "--out", proof, expected=2)
            report = json.loads((proof / "build.json").read_bytes())
            hints = report["repair_hints"]
            self.assertTrue(any(h["file"] == "sections/data.tex" and h["line"] == 2 for h in hints))
            rows.write_text(rows.read_text(encoding="utf-8").replace(r"% source line 4 \\", r"\\ % source line 4"),
                            encoding="utf-8")
            proof = root / "fixed"
            script("texbuild.py", "--project", project, "--out", proof)
            report = json.loads((proof / "build.json").read_bytes())
            self.assertEqual(report["status"], "compiled")
            self.assertFalse(report.get("repair_hints"))

    def test_raw_fragment_output_is_directly_insertable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "task.md").write_text("Insert the reference to the turbine map.", encoding="utf-8")
            (root / "template.txt").write_text(r"\ref{actual label}", encoding="utf-8")
            (root / "main.tex").write_text(r"\caption{Turbine map}\label{tab:wheel}", encoding="utf-8")
            self.assertEqual(script("fill_fragment.py", "--sources", root, "--emit", "tex").strip(), r"\ref{tab:wheel}")
            (root / "template.txt").write_text("no literal macro", encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", str(SKILL / "scripts/fill_fragment.py"),
                                  "--sources", str(root), "--emit", "tex"],
                                 env=environment(), capture_output=True, timeout=20)
            self.assertEqual(run.returncode, 1)
            self.assertEqual(run.stdout, b"")
            self.assertEqual(json.loads(run.stderr)["status"], "manual_review")
