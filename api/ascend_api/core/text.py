"""Arabic-aware normalization shared by search, grading and the Command Center."""

from __future__ import annotations

import re
import unicodedata

DIACRITICS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
TOKEN = re.compile(r"[^\W_]+(?:[./-][^\W_]+)*", re.UNICODE)
FOLD = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه", "ـ": ""}
)
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال")
SUFFIXES = ("ات", "ها", "هم", "ين", "ون", "يه", "ه")
STOP = frozenset(
    [
        "في",
        "من",
        "علي",
        "الي",
        "عن",
        "مع",
        "هو",
        "هي",
        "ان",
        "لما",
        "اللي",
        "ده",
        "دي",
        "دا",
        "كل",
        "او",
        "ثم",
        "لا",
        "ما",
        "هل",
        "يا",
        "و",
        "the",
        "a",
        "an",
        "of",
        "to",
        "in",
        "on",
        "is",
        "are",
        "and",
        "or",
        "for",
    ]
)


def normalize(text: str) -> str:
    """Fold spelling variants that Arabic readers treat as the same word; lower-case Latin; unify digits."""
    folded = unicodedata.normalize("NFKC", text).translate(DIGITS)
    return re.sub(r"\s+", " ", DIACRITICS.sub("", folded).translate(FOLD).casefold()).strip()


def stem(token: str) -> str:
    """Light stemming: drop the definite article and one common suffix, never below three letters."""
    if not token or not ("\u0600" <= token[0] <= "\u06ff"):
        return token[:-1] if len(token) > 4 and token.endswith("s") else token
    for prefix in PREFIXES:
        if token.startswith(prefix) and len(token) - len(prefix) >= 3:
            token = token[len(prefix) :]
            break
    for suffix in SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)]
    return token


def tokens(text: str) -> list[str]:
    return [stem(item) for item in TOKEN.findall(normalize(text)) if item not in STOP]


def search_text(text: str) -> str:
    return " ".join(tokens(text))


def contains_phrase(haystack: list[str], phrase: str) -> bool:
    """True when every token of the phrase occurs, in order, within a short window."""
    needle = tokens(phrase)
    if not needle:
        return False
    for start, token in enumerate(haystack):
        if token != needle[0]:
            continue
        position, matched = start, 1
        while matched < len(needle) and position + 1 < min(len(haystack), start + len(needle) + 4):
            position += 1
            if haystack[position] == needle[matched]:
                matched += 1
        if matched == len(needle):
            return True
    return False
