Add two options to wordcount.py:

1. `--top N`: after the existing "words: <total>" line, print the N most common words, one per line, formatted exactly as two spaces, the word, a colon, a space and the count (for example `  the: 12`). Count words case-insensitively and print them lowercase, using the same word definition the script already uses. Sort by count, highest first, and break ties alphabetically. N must be a positive integer. Anything else should be rejected the normal argparse way (error message, exit status 2). If there are fewer than N distinct words, print all of them.

2. `--json`: instead of the text output, print a single JSON object on one line: `{"words": <total>}`, plus `"top": [[word, count], ...]` when `--top` is also given, in the same order as above.

Both options must work for a file argument and for stdin. Keep the existing behaviour unchanged when neither option is used. Add tests under tests/ and run them before you finish.
