"""Check case identity, declared result fields, editable files and cited excerpts."""

import argparse
import json
import re
import shutil
import subprocess
import sys
from decimal import Decimal, DecimalException, Inexact, localcontext
from pathlib import Path

sys.dont_write_bytecode = True
from delivery import PARTIAL, inspect_delivery, load, member, pointer
from render_review import check_visual
from table_evidence import CELL_NUMBER, NUMBER, ManualReview, check_scalar_text, csv_cell, region_text


class NumberText(str):
    """Retain the precision and exponent spelling of a number in an instrument JSON."""


def json_text(value):
    if isinstance(value, NumberText):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(map(json_text, value)) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(k, ensure_ascii=False)}: {json_text(v)}" for k, v in value.items()) + "}"
    return json.dumps(value, ensure_ascii=False)


def contains_excerpt(text, quote):
    # Prevent a quoted measurement from beginning or ending inside another numeric token.
    text = " ".join(text.split()).replace("\N{MINUS SIGN}", "-")
    quote = " ".join(quote.split()).replace("\N{MINUS SIGN}", "-")
    spans = [(m.start(), m.end()) for m in CELL_NUMBER.finditer(text)]
    for m in re.finditer(re.escape(quote), text):
        if not any(start < m.start() < end or start < m.end() < end for start, end in spans):
            return True
    return False


def names(items):
    if isinstance(items, dict):
        return list(items)
    if not isinstance(items, list):
        raise ValueError("Read the free-form output contract manually.")
    result = []
    for item in items:
        name = item
        if isinstance(item, dict):
            name = item.get("name") or item.get("field") or item.get("key")
        if not isinstance(name, str) or not name.strip() or re.search(r"\s", name):
            raise ValueError("Read the output field descriptions manually.")
        result.append(name)
    return result


def check_fields(contract, result, errors, manual):
    schema_keys = {"$schema", "$id", "$ref", "$defs", "definitions", "properties", "allOf", "anyOf",
                   "oneOf", "not", "if", "patternProperties", "additionalProperties", "dependentRequired"}
    if type(contract) is bool or (isinstance(contract, dict) and
                                  (bool(schema_keys.intersection(contract)) or contract.get("type") == "object")):
        def remote_ref(value):
            if isinstance(value, dict):
                return any((k in {"$ref", "$dynamicRef", "$recursiveRef"} and not str(v).startswith("#")) or remote_ref(v)
                           for k, v in value.items())
            return isinstance(value, list) and any(remote_ref(v) for v in value)

        if not remote_ref(contract):
            try:
                from jsonschema import validators
            except ImportError:
                manual.append("Only field presence was checked. Full JSON Schema validation needs jsonschema.")
            else:
                validator = validators.validator_for(contract)
                try:
                    validator.check_schema(contract)
                    errors.extend(f"result{list(err.absolute_path)}: {err.message}"
                                  for err in validator(contract).iter_errors(result))
                    return
                except Exception as exc:
                    manual.append(f"Schema needs manual interpretation ({type(exc).__name__}).")
        else:
            manual.append("Resolve external schema references from the supplied materials.")
        if not isinstance(contract, dict):
            if contract is False:
                errors.append("The case's Boolean schema rejects every result.")
            return
        fields = names(contract.get("required", []))
    elif isinstance(contract, dict):
        for key in ("required_fields", "fields", "required"):
            if key in contract:
                fields = names(contract[key])
                break
        else:
            fields = names(contract)
    else:
        fields = names(contract)
    if not fields:
        manual.append("No field list could be established from the case contract.")
    errors.extend(f"Missing output field: {key}" for key in fields if key not in result)


def locate(root, locator, require_cells=False):
    if not isinstance(locator, dict):
        raise ValueError("Each source or target needs a file locator.")
    path = member(root, locator.get("path"))
    quote = locator.get("quote")
    if not isinstance(quote, str) or not quote.strip():
        raise ValueError(f"An exact excerpt is required for {path.name}.")
    numeric = bool(CELL_NUMBER.fullmatch(quote.strip().replace("\N{MINUS SIGN}", "-")))
    cell_present = "cell" in locator
    if "bbox" in locator and "page" not in locator:
        raise ValueError("bbox requires a PDF page.")
    if sum([cell_present or "lines" in locator, "page" in locator, "pointer" in locator]) != 1:
        raise ValueError(f"Choose one source locator for {path.name}.")
    if cell_present:
        text = csv_cell(path, locator["cell"], locator.get("lines"))
        if numeric:
            check_scalar_text(text, path.name)
    elif "lines" in locator:
        span = locator["lines"]
        if not isinstance(span, list) or len(span) != 2 or any(type(i) is not int for i in span):
            raise ValueError(f"Invalid line range in {path.name}.")
        first, last = span
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        if not 1 <= first <= last <= len(lines):
            raise ValueError(f"Line range outside {path.name}: {span}")
        if require_cells and numeric and path.suffix.lower() in {".csv", ".tsv"}:
            raise ManualReview(f"Select a row key and column for the measurement in {path.name}.")
        text = "\n".join(lines[first-1:last])
    elif "page" in locator:
        page = locator["page"]
        if type(page) is not int or page < 1:
            raise ValueError("PDF page numbers start at 1.")
        if path.suffix.lower() != ".pdf":
            raise ValueError(f"A page locator requires a PDF file: {path.name}.")
        if "bbox" in locator:
            text = region_text(path, page, locator["bbox"], numeric)
            if not contains_excerpt(text, quote):
                raise ValueError(f"Excerpt not found in the cited region on page {page} of {path.name}.")
            return quote
        if numeric:
            raise ManualReview(f"A numeric excerpt on page {page} of {path.name} needs a cell bbox or visual source verification.")
        if not shutil.which("pdftotext"):
            raise ManualReview("PDF text extraction is unavailable. Inspect the cited page visually.")
        result = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-layout",
                                 "-enc", "UTF-8", str(path), "-"], capture_output=True, timeout=20)
        if result.returncode:
            raise ValueError(f"Could not extract page {page} of {path.name}.")
        text = result.stdout.decode("utf-8", "replace")
        if not text.strip():
            raise ManualReview(f"Page {page} of {path.name} has no text layer. Check the original page visually.")
    else:
        data = json.loads(path.read_text(encoding="utf-8-sig"), parse_float=NumberText, parse_int=NumberText)
        value = pointer(data, locator["pointer"])
        text = value if isinstance(value, str) else json_text(value)
    if not contains_excerpt(text, quote):
        raise ValueError(f"Excerpt not found at the stated location in {path.name}.")
    return quote


def quantity(root, locator, require_cells=False):
    token = locate(root, locator, require_cells).strip().replace("\N{MINUS SIGN}", "-")
    if not NUMBER.fullmatch(token):
        raise ValueError("A quantity locator must quote one complete signed numeric token.")
    return Decimal(token)


def check_quantity(check, inputs, output, require_cells=False):
    operation = check["operation"]
    expected_count = {"copy": 1, "difference": 2, "sum": 2}.get(operation)
    if expected_count is None:
        raise ManualReview(f"Verify the declared operation {operation!r} using the case units and rounding.")
    if not isinstance(check["inputs"], list) or len(check["inputs"]) != expected_count:
        raise ValueError(f"{operation} requires {expected_count} source values.")
    values = [quantity(inputs, point, require_cells) for point in check["inputs"]]
    target = quantity(output, check["target"], require_cells)
    with localcontext() as context:
        context.traps[Inexact] = True
        expected = values[0]
        if operation == "difference":
            expected -= values[1]
        elif operation == "sum":
            expected += values[1]
    if target != expected:
        raise ValueError(f"{operation}: source values yield {expected}, delivered manuscript says {target}.")
    if operation == "copy" and target.as_tuple() != expected.as_tuple():
        raise ValueError(f"Copied measurement changed sign or reported precision: {expected} -> {target}.")


def _provenance_advisory(case, result):
    """Emit non-blocking provenance reminders when contract permits top-level sources/uncertainty/change_records."""
    contract = case.get("output_contract")
    if isinstance(contract, dict) and contract.get("additionalProperties") is False:
        return []
    advisory = []
    sources = result.get("sources")
    src_json = json.dumps(sources, ensure_ascii=False) if sources is not None else ""
    has_locator = bool(re.search(r"(?:line|lines|row|rows|page|pages|table|section|p\.|l\.)\s*[:#]?\s*\d+|:\d+", src_json, re.I))
    if not isinstance(sources, (list, dict)) or not sources or not has_locator:
        advisory.append(
            "Top-level 'sources' should be a structured list/dict mapping key claims to exact input filenames and "
            "line/row/page/section locators (e.g. [{'claim': '...', 'source': 'data.csv:4', 'target': 'main.tex:sec2'}])."
        )
    uncertainty = result.get("uncertainty")
    summary_text = str(result.get("summary", ""))
    mentions_gap = bool(re.search(
        r"\b(?:abstain|absent|not provided|not supplied|cannot be determined|missing data|insufficient|conflict|discrepancy|tentative|withheld|not determined)\b",
        summary_text, re.I,
    ))
    split_keys = ("missing_materials", "conflicts_needing_human_confirmation", "undeterminable", "run_failures")
    if uncertainty is None or (isinstance(uncertainty, str) and not uncertainty.strip()):
        advisory.append(
            "Include top-level 'uncertainty' as a 4-part object {'missing_materials': [...], "
            "'conflicts_needing_human_confirmation': [...], 'undeterminable': [...], 'run_failures': [...]} "
            "(or a string if strictly required by schema)."
        )
    elif isinstance(uncertainty, dict):
        missing_buckets = [k for k in split_keys if k not in uncertainty]
        if missing_buckets:
            advisory.append(
                f"Structured 'uncertainty' object is missing named bucket(s): {', '.join(missing_buckets)}."
            )
        has_any_note = any(bool(uncertainty.get(k)) for k in split_keys)
        if mentions_gap and not has_any_note:
            advisory.append(
                "Summary mentions missing data, conflict, or abstention, but all four 'uncertainty' buckets are empty; "
                "record each item under missing_materials, conflicts_needing_human_confirmation, undeterminable, or run_failures."
            )
    elif isinstance(uncertainty, str):
        if (uncertainty.strip().casefold() in {"none", "n/a", "no uncertainty"} and mentions_gap):
            advisory.append(
                "Summary notes missing data or abstention, but 'uncertainty' says 'none'; record explicit gaps in 'uncertainty'."
            )
        elif mentions_gap:
            props = contract.get("properties", {}) if isinstance(contract, dict) and isinstance(contract.get("properties"), dict) else {}
            if not (isinstance(props.get("uncertainty"), dict) and props["uncertainty"].get("type") == "string"):
                advisory.append(
                    "When reporting gaps/conflicts/abstentions, prefer splitting 'uncertainty' into 4 named keys: "
                    "missing_materials, conflicts_needing_human_confirmation, undeterminable, run_failures."
                )
    cr = result.get("change_records")
    if cr is None or (isinstance(cr, str) and cr.strip() in {"", "changes.diff"}) or (
        isinstance(cr, list) and (not cr or (len(cr) == 1 and str(cr[0]).strip() == "changes.diff"))
    ):
        advisory.append(
            "Include itemized top-level 'change_records' (list of concise edits made plus 'changes.diff') rather than a bare filename."
        )
    return advisory


def inspect(case_path, result_path, sources, ledger_path=None, require_visual=False, require_cells=False):
    case, result = load(case_path), load(result_path)
    if not isinstance(case, dict) or not isinstance(result, dict):
        raise ValueError("case.json and result.json must contain JSON objects.")
    errors, manual = [], []
    if (case.get("case_id") is None or type(result.get("case_id")) is not type(case.get("case_id"))
            or result.get("case_id") != case["case_id"]):
        errors.append("case_id is absent or differs from the input.")
    try:
        check_fields(case.get("output_contract"), result, errors, manual)
    except ValueError as exc:
        manual.append(str(exc))
    output = result_path.resolve().parent
    if ledger_path is None:
        is_partial = str(result.get("status", "")).strip().casefold() in PARTIAL
        for field in ("editable_project", "main_tex", "pdf", "pdf_path"):
            raw = result.get(field)
            if not isinstance(raw, str) or not raw.strip():
                continue
            rel = raw.strip()
            if rel.startswith("/app/output/"):
                rel = rel[len("/app/output/"):]
            elif rel == "/app/output":
                rel = "."
            if rel.startswith("/"):
                continue
            target = (output / rel).resolve()
            if not target.is_relative_to(output) or not target.exists():
                if not (is_partial and field in ("pdf", "pdf_path")):
                    errors.append(f"Result field '{field}' points to missing output path: {raw}")
        payload = {
            "status": "invalid" if errors else "manual_review" if manual else "checked",
            "case_id": case.get("case_id"),
            "mode": "contract_only",
            "errors": errors,
            "manual": manual,
        }
        if not errors:
            advisory = _provenance_advisory(case, result)
            if advisory:
                payload["provenance_advisory"] = advisory
        return payload
    ledger = load(ledger_path)
    artifacts, links = ledger["artifacts"], ledger["links"]
    if not isinstance(artifacts, list) or not isinstance(links, list):
        raise ValueError("The ledger needs an artifacts list and a links list.")
    if not artifacts:
        if str(result.get("status", "")).strip().casefold() in PARTIAL:
            manual.append("No artifact could be produced. Review the stated input or runtime limitation.")
        else:
            errors.append("A completed delivery must identify its actual artifacts.")
    for name in artifacts:
        try:
            if member(output, name).stat().st_size == 0:
                errors.append(f"Empty delivered artifact: {name}")
        except ValueError as exc:
            errors.append(str(exc))
    if not links:
        manual.append("No source-to-manuscript evidence links were provided.")
    for index, link in enumerate(links, 1):
        if not isinstance(link, dict):
            errors.append(f"Link {index} must contain a source and target.")
            continue
        for side, root in (("source", sources), ("target", output)):
            try:
                locate(root, link[side], require_cells)
            except ManualReview as exc:
                manual.append(f"Link {index}, {side}: {exc}")
            except (OSError, ValueError, IndexError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
                errors.append(f"Link {index}, {side}: {exc}")
    quantities = ledger.get("quantities", [])
    if not isinstance(quantities, list):
        raise ValueError("quantities must be a list.")
    for index, item in enumerate(quantities, 1):
        try:
            check_quantity(item, sources, output, require_cells)
        except (ManualReview, DecimalException) as exc:
            manual.append(f"Quantity {index}: {exc}")
        except (OSError, ValueError, IndexError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
            errors.append(f"Quantity {index}: {exc}")
    pdf = None
    try:
        pdf = inspect_delivery(output, result, ledger, artifacts, errors, manual)
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.TimeoutExpired) as exc:
        errors.append(f"Delivery: {exc}")
    try:
        visual = check_visual(output, sources, pdf, ledger.get("visual_review"), require_visual, errors, manual)
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        errors.append(f"Visual review: {exc}")
        visual = {"status": "invalid"}
    return {"status": "invalid" if errors else "manual_review" if manual else "checked",
            "case_id": case.get("case_id"), "artifacts": len(artifacts), "links": len(links),
            "quantities": len(quantities), "visual_review": visual, "errors": errors, "manual": manual}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, type=Path)
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--ledger", type=Path, help="optional source-map.json for full provenance and visual verification")
    parser.add_argument("--sources", type=Path, help="source root, default: directory of case.json")
    parser.add_argument("--require-visual", action="store_true", help="require source-grounded review of every final PDF page")
    parser.add_argument("--require-cells", action="store_true", help="require keyed fields for bare numeric CSV and TSV evidence")
    args = parser.parse_args()
    try:
        report = inspect(args.case, args.result, (args.sources or args.case.parent).resolve(), args.ledger,
                         require_visual=args.require_visual, require_cells=args.require_cells)
    except (KeyError, ValueError, TypeError, OSError) as exc:
        report = {"status": "invalid", "errors": [str(exc)]}
    ascii_output = (sys.stdout.encoding or "").lower() != "utf-8"
    print(json.dumps(report, ensure_ascii=ascii_output, indent=2))
    return {"checked": 0, "manual_review": 1, "invalid": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
