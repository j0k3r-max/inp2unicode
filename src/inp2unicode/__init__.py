"""Convert InPage 2.x / 2009 documents (.inp, .B01) to Unicode text."""
__version__ = '0.1.0'

from .reader import convert, convert_paragraph, load_table, paragraphs, read_stream  # noqa: E402,F401