"""Command line: inp2unicode convert | codes | context | write."""
import argparse
import os
import sys

from . import __version__
from .reader import UNKNOWN_MODES, code_counts, contexts, convert, load_table

EXTS = ('.inp', '.b01')


def _inputs(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, _, files in os.walk(p):
                for f in sorted(files):
                    if f.lower().endswith(EXTS):
                        yield os.path.join(root, f)
        else:
            yield p


def _hex_code(s):
    try:
        code = int(s, 16)
    except ValueError:
        code = -1
    if not 0 <= code <= 0xFF:
        raise argparse.ArgumentTypeError('%r is not a hex code like DA' % s)
    return code


def _free_name(path, used):
    """path, or path with _2, _3 ... added if this run has already written a file there."""
    stem, ext = os.path.splitext(path)
    n, out = 1, path
    while os.path.normcase(os.path.abspath(out)) in used:
        n += 1
        out = '%s_%d%s' % (stem, n, ext)
    used.add(os.path.normcase(os.path.abspath(out)))
    return out


def cmd_convert(a):
    table = load_table(a.table)
    files = list(_inputs(a.inputs))
    if not files:
        print('no .inp or .B01 files found', file=sys.stderr)
        return 1
    if a.output and len(files) > 1:
        print('-o works with one input; use --out-dir for several', file=sys.stderr)
        return 2
    failed, used = 0, set()
    for f in files:
        try:
            paras = convert(f, table, a.unknown)
        except Exception as e:                      # keep going through a batch
            print('FAILED %s: %s' % (f, e), file=sys.stderr)
            failed += 1
            continue
        if not any(p.strip() for p in paras):
            print('FAILED %s: no text found' % f, file=sys.stderr)
            failed += 1
            continue
        text = '\n'.join(paras) + '\n'
        if a.output == '-' or (not a.output and not a.out_dir and len(files) == 1 and not a.next_to):
            sys.stdout.write(text)
            continue
        if a.output:
            out = a.output
        else:
            base = os.path.basename(f) + '.txt' if f.lower().endswith('.b01') else os.path.splitext(os.path.basename(f))[0] + '.txt'
            out = os.path.join(a.out_dir or os.path.dirname(os.path.abspath(f)), base)
            out = _free_name(out, used)       # same file name in two folders
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, 'w', encoding='utf-8-sig' if a.bom else 'utf-8', newline='\n') as fh:
            fh.write(text)
        unk = text.count('\ufffd') if a.unknown == 'replace' else None
        print('%s -> %s  (%d paragraphs, %d characters%s)' % (
            f, out, len(paras), len(text), '' if unk is None else ', %d unidentified' % unk), file=sys.stderr)
    return 1 if failed else 0


def cmd_codes(a):
    table = load_table(a.table)
    counts = code_counts(a.input)
    for code, n in sorted(counts.items(), key=lambda x: -x[1]):
        ch = table.get(code)
        print('%02X  %7d  %s' % (code, n, repr(ch) if ch is not None else 'UNKNOWN'))
    return 0


def cmd_context(a):
    for code, snippets in contexts(a.input, a.codes, load_table(a.table), a.n).items():
        print('== %02X (%d shown)' % (code, len(snippets)))
        for s in snippets:
            print('   ' + s)
    return 0


def cmd_write(a):
    from .writer import write
    with open(a.text, encoding='utf-8-sig') as f:
        paras = [l.rstrip('\r\n') for l in f if l.strip()]
    if a.max_paras:
        paras = paras[:a.max_paras]
    if os.path.exists(a.output) and not a.force:
        print('%s already exists; use --force to replace it' % a.output, file=sys.stderr)
        return 1
    dropped = write(paras, a.output, a.template, overwrite=a.force)
    print('wrote %s (%d paragraphs)' % (a.output, len(paras)), file=sys.stderr)
    if dropped:
        print('characters with no InPage code (left out): %s' % ', '.join(
            '%r x%d' % kv for kv in sorted(dropped.items(), key=lambda x: -x[1])), file=sys.stderr)
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding='utf-8')
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog='inp2unicode', description='Convert InPage 2.x/2009 documents (.inp, .B01) to Unicode text.')
    p.add_argument('--version', action='version', version=__version__)
    sub = p.add_subparsers(dest='cmd')

    c = sub.add_parser('convert', help='convert documents to UTF-8 text (default command)')
    c.add_argument('inputs', nargs='+', help='.inp/.B01 files or folders (searched recursively)')
    c.add_argument('-o', '--output', help="output file for a single input ('-' = print)")
    c.add_argument('-d', '--out-dir', help='folder for the .txt files (one per input)')
    c.add_argument('-n', '--next-to', action='store_true', help='write each .txt next to its input')
    c.add_argument('-u', '--unknown', choices=UNKNOWN_MODES, default='replace',
                   help='unidentified codes: replace with U+FFFD (default), drop, or show as [XX]')
    c.add_argument('--bom', action='store_true', help='write UTF-8 with a BOM (helps old Windows Notepad)')
    c.add_argument('--table', help='use another code table (JSON, hex code -> text)')
    c.set_defaults(func=cmd_convert)

    k = sub.add_parser('codes', help='list the character codes a document uses, with counts')
    k.add_argument('input')
    k.add_argument('--table')
    k.set_defaults(func=cmd_codes)

    x = sub.add_parser('context', help='show codes in context, to identify unknown ones')
    x.add_argument('input')
    x.add_argument('codes', nargs='+', type=_hex_code, help='hex codes, e.g. DA CF')
    x.add_argument('-n', type=int, default=5, help='snippets per code')
    x.add_argument('--table')
    x.set_defaults(func=cmd_context)

    w = sub.add_parser('write', help='write a new .inp file from UTF-8 text (Windows, needs pywin32)')
    w.add_argument('text', help='UTF-8 text file, one paragraph per line')
    w.add_argument('output', help='the .inp file to create')
    w.add_argument('--template', help='InPage-made single-paragraph template (default: bundled)')
    w.add_argument('--max-paras', type=int, help='write only the first N paragraphs')
    w.add_argument('-f', '--force', action='store_true', help='replace the output file if it exists')
    w.set_defaults(func=cmd_write)

    if argv and argv[0] not in sub.choices and not argv[0].startswith('-'):
        argv.insert(0, 'convert')                 # `inp2unicode file.inp` = convert
    a = p.parse_args(argv)
    if not a.cmd:
        p.print_help()
        return 0
    try:
        return a.func(a)
    except (OSError, ValueError, RuntimeError) as e:
        print('error: %s' % e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
