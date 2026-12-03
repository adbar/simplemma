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
        (
            RelaxedMostCommonTokenSampler(),
            "ABCD Efgh ijkl mn",
            ["ABCD", "Efgh", "ijkl"],
        ),
        (CustomTokenSampler(4), "ABCD Efgh ijkl mn", []),
        # combining marks stay inside the word
        (MostCommonTokenSampler(), "नमस्ते दुनिया", ["नमस्ते", "दुनिया"]),
        (RelaxedMostCommonTokenSampler(), "नमस्ते दुनिया", ["नमस्ते", "दुनिया"]),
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
