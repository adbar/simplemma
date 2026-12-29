import csv

import pytest

from simplemma import Lemmatizer
from simplemma.strategies.default import DefaultStrategy
from simplemma.strategies.dictionaries import DefaultDictionaryFactory
from training import evaluate_simplemma
from training.evaluate_simplemma import evaluate_dataset
from training.ud_conllu import iter_word_tokens

from .conftest import FixedMapping

# base-form tokens (form == lemma): tests the counting logic, not accuracy
CONLLU = (
    "1\trun\trun\tVERB\t_\t_\t0\troot\t_\t_\n"
    "2\tfast\tfast\tADJ\t_\t_\t1\tadvmod\t_\t_\n"
    "3\tcat\tcat\tNOUN\t_\t_\t1\tnsubj\t_\t_\n"
    "\n"
)

# OOV token (guaranteed error) + a lemma == "_" token (skipped)
CONLLU_ERRORS = (
    "1\tqwxztest\tqwxzlemma\tVERB\t_\t_\t0\troot\t_\t_\n"
    "2\tword\t_\tNOUN\t_\t_\t1\tdep\t_\t_\n"
    "\n"
)


def _tokens(tmp_path, text: str, lang: str):
    path = tmp_path / "x.conllu"
    path.write_text(text, encoding="utf-8")
    return iter_word_tokens(path, lang)


@pytest.fixture
def lemmatizers() -> tuple[Lemmatizer, Lemmatizer]:
    factory = DefaultDictionaryFactory()
    return (
        Lemmatizer(
            lemmatization_strategy=DefaultStrategy(
                greedy=False, dictionary_factory=factory
            )
        ),
        Lemmatizer(
            lemmatization_strategy=DefaultStrategy(
                greedy=True, dictionary_factory=factory
            )
        ),
    )


def test_evaluate_dataset(tmp_path, lemmatizers):
    lemmatizer, greedy_lemmatizer = lemmatizers
    overall, focus, _ = evaluate_dataset(
        _tokens(tmp_path, CONLLU, "en"),
        lemmatizer,
        greedy_lemmatizer,
        "en",
    )

    assert overall.total == 3
    assert overall.baseline == 3
    assert focus.total == 2
    assert focus.baseline == 2


def test_evaluate_dataset_errors_and_skip(tmp_path, lemmatizers):
    lemmatizer, greedy_lemmatizer = lemmatizers
    overall, _, errors = evaluate_dataset(
        _tokens(tmp_path, CONLLU_ERRORS, "en"),
        lemmatizer,
        greedy_lemmatizer,
        "en",
    )

    assert overall.total == 1
    assert overall.baseline == 0
    assert len(errors) == 1
    assert errors[0][0] == "qwxztest"


def test_evaluate_dataset_canonicalizes_ar_gold_lemma(tmp_path):
    """Vocalized ar gold lemmas are canonicalized before comparison."""

    mapping = {"كتاب": "كتاب"}
    lemmatizer = Lemmatizer(
        lemmatization_strategy=DefaultStrategy(dictionary_factory=FixedMapping(mapping))
    )
    conllu = "1\tكتاب\tكِتَاب\tNOUN\t_\t_\t0\troot\t_\t_\n\n"
    overall, _, errors = evaluate_dataset(
        _tokens(tmp_path, conllu, "ar"), lemmatizer, lemmatizer, "ar"
    )
    assert overall.total == 1
    assert overall.nongreedy == 1
    assert not errors


def test_main_writes_results(tmp_path):
    """Dev and test splits are scored, train is excluded."""
    splits = tmp_path / "splits"
    splits.mkdir()
    (splits / "en_test-ud-train.conllu").write_text(CONLLU, encoding="utf-8")
    (splits / "en_test-ud-dev.conllu").write_text(CONLLU, encoding="utf-8")
    (splits / "en_test-ud-test.conllu").write_text(CONLLU, encoding="utf-8")
    results = tmp_path / "results"

    # the second run exercises the results-folder reset
    evaluate_simplemma.main(splits, results)
    evaluate_simplemma.main(splits, results)

    with open(results / "results_summary.csv", newline="", encoding="utf-8") as fh:
        rows = {row[0]: row for row in csv.reader(fh)}
    assert "dataset" in rows
    assert rows["en_test"][2] == "6"  # dev and test only
    assert (results / "en_test.csv").exists()


def test_main_skips_train_only_dataset(tmp_path):
    """A dataset with ONLY a train split yields nothing to score."""
    splits = tmp_path / "splits"
    splits.mkdir()
    (splits / "en_test-ud-train.conllu").write_text(CONLLU, encoding="utf-8")
    results = tmp_path / "results"

    evaluate_simplemma.main(splits, results)
    assert "en_test" not in (results / "results_summary.csv").read_text()


def test_main_requires_data(tmp_path):
    with pytest.raises(Exception, match="doesn't seem like data"):
        evaluate_simplemma.main(tmp_path / "missing", tmp_path / "results")


def test_main_maps_dataset_name_to_lang(tmp_path):
    """A UD prefix that is not an ISO code (no_nynorsk) goes through dataset_to_lang."""
    splits = tmp_path / "splits"
    splits.mkdir()
    (splits / "no_nynorsk-ud-test.conllu").write_text(CONLLU, encoding="utf-8")
    results = tmp_path / "results"

    evaluate_simplemma.main(splits, results)
    assert "no_nynorsk" in (results / "results_summary.csv").read_text()
