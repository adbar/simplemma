"""Per-language build-time tables consumed by dictionary_builder.py."""

import unicodedata
from collections.abc import Callable, Mapping

from simplemma.utils import (
    _ARABIC_MARKS,
    _APOSTROPHE_GLYPHS,
    normalize_token,
)

Fold = Callable[[str], str]


def _table_fold(table: Mapping[int, int | str | None]) -> Fold:
    """Translate, then NFC as a deletion can strand a combining mark."""
    return lambda text: normalize_token(text.translate(table))


def _mark_fold(marks: frozenset[str], keep: str = "") -> Fold:
    """Delete combining `marks`, except from the letters in `keep`."""

    def fold(text: str) -> str:
        if marks.isdisjoint(unicodedata.normalize("NFD", text)):
            return normalize_token(text)
        return normalize_token(
            "".join(
                ch
                if ch in keep
                else "".join(
                    c for c in unicodedata.normalize("NFD", ch) if c not in marks
                )
                for ch in text
            )
        )

    return fold


# Arabic ي/ك to Persian ی/ک (lookalike glyphs).
_FA_FOLD = _table_fold({**_ARABIC_MARKS, ord("ي"): "ی", ord("ك"): "ک"})

# Pitch and length marks, never typed in real text. Breve is not a BCS mark.
_HBS_PITCH_MARKS = frozenset("\u0300\u0301\u0304\u030f\u0311\u0302")
_HBS_PITCH_FOLD = _mark_fold(_HBS_PITCH_MARKS, keep="ćĆśŚźŹ")

# sl tonemic marks match BCS, plus the dot below of close e and o (agẹncija).
_SL_PITCH_FOLD = _mark_fold(_HBS_PITCH_MARKS | {"\u0323"}, keep="ćĆśŚźŹ")

# Acute only: grave ѝ is orthographic Bulgarian.
_BG_STRESS_FOLD = _mark_fold(frozenset("\u0301"), keep="ѓЃќЌ")

# Unlike bg, grave is only a stress mark in Ukrainian.
_UK_STRESS_FOLD = _mark_fold(frozenset("\u0300\u0301"), keep="ѓЃќЌ")

# U+0307 rides accented i, but ė is a real letter built from it.
_LT_PITCH_FOLD = _mark_fold(frozenset("\u0300\u0301\u0303\u0307"), keep="ėĖ")

# Pedagogical vowel length, never marked in real Latin text.
_LA_LENGTH_FOLD = _mark_fold(frozenset("\u0304\u0306"))

# The tokenizer yields the bare elided stem. ca/fr/it use the apostrophe strategy.
_ELISION_FOLD = _table_fold(str.maketrans("", "", "'" + _APOSTROPHE_GLYPHS + "᾽"))


def _foreign_script_key(
    ks: frozenset[str], vs: frozenset[str], allowed: frozenset[str]
) -> bool:
    """Key uses no `allowed` script while the value does.

    Swap the arguments to test the value side instead."""
    return bool(ks) and bool(vs) and not (ks & allowed) and bool(vs & allowed)


def _foreign_script_entry(
    ks: frozenset[str], vs: frozenset[str], allowed: frozenset[str]
) -> bool:
    """Both sides scripted and the key uses no `allowed` script."""
    return bool(ks) and bool(vs) and not (ks & allowed)


# Module-level so lambdas don't rebuild them per entry.
_CYRILLIC_SCRIPTS = frozenset({"CYRILLIC"})
_GREEK_SCRIPTS = frozenset({"GREEK", "CYPRIOT", "LINEAR"})
_ARABIC_SCRIPTS = frozenset({"ARABIC"})
_DEVANAGARI_SCRIPTS = frozenset({"DEVANAGARI"})
_HEBREW_SCRIPTS = frozenset({"HEBREW"})
_HANGUL_SCRIPTS = frozenset({"HANGUL"})
_LATIN_PLUS_CYRILLIC = frozenset({"LATIN", "CYRILLIC"})


def _ar_fa_junk(k: str, ks: frozenset[str], vs: frozenset[str]) -> bool:
    """Shared ar/fa predicate: same defect shape in both."""
    return _foreign_script_entry(ks, vs, _ARABIC_SCRIPTS)


# Per-language only: digit-leading and Latin keys are real words in many languages.
JUNK_ENTRY_PREDICATES: dict[
    str, Callable[[str, frozenset[str], frozenset[str]], bool]
] = {
    # uk digit-leading keys are paradigm-class codes ("10a").
    "uk": lambda k, ks, vs: (
        k[:1].isdigit()
        or _foreign_script_entry(ks, vs, _CYRILLIC_SCRIPTS)
        or _LATIN_PLUS_CYRILLIC <= ks
    ),
    "ar": _ar_fa_junk,
    # Swapped arguments catch English glosses as values.
    "grc": lambda k, ks, vs: (
        _foreign_script_entry(ks, vs, _GREEK_SCRIPTS)
        or _foreign_script_key(vs, ks, _GREEK_SCRIPTS)
    ),
    "fa": _ar_fa_junk,
    # Not the broad check: Latin abbreviations (US, DM) are legitimate in bg.
    "bg": lambda k, ks, vs: _foreign_script_key(ks, vs, _CYRILLIC_SCRIPTS),
    # Romanized forms and English table headers (form -> жаль) as keys.
    "ru": lambda k, ks, vs: _foreign_script_key(ks, vs, _CYRILLIC_SCRIPTS),
    "hi": lambda k, ks, vs: _foreign_script_entry(ks, vs, _DEVANAGARI_SCRIPTS),
    # ms is biscriptal: Jawi keys are fine, a Latin key with a Jawi value is not.
    "ms": lambda k, ks, vs: _foreign_script_key(ks, vs, _ARABIC_SCRIPTS),
    "tl": lambda k, ks, vs: "TAGALOG" in ks,
    # Not the broad check: it would drop Phoenician attestations.
    "he": lambda k, ks, vs: _foreign_script_key(ks, vs, _HEBREW_SCRIPTS),
    # Latin forms listed under a Cyrillic lemma.
    "hbs": lambda k, ks, vs: _foreign_script_key(ks, vs, _CYRILLIC_SCRIPTS),
    # Romanized readings and Hanja spellings, English words in text stay unknown.
    "ko": lambda k, ks, vs: bool((ks | vs) - _HANGUL_SCRIPTS),
}


# Folded out of a word list, keys and values. Overrides are left as reviewed.
LIST_FOLDS: dict[str, Fold] = {
    "fa": _FA_FOLD,
    "hbs": _HBS_PITCH_FOLD,
    "bg": _BG_STRESS_FOLD,
    "uk": _UK_STRESS_FOLD,
    "lt": _LT_PITCH_FOLD,
    "sl": _SL_PITCH_FOLD,
    "la": _LA_LENGTH_FOLD,
}

# Alternative spellings added as extra keys next to the original.
KEY_ALIASES: dict[str, Fold] = {
    "ar": _table_fold(str.maketrans("أإآٱى", "ااااي")),
    # Keys only: a value fold would merge real pairs like все/всё.
    "ru": _table_fold(str.maketrans("ёЁ", "еЕ")),
    "grc": _ELISION_FOLD,
    "el": _ELISION_FOLD,
}
