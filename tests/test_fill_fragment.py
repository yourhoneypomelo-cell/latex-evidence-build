import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from demo import SKILL, environment


class TestFragmentFromMaterials(unittest.TestCase):
    def run_case(self, task, template, table=None, objects="", bib="", expected=0):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "task.md").write_text(task, encoding="utf-8")
            (folder / "template.txt").write_text(template, encoding="utf-8")
            (folder / "main.tex").write_text(objects, encoding="utf-8")
            if table:
                (folder / "source.tsv").write_bytes(table.encode())
            if bib:
                (folder / "refs.bib").write_text(bib, encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", str(SKILL / "scripts/fill_fragment.py")], cwd=folder,
                                 env=environment(), capture_output=True, timeout=15)
            self.assertEqual(run.returncode, expected, run.stderr.decode("utf-8", errors="replace") or run.stdout)
            return json.loads(run.stdout)

    def test_copy_preserves_order_key_and_precision(self):
        result = self.run_case("For head G-18 copy the gain reading. Cite the receiver register.",
                               r"\Gain{unit}{printed value}{head ID}{table label}",
                               "Head\tGain (dB)\nG-81\t+1.10\nG-18\t-0.030\n",
                               r"\caption{Receiver register}\label{tab:x}")
        self.assertEqual(result["tex"], r"\Gain{dB}{-0.030}{G-18}{tab:x}")
        self.assertEqual(result["inputs"][0]["cell"]["key"], "G-18")

    def test_explicit_order_and_source_match(self):
        result = self.run_case("For switch SW-5 report cold minus hot. Use two decimal places. Cite the thermal record.",
                               r"\Loss{switch ID}{unit}{value}{label}",
                               "Switch\tHot (K)\tCold (K)\nSW-5\t16.25\t14.10\n",
                               r"\caption{Thermal record}\label{tab:q}")
        self.assertEqual(result["tex"], r"\Loss{SW-5}{K}{-2.15}{tab:q}")

    def test_abstains_on_unclear_operation_or_tied_captions(self):
        self.assertEqual(self.run_case("For SW-5 compare hot and cold. Cite the thermal record.",
                                       r"\Loss{switch ID}{value}{unit}{label}",
                                       "Switch\tHot (K)\tCold (K)\nSW-5\t16.2\t14.1\n",
                                       r"\caption{Thermal record}\label{tab:q}", expected=1)["status"], "manual_review")
        self.assertEqual(self.run_case("Refer to the throughput table.", r"\ref{label}", objects=
                                       r"\caption{Throughput by day}\label{tab:a}\caption{Throughput by run}\label{tab:b}",
                                       expected=1)["status"], "manual_review")

    def test_reads_authors_title_and_year_and_refuses_unknown_slots(self):
        b = "@misc{old, author={Ng and Cook},title={Gauge calibration},year={2018}}\n" + \
            "@misc{new, author={Ng and Cook},title={Revised gauge calibration},year={2022}}"
        self.assertEqual(self.run_case("Cite the revised 2022 gauge calibration by Ng and Cook.",
                                       r"\cite{key}", bib=b)["tex"], r"\cite{new}")
        self.assertEqual(self.run_case("For G-18 copy the gain.", r"\Gain{invent a mechanism}",
                                       "Head\tGain (dB)\nG-18\t+0.10\n", expected=1)["status"], "manual_review")

    def test_cite_a_table_uses_the_real_label_and_required_rounding_stays_open(self):
        self.assertEqual(self.run_case("Cite the table of phase delays.", r"\UseRef{label}",
                                       objects=r"\caption{Phase delays}\label{tab:t}")["tex"], r"\UseRef{tab:t}")
        result = self.run_case("For X-7 give hot minus cold, rounded to two decimals.",
                               r"\Value{sample ID}{number}{unit}",
                               "Sample\tHot (K)\tCold (K)\nX-7\t12.115\t12.100\n", expected=1)
        self.assertIn("round", result["reason"])
