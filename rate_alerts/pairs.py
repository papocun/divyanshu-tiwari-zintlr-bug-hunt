"""
Currency-pair parsing.

Pairs reach us in many shapes because they come from URLs, CSV files and user input:
    "USD/INR", "usd/inr", " USD/INR ", "USD%2FINR" (URL-encoded slash), "USD-INR"
"""

from urllib.parse import unquote


class InvalidPair(ValueError):
    pass


def parse_pair(raw):
    """Returns (base, quote) as UPPERCASE 3-letter codes, or raises InvalidPair."""
    if not isinstance(raw, str):
        raise InvalidPair("pair must be a string")
    text = unquote(raw).strip().upper().replace("-", "/")
    parts = text.split("/")
    if len(parts) != 2 or not all(len(p) == 3 and p.isalpha() for p in parts):
        raise InvalidPair("bad pair: %r" % raw)
    return parts[0], parts[1]


def canonical(raw):
    """'usd%2finr' -> 'USD/INR'"""
    base, quote = parse_pair(raw)
    return "%s/%s" % (base, quote)
