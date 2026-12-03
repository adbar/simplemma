import warnings

import pytest

from simplemma import LanguageDetector, in_target_language, langdetect
from simplemma.strategies import DefaultStrategy, DictionaryLookupStrategy
from simplemma.token_sampler import MostCommonTokenSampler, TokenSampler

from .conftest import CustomTokenSampler

_CS = '"Exoplaneta, též extrasolární planeta, je planeta obíhající kolem jiné hvězdy než kolem Slunce."'
_CS_WIKI = '"Moderní studie narazily na několik tajemství." Extracted from Wikipedia.'
_GIBBERISH = "Nztruedg nsüplke deutsches weiter bgfnki gtrpinadsc."
_LA = "opera post physica posita (τὰ μετὰ τὰ φυσικά)"
# no dictionary key matches (ko particles), only the full strategy recognizes it
_KO = "대륙과의 왕래가 불가능하게 된 것이다."


@pytest.mark.parametrize(
    "lang, text",
    [
        (("de", "en"), "Test test"),
        (("de", "en"), _GIBBERISH),
        (("cs", "sk"), _CS),
        # en outscores de: pins the descending sort against alphabetical order
        (("de", "en"), "It was a true gift"),
        # "unk" outscores both languages: pins its unconditional last place
        (("de", "sv"), _GIBBERISH),
    ],
)
def test_langdetect_agrees_with_class(lang: tuple[str, ...], text: str) -> None:
    """langdetect() must return the class' data, descending by score, "unk" last."""
    detector = LanguageDetector(lang=lang)
    result = langdetect(text, lang=lang)
    assert dict(result) == detector.proportion_in_each_language(text)
    scores = [score for code, score in result if code != "unk"]
    assert scores == sorted(scores, reverse=True)
    if len(result) > 1:
        assert result[-1][0] == "unk"


@pytest.mark.parametrize(
    "lang, text, strategy, sampler, expected",
    [
        (("de", "en"), " a ", DefaultStrategy(greedy=True), None, {"unk": 1}),
        (
            ("de", "en"),
            "Test test",
            DefaultStrategy(),
            None,
            {"de": 1.0, "en": 1.0, "unk": 0.0},
        ),
        (
            ("de", "en"),
            "Test test",
            DefaultStrategy(greedy=True),
            None,
            {"de": 1.0, "en": 1.0, "unk": 0.0},
        ),
        (
            ("de", "en"),
            _GIBBERISH,
            DefaultStrategy(),
            None,
            {"de": 0.4, "en": 0.0, "unk": 0.6},
        ),
        (("cs", "sk"), _CS, None, None, {"cs": 8 / 9, "sk": 3 / 9, "unk": 1 / 9}),
        ("ko", _KO, None, None, {"ko": 1.0, "unk": 0.0}),
        (
            ("cs", "en"),
            _CS_WIKI,
            None,
            CustomTokenSampler(6),
            {"en": 1.0, "cs": 0.0, "unk": 0.0},
        ),
    ],
)
def test_proportion_in_each_language(
    lang: tuple[str, ...],
    text: str,
    strategy: DefaultStrategy | None,
    sampler: TokenSampler | None,
    expected: dict[str, float],
) -> None:
    detector = LanguageDetector(
        lang, sampler or MostCommonTokenSampler(), lemmatization_strategy=strategy
    )
    assert detector.proportion_in_each_language(text) == expected


@pytest.mark.parametrize(
    "lang, text, by_class, by_function",
    [
        ("en", "", 0, 0),
        (("la",), _LA, 4 / 7, 4 / 7),
        ("la", _LA, 4 / 7, 4 / 7),
        (("en", "de"), "It was a true gift", 1.0, 1.0),
        # several languages: the class looks words up, the function lemmatizes
        (("cs", "sk"), _CS, 8 / 9, 1.0),
        # a single language: both use the full strategy
        ("cs", _CS, 1.0, 1.0),
        ("ko", _KO, 1.0, 1.0),
    ],
)
def test_in_target_language(
    lang: str | tuple[str, ...], text: str, by_class: float, by_function: float
) -> None:
    assert LanguageDetector(lang=lang).proportion_in_target_languages(text) == by_class
    assert in_target_language(text, lang=lang) == by_function


def test_in_target_language_custom_sampler() -> None:
    sampler = CustomTokenSampler(6)
    detector = LanguageDetector(lang="en", token_sampler=sampler)
    assert detector.proportion_in_target_languages(_CS_WIKI) == 1.0
    assert in_target_language(_CS_WIKI, lang="en", token_sampler=sampler) == 1.0


_EMPTY_SECOND = [MostCommonTokenSampler(), CustomTokenSampler(6)]
_KO_EN = [("ko", 1.0), ("en", 0.0), ("unk", 0.0)]


@pytest.mark.parametrize(
    "lang, text, samplers, low_memory, expected",
    [
        (("de", "en"), "Dies ist ein Test.", [], False, []),
        (("ko", "en"), _KO, None, False, _KO_EN),
        (("ko", "en"), _KO, None, True, _KO_EN),
        # an empty sample from a later sampler does not end the search
        (("ko", "en"), _KO, _EMPTY_SECOND, False, _KO_EN),
        # one language has nothing to rank, the full strategy scores it
        ("ko", _KO, None, False, [("ko", 1.0), ("unk", 0.0)]),
        ("ko", _KO, None, True, [("ko", 1.0), ("unk", 0.0)]),
        (("ko",), _KO, None, False, [("ko", 1.0), ("unk", 0.0)]),
        # no winner anywhere: the last pass is returned
        (
            ("de", "en"),
            "xyzzy qwerty plugh",
            None,
            False,
            [("de", 0.0), ("en", 0.0), ("unk", 1.0)],
        ),
        # a tie with "unk" is a win, the relaxed sampler (de 1.0) is not tried
        ("de", "und zz", None, False, [("de", 0.5), ("unk", 0.5)]),
    ],
)
def test_langdetect(
    lang: str | tuple[str, ...],
    text: str,
    samplers: list[TokenSampler] | None,
    low_memory: bool,
    expected: list[tuple[str, float]],
) -> None:
    result = langdetect(text, lang=lang, token_samplers=samplers, low_memory=low_memory)
    assert result == expected


def test_langdetect_greedy_deprecated() -> None:
    text = "Dieser Satz ist auf Deutsch."
    with pytest.warns(DeprecationWarning, match="greedy"):
        result = langdetect(text, lang=("de", "en"), greedy=True)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert result == langdetect(text, lang=("de", "en"))


@pytest.mark.parametrize(
    "lang, text, expected",
    [
        (("de", "en"), "Dieser Satz ist auf Deutsch.", "de"),
        (("de", "en"), "aa bb cc", "unk"),
        # "test" is a lemma in both languages under every sampler
        (("de", "en"), "Test test", "unk"),
        (("ko", "en"), _KO, "ko"),
        ("ko", _KO, "ko"),
        ("ko", "xyzzy qwerty plugh", "unk"),
        ("de", "und zz", "de"),
    ],
)
def test_main_language(lang: str | tuple[str, ...], text: str, expected: str) -> None:
    detector = LanguageDetector(lang)
    sampler = detector._token_sampler
    assert detector.main_language(text) == expected
    # samplers are passed as arguments, never set on the instance
    assert detector._token_sampler is sampler


def test_main_language_lookup_only() -> None:
    detector = LanguageDetector(
        ("ko", "en"), lemmatization_strategy=DictionaryLookupStrategy()
    )
    assert detector.main_language(_KO) == "unk"
