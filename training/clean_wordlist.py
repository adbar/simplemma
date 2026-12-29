"""Language-independent character hygiene for wordlist readers and writers."""

import unicodedata
from collections.abc import Iterable
from pathlib import Path

from simplemma.utils import canonicalize_token, normalize_token

_REJECT_CATEGORIES = ("Cc", "Cf", "Cs", "Co", "Cn")
_ALLOWED_FORMAT = {"\N{ZERO WIDTH NON-JOINER}", "\N{ZERO WIDTH JOINER}"}


def _canon(text: str, langcode: str) -> str:
    """Runtime key space: canon then NFC, since canon can strand a combining mark."""
    return normalize_token(canonicalize_token(text, langcode))


def check_field(text: str) -> str | None:
    """Rejection reason for mojibake or control characters, else None."""
    for ch in text:
        if ch == "�":
            return "replacement_char"
        if ch in _ALLOWED_FORMAT:
            continue
        if unicodedata.category(ch) in _REJECT_CATEGORIES:
            return f"control_or_unassigned:{ch!r}"
    return None


# Wiktionary inflection-table headers that leak in as forms (sq form -> Teuta).
_TABLE_HEADERS = frozenset(
    "form forms conjugation declension inflection nominative accusative genitive "
    "dative vocative ablative locative instrumental definite indefinite singular "
    "plural masculine feminine neuter gender voice".split()
)
_HEADER_LANGS_EXEMPT = frozenset({"en", "enm"})  # the headers are real words there


def table_header_pair(key: str, value: str, lang: str) -> bool:
    """Key is an English table header unrelated to its value (pl form -> forma stays)."""
    return (
        lang not in _HEADER_LANGS_EXEMPT
        and key in _TABLE_HEADERS
        and value.lower()[:4] != key[:4]
    )


def pair_violation(lemma: str, form: str) -> str | None:
    """Violation reason for a folded override pair, else None."""
    for name, value in (("lemma", lemma), ("form", form)):
        if not value:
            return f"empty {name}"
        # The tokenizer never yields a spaced form.
        reason = "space" if " " in value else check_field(value)
        if reason:
            return f"{name} {value!r} rejected ({reason})"
    return None


def read_pairs(path: Path, langcode: str) -> dict[str, str]:
    """Strictly load a curated ``lemma<TAB>form`` file into a form to lemma dict.

    Fields are folded to the runtime key space. A missing file is empty.
    Raises ValueError on a malformed row, a bad field or a conflicting form."""
    mapping: dict[str, str] = {}
    if not path.exists():
        return mapping
    with open(path, encoding="utf-8") as filehandle:
        for line_no, line in enumerate(filehandle, start=1):
            stripped = line.rstrip("\n")
            if not stripped:
                continue
            parts = stripped.split("\t")
            if len(parts) != 2:
                raise ValueError(
                    f"{path}:{line_no}: expected 'lemma<TAB>form', got {stripped!r}"
                )
            lemma, form = (_canon(normalize_token(part), langcode) for part in parts)
            reason = pair_violation(lemma, form)
            if reason:
                raise ValueError(f"{path}:{line_no}: {reason} in {stripped!r}")
            if mapping.setdefault(form, lemma) != lemma:
                raise ValueError(
                    f"{path}:{line_no}: form {form!r} maps to both "
                    f"{mapping[form]!r} and {lemma!r}"
                )
    return mapping


def write_pairs(pairs: Iterable[tuple[str, str]], path: Path) -> int:
    """Write ``lemma<TAB>form`` lines to `path`, returning the pair count."""
    count = 0
    with open(path, "w", encoding="utf-8") as filehandle:
        for lemma, form in pairs:
            filehandle.write(f"{lemma}\t{form}\n")
            count += 1
    return count
