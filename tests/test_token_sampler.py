import pytest

from simplemma import (
    MostCommonTokenSampler,
    RelaxedMostCommonTokenSampler,
)
from simplemma.token_sampler import TokenSampler

from .conftest import CustomTokenSampler


@pytest.mark.parametrize(
    "sampler, text, expected",
    [
        (MostCommonTokenSampler(), "Abcd_E Abcde", ["Abcd", "Abcde"]),
        (
            MostCommonTokenSampler(capitalized_threshold=0),
            "ABCD Efgh ijkl mn o",
            ["ABCD", "Efgh", "ijkl", "mn"],
        ),
        (
            MostCommonTokenSampler(capitalized_threshold=0, sample_size=1),
            "Efgh Efgh ijkl mn",
            ["Efgh"],
        ),
        # no capitalization filter
        (
            RelaxedMostCommonTokenSampler(),
            "ABCD Efgh ijkl mn",
            ["ABCD", "Efgh", "ijkl", "mn"],
        ),
        (RelaxedMostCommonTokenSampler(), "état-major 2024", ["état", "major"]),
        (CustomTokenSampler(4), "ABCD Efgh ijkl mn", []),
        # combining marks stay inside the word
        (MostCommonTokenSampler(), "नमस्ते दुनिया", ["नमस्ते", "दुनिया"]),
        (RelaxedMostCommonTokenSampler(), "नमस्ते दुनिया", ["नमस्ते", "दुनिया"]),
        # single letters only outside ASCII, NFD input is composed first
        (MostCommonTokenSampler(), "à é ça x", ["à", "é", "ça"]),
        (MostCommonTokenSampler(), "à é ça x", ["à", "é", "ça"]),
        (MostCommonTokenSampler(), "в à1 _é", ["в"]),
        # numeric symbols are dropped, letters around them are kept
        (MostCommonTokenSampler(), "½ Ⅻ ¾¾¾ m² ʼ", ["m²", "ʼ"]),
        # stress marks NFC leaves are dropped, a composable и + grave stays ѝ
        (
            MostCommonTokenSampler(),
            "столи́ца краї́ни ѝ",
            ["столица", "країни", "ѝ"],
        ),
        # dropping the acute lets и + breve compose to й
        (MostCommonTokenSampler(), "и́̆", ["й"]),
        # 2 of 3 capitalized is under the 0.8 threshold, so they are removed
        (MostCommonTokenSampler(), "ABCD Efgh ijkl mn o", ["ijkl", "mn"]),
        # 4 of 4 capitalized meets the threshold, so they are kept
        (
            MostCommonTokenSampler(),
            "Abcd Efgh Ijkl Mnop",
            ["Abcd", "Efgh", "Ijkl", "Mnop"],
        ),
    ],
)
def test_sample_text(sampler: TokenSampler, text: str, expected: list[str]) -> None:
    assert sampler.sample_text(text) == expected


def test_sample_tokens_empty_token() -> None:
    sampler = MostCommonTokenSampler()
    assert sampler.sample_tokens(["hello", "", "World", "hello"]) == ["hello", ""]
