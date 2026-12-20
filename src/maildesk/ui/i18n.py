"""Translations used by the interface.

Only languages with a dictionary in this package are exposed by the UI.
"""

from __future__ import annotations

from .portuguese import PORTUGUESE
from .arabic import ARABIC
from .german import GERMAN
from .english import ENGLISH
from .spanish import SPANISH
from .french import FRENCH
from .italian import ITALIAN
from .dutch import DUTCH
from .russian import RUSSIAN
from .japanese import JAPANESE
from .chinese import CHINESE
from .turkish import TURKISH

_language = "en"
# English is the source language and therefore needs no dictionary.
LANGUAGES = ("en", "pt_BR", "ar", "es", "fr", "it", "de", "nl", "ru", "ja", "zh", "tr")

# Portuguese is the complete source catalogue. Every language file is checked
# against this set so a new interface string cannot silently be forgotten.
SOURCE_KEYS = frozenset(PORTUGUESE)


def _fix_encoding(value: str) -> str:
    """Repair values accidentally decoded as Windows-1252/Latin-1."""
    if not any(mark in value for mark in ("Ã", "Â", "â", "æ", "å", "Ð", "Ñ")):
        return value
    for encoding in ("cp1252", "latin1"):
        try:
            repaired = value.encode(encoding).decode("utf-8")
            if repaired != value:
                return repaired
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
    return value


def set_language(language: str) -> None:
    global _language
    _language = language if language in LANGUAGES else "en"


def language() -> str:
    return _language


def missing_keys(language_code: str | None = None) -> tuple[str, ...]:
    """Return source strings not yet translated for *language_code*."""
    code = language_code or _language
    dictionaries = {
        "pt_BR": PORTUGUESE, "ar": ARABIC, "de": GERMAN, "es": SPANISH,
        "fr": FRENCH, "it": ITALIAN, "nl": DUTCH, "ru": RUSSIAN,
        "ja": JAPANESE, "zh": CHINESE, "tr": TURKISH,
    }
    return tuple(sorted(SOURCE_KEYS - set(dictionaries.get(code, {}))))


def t(text: str) -> str:
    if _language == "pt_BR":
        return _fix_encoding(PORTUGUESE.get(text, text))
    if _language == "ar":
        return _fix_encoding(ARABIC.get(text, text))
    if _language == "de":
        return _fix_encoding(GERMAN.get(text, text))
    dictionaries = {
        "en": ENGLISH, "es": SPANISH, "fr": FRENCH, "it": ITALIAN,
        "nl": DUTCH, "ru": RUSSIAN, "ja": JAPANESE, "zh": CHINESE,
        "tr": TURKISH,
    }
    return _fix_encoding(dictionaries.get(_language, {}).get(text, text))
