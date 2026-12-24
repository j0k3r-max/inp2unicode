"""Put each speaker name of a converted play on the same line as the dialogue.

InPage scripts keep "speaker:" and the dialogue in separate paragraphs. This reads a
converted .txt and writes a new one with them joined, as they appear in print:

    python tools/join_speakers.py play.txt play_joined.txt

- A speaker line is a line of at most 4 words that ends in a colon.
- A speaker line repeated with nothing said in between is written once.
- Blank lines are left out. Every other line is kept as it is.
"""
import re
import sys

NOT_SPEAKERS = {'کردار'}                 # "cast:" heading
VERB = re.compile(r'(^|\s)(چھِ|چھُ|چھ)(\s|$)')      # "so-and-so writes:" is a sentence


def speaker(line):
    """The speaker's name if the line is only a speaker label, else None."""
    m = re.fullmatch(r'\s*([^:]*[^:\s])\s*:+\s*', line)
    if not m:
        return None
    name = ' '.join(m.group(1).split())
    if name in NOT_SPEAKERS or len(name.split()) > 4 or VERB.search(name):
        return None
    return name


def join(lines):
    out, waiting = [], None
    for line in lines:
        if not line.strip():
            continue
        name = speaker(line)
        if name:
            if waiting and waiting != name:
                out.append(waiting + ':')
            waiting = name
        elif waiting:
            out.append(waiting + ': ' + line.strip())
            waiting = None
        else:
            out.append(line.strip())
    if waiting:
        out.append(waiting + ':')
    return out


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding='utf-8-sig') as f:
        result = join(f.read().split('\n'))
    with open(sys.argv[2], 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(result) + '\n')
    print(len(result), 'lines ->', sys.argv[2])