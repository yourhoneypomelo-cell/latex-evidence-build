"""Apply exact, nonoverlapping corrections to a pinned UTF-8 proof and emit its complete content."""
import argparse
import hashlib
import json
from pathlib import Path
import sys


def apply(source, patch):
    if hashlib.sha256(source).hexdigest() != patch.get('source_sha256'):
        raise ValueError('The saved proof changed. Read it again before applying edits.')
    source.decode('utf8')
    edits = patch.get('edits')
    if not isinstance(edits, list) or not edits:
        raise ValueError('Supply a list of one or more exact replacements.')
    spans = []
    for edit in edits:
        if not isinstance(edit, dict) or not all(isinstance(edit.get(k), str) for k in ('old','new')):
            raise ValueError('Every replacement requires old and new text.')
        old, new = edit['old'].encode('utf8'), edit['new'].encode('utf8')
        at = source.find(old)
        if not old or at < 0 or source.find(old,at+1) >= 0 or old==new:
            raise ValueError('Each old span must match exactly once and change. Include context to disambiguate it.')
        spans.append((at, at+len(old), new))
    parts, cursor = [], 0
    for start,end,new in sorted(spans):
        if start<cursor:
            raise ValueError('Edits overlap. Supply one replacement for the combined span.')
        parts.extend((source[cursor:start],new))
        cursor=end
    return b''.join([*parts,source[cursor:]])


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target',type=Path,required=True)
    parser.add_argument('--edits',type=Path,required=True,help='JSON with source_sha256 and edits [{old,new}]')
    args=parser.parse_args()
    try:
        sys.stdout.buffer.write(apply(args.target.read_bytes(), json.loads(args.edits.read_bytes())))
    except (ValueError,TypeError,KeyError) as error:
        parser.exit(2, str(error)+'\n')
