"""Memory-frugal `DictionaryFactory` reading front-coded streams without a full dict.

A sparse per-block index lets each lookup decode only one block of records.
"""

from bisect import bisect_left
from collections.abc import Iterator, Mapping

from . import frontcode
from .dictionary_factory import (
    CachingDictionaryFactory,
    DecodedStrMapping,
    _read_decompressed,
)

_BLOCK_SIZE = 32


class StreamMap(DecodedStrMapping):
    """Read-only str->str view over a front-coded stream, decoded on demand.

    `_blocks` holds each block's (prev_key, prev_value, offset) resume seed.
    """

    __slots__ = ("_data", "_pos", "_rev", "_count", "_blocks")

    def __init__(self, lang: str) -> None:
        self._data = _read_decompressed(lang)
        self._rev, self._count, self._pos = frontcode._read_header(self._data)

        self._blocks: list[tuple[bytes, bytes, int]] = []
        prev_key, prev_value = b"", b""
        index = -1
        for index, (record_start, stored_key, stored_value) in enumerate(
            frontcode._iter_records(self._data, self._pos)
        ):
            if index % _BLOCK_SIZE == 0:
                self._blocks.append((prev_key, prev_value, record_start))
            prev_key, prev_value = stored_key, stored_value
        # catches a stream ending on a boundary with the wrong record count
        if index + 1 != self._count:
            raise ValueError(frontcode._CORRUPT_STREAM_MSG)

    def _lookup(self, key: str) -> str | None:
        target = key.encode()
        if self._rev:
            target = target[::-1]

        # the only block that can hold target is the last one seeded below it
        index = bisect_left(self._blocks, (target,)) - 1
        if index < 0:
            return None
        prev_key, prev_value, pos = self._blocks[index]
        for _, stored_key, stored_value in frontcode._iter_records(
            self._data, pos, prev_key, prev_value
        ):
            if stored_key >= target:
                if stored_key > target:
                    return None
                value = stored_value[::-1] if self._rev else stored_value
                return value.decode()
        return None

    def __iter__(self) -> Iterator[str]:
        for _, stored_key, _ in frontcode._iter_records(self._data, self._pos):
            key = stored_key[::-1] if self._rev else stored_key
            yield key.decode()

    def __len__(self) -> int:
        return self._count


class StreamDictionaryFactory(CachingDictionaryFactory):
    """`DictionaryFactory` backed by direct front-coded stream reads."""

    __slots__ = ()

    def __init__(self, cache_max_size: int = 8) -> None:
        super().__init__(cache_max_size)

    def _get_dictionary_uncached(self, lang: str) -> Mapping[str, str]:
        return StreamMap(lang)
