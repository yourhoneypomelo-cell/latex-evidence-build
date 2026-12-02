import hashlib
from pathlib import Path
import sys
import unittest

from demo import SKILL

sys.path.insert(0,str(SKILL/'scripts'))
from edit_proof import apply


class ExactProofChanges(unittest.TestCase):
    def test_unchanged_unicode_and_physical_lines(self):
        body='α = 3\r\nβ = 6\r\n'.encode()
        old='β = 6'
        revision={'source_sha256':hashlib.sha256(body).hexdigest(),'edits':[{'old':old,'new':'β ≈ 6'}]}
        self.assertEqual(apply(body,revision),'α = 3\r\nβ ≈ 6\r\n'.encode())
        with self.assertRaises(ValueError):
            apply(body+b' ',revision)

    def test_refuse_ambiguous_and_overlapping_replacements(self):
        body=b'abcabcde'
        for edits in ([{'old':'abc','new':'x'}],
                      [{'old':'bcd','new':'a'},{'old':'de','new':'b'}],
                      [{'old':'abcde','new':'abcde'}]):
            with self.subTest(edits=edits), self.assertRaises(ValueError):
                apply(body,{'source_sha256':hashlib.sha256(body).hexdigest(),'edits':edits})
