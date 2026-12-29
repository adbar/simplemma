"""Suffix-table rules shared by the data-driven languages."""

from collections.abc import Container


class SuffixRules:
    """Table `{target: "suffix suffix ..."}` replacing the longest matching suffix.

    Leading dots give the stem chars a suffix needs ("..ante": at least 2).
    `min_stem` floors every suffix, and `stops` make the rules abstain.
    The other keywords are token guards checked by `apply`.
    """

    def __init__(
        self,
        cells: dict[str, str],
        *,
        min_stem: int = 0,
        stops: str = "",
        min_len: int = 1,
        caps: bool = False,
        excluded: Container[str] = frozenset(),
    ) -> None:
        self.cells = cells
        self._table: dict[str, tuple[str | None, int]] = {}
        for target, suffixes in cells.items():
            for suffix in suffixes.split():
                bare = suffix.lstrip(".")
                self._table[bare] = (target, max(min_stem, len(suffix) - len(bare)))
        for suffix in stops.split():
            self._table[suffix] = (None, 0)
        self._max_suffix = max(map(len, self._table), default=0)
        self._min_len, self._caps = min_len, caps
        self._excluded = excluded

    def match(self, token: str) -> tuple[str, str] | None:
        """(suffix, target) of the longest match, or None, ignoring token guards."""
        for cut in range(max(0, len(token) - self._max_suffix), len(token)):
            hit = self._table.get(token[cut:])
            if hit is None:
                continue
            target, floor = hit
            if target is None:
                return None
            if cut >= floor:
                return token[cut:], target
        return None

    def apply(self, token: str) -> str | None:
        """The rewritten token, or None (guard tripped, miss or stop)."""
        if (
            len(token) < self._min_len
            or (self._caps and token[:1].isupper())
            or token.lower() in self._excluded
        ):
            return None
        found = self.match(token)
        if found is None:
            return None
        suffix, target = found
        return token[: len(token) - len(suffix)] + target
