import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from demo import ROOT, SKILL

sys.path.insert(0, str(Path(os.environ.get("WRITING_REVIEW_SKILL", SKILL)) / "scripts"))
from handoff import ManualReview, check_quantity, locate


RECORD = ROOT / "tests/fixtures/cell-evidence"


def pdf(value, box=None):
    point = {"path": "optical-record.pdf", "page": 1, "quote": value}
    if box is not None:
        point["bbox"] = box
    return point


def csv_point(value, column="After (mV)", key="L-17", name="readings.csv"):
    return {"path": name, "cell": {"key_column": "Specimen", "key": key, "column": column}, "quote": value}


class CellEvidence(unittest.TestCase):
    def test_pdf_words_must_be_in_the_selected_cell(self):
        box = [302, 114, 334, 130]
        self.assertEqual(locate(RECORD, pdf("7.70", box)), "7.70")
        with self.assertRaisesRegex(ValueError, "Excerpt"):
            locate(RECORD, pdf("8.10", box))
        with self.assertRaises(ManualReview):
            locate(RECORD, pdf("7.70"))
        self.assertEqual(locate(RECORD, pdf("Two independent runs.")), "Two independent runs.")

    def test_partial_words_and_empty_or_multi_value_regions_remain_open(self):
        for box in ([311, 164, 341, 180], [275, 204, 300, 209], [168, 114, 334, 130]):
            with self.subTest(box=box), self.assertRaises(ManualReview):
                locate(RECORD, pdf("7.70", box))
        for box in ([4, 2, 3, 5], [True, 1, 5, 7], [0, 1, float("nan"), 7], [1.0, 2, 8]):
            with self.subTest(box=box), self.assertRaises(ValueError):
                locate(RECORD, pdf("7.70", box))
        with patch("shutil.which", return_value=None), self.assertRaises(ManualReview):
            locate(RECORD, pdf("7.70", [302, 114, 334, 130]))

    def test_source_and_target_use_the_column_key_and_recorded_precision(self):
        self.assertEqual(locate(RECORD, csv_point("7.70")), "7.70")
        for value in ("8.10", "7.7"):
            with self.assertRaisesRegex(ValueError, "Excerpt"):
                locate(RECORD, {**csv_point(value), "lines": [2, 2]})
        with self.assertRaisesRegex(ValueError, "line"):
            locate(RECORD, {**csv_point("7.70"), "lines": [3, 3]})
        with self.assertRaisesRegex(ValueError, "column"):
            locate(RECORD, csv_point("7.70", "Before (V)"))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "note.tex").write_text("-0.40\n+0.40\n", encoding="utf-8")
            check = {
                "operation": "difference",
                "inputs": [pdf("7.70", [302, 114, 334, 130]), csv_point("8.10", "Before (mV)")],
                "target": {"path": "note.tex", "lines": [1, 1], "quote": "-0.40"},
            }
            check_quantity(check, RECORD, out)
            check["target"].update(lines=[2, 2], quote="+0.40")
            with self.assertRaisesRegex(ValueError, "source values"):
                check_quantity(check, RECORD, out)

    def test_delimiters_multiline_keys_and_nonunique_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f = root / "readings.csv"
            f.write_bytes(b'\xef\xbb\xbfSpecimen,Before (mV),After (mV)\r\n"L,17\nrepeat",9.0,7.70\r\n')
            point = csv_point("7.70", key="L,17\nrepeat")
            self.assertEqual(locate(root, {**point, "lines": [2, 3]}), "7.70")
            with f.open("a", encoding="utf-8", newline="") as out:
                out.write('"L,17\nrepeat",10.0,7.70\n')
            with self.assertRaises(ManualReview):
                locate(root, point)
            f.write_text("Specimen,After (mV),After (mV)\nL-17,7.70,8.10\n", encoding="utf-8")
            with self.assertRaises(ManualReview):
                locate(root, csv_point("7.70"))
            tsv = root / "series.tsv"
            tsv.write_text("Specimen\tAfter (mV)\nL-17\t+7.70\n", encoding="utf-8")
            self.assertEqual(locate(root, csv_point("+7.70", name=tsv.name)), "+7.70")

    def test_scan_stays_open_and_locator_kinds_cannot_be_mixed(self):
        inputs = ROOT / "docs/reports/multimodal/source"
        with self.assertRaises(ManualReview):
            locate(inputs, {"path": "run-sheet.pdf", "page": 1, "bbox": [5, 5, 100, 60], "quote": "5.80"})
        with self.assertRaises(ValueError):
            locate(RECORD, {**csv_point("7.70"), "page": 1})
        with self.assertRaises(ValueError):
            locate(RECORD, {"path": "readings.csv", "lines": [2, 2], "bbox": [1, 1, 10, 10], "quote": "7.70"})

    def test_numeric_csv_line_and_detached_signs_need_disposition(self):
        old = {"path": "readings.csv", "lines": [2, 2], "quote": "7.70"}
        self.assertEqual(locate(RECORD, old), "7.70")
        with self.assertRaises(ManualReview):
            locate(RECORD, old, require_cells=True)
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for expression in ("- 7.70", "(7.70)", "±7.70"):
                with self.subTest(expression=expression):
                    (folder / "readings.csv").write_text(
                        "Specimen,After (mV)\nL-17," + expression + "\n", encoding="utf-8"
                    )
                    with self.assertRaises(ManualReview):
                        locate(folder, csv_point("7.70"))
