"""Write InPage 2009 (.inp) documents containing given Unicode Kashmiri/Urdu text.

InPage 2009 cannot import or paste Unicode, so this is the way to get known text into it.
A minimal template made by InPage itself (one text box, one paragraph; bundled as
``data/template.inp``) is patched:

* its paragraph is replaced by the new paragraphs,
* section offsets in the stream header that point past the text shift by the change,
* the text-length fields before and after the text are set to the new length,
* the stored line record gets the new lengths (InPage lays the text out again on opening).

Field positions were found by comparing two templates that differ only in text length.
Do not use large real documents as templates: their stored layout refers to their own
text, and InPage closes when opening such a patched file.

Creating the OLE file needs pywin32 (Windows only).
"""
import os
import re
import struct
import unicodedata
from importlib import resources

import olefile

from .reader import STREAM, load_table

# Characters with no single InPage code, written as code sequences.
DECOMP = {'ٲ': [0x81, 0x3E], 'ۍ': [0x2F], 'آ': [0x81, 0xB3], 'ؤ': [0xA2, 0x3C], 'ئ': [0xA4, 0x3C],
          'ۂ': [0xA6, 0x3C], 'ۓ': [0xA5, 0x3C], 'أ': [0x81, 0x3E], 'ي': [0xA4], 'ك': [0x9C], 'ه': [0xA6],
          'ؠ': [0x2C], 'ۄ': [0x2E],          # yeh and waw with a ring
          'ٮ': [0xA4], '۪': [], '\u200c': [], '\u200d': []}


def reverse_table(table=None):
    rev = {}
    for code, ch in (table or load_table()).items():
        if len(ch) == 1 and ch not in rev:
            rev[ch] = code
    rev[' '] = 0x20
    return rev


def _english_context(text, i):
    """Is position i (a space or ASCII punctuation) part of an English run?"""
    j = i - 1
    while j >= 0 and not text[j].isalnum():
        j -= 1
    k = i + 1
    while k < len(text) and not text[k].isalnum():
        k += 1
    if j >= 0:
        return text[j].isascii()
    return k < len(text) and text[k].isascii()


def _units(b):
    i = 0
    while i < len(b):
        yield i
        i += 2 if b[i] == 4 and i + 1 < len(b) else 1


def _reverse_digit_runs(b):
    pairs = [b[i:i + 2] if b[i] == 4 else b[i:i + 1] for i in _units(b)]
    out, k = [], 0
    while k < len(pairs):
        if len(pairs[k]) == 2 and 0xD0 <= pairs[k][1] <= 0xD9:
            j = k
            while j < len(pairs) and len(pairs[j]) == 2 and 0xD0 <= pairs[j][1] <= 0xD9:
                j += 1
            out.extend(reversed(pairs[k:j]))
            k = j
        else:
            out.append(pairs[k])
            k += 1
    return b''.join(out)


def encode_paragraph(text, rev, dropped):
    """Unicode paragraph -> InPage paragraph body (without the trailing 0x0D).
    Characters with no InPage code are counted in ``dropped`` and left out."""
    out = bytearray()
    text = unicodedata.normalize('NFC', text)
    text = re.sub('(\u0601)([۰-۹]+)', r'\2\1', text)      # InPage has the year sign after the year
    i = 0
    while i < len(text):
        ch = text[i]
        if text.startswith('ٮ۪', i):
            out += bytes([4, 0x2C]); i += 2; continue
        if ch.isascii() and not ch.isalnum() and ch != '\t' and _english_context(text, i):
            out += ch.encode()
        elif ch in DECOMP:
            for c in DECOMP[ch]:
                out += bytes([4, c])
        elif ch in rev:
            out += bytes([4, rev[ch]])
        elif ch == '\t':
            out += b'\t'
        elif 0x20 <= ord(ch) < 0x7F:
            out += ch.encode()
        else:
            dropped[ch] = dropped.get(ch, 0) + 1
        i += 1
    return _reverse_digit_runs(bytes(out))


def _locate(s):
    """Position of the template's paragraph (its 4-byte length field) and its length."""
    i = s.find(bytes([4]))
    while i >= 0:
        L = struct.unpack_from('<I', s, i - 4)[0]
        if 1 <= L < 100000 and s[i + L - 1:i + L] == b'\r':
            return i - 4, L
        i = s.find(bytes([4]), i + 1)
    raise ValueError('no paragraph found in the template')


def _patch(stream, chain, total):
    s = bytearray(stream)
    p, L = _locate(s)
    old_end = p + 4 + L
    delta = len(chain) - (4 + L)
    for off in range(18, 64, 6):              # header: (u32 offset, u16 id) entries
        v = struct.unpack_from('<I', s, off)[0]
        if p < v <= len(s):
            struct.pack_into('<I', s, off, v + delta)
    for i in [i for i in range(p - 8, 0, -1)
              if struct.unpack_from('<I', s, i)[0] == L and struct.unpack_from('<I', s, i + 4)[0] == L][:1]:
        struct.pack_into('<II', s, i, total, total)
    suffix = bytearray(s[old_end:])
    fields = [(29, '<I', L - 1, total - 1), (373, '<I', L, total), (409, '<H', L - 1, total - 1),
              (411, '<H', L, total), (441, '<H', L - 1, total - 1)]
    for off, fmt, old, new in fields:
        if struct.unpack_from(fmt, suffix, off)[0] != old:
            raise ValueError('template field at +%d is not the expected length; use the bundled template' % off)
        struct.pack_into(fmt, suffix, off, min(new, 0xFFFF if fmt == '<H' else 0xFFFFFFFF))
    return bytes(s[:p]) + chain + bytes(suffix)


def _write_ole(streams, out):
    try:
        import pythoncom
        from win32com import storagecon
    except ImportError as e:
        raise RuntimeError('writing .inp files needs pywin32 (Windows): pip install "inp2unicode[write]"') from e
    if os.path.exists(out):                  # write() has checked that this is wanted
        os.remove(out)
    flags = storagecon.STGM_CREATE | storagecon.STGM_SHARE_EXCLUSIVE
    stg = pythoncom.StgCreateDocfile(os.path.abspath(out), flags | storagecon.STGM_READWRITE, 0)
    order = [n for n in ('DocumentInfo', STREAM) if n in streams] + [n for n in streams if n not in ('DocumentInfo', STREAM)]
    for name in order:
        st = stg.CreateStream(name, flags | storagecon.STGM_WRITE, 0, 0)
        st.Write(streams[name])
        st.Commit(0)
        del st
    stg.Commit(0)
    del stg


def write(paragraphs, out, template=None, overwrite=False):
    """Write the paragraphs (list of str) to a new .inp file. Returns {char: count} of dropped characters.

    An existing file is only replaced with ``overwrite=True``.
    """
    if os.path.exists(out) and not overwrite:
        raise FileExistsError('%s already exists' % out)
    if template is None:
        template = resources.files(__package__).joinpath('data', 'template.inp')
    with resources.as_file(template) if not isinstance(template, (str, os.PathLike)) else _nullctx(template) as tpl:
        with olefile.OleFileIO(str(tpl)) as o:
            streams = {'/'.join(x): o.openstream(x).read() for x in o.listdir()}
    rev, dropped = reverse_table(), {}
    chain, total = bytearray(), 0
    for t in paragraphs:
        body = encode_paragraph(t, rev, dropped) + b'\r'
        chain += struct.pack('<I', len(body)) + body
        total += len(body)
    streams[STREAM] = _patch(streams[STREAM], bytes(chain), total)
    _write_ole(streams, out)
    return dropped


class _nullctx:
    def __init__(self, v):
        self.v = v

    def __enter__(self):
        return self.v

    def __exit__(self, *a):
        return False
