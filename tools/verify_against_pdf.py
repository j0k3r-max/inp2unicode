"""Check an .inp conversion against the decoded PDF of the same document: for each
decoded line with no unknown glyph, find its best match in the converted text and
report the character error rate (vowel signs and spaces ignored).
Usage: python tools/verify_against_pdf.py <converted.txt> <decoded.txt>"""
import sys, re, unicodedata, statistics
from rapidfuzz import fuzz
sys.stdout.reconfigure(encoding='utf-8')
LET = re.compile(r'[ء-ي٠-٩ٮ-ۓە۰-۹]')


def letters(s):
    s = unicodedata.normalize('NFC', s).replace('ٲ', 'ا').replace('ۍ', 'ی').replace('ے', 'ی')
    return ''.join(c for c in s if LET.match(c))


conv = letters(open(sys.argv[1], encoding='utf-8-sig').read())
dec = [l for l in open(sys.argv[2], encoding='utf-8-sig').read().splitlines()
       if not l.startswith('===') and '◌' not in l and len(letters(l)) >= 10]
scores, worst = [], []
for l in dec:
    a = letters(l)
    al = fuzz.partial_ratio_alignment(a, conv)
    scores.append(al.score)
    worst.append((al.score, l, conv[al.dest_start:al.dest_end]))
print('clean decoded lines checked:', len(scores))
print('similarity to converted .inp text: median %.1f%%, mean %.1f%%' % (statistics.median(scores), statistics.mean(scores)))
print('lines >= 95%% similar: %.0f%%' % (100 * sum(s >= 95 for s in scores) / len(scores)))
for s, l, c in sorted(worst)[:6]:
    print('  %.0f%%  PDF: %s\n        INP: %s' % (s, l.strip(), c))
