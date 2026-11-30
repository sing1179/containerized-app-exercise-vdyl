"""Tests for tips.py."""

import pytest

import scoring
import tips


@pytest.fixture(autouse=True)
def use_test_weights(monkeypatch):
    """Use fixed weights so changing the real ones doesn't break these tests."""
    monkeypatch.setattr(scoring, "OBJECT_WEIGHTS", {"cup": 10, "book": 5})


def test_score_drop_counts_all_matching_objects():
    """Clearing both cups removes the points for both of them."""
    assert tips.get_score_drop({"cup": 2, "book": 1}, "cup") == 20


def test_score_drop_keeps_negative_space_the_same():
    """Clearing objects lowers object points but not clutter points."""
    assert tips.get_score_drop({"cup": 2}, "cup", negative_space=0.5) == 12


def test_clearing_unlisted_objects_does_not_lower_score():
    """Objects without a weight don't affect the score."""
    assert tips.get_score_drop({"cup": 1, "laptop": 1}, "laptop") == 0


@pytest.mark.parametrize("name, expected", [("book", 0), ("cup", 95)])
def test_score_drop_includes_the_cap(name, expected):
    """The score only drops if the remaining points are below the cap."""
    assert tips.get_score_drop({"cup": 11, "book": 1}, name) == expected
