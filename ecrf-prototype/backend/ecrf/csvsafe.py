"""CSV cells that a spreadsheet will not run.

Shared by every CSV the app writes (the listing export in api/reports.py and
the SDTM tables in export.py), so the rule is written once."""

import re

# A plain number, which a spreadsheet reads as a number whatever its sign.
_NUMBER = re.compile(r"-[\d.]+(e[-+]?\d+)?", re.IGNORECASE)


def safe_cell(value) -> str:
    """A spreadsheet runs a cell starting with one of these as a formula, and
    entered text should never be able to do that. A leading apostrophe makes
    it text. A negative number is left alone."""
    text = "" if value is None else str(value)
    if text[:1] in ("=", "+", "@", "\t", "\r") or (text[:1] == "-" and not _NUMBER.fullmatch(text)):
        return "'" + text
    return text
