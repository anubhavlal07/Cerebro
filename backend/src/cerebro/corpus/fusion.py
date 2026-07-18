"""Reciprocal Rank Fusion (RRF), shared by every corpus store backend."""

from __future__ import annotations

from collections.abc import Sequence

RRF_K = 60


def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[str]],
    *,
    k: int = RRF_K,
    weights: Sequence[float] | None = None,
) -> list[tuple[str, float]]:
    """Fuse ranked key lists into one ordering by RRF."""
    if weights is None:
        weights = [1.0] * len(ranked_lists)

    scores: dict[str, float] = {}
    for arm, keys in enumerate(ranked_lists):
        weight = weights[arm] if arm < len(weights) else 1.0
        for rank, key in enumerate(keys):
            scores[key] = scores.get(key, 0.0) + weight / (k + rank + 1)

    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))
