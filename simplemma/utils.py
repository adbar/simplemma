"""Shared utility functions for language processing."""

import unicodedata
from collections.abc import Iterable, Mapping


# NFC does not unify these with U+0027
_APOSTROPHE_GLYPHS = "’ʼ"
_APOSTROPHES = str.maketrans(_APOSTROPHE_GLYPHS, "''")


def fold_apostrophes(token: str) -> str:
    # guard: translate is slow and almost no token carries either glyph
    return token.translate(_APOSTROPHES) if "’" in token or "ʼ" in token else token


def normalize_token(token: str) -> str:
    """Normalize a token to NFC with straight apostrophes, as in the dictionaries."""
    return fold_apostrophes(unicodedata.normalize("NFC", token))


def strip_diacritics(word: str) -> str:
    """Remove combining diacritics and return NFC."""
    decomposed = unicodedata.normalize("NFD", word)
    return unicodedata.normalize(
        "NFC", "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    )


def longest_first(words: Iterable[str]) -> tuple[str, ...]:
    """Longest first, so a shorter affix never shadows a longer one it prefixes."""
    return tuple(sorted(words, key=len, reverse=True))


# hy intonation marks, not canonicalized: some dict keys carry them contrastively
_ARMENIAN_MARKS = "՛՜՞"


# canonicalization tables apply to dictionary keys at build time and tokens at runtime
# grc: running text writes a non-final grave, headwords use the acute
_GRAVE_TO_ACUTE = str.maketrans(
    "ἂἃἊἋἒἓἚἛἢἣἪἫἲἳἺἻὂὃὊὋὒὓὛὢὣὪὫὰὲὴὶὸὺὼᾂᾃᾊᾋᾒᾓᾚᾛᾢᾣᾪᾫᾲᾺῂῈῊῒῚῢῪῲῸῺ",
    "ἄἅἌἍἔἕἜἝἤἥἬἭἴἵἼἽὄὅὌὍὔὕὝὤὥὬὭάέήίόύώᾄᾅᾌᾍᾔᾕᾜᾝᾤᾥᾬᾭᾴΆῄΈΉΐΊΰΎῴΌΏ",
)

# he: dictionary forms are pointed, running text is not
_HEBREW_POINTS = str.maketrans("", "", "ְֱֲֳִֵֶַָׇֹֺֻּֽֿׁׂ֑֖֛֢֣֤֥֦֧֪ׅ֚֭֮֒֓֔֕֗֘֙֜֝֞֟֠֡֨֩֫֬֯ׄ")

# ar: strip tashkeel and tatweel, but not hamza seats (they change the lemma too)
_ARABIC_MARKS = str.maketrans("", "", "ـًٌٍَُِّْٰٕٖٜٟٓٔٗ٘ٙٚٛٝٞ")

# canon langs must stay out of AFFIX_LANGS and RULE_FUNCTIONS (raw token matchers)
_CANON_TABLES: dict[str, Mapping[int, int | None]] = {
    "grc": _GRAVE_TO_ACUTE,
    # geresh and gershayim to the ASCII quotes of the dictionary keys
    "he": _HEBREW_POINTS | str.maketrans("׳״", "'\""),
    "ar": _ARABIC_MARKS,
}

CANON_LANGS: frozenset[str] = frozenset(_CANON_TABLES)


def canonicalize_token(token: str, lang: str) -> str:
    """Fold `token` to its dictionary-matching form for `lang`."""
    table = _CANON_TABLES.get(lang)
    return fold_apostrophes(token.translate(table) if table is not None else token)


def validate_lang_input(lang: str | tuple[str, ...]) -> tuple[str, ...]:
    """Normalize `lang` to a tuple, raising on invalid input."""
    if isinstance(lang, str):
        lang = (lang,)
    if not isinstance(lang, tuple):
        raise TypeError("lang argument must be a language code or a tuple of codes")
    if not lang:
        raise ValueError("lang argument is empty: provide at least one language code")
    return lang


def levenshtein_dist(str1: str, str2: str) -> int:
    """Minimum edit distance between two strings."""
    if str1 == str2:
        return 0
    row = list(range(len(str2) + 1))
    for i, c1 in enumerate(str1, 1):
        diagonal, left = i - 1, i
        for j, c2 in enumerate(str2, 1):
            up = row[j]
            if c1 != c2:
                if left < diagonal:
                    diagonal = left
                diagonal = (up if up < diagonal else diagonal) + 1
            row[j] = left = diagonal
            diagonal = up
        row[0] = i
    return row[-1]
