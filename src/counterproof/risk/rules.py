"""Glob matching and per-path tier resolution (spec §6).

``glob_match`` supports ``**`` (any number of path segments, including zero),
``*`` (within a segment), and ``?`` (one non-slash char). Paths are POSIX,
relative, no leading slash.
"""

from __future__ import annotations

import re
from functools import lru_cache

from counterproof.policy.loader import TIER_ORDER, PolicyModel


@lru_cache(maxsize=4096)
def _compile(pattern: str) -> re.Pattern[str]:
    i, n = 0, len(pattern)
    out = ["^"]
    while i < n:
        c = pattern[i]
        if c == "*":
            if pattern[i : i + 2] == "**":
                if pattern[i : i + 3] == "**/":
                    out.append("(?:.*/)?")  # zero or more leading segments
                    i += 3
                    continue
                # trailing/!-slash "**": match anything (incl. slashes)
                j = i
                while j < n and pattern[j] == "*":
                    j += 1
                out.append(".*")
                i = j
                continue
            out.append("[^/]*")
            i += 1
            continue
        if c == "?":
            out.append("[^/]")
            i += 1
            continue
        if c == "/":
            out.append("/")
            i += 1
            continue
        out.append(re.escape(c))
        i += 1
    out.append("$")
    return re.compile("".join(out))


def glob_match(pattern: str, path: str) -> bool:
    """True iff POSIX ``path`` matches glob ``pattern``."""
    return _compile(pattern).match(path.lstrip("/")) is not None


def matches_any(patterns: tuple[str, ...], path: str) -> bool:
    return any(glob_match(p, path) for p in patterns)


def tier_for_path(policy: PolicyModel, path: str) -> tuple[str, list[str]]:
    """Return (tier, matched_rule_ids) for one path.

    A path's tier is the MAX tier across all rules it matches; a path matching no
    rule takes the policy ``default_tier``.
    """
    matched = [(r.rule_id, r.tier) for r in policy.rules if matches_any(r.patterns, path)]
    if not matched:
        return policy.default_tier, []
    best_tier = max((t for _, t in matched), key=lambda t: TIER_ORDER[t])
    return best_tier, [rid for rid, _ in matched]


def gate_hits(policy: PolicyModel, paths: list[str]) -> list[str]:
    """Changed paths that match any gate path (modifying the gate itself)."""
    return [p for p in paths if matches_any(policy.gate_paths, p)]
