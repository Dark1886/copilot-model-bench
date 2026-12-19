"""Count words in a file (or stdin)."""
import argparse
import re
import sys

WORD = re.compile(r"[A-Za-z']+")


def words(text):
    return WORD.findall(text)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", help="file to read (default: stdin)")
    args = parser.parse_args(argv)

    if args.file:
        with open(args.file, encoding="utf-8") as f:
            text = f.read()
    else:
        text = sys.stdin.read()

    print("words: %d" % len(words(text)))


if __name__ == "__main__":
    main()
