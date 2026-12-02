"""Unit tests for v5.0 capabilities: deliver.py, multi-error root-cause census, bilingual/writing checks, quadrature math, permissions, and anti-mock-case isolation."""

import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "submission/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "ops"))

import proof_contract
import handoff
from package_skill import pack


def _tex_env():
    env = dict(os.environ)
    tex_txt = ROOT / ".tmp/tex-bin.txt"
    poppler_dir = Path(r"C:\Users\YourH\.volit\tools\poppler\bin")
    parts = []
    if poppler_dir.is_dir():
        parts.append(str(poppler_dir))
    if tex_txt.is_file():
        tb = tex_txt.read_text(encoding="utf-8").strip()
        if tb and Path(tb).is_dir():
            parts.append(tb)
    if parts:
        env["PATH"] = os.pathsep.join(parts) + os.pathsep + env.get("PATH", "")
    return env


class TestV5Upgrades(unittest.TestCase):
    def test_deliver_init_readonly_and_finalize(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            inp = base / "input"
            proj = inp / "paper"
            proj.mkdir(parents=True)
            (inp / "case.json").write_text(json.dumps({
                "case_id": "V5-DELIVER-01",
                "output_contract": ["case_id", "status", "editable_project", "main_tex", "pdf", "summary"],
            }), encoding="utf-8")
            (proj / "mini.cls").write_text(
                "\\NeedsTeXFormat{LaTeX2e}\n\\ProvidesClass{mini}[2026/01/01]\n\\LoadClass{article}\n"
                "\\def\\m@kw{}\n\\newcommand\\keywords[1]{\\def\\m@kw{#1}}\n"
                "\\newcommand\\checkkw{\\ifx\\m@kw\\@empty\\ClassError{mini}{Mandatory \\string\\keywords\\space is empty}{}\\fi}\n",
                encoding="utf-8",
            )
            tex_file = proj / "main.tex"
            tex_file.write_text(
                "\\documentclass{mini}\n\\keywords{alpha, beta}\n\\begin{document}\nHello world.\n\\end{document}\n",
                encoding="utf-8",
            )
            # Make input source read-only to test read-only /input mount handling
            os.chmod(tex_file, stat.S_IREAD)
            work = base / "work"
            out = base / "output"
            try:
                r_init = subprocess.run(
                    [sys.executable, "-B", str(SCRIPTS / "deliver.py"), "init",
                     "--case", str(inp / "case.json"), "--input", str(inp),
                     "--work", str(work), "--out", str(out)],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(r_init.returncode, 0, r_init.stderr)
                init_data = json.loads(r_init.stdout)
                self.assertTrue(init_data["skeleton_result_written"])
                self.assertEqual(init_data["project"], "paper")
                self.assertTrue(any(m["macro"] == "\\keywords" for m in init_data["mandatory_class_macros"]))
                # Verify work copy is writable despite read-only /input
                work_tex = work / "paper/main.tex"
                work_tex.write_text(work_tex.read_text(encoding="utf-8").replace("Hello", "Updated"), encoding="utf-8")
                # Verify skeleton result.json is valid partial
                skel = json.loads((out / "result.json").read_text(encoding="utf-8"))
                self.assertEqual(skel["case_id"], "V5-DELIVER-01")
                self.assertEqual(skel["status"], "partial")
                self.assertIn("missing_materials", skel["uncertainty"])
                self.assertIn("run_failures", skel["uncertainty"])

                # Build cleanly with pdflatex if available, else mock build dir
                env = _tex_env()
                r_build = subprocess.run(
                    [sys.executable, "-B", str(SCRIPTS / "texbuild.py"),
                     "--project", str(work / "paper"), "--out", str(work / "build")],
                    capture_output=True, text=True, env=env, timeout=60,
                )
                self.assertEqual(r_build.returncode, 0, r_build.stdout + r_build.stderr)
                # Write final result.json
                (out / "result.json").write_text(json.dumps({
                    "case_id": "V5-DELIVER-01",
                    "status": "completed",
                    "editable_project": "paper",
                    "main_tex": "paper/main.tex",
                    "pdf": "build/manuscript.pdf",
                    "sources": [{"claim": "Updated greeting", "source": "case.json:1", "target": "paper/main.tex:4"}],
                    "uncertainty": {
                        "missing_materials": [],
                        "conflicts_needing_human_confirmation": [],
                        "undeterminable": [],
                        "run_failures": [],
                    },
                    "change_records": ["Updated body greeting.", "changes.diff"],
                    "summary": "Compiled cleanly.",
                }), encoding="utf-8")
                r_fin = subprocess.run(
                    [sys.executable, "-B", str(SCRIPTS / "deliver.py"), "finalize",
                     "--case", str(inp / "case.json"), "--input", str(inp),
                     "--work", str(work), "--out", str(out)],
                    capture_output=True, text=True, env=env, timeout=60,
                )
                self.assertEqual(r_fin.returncode, 0, r_fin.stdout + r_fin.stderr)
                fin_data = json.loads(r_fin.stdout)
                self.assertEqual(fin_data["diff_changed_files"], 1)
                self.assertIn("-Hello world.", (out / "changes.diff").read_text(encoding="utf-8"))
                self.assertTrue((out / "build/reproducibility.md").is_file())
                self.assertEqual(fin_data["handoff"]["status"], "checked")
            finally:
                os.chmod(tex_file, stat.S_IREAD | stat.S_IWRITE)

    def test_texbuild_multi_error_root_cause_census(self):
        env = _tex_env()
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "reqcls.cls").write_text(
                "\\NeedsTeXFormat{LaTeX2e}\n\\ProvidesClass{reqcls}[2026/01/01]\n\\LoadClass{article}\n"
                "\\def\\r@kw{}\n\\newcommand\\keywords[1]{\\def\\r@kw{#1}}\n"
                "\\let\\oldmt\\maketitle\\renewcommand\\maketitle{\\ifx\\r@kw\\@empty"
                "\\ClassError{reqcls}{Mandatory \\string\\keywords\\space is empty}{}\\fi\\oldmt}\n",
                encoding="utf-8",
            )
            (proj / "refs.bib").write_text(
                "@article{Smith2025alpha,\n  author={A. Smith},\n  title={Demo},\n  journal={J. Demo},\n  year={2025}\n}\n",
                encoding="utf-8",
            )
            (proj / "main.tex").write_text(
                "\\documentclass{reqcls}\n"
                "\\usepackage{hyperref}\n"
                "\\usepackage{amsmath}\n"
                "\\title{Broken}\n\\author{Test}\n\\keywords{}\n"
                "\\begin{document}\n\\maketitle\n"
                "See Table~\\ref{tab:res} and \\cite{smith2025}.\n"
                "\\begin{table}[h]\n\\caption{T}\\label{tab:results}\n"
                "\\resizebox{\\textwidth}{!}{%\n"
                "\\begin{tabular}{lc}\nA & B & C \\\\\n1 & 2 & 3 \\\\\n\\end{tabular}}\n"
                "\\end{table}\n"
                "\\bibliographystyle{plain}\n\\bibliography{refs}\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            out = Path(tmp) / "build"
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "texbuild.py"),
                 "--project", str(proj), "--engine", "pdflatex", "--out", str(out)],
                capture_output=True, text=True, env=env, timeout=60,
            )
            self.assertEqual(r.returncode, 2)
            report = json.loads((out / "build.json").read_text(encoding="utf-8"))
            census = report.get("root_cause_census") or []
            cats = {c["category"] for c in census}
            self.assertIn("template_mandatory_field", cats)
            self.assertIn("scaled_table_or_missing_graphics", cats)
            self.assertIn("table_column_mismatch", cats)
            self.assertIn("undefined_reference", cats)
            self.assertIn("undefined_citation", cats)
            self.assertIn("package_order", cats)
            ref_item = next(c for c in census if c["category"] == "undefined_reference")
            self.assertIn("tab:results", ref_item["fix"])
            cite_item = next(c for c in census if c["category"] == "undefined_citation")
            self.assertIn("Smith2025alpha", cite_item["fix"])

    def test_quadrature_and_percentage_findings(self):
        bad_quad = (
            r"\begin{align}"
            r"\sigma_R &= \sqrt{\left(\frac{0.34\,\mathrm{K}}{2.40\,\mathrm{W}}\right)^2 "
            r"+ \left(\frac{90.00\,\mathrm{K}\cdot 0.027\,\mathrm{W}}{(2.40\,\mathrm{W})^2}\right)^2}\\"
            r"&\approx 0.35\,\mathrm{K/W}."
            r"\end{align}"
        )
        hits = list(proof_contract.quadrature_and_pct_findings(bad_quad))
        self.assertTrue(hits, "Must catch hallucinated quadrature 0.35 vs 0.445")
        good_quad = bad_quad.replace("0.35", "0.44")
        self.assertEqual(list(proof_contract.quadrature_and_pct_findings(good_quad)), [])

        bad_pct = r"\[\Delta X = \frac{71.85 - 62.55}{62.55} \approx 18.2\%\]"
        self.assertTrue(list(proof_contract.quadrature_and_pct_findings(bad_pct)))
        good_pct = r"\[\Delta X = \frac{71.85 - 62.55}{62.55} \approx 14.9\%\]"
        self.assertEqual(list(proof_contract.quadrature_and_pct_findings(good_pct)), [])

    def test_package_order_and_bilingual_writing_findings(self):
        bad_preamble = (
            "\\documentclass{article}\n\\usepackage{hyperref}\n\\usepackage{amsmath}\n"
            "\\usepackage{natbib}\n\\usepackage{biblatex}\n\\begin{document}\nHi\n\\end{document}\n"
        )
        pnotes = list(proof_contract.package_order_findings(bad_preamble))
        self.assertTrue(any("hyperref is loaded before amsmath" in n for n in pnotes))
        self.assertTrue(any("natbib and biblatex" in n for n in pnotes))

        bilingual_mismatch = (
            "\\cnabstract{催化剂A转化率为62.55\\%，催化剂B为71.85\\%，相对提高14.2\\%。}\n"
            "\\begin{document}\n"
            "\\begin{abstract}Catalyst A reaches 62.55\\% and B reaches 71.85\\%, a relative gain of 14.9\\%.\\end{abstract}\n"
            "\\end{document}\n"
        )
        notes, metrics = proof_contract.writing_and_bilingual_findings(
            "English abstract at most 10 words; Chinese abstract at most 120 characters.",
            bilingual_mismatch,
        )
        self.assertTrue(any("exceeding the 10-word limit" in n for n in notes))
        self.assertTrue(any("Bilingual EN/ZH abstract numeric parity mismatch" in n for n in notes))
        self.assertGreater(metrics["english_abstract_words"], 10)

        bilingual_ok = bilingual_mismatch.replace("14.2", "14.9")
        notes_ok, _ = proof_contract.writing_and_bilingual_findings(
            "English abstract at most 120 words; Chinese abstract at most 200 characters.",
            bilingual_ok,
        )
        self.assertEqual(notes_ok, [])

    def test_handoff_four_part_uncertainty_advisory(self):
        case = {"case_id": "U1", "output_contract": ["case_id", "status", "summary"]}
        good_res = {
            "case_id": "U1",
            "status": "completed",
            "sources": [{"claim": "x", "source": "a.csv:2", "target": "m.tex:3"}],
            "uncertainty": {
                "missing_materials": ["TOF density absent"],
                "conflicts_needing_human_confirmation": [],
                "undeterminable": [],
                "run_failures": [],
            },
            "change_records": ["Updated Table 1", "changes.diff"],
            "summary": "Abstained from TOF because active-site density was not supplied.",
        }
        self.assertEqual(handoff._provenance_advisory(case, good_res), [])
        empty_buckets = dict(good_res, uncertainty={
            "missing_materials": [], "conflicts_needing_human_confirmation": [],
            "undeterminable": [], "run_failures": [],
        })
        adv = handoff._provenance_advisory(case, empty_buckets)
        self.assertTrue(any("all four 'uncertainty' buckets are empty" in a for a in adv))

    def test_source_audit_scan_and_verify_and_v6_proof_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            inp = base / "input"
            (inp / "materials").mkdir(parents=True)
            (inp / "paper").mkdir(parents=True)
            (inp / "case.json").write_text(json.dumps({"case_id": "SA-01", "constraints": {"max_pages": 1}}), encoding="utf-8")
            (inp / "materials/data.csv").write_text(
                "grp,rep,val\nX,1,10.0\nX,2,12.0\nX,3,14.0\nY,1,20.0\nY,2,22.0\nY,3,24.0\n",
                encoding="utf-8",
            )
            (inp / "materials/notes.md").write_text(
                "Each group had five replicates (n = 5).\nActivation energy was not determined.\n",
                encoding="utf-8",
            )
            (inp / "paper/tpl.cls").write_text("\\ProvidesClass{tpl}\n\\LoadClass{article}\n", encoding="utf-8")
            (inp / "paper/refs.bib").write_text(
                "@article{Doe2025,\n  author={J. Doe},\n  title={A & B},\n  year={2025}\n}\n",
                encoding="utf-8",
            )
            work = base / "work"
            r = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "source_audit.py"), "scan",
                 "--input", str(inp), "--work", str(work)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            scanned = json.loads(r.stdout)
            gx = scanned["csv_stats"]["materials/data.csv"]["groups"]["X"]["stats"]["val"]
            self.assertEqual(gx["mean_2dp"], "12.00")
            self.assertEqual(gx["sample_sd_2dp"], "2.00")
            kinds = {c["kind"] for c in scanned["conflicts_and_cues"]}
            self.assertIn("replicate_count_conflict", kinds)
            self.assertIn("missing_material_cue", kinds)
            self.assertTrue(any("unescaped '&'" in i for i in scanned["bib_audits"]["paper/refs.bib"]["issues"]))

            # Verify detects modified .cls and bad source line number
            out_proj = base / "out_paper"
            shutil.copytree(inp / "paper", out_proj)
            (out_proj / "tpl.cls").write_text("\\ProvidesClass{tpl}\n% tampered\n\\LoadClass{article}\n", encoding="utf-8")
            res_p = base / "result.json"
            res_p.write_text(json.dumps({
                "sources": [{"claim": "x", "source": "materials/data.csv:999", "target": "main.tex:1"}]
            }), encoding="utf-8")
            rv = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "source_audit.py"), "verify",
                 "--input", str(inp), "--project", str(out_proj), "--result", str(res_p)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(rv.returncode, 2)
            vdata = json.loads(rv.stdout)
            self.assertTrue(any("SHA-256 mismatch" in i for i in vdata["issues"]))
            self.assertTrue(any("only has 7 lines" in i for i in vdata["issues"]))

        # Unreferenced label check
        unref_tex = "\\begin{document}\n\\section{S}\n\\begin{equation}\\label{eq:orphan}x=1\\end{equation}\n\\end{document}"
        self.assertTrue(list(proof_contract.unreferenced_label_findings(unref_tex)))
        ref_tex = unref_tex.replace("\\end{document}", "See \\eqref{eq:orphan}.\n\\end{document}")
        self.assertEqual(list(proof_contract.unreferenced_label_findings(ref_tex)), [])

        # biblatex + bibliographystyle hygiene check
        bad_bib = "\\usepackage{biblatex}\\bibliographystyle{plain}\\begin{document}\\end{document}"
        self.assertTrue(list(proof_contract.natbib_biblatex_hygiene_findings(bad_bib)))

    def test_submission_package_hygiene_and_no_mock_case_leak(self):
        sub = ROOT / "submission"
        zbytes = pack(sub)
        self.assertLess(len(zbytes), 2_000_000)
        files = [p for p in sub.rglob("*") if p.is_file()]
        self.assertLessEqual(len(files), 50)
        forbidden = re.compile(r"MOCK-W13|mock-case|jcr\.cls|Li2024ceria|cpk_[A-Za-z0-9_-]{16,}")
        for f in files:
            txt = f.read_text(encoding="utf-8")
            self.assertIsNone(forbidden.search(txt), f"Forbidden mock-case or secret marker found in {f}")


if __name__ == "__main__":
    unittest.main()
