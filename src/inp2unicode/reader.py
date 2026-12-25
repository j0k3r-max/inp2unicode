"""Read InPage 2.x / 2009 documents (.inp, and .B01 backups) and convert their text to Unicode.

File format (as found):

* An .inp file is an OLE container (the old Microsoft Office file format) with a stream
  called ``InPage100``.
* Text is stored as paragraphs: a 4-byte little-endian length, then that many bytes,
  the last one being ``0x0D``. Some documents put a 5-byte marker between paragraphs:
  four zero bytes and then ``00`` or ``01``.
* Inside a paragraph, ``0x04 XX`` is an Urdu/Kashmiri character with InPage code ``XX``;
  printable ASCII is English; ``0x09`` is a tab and ``0x0B`` a line break.
* Runs of Urdu digits are stored in reverse (visual) order.

The code -> character table is ``data/codes.json``.
"""
import json
import re
import struct
import unicodedata
from importlib import resources

import olefile

STREAM = 'InPage100'
UNKNOWN_MODES = ('replace', 'drop', 'hex')

DIGITS = set(range(0xD0, 0xDA))      # Urdu digits ۰..۹
YEH_BARREE = 0xA5                    # ے
WAVY_HAMZA = 0x3E                    # after alef: Kashmiri ٲ
YEAR_SIGN = 0xF7
HAMZA = 0xA3                         # ء
WAW = 0xA2                           # و
HAMZA_ABOVE = 0xBF                   # still unidentified; probably a hamza above a letter
SEPARATORS = (b'\0\0\0\0\0', b'\0\0\0\0\1')   # optional marker between two paragraphs


def load_table(path=None):
    """InPage code (int) -> Unicode string. Defaults to the bundled table."""
    if path is None:
        text = resources.files(__package__).joinpath('data', 'codes.json').read_text(encoding='utf-8')
    else:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    return {int(k, 16): v for k, v in json.loads(text).items()}


def read_stream(path):
    """The raw bytes of the document's InPage100 stream."""
    if not olefile.isOleFile(path):
        raise ValueError('%s is not an InPage document (not an OLE file)' % path)
    with olefile.OleFileIO(path) as ole:
        if not ole.exists(STREAM):
            raise ValueError('%s has no %s stream; is it an InPage 2.x/2009 document?' % (path, STREAM))
        return ole.openstream(STREAM).read()


def _valid_body(b):
    i = 0
    while i < len(b):
        c = b[i]
        if c == 0x04 and i + 1 < len(b):
            i += 2
        elif c in (0x09, 0x0B) or 0x20 <= c < 0x7F:
            i += 1
        else:
            return False
    return True


def _chain_at(s, p):
    """The run of valid paragraphs starting at byte p, and where it ends."""
    n, out, end = len(s), [], p
    while p + 4 <= n:
        if any(out) and s[p:p + 5] in SEPARATORS:    # not after a leading empty placeholder
            p += 5
            if p + 4 > n:
                break
        L = struct.unpack_from('<I', s, p)[0]
        if L < 1 or p + 4 + L > n or s[p + 4 + L - 1] != 0x0D:
            break
        body = s[p + 4:p + 4 + L - 1]
        if not _valid_body(body):
            break
        out.append(body)
        p = end = p + 4 + L
    return out, end


def _scan(s, accept):
    p, n = 0, len(s)
    while p < n - 4:
        chain, end = _chain_at(s, p)
        if chain and accept(chain):
            yield from chain
            p = end
        else:
            p += 1


def paragraphs(stream):
    """Yield the raw bytes of each text paragraph (without its 0x0D), in stream order.

    A real story is a run of several valid paragraphs; scanning for such runs skips the
    binary layout data around them. A document holding a single paragraph has no such
    run, so if nothing is found, single paragraphs with at least two Urdu characters
    are accepted instead.
    """
    found = list(_scan(stream, lambda c: len(c) >= 2 and sum(map(len, c)) >= 8))
    if not found:
        found = list(_scan(stream, lambda c: c[0].count(0x04) >= 2))
    return found


def tokens(body):
    """(kind, value): ('u', code) for 0x04 XX, ('a', char) for ASCII, ('t', char) for tab/line break."""
    i = 0
    while i < len(body):
        c = body[i]
        if c == 0x04 and i + 1 < len(body):
            yield 'u', body[i + 1]
            i += 2
        elif c == 0x09:
            yield 't', '\t'
            i += 1
        elif c == 0x0B:
            yield 't', '\n'
            i += 1
        else:
            yield 'a', chr(c)
            i += 1


def _unknown(code, mode):
    if mode == 'drop':
        return ''
    if mode == 'hex':
        return '[%02X]' % code
    return '\ufffd'


_MARKS = '\u064b-\u065f\u0670'
_LOOSE = re.compile('([^\\W\\d_][%s]*) +([%s])(?=((?:[^\\W\\d_][%s]*)*))' % (_MARKS, _MARKS, _MARKS))


def attach_loose_marks(text):
    """Put a vowel sign typed after a space back on its letter.

    Typists put a space before a sign to place it better in print. Two cases:
    the sign is inside a word (``دو ٚن`` -> ``دوٚن``) or belongs to the end of the word
    before it (``نہ ٕبلکہِ`` -> ``نہٕ بلکہِ``). Signs after digits, tabs or punctuation stay.
    """
    out, pos = [], 0
    for m in _LOOSE.finditer(text):
        if m.start() < pos:
            continue
        letter, mark, after = m.groups()
        before = re.search('(?:[^\\W\\d_][%s]*)*$' % _MARKS, text[max(0, m.end(1) - 60):m.end(1)]).group()
        end = m.end()
        out.append(text[pos:m.end(1)])
        first = re.match('.[%s]*' % _MARKS, after)
        if mark in letter or (first and mark in first.group()):      # same sign typed twice
            out.append(' ' if after else '')
        elif not after:
            out.append(mark)
        elif mark in 'ِٕ' and before != 'ا' and after != 'ہ' or letter[0] == 'ے':
            out.append(mark + ' ')
        elif mark == 'ٚ' and after[0] == 'و' and not re.search('[^ۍے]و$', before):
            out.append('و' + mark)                                    # و ٚونُس is ووٚنُس
            end += 1
        else:
            out.append(mark)
        pos = end
    out.append(text[pos:])
    return ''.join(out)


def convert_paragraph(body, table, unknown='replace'):
    """One paragraph's bytes -> Unicode text (NFC)."""
    if unknown not in UNKNOWN_MODES:
        raise ValueError('unknown must be one of %s' % (UNKNOWN_MODES,))
    toks = list(tokens(body))
    i = 0
    while i < len(toks):                       # digit runs are stored reversed
        if toks[i][0] == 'u' and toks[i][1] in DIGITS:
            j = i
            while j < len(toks) and toks[j][0] == 'u' and toks[j][1] in DIGITS:
                j += 1
            toks[i:j] = toks[i:j][::-1]
            m = j                              # year sign: typed after the year, Unicode puts it before
            while m < len(toks) and toks[m] in (('u', 0x20), ('a', ' ')):
                m += 1
            if m < len(toks) and toks[m] == ('u', YEAR_SIGN):
                toks.insert(i, toks.pop(m))
                j += 1
            i = j
        else:
            i += 1
    out = []
    skip = False
    for k, (kind, v) in enumerate(toks):
        if skip:
            skip = False
            continue
        if kind != 'u':
            out.append(v)
            continue
        ch = table[v] if v in table else _unknown(v, unknown)
        # ے typed inside a word (a letter follows, after any vowel signs) is drawn as ی
        if v == YEH_BARREE:
            j = k + 1
            while j < len(toks) and toks[j][0] == 'u' and unicodedata.category((table.get(toks[j][1], ' ') or ' ')[0]) == 'Mn':
                j += 1
            if j < len(toks) and toks[j][0] == 'u':
                nxt = table.get(toks[j][1], '')[:1]
                if nxt and unicodedata.category(nxt) == 'Lo':
                    ch = 'ی'
        # ء typed inside a word (a letter follows directly) is drawn joined: ئ, or ؤ with a waw
        if v == HAMZA and k + 1 < len(toks) and toks[k + 1][0] == 'u':
            code = toks[k + 1][1]
            nxt = table.get(code, '')[:1]
            if code == WAW:
                ch, skip = 'ؤ', True
            elif nxt and unicodedata.category(nxt) == 'Lo':
                ch = 'ئ'
        # with no letter to sit on it prints nothing
        if v == HAMZA_ABOVE and v not in table and not ''.join(out).strip():
            continue
        # wavy hamza after alef is the Kashmiri letter ٲ
        if v == WAVY_HAMZA and out and out[-1] == 'ا':
            out[-1] = 'ٲ'
            continue
        out.append(ch)
    return unicodedata.normalize('NFC', attach_loose_marks(''.join(out)))


def convert(path, table=None, unknown='replace'):
    """List of the document's paragraphs as Unicode text."""
    table = table or load_table()
    return [convert_paragraph(b, table, unknown) for b in paragraphs(read_stream(path))]


def code_counts(path):
    """{code: uses} for every Urdu character code in the document."""
    counts = {}
    for b in paragraphs(read_stream(path)):
        for kind, v in tokens(b):
            if kind == 'u':
                counts[v] = counts.get(v, 0) + 1
    return counts


def contexts(path, codes, table=None, per_code=5, width=10):
    """Up to per_code snippets around each given code: known codes converted, unknown as [XX]."""
    table = table or load_table()
    want = set(codes)
    shown = {c: [] for c in want}
    for b in paragraphs(read_stream(path)):
        toks = list(tokens(b))
        for i, (k, v) in enumerate(toks):
            if k == 'u' and v in want and len(shown[v]) < per_code:
                snippet = ''.join((table.get(x, '[%02X]' % x) if kk == 'u' else x)
                                  for kk, x in toks[max(0, i - width):i + width])
                shown[v].append(re.sub(r'\s', ' ', snippet))
    return shown
