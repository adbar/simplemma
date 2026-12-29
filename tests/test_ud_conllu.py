import logging

import pytest

from training import ud_conllu
from training.ud_conllu import (
    allowed_license,
    canon_lemma,
    dataset_to_lang,
    iter_word_tokens,
    ko_gold_lemma,
    licensed_treebanks,
    read_licenses,
)

from .conftest import write_licenses

# 3.1 is an empty node with a real lemma and 1-2 an MWT span, both skipped
CONLLU = (
    "1-2\tdunno\t_\t_\t_\t_\t_\t_\t_\t_\n"
    "1\tDo\tdo\tAUX\t_\t_\t0\troot\t_\t_\n"
    "2\tnot\tnot\tPART\t_\t_\t1\tadvmod\t_\t_\n"
    "3\tknow\tknow\tVERB\t_\t_\t1\txcomp\t_\t_\n"
    "3.1\tknow\tknow\tVERB\t_\t_\t_\t_\t_\t_\n"
    "4\tit\tit\tPRON\t_\t_\t3\tobj\t_\t_\n\n"
)


@pytest.fixture
def read(tmp_path):
    """Read CoNLL-U text through iter_word_tokens."""

    def _read(text: str, lang: str):
        path = tmp_path / "x.conllu"
        path.write_text(text, encoding="utf-8")
        return list(iter_word_tokens(path, lang))

    return _read


def test_iter_word_tokens_skips_mwt_and_empty_nodes(read):
    forms = [f for f, _ in read(CONLLU, "en")]
    assert forms == ["do", "not", "know", "it"]


def test_iter_word_tokens_lowercases_sentence_initial_only(read):
    text = CONLLU.replace("know\tknow", "Know\tknow")
    assert [f for f, _ in read(text, "en")] == ["do", "not", "Know", "it"]


def test_iter_word_tokens_canonicalizes_lemma_for_lang(read):
    """The gold lemma, not the form, is canonicalized for lang."""
    conllu = "1\tكتاب\tكِتَاب\tNOUN\t_\t_\t0\troot\t_\t_\n\n"
    ((form, token),) = read(conllu, "ar")
    assert token["lemma"] == "كتاب"  # vocalization stripped
    assert form == "كتاب"
    # no-op without a canon table
    ((_, token2),) = read(conllu, "en")
    assert token2["lemma"] == "كِتَاب"


# he treebanks mark the elided side of a split morpheme with an edge underscore
MWT_ARTIFACT_CONLLU = (
    "1-2\tשיכולת\t_\t_\t_\t_\t_\t_\t_\t_\n"
    "1\tש\tש_\tSCONJ\t_\t_\t2\tmark\t_\t_\n"
    "2\tיכולת\t_יכולת\tNOUN\t_\t_\t0\troot\t_\t_\n\n"
)


def test_iter_word_tokens_strips_mwt_artifact_from_form_and_lemma(read):
    results = read(MWT_ARTIFACT_CONLLU, "he")
    forms = [f for f, _ in results]
    lemmas = [t["lemma"] for _, t in results]
    assert forms == ["ש", "יכולת"]
    assert lemmas == ["ש", "יכולת"]


def test_iter_word_tokens_token_fields(read):
    """token["form"] is stripped too, comments are skipped and feats are parsed."""
    text = "# text = 1\n1\tש_\tש_\tVERB\t_\tMood=Ind|VerbForm=Part\t0\troot\t_\t_\n\n"
    assert read(text, "he") == [
        (
            "ש",
            {
                "form": "ש",
                "gold": "ש_",
                "lemma": "ש",
                "upos": "VERB",
                "feats": {"Mood": "Ind", "VerbForm": "Part"},
            },
        )
    ]


def test_iter_word_tokens_null_marker_unaffected_by_strip(read):
    """The CoNLL-U null value '_' is not an artifact and stays untouched."""
    forms = [f for f, _ in read(CONLLU, "en")]
    assert forms == ["do", "not", "know", "it"]


def test_iter_word_tokens_underscore_run_form_survives(read):
    """An underscore-run PUNCT token must not strip to an empty form."""
    conllu = "1\t____\t____\tPUNCT\t_\t_\t0\tpunct\t_\t_\n\n"
    ((form, token),) = read(conllu, "et")
    assert form == "____" and token["lemma"] == "____"


def test_iter_word_tokens_skips_null_form(read):
    """ar_nyuad ships '_' forms with real lemmas."""
    conllu = "1\t_\tكتاب\tNOUN\t_\t_\t0\troot\t_\t_\n\n"
    assert read(conllu, "ar") == []


def test_read_licenses(tmp_path):
    path = tmp_path / "licenses.tsv"
    path.write_text("de_gsd\tCC BY-SA 4.0\n\nla_ittb\tCC BY-NC-SA 3.0\n")
    assert read_licenses(path) == {
        "de_gsd": "CC BY-SA 4.0",
        "la_ittb": "CC BY-NC-SA 3.0",
    }


def test_read_licenses_exits_on_missing_file(tmp_path):
    with pytest.raises(SystemExit, match="re-run training.download_eval_data"):
        read_licenses(tmp_path / "licenses.tsv")


@pytest.mark.parametrize(
    ("license", "lang", "allowed"),
    [
        ("CC BY 4.0", "zz", True),
        ("CC BY-SA 3.0", "zz", True),
        ("CC0 1.0", "zz", True),
        ("CC0", "zz", True),
        ("Public Domain", "zz", True),
        ("CC BY-NC-SA 4.0", "zz", False),
        ("CC BY-NC-SA 2.5", "la", True),
        ("CC BY-NC-SA 4.0", "grc", True),
        ("CC BY-NC-ND 4.0", "la", False),
        ("GNU GPL 3.0", "zz", False),
        ("LGPL-LR", "zz", False),
        ("", "la", False),
    ],
)
def test_allowed_license(license, lang, allowed):
    assert allowed_license(license, lang) is allowed


def test_licensed_treebanks(tmp_path, monkeypatch, caplog):
    write_licenses(monkeypatch, tmp_path, zz_x="CC BY 4.0", zz_y="CC BY-NC-SA 4.0")
    paths = [tmp_path / f"zz_{t}-ud-train.conllu" for t in "xyz"]
    with caplog.at_level(logging.WARNING, logger=ud_conllu.log.name):
        assert licensed_treebanks(paths, "zz") == paths[:1]
    assert "zz: skipping zz_y (CC BY-NC-SA 4.0)" in caplog.text
    assert "zz: skipping zz_z (no license)" in caplog.text
    with pytest.raises(SystemExit, match="allowed license"):
        licensed_treebanks(paths[1:], "zz")


def test_canon_lemma_strips_compound_separators():
    assert canon_lemma("yli#opisto", "yliopisto", "fi") == "yliopisto"
    assert canon_lemma("sisse_tulek", "sissetulek", "et") == "sissetulek"
    assert canon_lemma("el+mond", "elmond", "hu") == "elmond"
    assert canon_lemma("klooster_orde", "kloosterorde", "nl") == "kloosterorde"
    assert canon_lemma("klooster_orde", "kloosterorde", "de") == "klooster_orde"
    assert canon_lemma("op=staan", "opstaan", "et") == "opstaan"
    assert canon_lemma("$.", ".", "nb") == "."
    assert canon_lemma('$"', "«", "nn") == "«"


def test_canon_lemma_keeps_hyphen_shown_by_form():
    assert canon_lemma("minister_president", "minister-president", "nl") == (
        "minister-president"
    )
    assert canon_lemma("21_jarig", "21-jarige", "nl") == "21-jarig"
    assert canon_lemma("1980#luku", "1980-luvun", "fi") == "1980-luku"
    assert canon_lemma("maahan#muutto", "maahanmuutto-", "fi") == "maahanmuutto"


def test_canon_lemma_strips_bg_optional_clitic():
    assert canon_lemma("смея-(се)", "смее", "bg") == "смея"
    assert canon_lemma("ходя-(си)", "ходи", "bg") == "ходя"
    assert canon_lemma("-(се)", "се", "bg") == "-(се)"


def test_canon_lemma_folds_apostrophes_like_the_runtime():
    assert canon_lemma("Chomksy’ye", "Chomksy’ye", "tr") == "Chomksy'ye"


def test_canon_lemma_keeps_marker_present_in_the_form():
    """A marker in the surface form is token content, not annotation."""
    assert canon_lemma("#luonto", "#luonto", "fi") == "#luonto"
    assert canon_lemma("MAX_FILE_SIZE", "MAX_FILE_SIZE", "et") == "MAX_FILE_SIZE"
    assert canon_lemma("16+3", "16+3", "hu") == "16+3"
    # MWT artifacts strip first, so they cannot defeat the gate
    assert canon_lemma("20_000_", "_20_000", "et") == "20_000"


def test_canon_lemma_keeps_marker_per_occurrence_on_inflected_forms():
    """Edge markers the inflected form carries stay, internal compound markers go."""
    assert canon_lemma("#Oscar", "#oscarit", "fi") == "#Oscar"
    assert canon_lemma("#luonto#kuva", "#luontokuvan", "fi") == "#luontokuva"
    # no marker in the form at all: the lemma's markers are annotation
    assert canon_lemma("#yli#opisto", "yliopistot", "fi") == "yliopisto"


def test_canon_lemma_trailing_edge_marker_follows_the_form():
    """A trailing marker survives only when the form also ends with it."""
    assert canon_lemma("Oscar#", "oscarit#", "fi") == "Oscar#"
    assert canon_lemma("Oscar#", "oscarit", "fi") == "Oscar"
    assert canon_lemma("yli#opisto#", "yliopistot", "fi") == "yliopisto"


def test_canon_lemma_never_strips_a_lemma_to_nothing():
    """An all-marker lemma is kept rather than stripped to an empty string."""
    assert canon_lemma("###", "hashtags", "fi") == "###"
    assert canon_lemma("+++", "plusses", "hu") == "+++"


def test_dataset_to_lang_overrides_and_default():
    assert dataset_to_lang("no_nynorsk") == "nn"
    assert dataset_to_lang("sme_giella") == "se"
    assert dataset_to_lang("hr_set") == "hbs"
    assert dataset_to_lang("sr_set") == "hbs"
    assert dataset_to_lang("ro_rrt") == "ro"
    assert dataset_to_lang("en") == "en"


def test_ko_gold_lemma():
    """Morpheme sequence to dictionary form, cut before particles and endings."""
    assert ko_gold_lemma("주관+하+고", "ncpa+xsv+ecc") == "주관하다"
    assert ko_gold_lemma("학교+에서", "ncn+jca") == "학교"
    assert ko_gold_lemma("학생+이+다", "NNG+VCP+EF") == "학생"
    assert ko_gold_lemma("학생+이+다", "ncn+jp+ef") == "학생"
    assert ko_gold_lemma("행복+하+ㄴ", "NNG+XSA+ETM") == "행복하다"
    assert ko_gold_lemma("조용+히", "ncps+xsa") == "조용히"
    # stem-only lemma (PUD): the first tag decides
    assert ko_gold_lemma("먹", "VV+EP+EF") == "먹다"
    # misaligned morpheme sequence (KSL): kept, no 다
    assert ko_gold_lemma("말+으시+ㅂ시오", "VX+EF") == "말+으시+ㅂ시오"
    # standalone copula
    assert ko_gold_lemma("이+다", "VCP+EF") == "이다"
    assert ko_gold_lemma("이", "VC") == "이다"
    assert ko_gold_lemma("이+다", "jp+ef") == "이다"


def test_iter_word_tokens_ko_gold(read):
    conllu = "1\t학교에서\t학교+에서\tNOUN\tncn+jca\t_\t0\troot\t_\t_\n\n"
    ((_, token),) = read(conllu, "ko")
    assert token["lemma"] == "학교"
    ((_, token),) = read(conllu, "en")
    assert token["lemma"] == "학교+에서"
    conllu = "1\t학교에서\t학교+에서\tNOUN\t_\t_\t0\troot\t_\t_\n\n"
    ((_, token),) = read(conllu, "ko")
    assert token["lemma"] == "학교+에서"
