"""End-to-end template and backend checks, including a bilingual Biber manuscript."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from demo import SKILL, environment, script

sys.path.insert(0, str(SKILL / "scripts"))
import texbuild


class TemplateBuildReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "paper"
        self.project.mkdir()
        (self.project / "fieldnote.cls").write_text(
            "\\ProvidesClass{fieldnote}\n\\LoadClass{article}\n\\RequirePackage{readout}\n", encoding="utf-8")
        (self.project / "main.tex").write_text(
            "\\documentclass{fieldnote}\n\\begin{document}Batch reading 42.\\end{document}\n", encoding="utf-8")

    def run_build(self, style, extra=()):
        (self.project / "readout.sty").write_text(style, encoding="utf-8")
        proof = self.root / "evidence"
        script("texbuild.py", "--project", self.project, "--out", proof, *extra)
        record = json.loads((proof / "build.json").read_text(encoding="utf-8"))
        rendered = subprocess.check_output(["pdftotext", "-enc", "UTF-8", str(proof / "manuscript.pdf"), "-"])
        return record, rendered.decode("utf-8")

    def test_class_using_a_lua_only_style(self):
        record, text = self.run_build("\\RequirePackage{iftex}\\RequireLuaTeX\n")
        self.assertEqual(record["engine"], "lualatex")
        self.assertEqual(set(record["source_index"]["files"]), {"main.tex", "fieldnote.cls", "readout.sty"})
        self.assertIn("Batch reading 42.", text)

    def test_class_requiring_fontspec(self):
        record, text = self.run_build(r"\RequirePackage{fontspec}")
        self.assertIn(record["engine"], ("xelatex", "lualatex", "tectonic"))
        self.assertIn("Batch reading 42.", text)

    def test_unavailable_bibtex_message_is_actionable(self):
        shutil.copytree(SKILL / "examples/calibration", self.project, dirs_exist_ok=True)
        proof = self.root / "build"
        proof.mkdir()
        from argparse import Namespace
        options = Namespace(project=str(self.project), main="main.tex", cwd=None, engine="pdflatex",
                            bundle=None, timeout=120)
        report = {"versions": {}, "commands": [], "tex_passes": 0, "review": [], "errors": [], "pdf": None}
        system_which = shutil.which
        with patch.dict(os.environ, environment()), patch.object(shutil, "which",
                side_effect=lambda name, *a, **kw: None if name == "bibtex" else system_which(name, *a, **kw)):
            texbuild.build(options, proof, report)
        self.assertIsNone(report["pdf"])
        self.assertTrue(any("bibtex" in msg.lower() and "unavailable" in msg.lower() for msg in report["errors"]))

    def test_bilingual_complete_pdf_with_biber(self):
        env = environment()
        if not shutil.which("biber", path=env["PATH"]):
            self.skipTest("This integration test requires Biber, biblatex, xeCJK and the Fandol font.")
        (self.project / "main.tex").write_text(
            "\\documentclass{fieldnote}\n\\begin{document}\n薄膜厚度。Film thickness: "
            "\\(16.90\\,\\mu\\mathrm{m}\\). See the method~\\cite{film}.\\printbibliography\n\\end{document}",
            encoding="utf-8")
        (self.project / "methods.bib").write_text(
            "@misc{film, author={{Methods Desk}}, title={Film measurement protocol}, year={2026}}", encoding="utf-8")
        style = (r"\RequirePackage{xeCJK}\setCJKmainfont{FandolSong-Regular.otf}"
                 r"\RequirePackage[backend=biber,style=numeric]{biblatex}\addbibresource{methods.bib}")
        report, text = self.run_build(style)
        self.assertEqual(report["engine"], "xelatex")
        self.assertIn("biber", [c["argv"][0] for c in report["commands"]])
        self.assertIn("薄膜厚度", "".join(text.split()))
        for term in ("16.90", "Film measurement protocol", "[1]"):
            self.assertIn(term, " ".join(text.split()))


if __name__ == "__main__":
    unittest.main()
