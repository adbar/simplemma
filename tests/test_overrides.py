"""Integrity guard for the shipped override lexicons in training/overrides."""

from pathlib import Path

import pytest

from simplemma.strategies.dictionaries.dictionary_factory import (
    _load_dictionary_from_disk,
)
from training.clean_wordlist import read_pairs

OVERRIDES_DIR = Path(__file__).parent.parent / "training" / "overrides"
OVERRIDE_FILES = sorted(OVERRIDES_DIR.glob("*.tsv"))


def test_at_least_one_override_shipped():
    assert OVERRIDE_FILES, f"no override files found in {OVERRIDES_DIR}"


@pytest.mark.parametrize("path", OVERRIDE_FILES, ids=lambda p: p.stem)
def test_override_file_reads_cleanly(path):
    """read_pairs enforces well-formed, NFC, junk-free and conflict-free rows."""
    assert read_pairs(path, path.stem), f"{path} is empty"


@pytest.mark.parametrize("lang", ["cs", "cy", "ga", "hu", "is", "nl", "sq", "sv"])
def test_no_two_way_swaps(lang):
    d = _load_dictionary_from_disk(lang)
    swaps = [k for k, v in d.items() if v != k and d.get(v) == k]
    assert not swaps, swaps[:10]
