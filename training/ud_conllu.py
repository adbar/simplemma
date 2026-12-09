"""Shared conventions for reading the UD treebank files."""

import logging
import re
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from conllu import parse_incr

from simplemma.utils import canonicalize_token, normalize_token

log = logging.getLogger(__name__)

UD_SPLITS = Path(__file__).parent / "data" / "UD" / "splits"
# Dataset name to the license line of its README, written at download.
UD_LICENSES = UD_SPLITS.parent / "licenses.tsv"

DATASET_LANG_OVERRIDES = {
    "no_bokmaal": "nb",
    "no_nynorsk": "nn",
    "sme_giella": "se",
    "hr_set": "hbs",
    "sr_set": "hbs",
}


def dataset_to_lang(dataset_name: str) -> str:
    """Map a UD dataset name (e.g. ``ro_rrt``) to simplemma's language code."""
    return DATASET_LANG_OVERRIDES.get(dataset_name, dataset_name.split("_", 1)[0])


def dataset_name(path: Path) -> str:
    """Dataset name of a ``{dataset}-ud-{split}.conllu`` file (``ro_rrt``)."""
    return path.name.split("-ud-", 1)[0]


def discover_treebanks(
    lang: str, split: str, ud_splits: Path | None = None
) -> list[Path]:
    """Every *-ud-<split>.conllu file whose dataset belongs to `lang`."""
    suffix = f"-ud-{split}.conllu"
    return sorted(
        path
        for path in (ud_splits or UD_SPLITS).glob(f"*{suffix}")
        if dataset_to_lang(dataset_name(path)) == lang
    )


FREE_LICENSE = re.compile(r"CC BY(-SA)? \d\.\d|CC0( 1\.0)?|Public Domain")
# Digital humanities languages, where non-commercial data is accepted.
NC_LICENSE = re.compile(r"CC BY-NC-SA \d\.\d")
NC_LANGS = frozenset({"grc", "la"})


def read_licenses(path: Path | None = None) -> dict[str, str]:
    """Dataset name to license. Exits if the file is missing."""
    path = path or UD_LICENSES
    if not path.exists():
        sys.exit(
            f"no {path}, move training/data/UD/ aside "
            "and re-run training.download_eval_data"
        )
    lines = path.read_text(encoding="utf-8").splitlines()
    return dict(line.split("\t", 1) for line in lines if line)


def allowed_license(lic: str, lang: str) -> bool:
    """CC BY, CC BY-SA, CC0 or public domain, plus CC BY-NC-SA for NC_LANGS."""
    return bool(
        FREE_LICENSE.fullmatch(lic) or (lang in NC_LANGS and NC_LICENSE.fullmatch(lic))
    )


def licensed_treebanks(paths: Iterable[Path], lang: str) -> list[Path]:
    """Train paths under an allowed license. Warns on each other, exits if none."""
    licenses = read_licenses()
    kept = []
    for path in paths:
        name = dataset_name(path)
        lic = licenses.get(name, "")
        if allowed_license(lic, lang):
            kept.append(path)
        else:
            log.warning(f"{lang}: skipping {name} ({lic or 'no license'})")
    if not kept:
        sys.exit(f"no train split under an allowed license for {lang!r}")
    return kept


def _strip_mwt_artifact(value: str) -> str:
    """Strip edge underscores marking MWT parts, unless nothing would remain."""
    return value.strip("_") or value


# Gold annotation markers (yli#opisto, $. in nb/nn, ar PUD ` for the dagger alif),
# per language as '_' or '+' are real elsewhere.
_GOLD_MARKERS = {
    "ar": "`",
    "et": "_=+",
    "fi": "#",
    "hu": "+",
    "la": "+",
    "nb": "$",
    "nl": "_",
    "nn": "$",
}
# bg BTB marks an optional clitic (смея-(се), ходя-(си)).
_GOLD_SUFFIXES = {"bg": re.compile(r"-\(\w+\)$")}


def canon_lemma(lemma: str, form: str, lang: str) -> str:
    """Gold lemma cleaned of markers and folded into the shipped dict's key space."""
    lemma = _strip_mwt_artifact(lemma)
    for marker in _GOLD_MARKERS.get(lang, ""):
        if marker in lemma:
            lemma = _strip_compound_markers(lemma, _strip_mwt_artifact(form), marker)
            if marker == "$" and not any(ch.isalpha() for ch in lemma):
                lemma = _strip_mwt_artifact(form)  # nb/nn write $" for « » '
    suffix = _GOLD_SUFFIXES.get(lang)
    if suffix:
        lemma = suffix.sub("", lemma) or lemma
    return canonicalize_token(normalize_token(lemma), lang)


# Last stem tag before 다. KAIST tags are lowercase: xsa marks an adverb, Sejong XSA
# an adjective. VC, VCP and jp only end a standalone copula token (이다).
_KO_PREDICATE_TAGS = frozenset(
    "pvg pvd paa pad px xsv xsm VV VA VX VCN XSV XSA JJ VC VCP jp".split()
)


def ko_gold_lemma(lemma: str, xpos: str) -> str:
    """Dictionary form: the stem before the first particle, ending or copula."""
    tags = xpos.split("+")
    cut = next(
        (i for i, tag in enumerate(tags) if i and (tag[:1] in "jeJE" or tag == "VCP")),
        len(tags),
    )
    morphemes = lemma.split("+")
    aligned = len(morphemes) == len(tags)
    stem = "".join(morphemes[:cut]) if aligned else lemma
    last = tags[cut - 1] if aligned else tags[0]
    # A misaligned morpheme sequence can't be cut, so it stays as is.
    if not stem or (not aligned and "+" in lemma):
        return lemma
    return stem + "다" if last in _KO_PREDICATE_TAGS else stem


def lacks_first_part(gold: str, form: str, lang: str) -> bool:
    """Whether the form lacks the first part of a marked gold lemma, as a
    separated particle (op_merken for merkte)."""
    for marker in _GOLD_MARKERS.get(lang, ""):
        core = gold.strip(marker)
        if marker in core and not form.lower().startswith(
            core.split(marker)[0].lower()
        ):
            return True
    return False


def _strip_compound_markers(lemma: str, form: str, separator: str) -> str:
    """Strip compound markers from `lemma` unless `form` shows them as content."""
    core = lemma.strip(separator)
    if not core or separator in form.strip(separator):
        return lemma
    head = lemma[: len(lemma) - len(lemma.lstrip(separator))]
    tail = lemma[len(lemma.rstrip(separator)) :]
    if not form.startswith(separator):
        head = ""
    if not form.endswith(separator):
        tail = ""
    first, *rest = core.split(separator)
    joined = first
    for part in rest:
        if form.lower().startswith(joined.lower() + "-"):
            joined += "-"  # minister_president as written: minister-president
        joined += part
    return head + joined + tail


def iter_word_tokens_in_sentences(
    sentences: Iterable[Any], lang: str
) -> Iterator[tuple[str, Any]]:
    """Yield (form, token) for word tokens, lowercasing sentence-initial forms.

    Normalizes token["form"] and token["lemma"] in place, the unnormalized lemma
    stays in token["gold"] (after ko_gold_lemma for ko)."""
    for tokens in sentences:
        for token in tokens:
            token_id = token["id"]
            # ar_nyuad ships "_" forms with real lemmas.
            if not isinstance(token_id, int) or "_" in (token["form"], token["lemma"]):
                continue
            token["form"] = normalize_token(_strip_mwt_artifact(token["form"]))
            if lang == "ko" and token.get("xpos"):
                token["lemma"] = ko_gold_lemma(token["lemma"], token["xpos"])
            token["gold"] = token["lemma"]
            token["lemma"] = canon_lemma(token["lemma"], token["form"], lang)
            form = token["form"].lower() if token_id == 1 else token["form"]
            yield form, token


def iter_word_tokens(path: Path, lang: str) -> Iterator[tuple[str, Any]]:
    """iter_word_tokens_in_sentences over the conllu file at `path`."""
    with open(path, encoding="utf-8") as filehandle:
        yield from iter_word_tokens_in_sentences(parse_incr(filehandle), lang)
