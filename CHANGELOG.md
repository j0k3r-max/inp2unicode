# Changelog

## 0.2.1 (2026-12-25)

Checked against a 170-page print of Urdu and Kashmiri radio dramas.

### Fixed
- Hamza typed inside a word is written the way it prints: `کوئی` (was `کوءی`), `جاؤں`
  (was `جاءوں`). At the end of a word it stays `ء`.
- Codes `04` and `A9` no longer show as `�`: `A9` prints nothing and `04` an empty box.
  `BF` is left out where there is no letter before it, and is otherwise still unidentified.

## 0.2.0 (2026-12-24)

Text converted with 0.1.0 should be converted again: several signs were wrong.

### Fixed
- Signs corrected after comparing with printed pages: `/` (was `،`), `ۄ` (was `وٚ`), `ؠ` (was
  `ٮ۪`), `؍` after list numbers (was `۔`), and the two quote shapes (were swapped).
- Text was skipped in documents with a 5-byte marker between paragraphs.
- Paragraphs longer than about 10,000 characters were skipped.
- Files with the same name in different folders overwrote each other in `--out-dir`.
- A document with no text was reported as converted.
- `codes`, `context` and `write` print a short message for a missing file or bad code.

### Added
- Codes for `؛`, `؎`, `!`, `ئ`, the name sign `ؔ`, `ؐ` and the year sign (U+0601).
- Vowel signs typed after a space are put back on their letter.
- `tools/join_speakers.py` for plays.
- MIT licence.

### Changed
- `write` does not replace an existing file unless `--force` (`overwrite=True` in Python) is given.

## 0.1.0 (2026-12-19)

First version.
