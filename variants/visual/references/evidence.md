# Evidence handoff

## Contents
- [Reproducible artifacts](#reproducible-artifacts)
- [Source map](#source-map)
- [Bind the manuscript and its PDF](#bind-the-manuscript-and-its-pdf)
- [Verify a transcription or a derived value](#verify-a-transcription-or-a-derived-value)

The case defines the result schema. Read the actual contract and populate its fields using the requested language and data types. Report the status of the scientific task and the status of its compilation independently when the schema permits. A table of input values can be ready for use while a missing class prevents PDF generation. A successful build can still contain a scientifically wrong sign.

## Reproducible artifacts

Keep the final source tree complete, including local class/style, bibliography and figure files. Note the working directory, main file, engine, command sequence and versions. The build record contains hashes of inputs copied into the clean build and of the resulting PDF. Font names/embedding come from Poppler if installed. A font file shipped by the case is covered by the input hashes. For a system font whose exact version matters, use the available font manager to locate its file and record its version or digest. PDF metadata and font subset identifiers may vary across machines; compare extracted values, resolved numbering and actual page layout when corroborating a second build.

For proof of changes, use two trees and `git diff --no-index -- original/paper final/paper` when Git is present. Exit 1 means differences were found. Without Git, quote the original and new lines with their file positions, and relate each change to a source. For a newly written section, identify the source passage and the location of its first editable version. Do not treat a successful excerpt check as verification of a calculation or scientific interpretation.

## Source map

The companion `source-map.json` has an `artifacts` array of files relative to the output directory and a `links` array. Each row connects a `source` (relative to the input directory, or `--sources`) to a `target` (relative to the directory containing `result.json`). Use an exact excerpt at each end. Locators accept inclusive one-based `lines`, a one-based PDF `page`, or a JSON `pointer`. Use `change` for the reason or derivation. Describe unresolved items in the result even when no evidence link can yet be supplied. Scanned pages may need OCR or visual inspection. Record the page and manual verification when text extraction cannot verify it.

Illustrative excerpt for the supplied calibration example, assuming the editable files are delivered in `paper/` and the source note is at the input root:

```json
{
  "artifacts": ["paper/main.tex", "paper/sections/result.tex", "paper/sources.bib", "build/manuscript.pdf"],
  "links": [{
    "change": "Transcribed the gauge indication in millimetres, preserving its decimal precision.",
    "source": {"path": "material.txt", "lines": [3, 3], "quote": "10.2 mm"},
    "target": {"path": "paper/sections/result.tex", "lines": [9, 9], "quote": "10.2"}
  }]
}
```

`handoff.py` reads the actual case ID, the declared fields and the result. It supports field lists, name-to-description maps, and JSON Schema objects. A free-form contract or an unavailable schema dependency can require manual review. Keep the actual allowed output values even if the examples in this guide use different names. If the case gives a fixed schema with no additional properties, keep the source map as a sidecar. A failed path or excerpt includes the offending link number. Check arithmetic, claim coverage, unsupported assertions and visual layout directly against the source after the structural check.

## Bind the manuscript and its PDF

For a delivered PDF, use the page-render and final handoff commands in the Skill entry point.
The renderer saves a draft review with each page pending. Open the actual PNG alongside the original
figure, ledger row or scanned region. For each page, keep the sources actually used, fill their
`location` fields, enter a concrete `observation`, and set the outcome.
For example, a note can identify the sample on each side of a page break, its value and unit,
or the color and shape associated with a plotted curve in the original legend. Keep the generated
PDF, source and image hashes intact. If extra sources are needed, generate a fresh set with the
additional source paths. Never copy observations from an earlier build without inspecting the current pages.

A legacy structural run reports `visual_review.status=not_recorded` when its ledger has no page evidence.
The strict PDF command leaves the delivery in `manual_review` in that situation. A reviewer-recorded
failure blocks the handoff. An incomplete page set, an uncertain reading or unavailable page count
stays open. A changed image, PDF or cited source invalidates its recorded review. The checker compares
each passing page with a fresh Poppler rendering of the delivered PDF. If another
renderer version produces different PNG bytes, regenerate the previews in the current environment
and inspect them again. The observation records what a reviewer saw. Direct comparison with the supplied scientific materials establishes
the meaning of a figure, equation or number. A scan without extractable text may still require a
manual source disposition even after all output pages were reviewed.

When the build record identifies a supplied `.bbl`, retain that exact file in the editable tree. Report the missing database names and cite the available bibliography entry for what it contains. Changing the references requires the original sources or an explicitly documented editing workflow. For a standard printed index, inspect `engine.ilg` and check its terms and page numbers against the final PDF.

List the retained `build/build.json` and source files in `artifacts`. For an ordinary `main_tex` or a `.tex` path in `editable_project`, the helper uses the build entry to locate the project. It checks every recorded input hash and the delivered PDF's size and SHA-256. A PDF may be copied or renamed after the build if the bytes match. For custom layouts, add `"build": {"report": "build/build.json", "project": "paper"}` to the sidecar. For nonstandard result fields use `"artifact_fields": ["/deliverables/source", "/deliverables/pdf"]`. These JSON Pointers name actual files in the result. Keep prose fields and directory names out of this list. If a required material or tool is missing, record the limitation and use the case's allowed partial status. Supply a locator for every artifact that was actually produced.

When a result lists several PDFs or several `.tex` files, select the final ones with the JSON Pointers `build.pdf_field` and `build.main_field`. For instance, `"pdf_field": "/deliverables/1/file"` selects the second entry's file. A unique custom PDF or source field can be matched automatically.

## Verify a transcription or a derived value

To turn a table reading into a quantity record, run the packaged row reader in the source
directory. For example, with a task naming a unique sample and headings printed in grams:

~~~sh
python -B /skills/weekly-skill/scripts/measure.py material.csv --difference "Wet (g)" "Dry (g)" --unit g
~~~

Copy the returned operation and the two `inputs` from `calculations[0]` into a `quantities`
item. Add `target` pointing to the actual editable line containing the reported difference.
Use `links` for the edit and its explanation. The left and right headings identify the operand
order. The reader preserves copied numeric spellings and computes exact decimal sums and
differences within its arithmetic precision. Apply any case-specified rounding separately and
record the derivation. An exact-check mismatch on a rounded result needs interpretation.
The first-column default assumes a row identifier. Pick its real header with `--key-column`
when necessary. Merged headers, inferred identifiers, conflicting records and unit conversions
require the original context. The task clause used by `--anchor` must name the intended subject.

For a tabulated measurement, identify the specimen, condition, literal column heading, unit and requested
operation in the original task before selecting a value. Inspect the intersection in the source and
check the destination's row or equation. An exact value from a different series can still be wrong.
When the source is a CSV or TSV with a header, cite a unique key and an exact field. Keep identifier
spelling and units as printed. This illustrative locator selects one after-reading:

~~~json
{"path":"readings.csv","cell":{"key_column":"Specimen","key":"L-17","column":"After (mV)"},"quote":"7.70"}
~~~

The reader uses the standard CSV parser with comma or tab delimiters, quoted fields, and UTF-8.
Optional inclusive `lines` must match the physical extent of the selected record. Duplicate keys or
headings, multiple numbers in one cell and ambiguous sign conventions require review. A single JSON
instrument field can still be located with a JSON Pointer.

For a born-digital PDF use Poppler's word coordinates to narrow a numeric citation to one complete
value. Run `pdftotext -f 1 -l 1 -cropbox -r 72 -bbox-layout -enc UTF-8 record.pdf words.html`.
Inspect the page image and match the printed row and column headings. Use the word coordinates from
the same page and the same Poppler options. Page numbers start at one. The box is
`[left, top, right, bottom]` in 72-dpi points from the displayed crop's top left. A 135-dpi preview
has 135/72 pixels per point. A small padding around the whole value must include its sign and exclude
adjacent cells. These illustrative coordinates belong to a sample page:

~~~json
{"path":"record.pdf","page":1,"bbox":[302,114,334,130],"quote":"7.70"}
~~~

Use the same locator types on either side of a link or in the ordered operands of a quantity check.
For multi-level headings, merged cells, scans, a clipped glyph or split sign, inspect the original
and retain the unresolved mapping if necessary. OCR can suggest a reading for visual confirmation.
The final command's `--require-cells` keeps a bare numeric CSV or TSV line pending until its keyed
field is supplied. A bare PDF-page number remains pending when the quote is only a number.

For each important same-unit transcription or two-term sum or difference, add a `quantities` item. The order of `inputs` is the order of the calculation. Each quote is one entire numeric token, including its sign. For the calibration example above the quantity record for gauge minus reference is:

```json
{
  "operation": "difference",
  "inputs": [
    {"path": "material.txt", "lines": [3, 3], "quote": "10.2"},
    {"path": "material.txt", "lines": [2, 2], "quote": "10.0"}
  ],
  "target": {"path": "paper/sections/result.tex", "lines": [16, 16], "quote": "+0.2"}
}
```

`copy` checks the value, sign and trailing decimal precision against one source. `sum` and `difference` use decimal arithmetic and compare the value with the target. Give the unit, significant-figure rule and any conversion in `change` and inspect them against the case. Rounded calculations, other formulae and inferred claims need an explicit derivation and a human or agent check. For JSON instrument data, use a pointer to the individual number to preserve its written precision. To distinguish a measured value from a coincidental number elsewhere, cite a row, named field, equation or narrow range carrying its context.
