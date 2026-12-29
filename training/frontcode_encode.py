"""Build-time encoder for the front-coded dictionary format."""

import lzma

from simplemma.strategies.dictionaries.frontcode import (
    _LITERAL_VALUE,
    _MAGIC,
    _REVERSE_FLAG,
    _SAME_AS_PREV,
    _decode_stream,
)


def _write_varint(buf: bytearray, value: int) -> None:
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            buf.append(byte | 0x80)
        else:
            buf.append(byte)
            return


def _common_prefix_len(a: bytes, b: bytes) -> int:
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


def _encode(mapping: dict[bytes, bytes], reverse_key: bool = False) -> bytes:
    """Encode a bytes dict into a front-coded, lzma-compressed blob.

    reverse_key front-codes reversed bytes, for prefixing morphology."""
    if reverse_key:
        mapping = {key[::-1]: value[::-1] for key, value in mapping.items()}

    stream = bytearray(_MAGIC)
    stream.append(_REVERSE_FLAG if reverse_key else 0)
    _write_varint(stream, len(mapping))

    prev_key = b""
    prev_value: bytes | None = None
    for key, value in sorted(mapping.items()):
        shared = _common_prefix_len(prev_key, key)
        _write_varint(stream, shared)
        _write_varint(stream, len(key) - shared)
        stream += key[shared:]

        if value == prev_value:
            stream.append(_SAME_AS_PREV)
        else:
            kept = _common_prefix_len(key, value)
            trim = len(key) - kept
            if trim >= _SAME_AS_PREV:
                # Trim would collide with the marker bytes.
                trim, kept = _LITERAL_VALUE, 0
            stream.append(trim)
            _write_varint(stream, len(value) - kept)
            stream += value[kept:]

        prev_key, prev_value = key, value

    return lzma.compress(bytes(stream), preset=9 | lzma.PRESET_EXTREME)


def _decode(blob: bytes) -> dict[bytes, bytes]:
    """Decompress and decode a full blob (inverse of `_encode`)."""
    return _decode_stream(lzma.decompress(blob))
