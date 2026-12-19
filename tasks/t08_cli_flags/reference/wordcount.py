"""Count words in a file (or stdin)."""
import argparse
import json
import re
import sys
from collections import Counter

WORD = re.compile(r"[A-Za-z']+")


def words(text):
    return WORD.findall(text)


def positive_int(value):
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a positive integer")
    if n < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return n


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", help="file to read (default: stdin)")
    parser.add_argument("--top", type=positive_int, metavar="N")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.file:
        with open(args.file, encoding="utf-8") as f:
            text = f.read()
    else:
        text = sys.stdin.read()

    found = words(text)
    top = None
    if args.top:
        counts = Counter(w.lower() for w in found)
        top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:args.top]

    if args.json:
        out = {"words": len(found)}
        if top is not None:
            out["top"] = [[w, c] for w, c in top]
        print(json.dumps(out))
        return
    print("words: %d" % len(found))
    for w, c in top or []:
        print("  %s: %d" % (w, c))


if __name__ == "__main__":
    main()
