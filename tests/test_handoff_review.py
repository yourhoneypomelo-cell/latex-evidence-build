"""Functional controls using the same public command for the frozen and candidate releases."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from demo import ROOT, SKILL, save


class HandoffReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.inputs = self.root / "input"
        self.output = self.root / "output"
        self.inputs.mkdir()
        self.output.mkdir()
        self.source = self.inputs / "instrument.txt"
        self.target = self.output / "report.tex"
        self.source.write_text("18.6\n16.9\n", encoding="utf-8")
        self.target.write_text("18.6\n16.9\n+1.7\n", encoding="utf-8")
        self.case = {"case_id": "trial", "output_contract": {"required_fields": ["case_id", "status", "main_tex"]}}
        self.result = {"case_id": "trial", "status": "complete", "main_tex": "report.tex"}
        self.link = {"source": self.at("instrument.txt", 2, "16.9"), "target": self.at("report.tex", 2, "16.9")}
        self.ledger = {"artifacts": ["report.tex"], "links": [self.link]}

    @staticmethod
    def at(filename, line, quote):
        return {"path": filename, "lines": [line, line], "quote": quote}

    def check(self, expected):
        save(self.inputs / "case.json", self.case)
        save(self.output / "result.json", self.result)
        save(self.output / "source-map.json", self.ledger)
        skill = Path(os.environ.get("WRITING_REVIEW_SKILL", SKILL))
        cmd = [sys.executable, "-B", str(skill / "scripts/handoff.py"), "--case", str(self.inputs / "case.json"),
               "--result", str(self.output / "result.json"), "--ledger", str(self.output / "source-map.json")]
        proc = subprocess.run(cmd, capture_output=True, encoding="utf-8", timeout=30,
                              env=dict(os.environ, PYTHONUTF8="1"))
        self.assertIn(proc.returncode, (0, 1, 2), proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["status"], expected, report)
        self.assertEqual(proc.returncode, {"checked": 0, "manual_review": 1, "invalid": 2}[expected])
        return report

    def test_paths_in_result_are_the_delivered_files(self):
        self.result["main_tex"] = "renamed.tex"
        self.check("invalid")

    def test_nested_custom_result_binds_its_actual_pdf_and_main(self):
        original = ROOT / "demo/output"
        for name in ("paper", "build"):
            shutil.copytree(original / name, self.output / name)
        self.case["output_contract"] = {"required_fields": ["case_id", "status", "deliverables"]}
        self.result = {"case_id": "trial", "status": "complete",
                       "deliverables": [{"file": "paper/main.tex"}, {"file": "build/manuscript.pdf"}]}
        self.ledger.update(artifacts=["paper/main.tex", "build/manuscript.pdf", "build/build.json"],
                           artifact_fields=["/deliverables/0/file", "/deliverables/1/file"],
                           build={"report": "build/build.json", "project": "paper"})
        self.check("checked")
        (self.output / "another.pdf").write_bytes((ROOT / "demo/before-build/manuscript.pdf").read_bytes())
        self.result["deliverables"][1]["file"] = "another.pdf"
        self.check("invalid")
        self.result["deliverables"][1]["file"] = "build/manuscript.pdf"
        self.result["deliverables"].append({"file": "another.pdf"})
        self.ledger["artifact_fields"].append("/deliverables/2/file")
        self.check("manual_review")
        self.ledger["build"]["pdf_field"] = "/deliverables/1/file"
        self.check("checked")

    def test_quote_cannot_match_inside_a_different_signed_number(self):
        for wrong in ("116.90", "-16.9", "16.900", "16.9e2"):
            with self.subTest(wrong=wrong):
                self.target.write_text(f"18.6\n{wrong}\n", encoding="utf-8")
                self.check("invalid")

    def test_instrument_json_retains_sign_precision_and_exponent(self):
        instrument = self.inputs / "readings.json"
        instrument.write_text('{"film": [16.90, -0.00, 1.690E+1]}', encoding="utf-8")
        self.target.write_text("16.90\n-0.00\n1.690E+1\n", encoding="utf-8")
        self.ledger["links"] = [
            {"source": {"path": instrument.name, "pointer": f"/film/{i}", "quote": token},
             "target": self.at("report.tex", i + 1, token)}
            for i, token in enumerate(("16.90", "-0.00", "1.690E+1"))]
        self.check("checked")

    def test_composed_schema_accepts_the_right_fields_and_enforces_enum(self):
        self.case["output_contract"] = {"$schema": "https://json-schema.org/draft/2020-12/schema",
                                        "$defs": {"state": {"properties": {"status": {"enum": ["complete"]}}}},
                                        "allOf": [{"$ref": "#/$defs/state"}, {"required": ["case_id", "status"]}]}
        import importlib.util
        if importlib.util.find_spec("jsonschema") is None:
            self.check("manual_review")
        else:
            self.check("checked")
            self.result["status"] = "unspecified"
            self.check("invalid")

    def test_unavailable_material_can_be_an_honest_partial(self):
        self.result.update(main_tex=None, status="partial", uncertainty=["Only the task card was delivered."])
        self.ledger = {"artifacts": [], "links": []}
        self.check("manual_review")
        self.result["status"] = "complete"
        self.check("invalid")

    def test_changed_manuscript_invalidates_retained_build_evidence(self):
        original_hash = hashlib.sha256(self.target.read_bytes()).hexdigest()
        pdf = self.output / "paper.pdf"
        pdf.write_bytes((ROOT / "demo/output/build/manuscript.pdf").read_bytes())
        self.result["pdf"] = pdf.name
        self.ledger["artifacts"].extend(["build.json", pdf.name])
        save(self.output / "build.json", {"status": "compiled", "main": "report.tex",
             "input_sha256": {"report.tex": original_hash}, "pdf": {"path": pdf.name,
             "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(), "bytes": pdf.stat().st_size}})
        self.check("checked")
        with self.target.open("a", encoding="utf-8") as out:
            out.write("A late change after compilation.\n")
        self.check("invalid")

    def test_signed_derivation_compares_the_output_to_its_source_values(self):
        sources = [self.at("instrument.txt", 1, "18.6"), self.at("instrument.txt", 2, "16.9")]
        check = {"operation": "difference", "inputs": sources, "target": self.at("report.tex", 3, "+1.7")}
        self.ledger["quantities"] = [check]
        self.check("checked")
        self.target.write_text("18.6\n16.9\n-1.7\n", encoding="utf-8")
        check["target"]["quote"] = "-1.7"
        self.check("invalid")

    def test_literal_copied_reading_retains_declared_precision(self):
        self.target.write_text("18.6\n16.9\n16.90\n", encoding="utf-8")
        self.ledger["quantities"] = [{"operation": "copy", "inputs": [self.at("instrument.txt", 2, "16.9")],
                                      "target": self.at("report.tex", 3, "16.90")}]
        self.check("invalid")


if __name__ == "__main__":
    unittest.main()
