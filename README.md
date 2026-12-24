# inp2unicode

Convert **InPage 2.x / InPage 2009** documents (`.inp`, and `.B01` backups) to Unicode
Kashmiri and Urdu text.

InPage stores text in its own private character codes, so its files can't be opened or
searched outside InPage. This tool reads the text straight out of the file: no PDF, no
OCR, no guessing of letters. The words are the author's own; the few things that are tidied
(such as vowel signs typed after a space) are listed under
[What the converter handles](#what-the-converter-handles).

```
inp2unicode "Anhaar special issue.inp" -o anhaar.txt
```

## Install

Needs Python 3.9 or newer.

```powershell
git clone https://github.com/j0k3r-max/inp2unicode.git
cd inp2unicode
python -m venv .venv
.\.venv\Scripts\pip install -e .
```

Then run `.\.venv\Scripts\inp2unicode` (or activate the environment with
`.\.venv\Scripts\Activate.ps1` and just type `inp2unicode`).

To also write `.inp` files (Windows only), install with `pip install -e ".[write]"`.

## Converting

| Task | Command |
|---|---|
| Print one document's text | `inp2unicode document.inp` |
| Save one document | `inp2unicode document.inp -o out.txt` |
| Convert a whole folder (searched recursively) into another folder | `inp2unicode convert D:\books --out-dir D:\books_text` |
| Save each `.txt` next to its `.inp` | `inp2unicode convert D:\books --next-to` |
| Show unidentified codes as `[XX]` instead of `�` | `inp2unicode document.inp -u hex` |
| Leave unidentified codes out | `inp2unicode document.inp -u drop` |
| Add a BOM so old Notepad shows Urdu correctly | `inp2unicode document.inp -o out.txt --bom` |

Output is UTF-8, one paragraph per line. A batch keeps going past a file it can't read or that
has no text, prints `FAILED` for it, and ends with exit code 1. If two folders hold files with
the same name, the second is saved as `name_2.txt`.

## What the converter handles

- Urdu and Kashmiri letters, vowel signs and the Kashmiri marks `ٕ ٚ ٛ ٖ ٗ ٟ`.
- `ٲ` (alef followed by InPage's wavy hamza), `ۍ`, `ؠ` and `ۄ`. Waw with a ring (`ۄ`) and waw
  with a v (`وٚ`) are different signs in InPage and are kept apart.
- `ے` typed inside a word (InPage draws it as `ی`) becomes `ی`.
- Urdu digits, which InPage stores in reverse order, are turned back.
- A vowel sign typed after a space is put back on its letter (`دو ٚن` → `دوٚن`).
- English text, tabs and line breaks inside paragraphs.
- Documents with any number of text boxes, and single-paragraph documents.

Results on real documents, checked against prints of them (for Anhaar, the first 78 pages):

| Document | Characters | Unidentified |
|---|---|---|
| Anhaar, Akhtar Mohi-ud-Din special issue | 218,726 | 1 |
| Syllabus of M.A. Kashmiri | 27,334 | 0 |
| Radio Kashmir, Mann Ki Baat script, 28 Dec 2025 | 19,139 | 0 |
| Radio Kashmir, drama script (دم کوٹھٕر) | 95,001 | 0 |

## Unknown codes

A few rare codes, mostly punctuation in Arabic passages, are not identified yet (
`40`, `BF`, `B1`, `C9`, `CA`, `FC`, ...). They show as `�`.
To identify one:

```powershell
inp2unicode codes document.inp            # every code used, with counts; unknown ones marked
inp2unicode context document.inp 40 BF    # each code shown in the words around it
```

Once you know what a code means, add it to `src/inp2unicode/data/codes.json`
(`"40": "…"`), or keep your own copy and pass `--table my_codes.json`.

## Writing .inp files

```powershell
inp2unicode write text.txt out.inp            # one paragraph per line
```

Makes an InPage 2009 document from Unicode text, so InPage can typeset known text (it
can't import or paste Unicode itself). Windows only; needs `pip install -e ".[write]"`.

- Text longer than one page needs pages added in InPage (Insert → Page); it then flows onto them.
- Characters with no InPage code are left out and listed.
- An existing `out.inp` is not replaced unless you add `--force`.
- `ٮ۪` is written as `ؠ`, `أ` as `ٲ`, Arabic `ه` as `ہ`.

## Using it from Python

```python
from inp2unicode import convert

paragraphs = convert("document.inp")             # list of str
text = "\n".join(paragraphs)
```

## Repository layout

| Path | What |
|---|---|
| `src/inp2unicode/reader.py` | reads the file and converts the text |
| `src/inp2unicode/writer.py` | writes `.inp` files |
| `src/inp2unicode/cli.py` | the `inp2unicode` command |
| `src/inp2unicode/data/codes.json` | InPage code → Unicode table |
| `src/inp2unicode/data/template.inp` | InPage-made template used by the writer |
| `docs/FORMAT.md` | the `.inp` file format and how the code table was found |
| `tools/learn_codes.py` | find codes by aligning an `.inp` with a decoded PDF of it (needs `rapidfuzz`) |
| `tools/join_speakers.py` | plays: put each speaker name on the same line as the dialogue |
| `tools/verify_against_pdf.py` | check a conversion against a decoded PDF (needs `rapidfuzz`) |
| `CHANGELOG.md` | what changed in each version |
| `tests/` | tests, with small sample documents |

Run the tests with `pip install -e ".[dev,write]"` then `pytest`.

Put your own documents in `input/` and results in `output/` inside this folder if you like:
both are ignored by git, so they never end up in the repository.

## Licence

[MIT](LICENSE)
