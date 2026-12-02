import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from demo import ROOT, SKILL, environment, save


class PageReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.skill = Path(os.environ.get("WRITING_REVIEW_SKILL", SKILL))
        self.source = ROOT / "tests/fixtures/foil-review"
        self.out = self.root / "output"
        shutil.copytree(ROOT / "docs/reports/foil-review", self.out)
        self.pdf = self.out / "build/manuscript.pdf"
        self.directory = self.out / "visual"
        self.ledger = self.out / "source-map.json"
        self.review = self.directory / "review.json"

    def cli(self, script, *args):
        return subprocess.run([sys.executable, "-B", self.skill / "scripts" / script, *args], env=environment(),
                              capture_output=True, encoding="utf-8", timeout=75)

    def check_status(self, status, mode, *switches):
        proc = self.cli("handoff.py", "--case", self.source / "case.json", "--result", self.out / "result.json",
                        "--ledger", self.ledger, *switches)
        self.assertEqual(proc.returncode, {"checked": 0, "manual_review": 1, "invalid": 2}[status], proc.stdout + proc.stderr)
        record = json.loads(proc.stdout)
        self.assertEqual((record["status"], record["visual_review"]["status"]), (status, mode))

    def render(self):
        proc = self.cli("render_review.py", "--pdf", self.pdf, "--out", self.directory,
                        "--sources", self.source, "--source", "materials/readings.csv")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(self.review.read_bytes())
        self.assertEqual(data["pdf_sha256"], hashlib.sha256(self.pdf.read_bytes()).hexdigest())
        self.assertEqual(data["pages"][0]["outcome"], "pending")
        self.assertEqual(data["pages"][0]["observation"], "")
        ledger = json.loads(self.ledger.read_bytes())
        ledger["visual_review"] = "visual/review.json"
        save(self.ledger, ledger)
        return data

    def complete(self, data, outcome="pass"):
        data["pages"][0].update(outcome=outcome, observation="Fixture reviewer compared the named film table.")
        data["pages"][0]["sources"][0]["location"] = "rows 2 and 3"
        save(self.review, data)

    def test_absent_review_is_visible_and_strict_delivery_waits(self):
        self.check_status("checked", "not_recorded")
        self.check_status("manual_review", "not_recorded", "--require-visual")

    def test_review_captures_uncertainty_failure_and_complete_observations(self):
        data = self.render()
        self.check_status("manual_review", "incomplete", "--require-visual")
        self.complete(data, "uncertain")
        self.check_status("manual_review", "incomplete")
        self.complete(data, "fail")
        self.check_status("invalid", "rejected")
        self.complete(data)
        self.check_status("checked", "reviewed")
        data["pages"][0]["sources"][0]["sha256"] = "0" * 64
        save(self.review, data)
        self.check_status("invalid", "invalid")
        data["pages"][0]["sources"] = [{"path": "unavailable.txt", "location": "line 1"}]
        save(self.review, data)
        self.check_status("invalid", "invalid")

    def test_review_is_bound_to_the_actual_pdf_png_and_page_set(self):
        data = self.render()
        self.complete(data)
        row = data["pages"][0]
        for change in ({"page_count": 2}, {"pdf_sha256": "0"*64}, {"pages": [row, row]}):
            with self.subTest(change=list(change)):
                save(self.review, {**data, **change})
                self.check_status("invalid", "invalid")
        save(self.review, {**data, "pages": []})
        self.check_status("manual_review", "incomplete")
        save(self.review, data)
        image = self.directory / row["image"]
        image.write_bytes(image.read_bytes() + b"changed")
        self.check_status("invalid", "invalid")

    def test_matched_image_and_hash_from_a_different_pdf_cannot_sign_off_this_page(self):
        data = self.render()
        self.complete(data)
        alternative = self.root / "other-pages"
        run = self.cli("render_review.py", "--pdf", ROOT / "demo/output/build/manuscript.pdf", "--out", alternative)
        self.assertEqual(run.returncode, 0, run.stderr)
        other = json.loads((alternative / "review.json").read_bytes())["pages"][0]
        data["pages"][0]["image_sha256"] = other["image_sha256"]
        shutil.copyfile(alternative / other["image"], self.directory / other["image"])
        save(self.review, data)
        self.check_status("invalid", "invalid", "--require-visual")

