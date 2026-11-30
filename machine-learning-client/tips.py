"""Cleanup tips for Rate My Desk."""

from scoring import compute_score


def get_score_drop(counts, name, negative_space=None):
    """Return how much the score drops if all objects with this name are cleared.

    Negative space stays the same because we don't know how much would open up.
    """
    remaining = {label: count for label, count in counts.items() if label != name}
    before = compute_score(counts, negative_space)
    return before - compute_score(remaining, negative_space)
