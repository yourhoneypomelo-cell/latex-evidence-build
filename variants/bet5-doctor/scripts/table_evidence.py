"""Read a cited delimited field or complete Poppler words inside a PDF region."""

import csv
from contextlib import contextmanager
from functools import lru_cache
import math
import re
import shutil
import subprocess
from xml.etree import ElementTree


class ManualReview(ValueError):
    pass


NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[Ee][+-]?\d+)?")
CELL_NUMBER = re.compile(r"(?<!\d)[+-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)(?:[Ee][+-]?\d+)?")


def check_scalar_text(text, filename):
    text = text.replace("\N{MINUS SIGN}", "-")
    if len(CELL_NUMBER.findall(text)) > 1:
        raise ManualReview(f"Several numeric tokens occur in the selected cell in {filename}.")
    if re.search(r"(?:[+-]\s+|[±(]\s*)[+\-]?(?:\d|\.\d)", text):
        raise ManualReview(f"The sign, parentheses or uncertainty need interpretation in {filename}.")


@contextmanager
def open_table(path):
    """Yield the header and a stream of records with inclusive physical line numbers."""
    delimiter = {".csv": ",", ".tsv": "\t"}.get(path.suffix.lower())
    if not delimiter:
        raise ValueError("A named cell requires a CSV or TSV source.")
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, delimiter=delimiter, strict=True)
            header = next(reader, [])

            def records():
                last = reader.line_num
                for row in reader:
                    first, last = last + 1, reader.line_num
                    if not row:
                        continue
                    if len(row) != len(header):
                        raise ManualReview(f"Ragged record on line {first} of {path.name}. Inspect the table.")
                    yield row, [first, last]

            yield header, records()
    except csv.Error as exc:
        raise ManualReview(f"Unresolved delimited table in {path.name}: {exc}") from exc


def column_index(header, label, filename):
    count = header.count(label)
    if not count:
        raise ValueError(f"Missing column {label!r} in {filename}.")
    if count != 1:
        raise ManualReview(f"Ambiguous column {label!r} in {filename}.")
    return header.index(label)


def csv_cell(path, selector, lines=None):
    keys = {"key_column", "key", "column"}
    if not isinstance(selector, dict) or set(selector) != keys or any(
            not isinstance(selector[k], str) or not selector[k].strip() for k in keys):
        raise ValueError("cell requires nonempty key_column, key and column strings.")
    if lines is not None and (not isinstance(lines, list) or len(lines) != 2 or
                              any(type(n) is not int for n in lines) or not 1 <= lines[0] <= lines[1]):
        raise ValueError("Invalid line range for the selected cell.")
    found = None
    with open_table(path) as (header, records):
        key_index = column_index(header, selector["key_column"], path.name)
        value_index = column_index(header, selector["column"], path.name)
        for row, span in records:
            if row[key_index] == selector["key"]:
                if found is not None:
                    raise ManualReview(f"Repeated row key {selector['key']!r} in {path.name}.")
                found = row[value_index], span
    if found is None:
        raise ValueError(f"Missing row key {selector['key']!r} in {path.name}.")
    if lines is not None and found[1] != lines:
        raise ValueError(f"The selected record in {path.name} occupies lines {found[1]}, not {lines}.")
    return found[0]


@lru_cache(maxsize=16)
def _page_words(path, page, stat_signature):
    # The file's change metadata is part of the key when several ledger items use this page.
    args = ["pdftotext", "-f", str(page), "-l", str(page), "-cropbox", "-r", "72", "-bbox-layout",
            "-enc", "UTF-8", str(path), "-"]
    run = subprocess.run(args, capture_output=True, timeout=20)
    if run.returncode:
        raise ManualReview(f"Cannot read word coordinates for page {page} of {path.name}. Inspect the page.")
    try:
        element = ElementTree.fromstring(run.stdout).find(".//{*}page")
        if element is None:
            raise ValueError
        words = []
        for word in element.findall(".//{*}word"):
            box = tuple(float(word.attrib[k]) for k in ("xMin", "yMin", "xMax", "yMax"))
            if not all(map(math.isfinite, box)):
                raise ValueError
            words.append(("".join(word.itertext()), box))
        return words
    except (ElementTree.ParseError, KeyError, ValueError) as exc:
        raise ManualReview(f"Unreadable word geometry for page {page} of {path.name}.") from exc


def region_text(path, page, box, numeric):
    if (not isinstance(box, list) or len(box) != 4 or
            any(type(n) not in (int, float) or type(n) is float and not math.isfinite(n) for n in box) or
            not (0 <= box[0] < box[2] and 0 <= box[1] < box[3])):
        raise ValueError("bbox requires four finite point coordinates [left, top, right, bottom] of a positive region.")
    if not shutil.which("pdftotext"):
        raise ManualReview("PDF word coordinates are unavailable. Inspect the cited source region visually.")
    stat = path.stat()
    words = _page_words(path, page, (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino))
    left, top, right, bottom = box
    selected = []
    for text, (x0, y0, x1, y1) in words:
        if x1 <= left or x0 >= right or y1 <= top or y0 >= bottom:
            continue
        if x0 < left or y0 < top or x1 > right or y1 > bottom:
            raise ManualReview(f"The region cuts through a word on page {page} of {path.name}. Inspect or refine the box.")
        selected.append(text)
    if not selected:
        raise ManualReview(f"No complete text in the cited region on page {page} of {path.name}. Inspect the original.")
    text = " ".join(selected).replace("\N{MINUS SIGN}", "-")
    if numeric:
        check_scalar_text(text, path.name)
        for label, (x0, y0, x1, y1) in words:
            if (label in {"+", "-", "−", "±", "("} and y0 < bottom and y1 > top
                    and 0 <= left-x1 < y1-y0):
                raise ManualReview(f"The box may omit a nearby sign on page {page} of {path.name}.")
    return text
