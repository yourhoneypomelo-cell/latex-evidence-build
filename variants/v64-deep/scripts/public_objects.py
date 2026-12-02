"""Compare literal record IDs, table typography, panel alignment and boxed graph edges to public files."""
import csv
from io import StringIO
from pathlib import Path
import re


def records(sources):
    for name, text in sources.items():
        suffix = Path(name).suffix.casefold()
        if suffix in ('.csv', '.tsv'):
            reader = csv.DictReader(StringIO(text), delimiter='\t' if suffix == '.tsv' else ',')
            fields = {s.strip().casefold(): s for s in reader.fieldnames or ()}
            yield name, fields, reader


def literal_findings(request, commands, sources):
    if re.search(r'\b(?:ids?|identifiers?)\b', request, re.I):
        for name, fields, rows in records(sources):
            column = fields.get('id') or fields.get('identifier')
            if not column:
                continue
            for value in dict.fromkeys((r.get(column) or '').strip() for r in rows):
                if not re.fullmatch(r'[A-Z][a-z0-9]', value):
                    continue
                head, tail = value
                formatted = re.search(
                    r'(?<![A-Za-z\\])' + head + r'_\s*(?:\{' + tail + r'\}|' + tail + r')(?![A-Za-z0-9])',
                    commands,
                )
                if formatted:
                    yield (f"{name} column {column} spells the identifier {value}. The file contains "
                           f"{formatted[0]} as a mathematical subscript. Where it identifies that record, "
                           "copy its source spelling in text, including the list and decision.")
    if not re.search(r'comma[- ]separated\s+(?:without|with no)\s+spaces', request, re.I):
        return
    for table in re.finditer(r'\\begin\{(tabular\*?|tabularx|longtable)\}(.*?)\\end\{\1\}', commands, re.S):
        for cell in re.finditer(r'(?:&|\\\\)\s*\$([A-Za-z0-9]+(?:\s*,\s*[A-Za-z0-9]+)+)\$\s*(?=&|\\\\)', table[2]):
            yield (f"The table cell {cell[1]} uses an ordinary comma in math mode. TeX inserts "
                   "punctuation spacing in this cell. The requested compact list can be set with "
                   r"\texttt{" + re.sub(r'\s+', '', cell[1]) + "} in text mode.")


def trailing_prose_findings(request, commands, pdf):
    """Flag a short continuation after an illustrated page when it comes from the editable target."""
    if not pdf or r'\includegraphics' not in commands:
        return
    if re.search(r'\\(?:newpage|clearpage|pagebreak|appendix)\b|\\begin\{(?:landscape|longtable|titlepage)\}', commands):
        return
    if re.search(r'\b(?:separate|dedicated|new|blank|facing)\s+page\b|\b(?:page break|one page per|each on its own page)\b', request, re.I):
        return
    try:
        import fitz
    except ImportError:
        return
    with fitz.open(pdf) as doc:
        if len(doc) < 2:
            return
        prior, last = doc[-2], doc[-1]
        if (prior.rotation or last.rotation or prior.rect != last.rect or not prior.get_image_info()
                or last.get_image_info() or last.get_drawings()):
            return
        blocks = []
        for block in last.get_text('blocks'):
            words = block[4].strip()
            if not words or re.fullmatch(r'(?:[0-9]+|[ivxlcdm]+)', words, re.I):
                continue
            blocks.append(block)
        if not blocks or max(b[3] for b in blocks) > last.rect.height * 0.35:
            return
        printed = ' '.join(b[4].strip() for b in blocks)
        words = re.findall(r'[a-z]+', printed.lower())
        source = ' '.join(re.findall(r'[a-z]+', commands.lower()))
        if not 5 <= len(words) <= 100:
            return
        if not any(' '.join(words[i:i + 5]) in source for i in range(len(words) - 4)):
            return
        yield (f"Page {len(doc)} has a short text continuation near the top and the previous page "
               "contains an image. Examine the two rendered pages together. If the break is accidental, "
               "keep the closing sentences with their result by shortening repeated prose or modestly "
               "reducing the figure width. Keep every requested value, figure label and readable legend. "
               "Preserve intentional page breaks, margins and body type size.")


def edge_pairs(sources):
    for name, fields, rows in records(sources):
        for start, end in [('earlier', 'later'), ('source', 'target'), ('from', 'to')]:
            if start in fields and end in fields:
                for row in rows:
                    left, right = row.get(fields[start]), row.get(fields[end])
                    if left and right and left != right:
                        yield name, left.strip(), right.strip()
                break


def panel_findings(request, commands, pdf):
    """Locate a unique pair of printed panel labels without counting caption or body mentions."""
    if not pdf or not re.search(r'\bside[ -]by[ -]side\b', request, re.I):
        return
    figures = re.findall(r'\\begin\{(figure\*?)\}(.*?)\\end\{\1\}', commands, re.S)
    if len(figures) != 1:
        return
    labels = ('(a)', '(b)')
    before_caption = figures[0][1].partition(r'\caption')[0]
    if not all(label in request and label in before_caption for label in labels):
        return
    try:
        import fitz
    except ImportError:
        return
    locations = {label: [] for label in labels}
    with fitz.open(pdf) as document:
        for index, page in enumerate(document, 1):
            lines = {}
            for word in page.get_text('words'):
                lines.setdefault(tuple(word[5:7]), []).append(word)
            for words in lines.values():
                if all(word[4] in locations for word in words):
                    for x0, y0, x1, y1, label, *_ in words:
                        locations[label].append((index, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0))
    if any(len(found) != 1 for found in locations.values()):
        return
    left, right = (locations[label][0] for label in labels)
    if left[0] != right[0]:
        return
    dx, dy = right[1] - left[1], right[2] - left[2]
    width, height = max(left[3], right[3]), max(left[4], right[4])
    if abs(dx) <= width and abs(dy) > 1.5 * height:
        issue = 'occupy the same horizontal position on different rows'
    elif (dx < -2 * width and abs(dy) < height
          and re.search(r'\(a\)\s+(?:on\s+the\s+)?left\b', request, re.I)):
        issue = 'appear in reverse horizontal order'
    else:
        return
    yield (f'On PDF page {left[0]} the standalone panel labels (a) and (b) {issue} '
           f'(centres in points: {left[1]:.1f},{left[2]:.1f} and {right[1]:.1f},{right[2]:.1f}). '
           r'Place the actual first and second assets in a single row, each with its own label. '
           r'In a one-column float of a two-column paper size both boxes against \linewidth. '
           r'Rebuild and inspect the artwork as well as the labels.')


def box_around(word, horizontal, vertical):
    x0, y0, x1, y1 = word[:4]

    def lines_near(y):
        return [line for line in horizontal if line[0] < x0 and line[2] > x1
                and abs(line[1] - y) < 12]

    for top in lines_near(y0):
        for bottom in lines_near(y1):
            if not (top[1] <= y0 + 1 and bottom[1] >= y1 - 1 and top[1] < bottom[1]):
                continue
            if max(abs(top[edge] - bottom[edge]) for edge in (0, 2)) > 1:
                continue
            if all(any(abs(v[0] - top[edge]) < 1 and abs(v[1] - top[1]) < 1
                       and abs(v[3] - bottom[1]) < 1 for v in vertical) for edge in (0, 2)):
                return top[0], top[1], top[2], bottom[1]
    return None


def diagram_findings(request, commands, sources, pdf):
    if not pdf or r'\downarrow' not in commands or not re.search(r'\barrows?\b', request, re.I):
        return
    edges = list(edge_pairs(sources))
    if not edges:
        return
    try:
        import fitz
    except ImportError:
        yield 'PDF geometry unavailable. Trace each printed arrowhead to its named destination on the actual page.'
        return
    with fitz.open(pdf) as document:
        for index, page in enumerate(document, 1):
            words = page.get_text('words')
            arrows = [w for w in words if w[4] == '\u2193']
            if not arrows:
                continue
            horizontal, vertical = [], []
            for path in page.get_drawings():
                for item in path['items']:
                    if item[0] == 'l':
                        a, b = item[1:3]
                        if abs(a.y - b.y) < 0.1 and abs(a.x - b.x) > 2:
                            horizontal.append((min(a.x, b.x), a.y, max(a.x, b.x), b.y))
                        elif abs(a.x - b.x) < 0.1 and abs(a.y - b.y) > 2:
                            vertical.append((a.x, min(a.y, b.y), b.x, max(a.y, b.y)))
            labels = {label for _, start, end in edges for label in (start, end)}
            boxes = {label: [box for w in words if w[4] == label
                             if (box := box_around(w, horizontal, vertical))] for label in labels}
            for name, start, end in edges:
                if len(boxes[start]) != 1 or len(boxes[end]) != 1:
                    continue
                origin, destination = boxes[start][0], boxes[end][0]
                for arrow in arrows:
                    x = (arrow[0] + arrow[2]) / 2
                    if not (origin[0] <= x <= origin[2] and origin[3] <= arrow[1]
                            and arrow[3] <= destination[1] and destination[1] - origin[3] < 75):
                        continue
                    if arrow[2] < destination[0] - 1 or arrow[0] > destination[2] + 1:
                        yield (f"On page {index}, {name} gives the edge {start} to {end}. The printed "
                               f"down arrow below {start} is at x={x:.1f} pt. The box for {end} spans "
                               f"x={destination[0]:.1f} to {destination[2]:.1f} pt. "
                               "Align or redirect the arrow into its destination and inspect the rebuilt figure.")
