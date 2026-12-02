"""Submission forms encountered in public TeX build, preflight and source-analysis tools."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from demo import SKILL, environment


BIB_TEX = r"""\documentclass{article}
\begin{document}Consult the method~\cite{rule}.
\bibliographystyle{plain}\bibliography{procedure}
\end{document}
"""
SUPPLIED = r"""\begin{thebibliography}{1}
\bibitem{rule}Methods Group. Supplied optical manual.
\end{thebibliography}
"""
INDEX_TEX = r"""\documentclass{article}
\usepackage{makeidx}
\makeindex
\begin{document}Record one datum.\index{Spectral width}
\printindex
\end{document}
"""


class UpstreamCases(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.paper = self.root / "paper"
        self.paper.mkdir()

    def write(self, **files):
        for name, contents in files.items():
            dest = self.paper / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(contents, encoding="utf-8")

    def build(self, *options, expected=0, serial="proof"):
        dest = self.root / serial
        env = environment()
        cli = Path(os.environ.get("WRITING_REVIEW_SKILL", SKILL)) / "scripts/texbuild.py"
        proc = subprocess.run([sys.executable, "-B", str(cli), "--project", str(self.paper), "--main", "main.tex",
                               "--out", str(dest), *options], capture_output=True, text=True, encoding="utf-8", env=env,
                              timeout=210)
        self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
        record = json.loads((dest / "build.json").read_text(encoding="utf-8"))
        pdf = dest / "manuscript.pdf"
        text = ""
        if pdf.is_file():
            actual = subprocess.check_output(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"], env=env)
            text = " ".join(actual.decode("utf-8").split())
        return record, text

    def test_reference_list_supplied_without_original_database(self):
        self.write(**{"main.tex": BIB_TEX, "main.bbl": SUPPLIED})
        record, text = self.build()
        self.assertIn("[1]", text)
        self.assertIn("Supplied optical manual", text)
        self.assertEqual(record["bibliography"]["mode"], "supplied-bbl")
        self.assertEqual(record["bibliography"]["unavailable_databases"], ["procedure.bib"])
        self.assertTrue(record["source_index"]["definitions"]["citation"]["rule"])
        self.assertFalse(any(row["argv"][0] == "bibtex" for row in record["commands"]))
        self.assertEqual((self.paper / "main.bbl").read_text(encoding="utf-8"), SUPPLIED)
        # A task requiring edits to the database cannot claim regeneration.
        failed, _ = self.build("--require-bib-sources", expected=2, serial="editing")
        self.assertTrue(any("procedure" in m for m in failed["errors"]))

    def test_valid_database_regenerates_even_if_an_old_bbl_is_supplied(self):
        self.write(**{"main.tex": BIB_TEX, "main.bbl": SUPPLIED,
                      "procedure.bib": "@misc{rule,title={Current optical procedure},author={{Bench Lab}},year={2026}}"})
        record, text = self.build()
        self.assertIn("Current optical procedure", text)
        self.assertNotIn("Supplied optical manual", text)
        self.assertIn("bibtex", [row["argv"][0] for row in record["commands"]])

    def test_prebuilt_bibliography_with_missing_citation_still_needs_review(self):
        self.write(**{"main.tex": BIB_TEX.replace(r"\cite{rule}", r"\cite{absent}"), "main.bbl": SUPPLIED})
        report, text = self.build(expected=1)
        self.assertEqual(report["status"], "needs_review")
        self.assertTrue(report["review"])
        self.assertIn("[?]", text)

    def test_a_requested_index_is_in_the_actual_pdf(self):
        self.write(**{"main.tex": INDEX_TEX, "main.ind": r"\begin{theindex}\item Obsolete term, 9\end{theindex}"})
        report, text = self.build()
        self.assertIn("Spectral width, 1", text)
        self.assertNotIn("Obsolete term", text)
        self.assertIn("makeindex", [row["argv"][0] for row in report["commands"]])

    def test_prebuilt_index_as_sole_input_is_preserved(self):
        self.write(**{"main.tex": r"\documentclass{article}\usepackage{makeidx}\begin{document}A note.\printindex\end{document}",
                      "main.ind": r"\begin{theindex}\item Supplied entry, 1\end{theindex}"})
        record, text = self.build()
        self.assertIn("Supplied entry", text)
        self.assertNotIn("makeindex", [row["argv"][0] for row in record["commands"]])

    def test_index_collection_without_printing_does_not_schedule_makeindex(self):
        self.write(**{"main.tex": INDEX_TEX.replace(r"\printindex", "")})
        record, text = self.build()
        self.assertIn("Record one datum", text)
        self.assertNotIn("makeindex", [row["argv"][0] for row in record["commands"]])

    def test_missing_index_tool_explains_the_missing_section(self):
        self.write(**{"main.tex": INDEX_TEX})
        dest = self.root / "no-index-tool"
        helper = Path(os.environ.get("WRITING_REVIEW_SKILL", SKILL)) / "scripts/texbuild.py"
        # Keep the real TeX installation. Only the optional index executable is unavailable.
        wrapper = textwrap.dedent("""\
            import os, runpy, shutil, sys
            from unittest.mock import patch
            script = sys.argv.pop(1)
            sys.path.insert(0, os.path.dirname(script))
            lookup = shutil.which
            def without_indexer(name, *args, **kwargs):
                return None if name == 'makeindex' else lookup(name, *args, **kwargs)
            with patch('shutil.which', side_effect=without_indexer):
                runpy.run_path(script, run_name='__main__')
            """)
        result = subprocess.run([sys.executable, "-B", "-c", wrapper, str(helper),
                                 "--project", str(self.paper), "--out", str(dest)], env=environment(),
                                capture_output=True, timeout=120)
        record = json.loads((dest / "build.json").read_text(encoding="utf-8"))
        self.assertEqual(result.returncode, 2)
        self.assertTrue(any("makeindex" in msg and "unavailable" in msg for msg in record["errors"]))

    def test_partial_set_of_databases_has_an_explicit_review_item(self):
        self.write(**{"main.tex": BIB_TEX.replace("{procedure}", "{procedure,companion}"), "main.bbl": SUPPLIED,
                      "companion.bib": "@misc{other,title={An existing record},year={2026}}"})
        record, text = self.build(expected=1)
        self.assertIn("Supplied optical manual", text)
        self.assertTrue(any("Some databases" in issue for issue in record["review"]))
        self.assertEqual(record["bibliography"]["unavailable_databases"], ["procedure.bib"])

    def test_nested_import_uses_active_directory_and_not_sibling_basename(self):
        self.write(**{
            "main.tex": r"\documentclass{article}\usepackage{import}\begin{document}"
                        r"Section~\ref{sec:nested}.\import{chapters/}{intro/body}\end{document}",
            "chapters/intro/body.tex": "\\subinputfrom{exp/}% the second part is on the next line\n{sample}\n",
            "chapters/exp/sample.tex": "\\input{result}\n",
            "chapters/exp/result.tex": "\\section{Actual experiment}\\label{sec:nested}\n",
            "chapters/intro/exp/result.tex": "\\section{Other draft}\\label{sec:nested}\n",
        })
        record, text = self.build()
        self.assertIn("Actual experiment", text)
        self.assertEqual(record["source_index"]["definitions"]["label"].get("sec:nested"),
                         [{"file": "chapters/exp/result.tex", "line": 1}])
        self.assertFalse(record["source_index"]["advisory"])

    def test_biber_receipt_can_use_a_matching_supplied_bbl(self):
        env = environment()
        if not shutil.which("biber", path=env.get("PATH")):
            self.skipTest("Biber and biblatex are needed to create this real version-matched fixture.")
        doc = (r"\documentclass{article}\usepackage[backend=biber]{biblatex}\addbibresource{procedure.bib}"
               r"\begin{document}Note~\cite{rule}.\printbibliography\end{document}")
        self.write(**{"main.tex": doc, "procedure.bib":
                   "@misc{rule,title={Archived spectral procedure},author={{Physics Desk}},year={2026}}"})
        supplied = self.root / "producer"
        shutil.copytree(self.paper, supplied)
        for command in (["pdflatex", "-no-shell-escape", "-halt-on-error", "main.tex"], ["biber", "main"]):
            program = shutil.which(command[0], path=env["PATH"])
            subprocess.run([program, *command[1:]], cwd=supplied, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           check=True, timeout=100)
        shutil.copyfile(supplied / "main.bbl", self.paper / "main.bbl")
        (self.paper / "procedure.bib").unlink()
        record, text = self.build()
        self.assertIn("Archived spectral procedure", text)
        self.assertIn("[1]", text)
        self.assertEqual(record["bibliography"]["mode"], "supplied-bbl")


if __name__ == "__main__":
    unittest.main()
