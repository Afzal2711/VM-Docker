"""Text normalisation and quote matching shared by citation and evidence verification, plus Lucene escaping."""

from difflib import SequenceMatcher

FUZZY_QUOTE_THRESHOLD = 0.9
_QUOTE_TRANSLATION = str.maketrans({"\u201c": '"', "\u201d": '"', "\u2018": "'", "\u2019": "'", "\u2013": "-", "\u2014": "-"})
_LUCENE_SPECIAL = set('+-&|!(){}[]^"~*?:\\/')


def normalise(text: str) -> str:
    return " ".join(text.translate(_QUOTE_TRANSLATION).lower().split())


def quote_in(quote: str, text: str) -> bool:
    """True when quote appears in text verbatim (after normalisation) or nearly verbatim."""
    quote, text = normalise(quote), normalise(text)
    if not quote:
        return False
    if quote in text:
        return True
    matched = sum(block.size for block in SequenceMatcher(None, quote, text, autojunk=False).get_matching_blocks())
    return matched / len(quote) >= FUZZY_QUOTE_THRESHOLD


def lucene_escape(text: str) -> str:
    return "".join(f"\\{char}" if char in _LUCENE_SPECIAL else char for char in text)


def lucene_phrase(text: str) -> str:
    return f'"{lucene_escape(text)}"'
