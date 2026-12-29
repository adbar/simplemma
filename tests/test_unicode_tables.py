"""Guard the hand-typed Unicode table literals by regenerating them from `unicodedata`."""

import re
import unicodedata

import pytest

from simplemma.tokenizer import _MARKS
from simplemma.utils import (
    _ARABIC_MARKS,
    _CANON_TABLES,
    _GRAVE_TO_ACUTE,
    _HEBREW_POINTS,
)
from training.build_lang_config import (
    _HBS_PITCH_MARKS,
    KEY_ALIASES,
    LIST_FOLDS,
    _mark_fold,
)


def test_hebrew_points_table_is_exactly_the_block_combining_marks() -> None:
    expected = {
        cp for cp in range(0x0591, 0x05C8) if unicodedata.category(chr(cp)) == "Mn"
    }
    assert set(_HEBREW_POINTS) == expected
    assert all(v is None for v in _HEBREW_POINTS.values())


def test_arabic_marks_table_is_tashkeel_plus_dagger_alef_and_tatweel() -> None:
    tashkeel = {
        cp for cp in range(0x064B, 0x0660) if unicodedata.category(chr(cp)) == "Mn"
    }
    # U+0670 superscript alef + U+0640 tatweel
    expected = tashkeel | {0x0670, 0x0640}
    assert set(_ARABIC_MARKS) == expected
    assert all(v is None for v in _ARABIC_MARKS.values())


def test_grave_to_acute_table_matches_greek_varia_oxia_pairs() -> None:
    # NFC: a bare-vowel acute canonicalizes to tonos (U+03AC), not oxia (U+1F71)
    expected = {}
    for cp in range(0x0370, 0x2000):
        try:
            name = unicodedata.name(chr(cp))
        except ValueError:
            continue
        if "VARIA" in name and name.startswith(
            ("GREEK SMALL LETTER", "GREEK CAPITAL LETTER")
        ):
            oxia = unicodedata.normalize(
                "NFC", unicodedata.lookup(name.replace("VARIA", "OXIA"))
            )
            assert len(oxia) == 1
            expected[cp] = ord(oxia)
    assert _GRAVE_TO_ACUTE == expected


def test_tokenizer_marks_hebrew_and_arabic_ranges_are_exact() -> None:
    """The Hebrew and Arabic spans of _MARKS match their blocks' combining marks."""
    cls = re.compile(f"[{_MARKS}]")
    hebrew = {cp for cp in range(0x0591, 0x05C8) if cls.match(chr(cp))}
    assert hebrew == set(_HEBREW_POINTS)
    arabic = {cp for cp in range(0x064B, 0x0671) if cls.match(chr(cp))}
    tashkeel = {
        cp for cp in range(0x064B, 0x0660) if unicodedata.category(chr(cp)) == "Mn"
    }
    assert arabic == tashkeel | {0x0670}  # tashkeel + dagger alef, no tatweel here
    # nothing below the combining-diacritics block
    assert not any(cls.match(chr(cp)) for cp in range(0x00, 0x0300))


def test_tokenizer_marks_malayalam_range_is_exact() -> None:
    """The Malayalam span of _MARKS is the block's Mn and Mc, without its two Lo letters."""
    cls = re.compile(f"[{_MARKS}]")
    malayalam = {cp for cp in range(0x0D00, 0x0D80) if cls.match(chr(cp))}
    expected = {
        cp
        for cp in range(0x0D00, 0x0D80)
        if unicodedata.category(chr(cp)) in ("Mn", "Mc")
    }
    assert malayalam == expected
    assert 0x0D3D not in malayalam
    assert 0x0D4E not in malayalam


def test_fold_fa_strips_tashkeel_and_folds_letter_variants() -> None:
    """fa folds _ARABIC_MARKS plus the ي/ك -> ی/ک lookalikes."""
    fold = LIST_FOLDS["fa"]
    assert fold("".join(map(chr, _ARABIC_MARKS))) == ""
    assert fold("يك") == "یک"


def test_fold_ar_hamza_seats_and_maqsura() -> None:
    # hamza above, hamza below, madda, wasla, alef maqsura -> ya
    assert KEY_ALIASES["ar"]("أإآٱى") == "ااااي"


def test_canon_tables_registered_langs() -> None:
    assert set(_CANON_TABLES) == {"grc", "he", "ar"}


def test_mark_fold_deletes_marks_except_on_kept_letters() -> None:
    """The fold deletes marks, also from precomposed letters, and honors keep."""
    fold = _mark_fold(frozenset("\u0301"), keep="éÉ")
    assert fold("éáa") == "éaa"
    assert fold("р\u0301") == "р"  # Cyrillic, no precomposed form
    assert fold("ά") == "α"
    assert fold("à") == "à"  # another mark


def test_hbs_pitch_fold_protects_orthographic_letters() -> None:
    """The pitch fold strips marks, precomposed ones too, but never letters like ć."""
    fold = LIST_FOLDS["hbs"]
    kept = "ćĆčČšŠžŽđĐ"
    assert fold(kept) == kept
    assert fold("Hr̀vātskā") == "Hrvatska"  # combining marks
    assert fold("Afganìstān") == "Afganistan"  # precomposed ì and ā
    assert fold("ки̏лограм") == "килограм"  # Cyrillic + double grave
    # grave, acute, macron, double grave, inverted breve, circumflex, not breve or caron
    assert set(map(ord, _HBS_PITCH_MARKS)) == {
        0x0300,
        0x0301,
        0x0304,
        0x030F,
        0x0311,
        0x0302,
    }


@pytest.mark.parametrize(
    "lang, text, folded",
    [
        ("lt", "ėĖ i\u0307\u0301", "ėĖ i"),
        ("bg", "ѝ вода\u0301", "ѝ вода"),
        ("el", "απ\u2019", "απ"),
        ("grc", "ἀλλ\u1fbd", "ἀλλ"),
    ],
)
def test_build_fold(lang: str, text: str, folded: str) -> None:
    assert (LIST_FOLDS | KEY_ALIASES)[lang](text) == folded


def test_sl_pitch_fold_strips_dot_below() -> None:
    fold = LIST_FOLDS["sl"]
    assert fold("agẹncija bọžati čšž") == "agencija božati čšž"
