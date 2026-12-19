"""URL slug generation."""
import re
import unicodedata


def slugify(text, max_length=50):
    """Turn arbitrary text into a URL slug.

    Rules:
      * Accented Latin letters are converted to plain ASCII ("Café" -> "cafe").
        Characters with no ASCII equivalent are dropped.
      * The result is lowercase.
      * Every run of characters that are not ASCII letters or digits becomes a
        single hyphen.
      * No leading or trailing hyphens.
      * The slug is cut to at most `max_length` characters, and a cut never
        leaves a trailing hyphen.
      * If nothing is left, return "n-a".
    """
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    slug = slug[:max_length + 1].rstrip("-")
    return slug or "n-a"
