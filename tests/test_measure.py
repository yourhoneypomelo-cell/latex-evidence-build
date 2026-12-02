import json
from decimal import Decimal
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from demo import SKILL, environment


class TestRequestedMeasurement(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)
        self.task = self.root / "task.md"
        self.task.write_text("Write the result for K-3.", encoding="utf-8")
        self.data = self.root / "bench.csv"
        self.data.write_text("Tag,Cold (mm),Warm (mm)\nK-30,4.35,4.10\nK-3,4.10,4.35\n", encoding="utf-8")

    def read(self, *flags, expected=0):
        proc = subprocess.run([sys.executable, "-B", str(SKILL / "scripts/measure.py"), self.data.name, *flags],
                              cwd=self.root, env=environment(), capture_output=True, timeout=20)
        self.assertEqual(proc.returncode, expected, proc.stderr.decode("utf-8", errors="replace"))
        return json.loads(proc.stdout)

    def test_project_arithmetic_uses_exact_literals_and_rejects_unsupported_expressions(self):
        cmd = [sys.executable, "-B", str(SKILL / "scripts/measure.py"), "--expression"]
        for expr, exact in [("(0.36 - 0.12) ÷ (2 × 0.03)", "4"), ("(9-5)+(13-11)", "6"),
                            ("1 / 3", "1/3"), ("0.7 - 0.8", "-1/10")]:
            proc = subprocess.run(cmd + [expr], cwd=self.root, env=environment(), capture_output=True, timeout=12)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["exact"], exact)
        for expr in ("1 / 0", "var(2)", "2 ** 6"):
            proc = subprocess.run(cmd + [expr], cwd=self.root, env=environment(), capture_output=True, timeout=12)
            self.assertNotEqual(proc.returncode, 0)
            self.assertNotIn("value", json.loads(proc.stdout))

    def test_scientific_helpers_preserve_trace_wrap_and_endpoint(self):
        expressions = ("eigmax(9,-4,3)", "eigmin(9,-4,3)", "wrap(-356,360)",
                       "inside(9,2,9)", "10^(-2)", "sq(3)+pow10(0)")
        args = [arg for value in expressions for arg in ("--expression", value)]
        response = self.derived(*args)
        self.assertEqual([float(row["decimal"]) for row in response["results"]],
                         [11, 1, 4, 0, .01, 10])
        self.assertEqual(self.derived("--expression", "3^(65)", expected=2)["status"], "invalid")

    def test_evidence_reader_exposes_math_macros_and_keyed_tables(self):
        (self.root / "main.tex").write_text(
            "\\documentclass{article}\n"
            "\\newcommand{\\Tref}{T_{\\mathrm{ref}}}\n"
            "\\begin{document}\\input{sections/part}\\end{document}\n",
            encoding="utf-8",
        )
        (self.root / "sections").mkdir()
        (self.root / "sections/part.tex").write_text("See \\(\\Tref\\).\n", encoding="utf-8")
        (self.root / "notes.txt").write_text("Use run P42 from signal.csv.\n", encoding="utf-8")
        (self.root / "signal.csv").write_text(
            "run,status,value_mV\nP4,draft,1.2\nP42,approved,3.5\n", encoding="utf-8"
        )
        results = self.derived("--emit", "evidence")["sources"]
        macros = results["main.tex"]["math_only_macros"]
        self.assertEqual(macros[0]["command"], r"\Tref")
        self.assertEqual(macros[0]["in_prose"], r"\(\Tref\)")
        sig = results["signal.csv"]
        self.assertEqual(sig["columns"], ["run", "status", "value_mV"])
        self.assertEqual(sig["row_count"], 2)
        self.assertEqual([r["run"] for r in sig["approved_rows"]], ["P42"])
        self.assertEqual([r["run"] for r in sig["rows_named_in_notes"]], ["P42"])

    def test_one_command_reads_requested_row_and_labels_both_directions(self):
        card = self.read()
        self.assertEqual(card["source"]["key"], "K-3")
        self.assertEqual(card["source"]["lines"], [3, 3])
        self.assertEqual(card["cells"]["Cold (mm)"], "4.10")
        actual = {(v["left"], v["right"]): v["value"] for v in card["calculations"]}
        self.assertEqual(actual, {("Warm (mm)", "Cold (mm)"): "+0.25", ("Cold (mm)", "Warm (mm)"): "-0.25"})

    def test_scientific_scalar_units_and_invalid_domains(self):
        for expr, value in [("20*log10(1.25)", 1.93820026016), ("atan_deg(1)", 45),
                            ("hypot(5,12)", 13), ("sqrt(0.16)", 0.4)]:
            out = self.derived("--expression",expr)
            self.assertAlmostEqual(float(out["decimal"]), value, places=8)
            self.assertIn("approximation",out["precision"])
        for expr in ("log10(0)", "sqrt(-4)", "hypot(1)", "sqrt(x)", "sqrt(1e999)"):
            self.assertEqual(self.derived("--expression",expr,expected=2)["status"], "invalid")
        batch = self.derived("--expression","fold(13,10)","--expression","wrap(-17,12)",
                             "--expression","inside(5,1,5)","--expression","median(1,7,3)")
        self.assertEqual([r["decimal"] for r in batch["results"]], ["3","7","0","3"])

    def derived(self, *args, expected=0):
        result = subprocess.run([sys.executable, "-B", str(SKILL / "scripts/measure.py"), *args],
                                cwd=self.root, env=environment(), capture_output=True, timeout=15)
        self.assertEqual(result.returncode, expected, result.stderr or result.stdout)
        return json.loads(result.stdout)

    def test_one_reading_used_twice_has_one_signed_sensitivity(self):
        result = self.derived("--expression", "(a*b-b) ÷ (a+1)", "--vary", "a", "3", "0.4",
                              "--vary", "b", "8", "0.6")
        self.assertEqual(Decimal(result["decimal"]), 4)
        self.assertEqual({k: Decimal(v) for k, v in result["sensitivities"].items()},
                         {"a": Decimal(1), "b": Decimal("0.5")})
        self.assertEqual(Decimal(result["variance"]), Decimal("0.25"))
        self.assertEqual(Decimal(result["standard_uncertainty"]), Decimal("0.5"))
        ratio = self.derived("--ratio", "a*b-b", "a+1", "--vary", "a", "3", "0.4", "--vary", "b", "8", "0.6")
        self.assertEqual(result["sensitivities"], ratio["sensitivities"])
        self.assertEqual(result["standard_uncertainty"], ratio["standard_uncertainty"])
        common = self.derived("--corrected-ratio", "A", "C", "D", "--quantity", "J", "--vary", "A", "7", "0.1",
                              "--vary", "C", "12", "0.1", "--vary", "D", "2", "0.1")
        self.assertEqual(Decimal(common["percent_estimate"]), 50)
        self.assertEqual(Decimal(common["sensitivities"]["D"]), Decimal("-0.05"))
        self.assertIn(r"J=(50.0\pm 1.2)\,\%", common["latex"])
        cancelled = self.derived("--expression", "a-a", "--vary", "a", "4", "2")
        self.assertEqual(Decimal(cancelled["standard_uncertainty"]), 0)
        for expression, args in [("a+c", []), ("a", ["--vary", "a", "1", "1"]), ("1 ÷ (a-a)", [])]:
            self.assertEqual(self.derived("--expression", expression, "--vary", "a", "3", "1",
                                          *args, expected=2)["status"], "invalid")

    def test_count_revisions_conserve_totals_and_cannot_respend_a_move(self):
        result = self.derived("--matrix", "3,2,0;1,0,4", "--move", "1", "2", "2", "2", "1",
                              "--drop", "2", "3", "2", "blur")
        self.assertEqual(result["matrix"], [[3, 1, 0], [1, 1, 2]])
        self.assertEqual(result["row_totals"], [4, 4])
        self.assertEqual(result["column_totals"], [4, 2, 2])
        self.assertEqual((result["original_total"], result["grand_total"], result["excluded"]),
                         (10, 8, {"blur": 2}))
        for args in [("--drop", "1", "3", "1", "blur"), ("--move", "0", "2", "1", "1", "1"),
                     ("--move", "1", "2", "2", "2", "1", "--drop", "2", "2", "1", "blur")]:
            self.assertEqual(self.derived("--matrix", "3,2,0;1,0,4", *args, expected=2)["status"], "invalid")

    def test_ratio_section_uses_existing_equation_and_method(self):
        (self.root / "entry.tex").write_text(r"\ref{eq:gain}\input{part}", encoding="utf8")
        (self.root / "part.tex").write_text(r"\begin{equation}1\label{eq:gain}\end{equation}", encoding="utf8")
        (self.root / "refs.tex").write_text(r"\bibitem{ac:w} Method AN-9, Eq. (3). \end{thebibliography}", encoding="utf8")
        args = ["--corrected-ratio", "X", "Y", "Z", "--quantity", "F", "--vary", "X", "7", "0.1",
                "--vary", "Y", "12", "0.1", "--vary", "Z", "2", "0.1", "--section-tex", "--method", "AN-9"]
        target = self.root / "published.tex"
        proc = subprocess.run([sys.executable, "-B", str(SKILL / "scripts/measure.py"), *args, "--write-tex", str(target)], cwd=self.root,
                              env=environment(), capture_output=True, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        source = proc.stdout.decode()
        self.assertIn(r"Eq.~(3) of \cite{ac:w}", source)
        self.assertIn(r"\begin{equation}\label{eq:gain}", source)
        self.assertIn(r"50.0\pm 1.2", source)
        previous = target.read_bytes()
        self.assertEqual(source.splitlines(), previous.decode("utf8").splitlines())
        self.assertEqual(self.derived(*args[:-1], "AN-90", "--write-tex", str(target), expected=2)["status"], "invalid")
        self.assertEqual(target.read_bytes(), previous)

    def test_latest_approved_revision_is_applied_once_per_original_batch(self):
        (self.root / "counts.csv").write_text("batch,truth,predicted,count\nb9,A,B,6\nb2,B,A,5\n", encoding="utf8")
        changes = self.root / "decisions.tsv"
        changes.write_text("ticket\tversion\tstatus\tbatch\tquantity\taction\n"
                           "x\t2\tapproved\tb9\t2\tset truth to B\n"
                           "x\t1\tapproved\tb9\t4\tset truth to B\n"
                           "x\t3\tdraft\tb9\t5\tset truth to B\n"
                           "y\t1\tapproved\tb2\t1\texclude for motion\n", encoding="utf8")
        result = self.derived("--review-counts", "A", "B")
        self.assertEqual(result["matrix"], [[0, 4], [4, 2]])
        self.assertEqual(result["active_versions"], {"x": 2, "y": 1})
        self.assertEqual(result["excluded"], {"motion": 1})
        self.assertEqual(len(result["largest_errors"]), 2)
        with changes.open("a", encoding="utf8") as f:
            f.write("z\t1\tapproved\tb9\t5\tset predicted to A\n")
        self.assertEqual(self.derived("--review-counts", "A", "B", expected=2)["status"], "invalid")

    def test_requested_operation_emits_ready_input_locators(self):
        value = self.read("--difference", "Warm (mm)", "Cold (mm)", "--unit", "mm")["calculations"][0]
        self.assertEqual((value["value"], value["unit"]), ("+0.25", "mm"))
        self.assertEqual([i["quote"] for i in value["inputs"]], ["4.35", "4.10"])
        self.assertEqual([i["cell"]["column"] for i in value["inputs"]], ["Warm (mm)", "Cold (mm)"])
        self.assertTrue(all(i["cell"]["key"] == "K-3" for i in value["inputs"]))
        self.assertEqual(self.read("--sum", "Cold (mm)", "Warm (mm)")["calculations"][0]["value"], "+8.45")
        self.assertEqual(self.read("--copy", "Cold (mm)")["calculations"][0]["value"], "4.10")

    def test_contrasting_ids_need_a_real_task_clause(self):
        self.task.write_text("K-30 is a check. Write the result for K-3.", encoding="utf-8")
        self.assertEqual(self.read(expected=1)["status"], "manual_review")
        self.assertEqual(self.read("--anchor", "result for K-3")["source"]["key"], "K-3")
        self.assertEqual(self.read("--anchor", "result for K-30", expected=1)["status"], "manual_review")
        self.task.write_text("只报告样品K-3的结果。", encoding="utf-8")
        self.assertEqual(self.read()["source"]["key"], "K-3")

    def test_ambiguous_or_missing_rows_and_incompatible_units_remain_open(self):
        with self.data.open("a", encoding="utf-8") as stream:
            stream.write("K-3,5.00,5.25\n")
        self.assertEqual(self.read(expected=1)["status"], "manual_review")
        self.task.write_text("Report K-300.", encoding="utf-8")
        self.assertEqual(self.read(expected=1)["status"], "manual_review")
        self.task.write_text("Report K-3.", encoding="utf-8")
        self.data.write_text("Tag,Cold (mm),Warm (cm)\nK-3,4.10,0.435\n", encoding="utf-8")
        self.assertEqual(self.read()["calculations"], [])
        self.assertEqual(self.read("--difference", "Warm (cm)", "Cold (mm)", expected=1)["status"], "manual_review")
        self.assertEqual(self.read("--copy", "Warm (cm)", "--unit", "mm", expected=1)["status"], "manual_review")

    def test_tsv_nonfirst_key_quoted_multiline_header_and_ambiguous_numeric_sign(self):
        self.data = self.root / "run.tsv"
        self.data.write_bytes(b'Note\tTag\tWarm (mm)\n"note\nline"\tK-3\t- 4.35\n')
        card = self.read("--key-column", "Tag")
        self.assertEqual(card["source"]["lines"], [2, 3])
        self.assertEqual(self.read("--key-column", "Tag", "--copy", "Warm (mm)", expected=1)["status"], "manual_review")

    def test_discovery_prefers_one_named_table_and_keeps_ambiguity_open(self):
        cli = [sys.executable, "-B", str(SKILL / "scripts/measure.py")]
        def run(expected):
            proc = subprocess.run(cli, cwd=self.root, env=environment(), capture_output=True, timeout=15)
            self.assertEqual(proc.returncode, expected)
            return json.loads(proc.stdout)
        self.assertEqual(run(0)["source"]["path"], "bench.csv")
        (self.root / "old-bench.csv").write_bytes(self.data.read_bytes())
        self.assertEqual(run(1)["status"], "manual_review")
        self.task.write_text("Report K-3 using old-bench.csv.", encoding="utf-8")
        self.assertEqual(run(0)["source"]["path"], "old-bench.csv")


if __name__ == "__main__":
    unittest.main()
