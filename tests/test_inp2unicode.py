import os
import unicodedata
from pathlib import Path

import pytest

from inp2unicode import cli, convert, convert_paragraph, load_table

FIX = Path(__file__).parent / 'fixtures'
TABLE = load_table()


def source_paras():
    with open(FIX / 'test_text.txt', encoding='utf-8-sig') as f:
        return [l.rstrip('\n') for l in f if l.strip()]


def nfc(s):
    return unicodedata.normalize('NFC', s)


def u(*codes):
    """Paragraph bytes from InPage codes (ints) and ASCII strings."""
    out = bytearray()
    for c in codes:
        out += c.encode() if isinstance(c, str) else bytes([4, c])
    return bytes(out)


# ---- single paragraphs -------------------------------------------------------------

def test_letters():
    assert convert_paragraph(u(0x9C, 0x93, 0x9F, 0xA4, 0x8E), TABLE) == 'کشمیر'


def test_wavy_hamza_after_alef_is_kashmiri_alef():
    assert convert_paragraph(u(0x9C, 0x81, 0x3E, 0x93, 0xAC, 0x8E), TABLE) == nfc('کٲشُر')


def test_yeh_barree_inside_word_becomes_yeh():
    # ے followed by a letter is drawn as ی; at the end of a word it stays ے
    assert convert_paragraph(u(0x9E, 0xA5, 0x9C), TABLE) == 'لیک'
    assert convert_paragraph(u(0x9E, 0xA5), TABLE) == 'لے'


def test_digit_runs_are_reversed():
    # stored as ۸ ۸ ۹ ۱ (visual order) -> ۱۹۸۸
    assert convert_paragraph(u(0xD8, 0xD8, 0xD9, 0xD1), TABLE) == '۱۹۸۸'


def test_english_and_tabs_pass_through():
    assert convert_paragraph(u(0x9F, 'ABC', 0x9F) + b'\t', TABLE) == 'مABCم\t'


@pytest.mark.parametrize('mode,expected', [('replace', 'م\ufffdم'), ('drop', 'مم'), ('hex', 'م[DA]م')])
def test_unknown_codes(mode, expected):
    assert convert_paragraph(u(0x9F, 0xDA, 0x9F), TABLE, mode) == expected


# ---- whole documents ---------------------------------------------------------------

def test_single_paragraph_document():
    assert convert(FIX / 'tmpl_a.inp') == ['افسانہ']


def test_document_matches_its_source_text():
    # test3.inp was written from the first 5 paragraphs of test_text.txt by an early writer
    # that had no codes for ؠ and ۄ (left out). أ is written as alef + wavy hamza (reads
    # back as ٲ) and Arabic ه as ہ.
    want = [nfc(p).replace('ؠ', '').replace('ۄ', '').replace('أ', 'ٲ').replace('ه', 'ہ')
            for p in source_paras()[:5]]
    assert convert(FIX / 'test3.inp') == [nfc(w) for w in want]


def test_not_an_inp_file(tmp_path):
    bad = tmp_path / 'x.inp'
    bad.write_bytes(b'hello')
    with pytest.raises(ValueError, match='not an InPage document'):
        convert(bad)


# ---- writer round trip -------------------------------------------------------------

def test_write_then_read_back(tmp_path):
    pytest.importorskip('pythoncom')
    from inp2unicode.writer import write
    paras = source_paras()
    out = tmp_path / 'round.inp'
    dropped = write(paras, out)
    assert dropped == {}
    # ؠ and ۄ have no InPage code of their own and come back as ٮ۪ and وٚ;
    # أ comes back as ٲ and Arabic ه as ہ
    want = [nfc(nfc(p).replace('ؠ', 'ٮ۪').replace('ۄ', 'وٚ').replace('أ', 'ٲ').replace('ه', 'ہ'))
            for p in paras]
    assert convert(out) == want


# ---- command line ------------------------------------------------------------------

def test_cli_convert_folder(tmp_path, capsys):
    rc = cli.main(['convert', str(FIX), '--out-dir', str(tmp_path)])
    assert rc == 0
    names = sorted(os.listdir(tmp_path))
    assert names == ['codechart.txt', 'test3.txt', 'tmpl_a.txt']
    assert (tmp_path / 'tmpl_a.txt').read_text(encoding='utf-8') == 'افسانہ\n'


def test_cli_default_command_prints(capsys):
    assert cli.main([str(FIX / 'tmpl_a.inp')]) == 0
    assert capsys.readouterr().out == 'افسانہ\n'


def test_cli_codes(capsys):
    assert cli.main(['codes', str(FIX / 'tmpl_a.inp')]) == 0
    assert "81" in capsys.readouterr().out
