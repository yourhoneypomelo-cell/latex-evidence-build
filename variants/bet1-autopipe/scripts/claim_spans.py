"""Partition an editable target into addressable excerpts without changing its characters."""
import argparse
import hashlib
import json
from pathlib import Path
import re


BOUNDARY = re.compile(r'\n[ \t]*\n|(?<=[.!?;])\s+(?=[A-Z\\$])')


def spans(text):
    """Return adjacent half-open character ranges. A TeX excerpt may contain multiple claims."""
    ends = [m.end() for m in BOUNDARY.finditer(text)] + [len(text)]
    start = 0
    rows = []
    for end in ends:
        if end <= start or not text[start:end].strip():
            continue
        rows.append(dict(id=len(rows)+1, start=start, end=end, text=text[start:end]))
        start = end
    if rows and start != len(text):
        rows[-1].update(end=len(text), text=text[rows[-1]['start']:])
    return rows


def review_fields(batch):
    claim_fields = {name:{'type':'string'} for name in ('quote','evidence','verdict','correction')}
    claim_fields['verdict']['enum'] = ['supported','layout','unestablished','contradicted']
    item = dict(type='object', properties=claim_fields, required=list(claim_fields), additionalProperties=False)
    return {f"excerpt_{s['id']}":dict(type='array',minItems=1,items=item) for s in batch}


def locate_prose(text, quote):
    """Return one exact source interval, allowing an ordinary prose space to cross a soft wrap."""
    if not isinstance(quote,str) or not quote.strip():
        return None
    at = text.find(quote)
    if at >= 0:
        return (at, at+len(quote)) if text.find(quote,at+1)<0 else None
    if any(ch in quote for ch in '\\%$#~{}') or re.search(r'\n[ \t]*\r?\n',quote):
        return None
    words = quote.strip().split()
    if len(words)<2:
        return None
    parts = [re.escape(w) for w in words]
    pattern = re.compile(r'[ \t]*(?:\r?\n[ \t]*|[ \t]+)'.join(parts))
    matches = list(pattern.finditer(text))
    return matches[0].span() if len(matches)==1 else None


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('target', type=Path)
    cli.add_argument('--fields',action='store_true',help='Emit fixed review fields for each consecutive group of three excerpts.')
    args = cli.parse_args()
    raw = args.target.read_bytes()
    rows = spans(raw.decode('utf8'))
    if args.fields:
        print(json.dumps([review_fields(rows[i:i+3]) for i in range(0,len(rows),3)], indent=2))
        raise SystemExit(0)
    print(json.dumps(dict(sha256=hashlib.sha256(raw).hexdigest(),
                          excerpts=rows), ensure_ascii=True, indent=2))
