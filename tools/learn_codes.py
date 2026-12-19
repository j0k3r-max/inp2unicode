"""Learn InPage character codes by aligning an .inp document with the decoded PDF of
the same document (printed from InPage 2009 and decoded with decode.py).

Both texts are reduced to Urdu-script characters (English, digits, symbols, spaces
and tabs dropped) and aligned with edit operations. For every InPage code, the
decoded characters it lines up with are counted; the seed table is checked the same way.

Usage: python tools/learn_codes.py <file.inp> <decoded.txt> [<file.inp> <decoded.txt> ...]
"""
import sys, re, collections, unicodedata
from rapidfuzz.distance import Levenshtein as L
from inp2unicode import reader as _r


class inp:  # adapter: the original scripts used the decoder's inp.py module
    SEED = {
        0x20: ' ', 0x81: 'ا', 0x82: 'ب', 0x83: 'پ', 0x84: 'ت', 0x85: 'ٹ', 0x86: 'ث', 0x87: 'ج', 0x88: 'چ',
        0x89: 'ح', 0x8A: 'خ', 0x8B: 'د', 0x8C: 'ڈ', 0x8D: 'ذ', 0x8E: 'ر', 0x8F: 'ڑ', 0x90: 'ز', 0x91: 'ژ',
        0x92: 'س', 0x93: 'ش', 0x94: 'ص', 0x95: 'ض', 0x96: 'ط', 0x97: 'ظ', 0x98: 'ع', 0x99: 'غ', 0x9A: 'ف',
        0x9B: 'ق', 0x9C: 'ک', 0x9D: 'گ', 0x9E: 'ل', 0x9F: 'م', 0xA0: 'ن', 0xA1: 'ں', 0xA2: 'و', 0xA3: 'ء',
        0xA4: 'ی', 0xA5: 'ے', 0xA6: 'ہ', 0xAA: 'ِ', 0x3E: 'ٔ',
    }
    table = staticmethod(_r.load_table)
    tokens = staticmethod(_r.tokens)
    convert_paragraph = staticmethod(lambda b, tab: _r.convert_paragraph(b, tab, 'drop'))
    paragraphs = staticmethod(lambda path: _r.paragraphs(_r.read_stream(path)))

sys.stdout.reconfigure(encoding='utf-8')
PUA = 0xE000
URDU = re.compile(r'[؀-ۿ-]')


def inp_chars(path, tab):
    import os
    if os.environ.get('INP_USE_TABLE'):
        text = '\n'.join(inp.convert_paragraph(b, tab) for b in inp.paragraphs(path))
        text = unicodedata.normalize('NFD', text.replace('ٲ', 'اٲ'))
        return ''.join(c for c in text if URDU.match(c))
    out = []
    for b in inp.paragraphs(path):
        for kind, v in inp.tokens(b):
            if kind == 'u' and v != 0x20:
                out.append(tab.get(v) if v in tab else chr(PUA + v))
    return ''.join(c for c in ''.join(out) if URDU.match(c))


def dec_chars(path):
    t = open(path, encoding='utf-8-sig').read()
    t = '\n'.join(l for l in t.splitlines() if not l.startswith('=== page'))
    t = unicodedata.normalize('NFD', t.replace('ٲ', 'اٲ'))   # mark ٲ as alef + a marker letter
    return ''.join(c for c in t if URDU.match(c) and c != '◌')


def main(pairs):
    import os
    tab = inp.table() if os.environ.get('INP_USE_TABLE') else {k: v for k, v in inp.SEED.items() if k != 0x3E}
    stats = collections.defaultdict(collections.Counter)
    for ip, dp in pairs:
        a, b = inp_chars(ip, tab), dec_chars(dp)
        print('%s: inp %d chars, decoded %d chars' % (ip.split('\\')[-1], len(a), len(b)))
        for op in L.opcodes(a, b):
            src, dst = a[op.src_start:op.src_end], b[op.dest_start:op.dest_end]
            if op.tag == 'equal':
                for x in src:
                    stats[x][x] += 1
            elif op.tag == 'replace' and len(src) == len(dst):
                for x, y in zip(src, dst):
                    stats[x][y] += 1
            elif op.tag == 'replace':
                for x in src:
                    stats[x]['~' + dst] += 1
            elif op.tag == 'delete':
                for x in src:
                    stats[x]['(none)'] += 1
    print('\n== unknown codes: what they align with')
    for ch in sorted(stats, key=lambda c: -sum(stats[c].values())):
        if ord(ch) >= PUA:
            c = stats[ch]; n = sum(c.values())
            print('  %02X  n=%-4d %s' % (ord(ch) - PUA, n, ', '.join('%s×%d' % (k, v) for k, v in c.most_common(5))))
    print('\n== seed codes: agreement with the decoded text')
    for code, u in sorted(tab.items()):
        c = stats.get(u)
        if c:
            n = sum(c.values())
            print('  %02X %s  agree %.0f%% of %d   top: %s' % (code, u, 100 * c[u] / n, n, ', '.join('%s×%d' % (k, v) for k, v in c.most_common(3))))


if __name__ == '__main__':
    main(list(zip(sys.argv[1::2], sys.argv[2::2])))
