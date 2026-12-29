"""Ingest a raw ``lemma<TAB>form`` wordlist into a language's dictionary.

Installed mappings win every shared key, so a re-extraction only adds.

Usage: uv run python -m training.wordlist_ingest <lang> [--gate] [--in-place]
"""

import argparse
import logging
from collections import Counter, defaultdict
from pathlib import Path

from simplemma.strategies.dictionaries import dictionary_factory
from simplemma.utils import levenshtein_dist, normalize_token
from training.build_lang_config import LIST_FOLDS
from training.clean_wordlist import _canon
from training.dictionary_builder import (
    _add_key_aliases,
    _compose_base,
    _compose_from_base,
    _reachable_key,
    _write_dictionary,
)
from training.eval_gate import gate as eval_gate, report_results

LISTS_DIR = Path(__file__).parent / "lists"

# Headword identity must not override an attested form-of mapping here.
IDENTITY_SOFT_LANGS = frozenset({"grc"})

# Break attestation ties by paradigm size before Levenshtein. Not a default.
PARADIGM_PRIOR_LANGS: frozenset[str] = frozenset(
    {"cy", "el", "et", "grc", "hy", "nl", "sk", "sv"}
)


def _collect_candidates(path: Path, langcode: str) -> dict[str, Counter[str]]:
    """Form to lemma counts over the usable lines, each line being one vote."""
    candidates: defaultdict[str, Counter[str]] = defaultdict(Counter)
    with open(path, encoding="utf-8") as filehandle:
        for line in filehandle:
            columns = [
                _canon(c, langcode) for c in normalize_token(line.strip()).split("\t")
            ]
            if len(columns) == 2 and all(c and _reachable_key(c) for c in columns):
                lemma, form = columns
                candidates[form][lemma] += 1
    return candidates


def _resolve_candidates(
    candidates: dict[str, Counter[str]], langcode: str
) -> dict[str, str]:
    """Pick one lemma per form, then add headword identities."""
    paradigm_size: Counter[str] = Counter()
    if langcode in PARADIGM_PRIOR_LANGS:
        for counts in candidates.values():
            paradigm_size.update(counts.keys())
    mydict = {
        form: next(iter(counts))
        if len(counts) == 1
        else min(
            counts,
            key=lambda lemma: (
                -counts[lemma],
                -paradigm_size[lemma],
                levenshtein_dist(form, lemma),
                lemma,
            ),
        )
        for form, counts in candidates.items()
    }
    # A lemma attested only by its own line can still lose its form to another lemma.
    identities = {
        lemma: lemma
        for form, counts in candidates.items()
        for lemma in counts
        if lemma != form
    }
    if langcode in IDENTITY_SOFT_LANGS:
        return identities | mydict
    return mydict | identities


def read_wordlist(path: Path, langcode: str) -> dict[str, str]:
    """Resolve a raw ``lemma<TAB>form`` wordlist into a form to lemma dict."""
    mydict = _resolve_candidates(_collect_candidates(path, langcode), langcode)
    fold = LIST_FOLDS.get(langcode)
    if fold is None:
        return mydict
    # After the vote, so a plain form's own lemma beats that of a marked twin.
    mydict = _add_key_aliases(mydict, fold)
    # Vocalized fa spellings do occur in real text, so their keys stay.
    return {
        k: fold(v)
        for k, v in mydict.items()
        if fold(k) == k or (langcode == "fa" and fold(k))
    }


def ingest(
    langcode: str,
    listdir: Path = LISTS_DIR,
    filepath: str | None = None,
    in_place: bool = False,
    gate: bool = False,
) -> None:
    """Build `langcode` from `listdir`/<langcode>.txt, raising on a gated regression."""
    shipped = (
        _compose_base(langcode)
        if langcode in dictionary_factory.SUPPORTED_LANGUAGES
        else None
    )
    mydict = read_wordlist(listdir / f"{langcode}.txt", langcode)
    if shipped:
        mydict.update(shipped)
    mydict = _compose_from_base(mydict, langcode)
    if gate:
        baseline = _compose_from_base(shipped, langcode) if shipped else {}
        if not report_results(eval_gate(langcode, baseline, mydict)):
            raise RuntimeError(f"{langcode}: eval gate FAILED, nothing written")
    _write_dictionary(mydict, langcode, filepath, in_place)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lang")
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="Write into the installed package's data directory (default: training/output/).",
    )
    parser.add_argument(
        "--gate", action="store_true", help="Refuse to write on a UD regression."
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    ingest(args.lang, in_place=args.in_place, gate=args.gate)
