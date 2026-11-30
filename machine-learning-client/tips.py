"""Cleanup tips for Rate My Desk."""

from scoring import compute_score


def get_score_drop(counts, name, negative_space=None):
    """Return how much the score drops if all objects with this name are cleared.

    Negative space stays the same because we don't know how much would open up.
    """
    remaining = {label: count for label, count in counts.items() if label != name}
    before = compute_score(counts, negative_space)
    return before - compute_score(remaining, negative_space)


def get_cleanup_tips(counts, negative_space=None):
    """Return (name, score drop) pairs, with the biggest drop first.

    Objects that wouldn't lower the score on their own are left out.
    """
    drops = {name: get_score_drop(counts, name, negative_space) for name in counts}
    useful = [(name, drop) for name, drop in drops.items() if drop > 0]
    return sorted(useful, key=lambda tip: tip[1], reverse=True)
