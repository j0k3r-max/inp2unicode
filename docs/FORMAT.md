# The InPage 2.x / 2009 file format (as found)

Nothing here comes from official documentation; it was worked out from real files.

## Container

An `.inp` file (and an InPage `.B01` backup) is an **OLE compound file**, the same container
old Microsoft Office `.doc` files use. Inside are a few streams; the text is in the stream
called **`InPage100`**, mixed with binary layout data (pages, text boxes, styles, line records).

## Paragraphs

Text is stored as runs of paragraphs:

```
[4-byte little-endian length L][L bytes, the last one 0x0D]
[4-byte length][bytes ... 0x0D]
...
```

Some documents (the Radio Kashmir drama script, for one) put a 5-byte marker between
paragraphs: `00 00 00 00` followed by `00` or `01`. It is skipped; its meaning is unknown.

The reader scans the stream for runs of at least two such paragraphs whose bytes are all
valid text (below), which separates real text from the binary data around it. If a document
has only one paragraph, single paragraphs with at least two Urdu characters are accepted.

## Inside a paragraph

| Bytes | Meaning |
|---|---|
| `0x04 XX` | Urdu/Kashmiri character with InPage code `XX` |
| `0x20`–`0x7E` | English (ASCII) character |
| `0x09` | tab |
| `0x0B` | line break inside the paragraph |

Special rules:

- **Digits** (`D0`–`D9`, `۰`–`۹`) are stored in visual order, so each run is reversed.
- **`ے` inside a word**: InPage draws `ے` (code `A5`) as `ی` when a letter follows it, so it is
  converted to `ی`.
- **Vowel sign after a space**: typists do this to place the sign better in print. It is put back
  on its letter: `دو ٚن` → `دوٚن`, `نہ ٕبلکہِ` → `نہٕ بلکہِ`. After a digit or tab it is left as typed.
- **Wavy hamza** (`3E`) after alef is the Kashmiri letter `ٲ`.
- **Hamza** (`A3`) with a letter right after it is drawn joined: `ئ`, or `ؤ` together with a
  following waw. Otherwise it is `ء`.
- `A9` prints nothing and `04 04` prints an empty box; both are left out of the text.

## The code table

`src/inp2unicode/data/codes.json` maps each code (hex) to its Unicode text. It was seeded
from the commonly published InPage letter codes, then checked and extended by aligning
documents' codes with decoded PDFs of the same documents printed from InPage 2009
(`tools/learn_codes.py`), and by reading unknown codes in context (`inp2unicode context`).

Kashmiri-specific codes found:

| Code | Character | Example |
|---|---|---|
| `3E` | wavy hamza (after alef: `ٲ`) | `کٲشُر` |
| `3D` | `ٕ` | `تہٕ` |
| `3A` | `ٛ` | `منٛز` |
| `3B` | `ٚ` | `ریٚش` |
| `B0` | `ٖ` | `عیٖسوی` |
| `BE` | `ٗ` | `صوٗفی` |
| `3F` | `ٟ` | `سٟتۍ` |
| `2F` | `ۍ` | `زبأنۍ` |
| `2E` | `ۄ` | `گۄو` |
| `2C` | `ؠ` | `لل دؠد` |
| `DF` | `/` (the comma `،` is `ED`) | |
| `EA` | `؛` | |
| `F3` | `۔` full stop | |
| `F1` | `؍` after list numbers | `1؍` |
| `F2` | `؎` before verse, after footnote numbers | |
| `F7` | U+0601, year sign under the digits (typed after the year, moved before it) | |
| `F8` | `ؐ` | `النبیؐ` |
| `FE`, `FD` | `’`, `‘` (opening, closing, in the shapes InPage prints) | `’’من کی بات‘‘` |

`DA` = `!`, `CF` = `ؔ` (name sign) and `B7` = `ئ` were read off a printed PDF of the drama script.

Still unidentified (shown as `�`): `40`, `BF`, `B1`, `C9`,
`CA`, `FC` and a few others, mostly in Arabic text.

## Checks

| Document | Characters | Unidentified | Decoded-PDF lines matching (median) |
|---|---|---|---|
| Anhaar, Akhtar Mohi-ud-Din special issue | 218,726 | 1 | 91.8% |
| Syllabus of M.A. Kashmiri | 27,334 | 0 | 92.9% |
| Radio Kashmir, Mann Ki Baat script, 28 Dec 2025 | 19,139 | 0 | read against the print |

The match figure is limited by the PDF decoder's own errors (about 7–8%), not by the
converter: every mismatch inspected was a decoder error.

## Writing

The writer patches a minimal InPage-made template (`data/template.inp`: one text box, one
paragraph). Comparing two templates that differ only in text length showed which fields
depend on the text:

- section offsets in the stream header (`(u32 offset, u16 id)` entries from byte 18),
- a pair of equal u32 length fields before the text,
- length fields in the stored line record after the text (+29, +373, +409, +411, +441).

The writer updates all of them; the stored line-layout numbers are left as they are, and
InPage lays the text out again on opening. Verified with 1, 5 and 40 Kashmiri paragraphs.
Large real documents can't be used as templates: their stored layout refers to their own
text and InPage closes when opening such a patched file.
