import os
import unicodedata
from pathlib import Path

import pytest

from inp2unicode import cli, convert, convert_paragraph, load_table
from inp2unicode.reader import attach_loose_marks, paragraphs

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


def test_hamza_inside_word_is_joined():
    assert convert_paragraph(u(0x9C, 0xA2, 0xA3, 0xA4), TABLE) == 'کوئی'
    assert convert_paragraph(u(0x87, 0x81, 0xA3, 0xA2, 0xA1), TABLE) == 'جاؤں'
    assert convert_paragraph(u(0xA6, 0xA2, 0xA3, 0xA5), TABLE) == 'ہوئے'


def test_hamza_at_end_of_word_stays():
    talaba = (0x96, 0x9E, 0x82, 0x81, 0xA3)
    assert convert_paragraph(u(*talaba), TABLE) == 'طلباء'
    assert convert_paragraph(u(*talaba, 0x20, 0x9C, 0xA4), TABLE) == 'طلباء کی'
    assert convert_paragraph(u(*talaba, 0xED), TABLE) == 'طلباء،'
    assert convert_paragraph(u(*talaba, 0x04, 0x20, 0x9C, 0xA4), TABLE) == 'طلباء کی'


def test_codes_that_print_nothing():
    assert convert_paragraph(u(0x9F, 0xA9, 0xE9), TABLE) == 'م:'
    assert convert_paragraph(u(0xBF, 0xBF, 0xE8), TABLE) == '☆'
    assert convert_paragraph(u(0x9F, 0xBF), TABLE) == 'م\ufffd'


def test_digit_runs_are_reversed():
    # stored as ۸ ۸ ۹ ۱ (visual order) -> ۱۹۸۸
    assert convert_paragraph(u(0xD8, 0xD8, 0xD9, 0xD1), TABLE) == '۱۹۸۸'


def test_english_and_tabs_pass_through():
    assert convert_paragraph(u(0x9F, 'ABC', 0x9F) + b'\t', TABLE) == 'مABCم\t'


@pytest.mark.parametrize('mode,expected', [('replace', 'م\ufffdم'), ('drop', 'مم'), ('hex', 'م[40]م')])
def test_unknown_codes(mode, expected):
    assert convert_paragraph(u(0x9F, 0x40, 0x9F), TABLE, mode) == expected


# ---- whole documents ---------------------------------------------------------------

def test_marker_between_paragraphs():
    # some documents put 00 00 00 00 + 00/01 between paragraphs
    def para(body):
        return (len(body) + 1).to_bytes(4, 'little') + body + b'\r'
    a, b, c = u(0x9F, 0x81, 0x9F), u(0x82, 0x81, 0x82), u(0x83, 0x81, 0x83)
    stream = (b'\xff' * 8 + para(b'') + b'\0\0\0\0\1' + para(a) + b'\0\0\0\0\1' + para(b)
              + b'\0\0\0\0\0' + para(c) + b'\0\0\0\0\0' + b'\xff' * 8)
    assert paragraphs(stream) == [a, b, c]


def test_very_long_paragraph():
    def para(body):
        return (len(body) + 1).to_bytes(4, 'little') + body + b'\r'
    a, b = u(0x9F, 0x81, 0x9F), u(0x82, 0x81) * 20000
    assert paragraphs(b'\xff' * 8 + para(a) + para(b) + para(a) + b'\xff' * 8) == [a, b, a]


def test_single_paragraph_document():
    assert convert(FIX / 'tmpl_a.inp') == ['افسانہ']


def test_document_matches_its_source_text():
    # test3.inp was written from the first 5 paragraphs of test_text.txt by an early writer
    # that had no codes for ؠ and ۄ (left out). أ is written as alef + wavy hamza (reads
    # back as ٲ) and Arabic ه as ہ.
    # It wrote وٚ with the ring-waw code, so that reads back as ۄ.
    want = [nfc(p).replace('ؠ', '').replace('ۄ', '').replace('وٚ', 'ۄ').replace('أ', 'ٲ').replace('ه', 'ہ')
            for p in source_paras()[:5]]
    assert convert(FIX / 'test3.inp') == [nfc(w) for w in want]


def test_signs_read_off_print():
    # Checked against the printed Mann Ki Baat script: slash and comma are different codes,
    # and so are waw with a ring and waw with a v.
    codes = [0xDF, 0xED, 0xEA, 0x2C, 0x2E, 0xA2, 0x3B, 0xFE, 0xFD]
    assert ''.join(load_table()[c] for c in codes) == '/،؛ؠۄوٚ’‘'


def test_signs_read_off_syllabus_and_anhaar_prints():
    assert ''.join(load_table()[c] for c in (0xF3, 0xF1, 0xF2, 0xF8)) == '۔؍؎\u0610'
    # year sign: stored after the (reversed) digits, comes before them in Unicode
    year = bytes([4, 0xD2, 4, 0xD6, 4, 0xD9, 4, 0xD1, 4, 0xF7])
    assert convert_paragraph(year, load_table()) == '\u0601۱۹۶۲'
    assert convert_paragraph(year[:-2] + b' ' + year[-2:], load_table()) == '\u0601۱۹۶۲ '
    from inp2unicode.writer import encode_paragraph, reverse_table
    assert encode_paragraph('\u0601۱۹۶۲', reverse_table(), {}) == year


@pytest.mark.parametrize('typed,want', [
    ('دو ٚن', 'دوٚن'), ('ناو ُت', 'ناوُت'), ('ا ِنسان', 'اِنسان'),           # inside a word
    ('گو ٚو', 'گوٚو'), ('و  ٚونُس', 'ووٚنُس'), ('د ٚویم', 'دوٚیم'),         # which waw
    ('نہ ٕبلکہِ', 'نہٕ بلکہِ'), ('چھے ٚافسانہ', 'چھےٚ افسانہ'),             # end of the word before
    ('اتہ ِ چھُ', 'اتہِ چھُ'), ('زبانہِ ِاِظہارس', 'زبانہِ اِظہارس'),        # typed alone, typed twice
    ('1957  ٕ', '1957  ٕ'), ('\t ُ', '\t ُ'), ('یہِ چھُ', 'یہِ چھُ')])       # left alone
def test_loose_marks(typed, want):
    assert attach_loose_marks(typed) == want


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
    # ٮ۪ comes back as ؠ, which is what InPage prints;
    # أ comes back as ٲ and Arabic ه as ہ
    want = [nfc(nfc(p).replace('ٮ۪', 'ؠ').replace('أ', 'ٲ').replace('ه', 'ہ'))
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


def test_cli_same_name_in_two_folders(tmp_path):
    for d in 'ab':
        (tmp_path / d).mkdir()
        (tmp_path / d / 'x.inp').write_bytes((FIX / ('tmpl_a.inp' if d == 'a' else 'codechart.inp')).read_bytes())
    out = tmp_path / 'out'
    assert cli.main(['convert', str(tmp_path / 'a'), str(tmp_path / 'b'), '--out-dir', str(out)]) == 0
    assert sorted(os.listdir(out)) == ['x.txt', 'x_2.txt']
    assert (out / 'x.txt').read_text(encoding='utf-8') == 'افسانہ\n'


def test_cli_no_text_is_a_failure(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, 'convert', lambda *a: [])
    out = tmp_path / 'x.txt'
    assert cli.main(['convert', str(FIX / 'tmpl_a.inp'), '-o', str(out)]) == 1
    assert 'no text found' in capsys.readouterr().err
    assert not out.exists()


def test_cli_errors_are_short_messages(tmp_path, capsys):
    assert cli.main(['codes', str(tmp_path / 'none.inp')]) == 1
    assert capsys.readouterr().err.startswith('error: ')
    with pytest.raises(SystemExit):
        cli.main(['context', str(FIX / 'tmpl_a.inp'), 'ZZ'])


def test_write_keeps_existing_file(tmp_path):
    from inp2unicode.writer import write
    out, src = tmp_path / 'mine.inp', tmp_path / 'src.txt'
    out.write_text('important')
    src.write_text('متن', encoding='utf-8')
    with pytest.raises(FileExistsError):
        write(['متن'], out)
    assert cli.main(['write', str(src), str(out)]) == 1
    assert out.read_text() == 'important'


def test_write_force_replaces(tmp_path):
    pytest.importorskip('pythoncom')
    out, src = tmp_path / 'mine.inp', tmp_path / 'src.txt'
    out.write_text('old')
    src.write_text('متن', encoding='utf-8')
    assert cli.main(['write', str(src), str(out), '--force']) == 0
    assert convert(out) == ['متن']
