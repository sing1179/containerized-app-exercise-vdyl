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


def test_tips_put_biggest_drop_first():
    """The tip that lowers the score the most comes first."""
    expected = [("cup", 20), ("book", 5)]
    assert tips.get_cleanup_tips({"book": 1, "cup": 2}) == expected


def test_tips_use_negative_space():
    """With negative space, tips use 60% of each object's points."""
    result = tips.get_cleanup_tips({"book": 2, "cup": 2}, negative_space=0.5)
    assert result == [("cup", 12), ("book", 6)]


def test_tips_leave_out_objects_that_do_not_help():
    """Objects that wouldn't lower the score on their own are left out."""
    counts = {"cup": 11, "book": 1, "laptop": 1}
    assert tips.get_cleanup_tips(counts) == [("cup", 95)]


@pytest.mark.parametrize("counts", [{}, {"laptop": 1}, {"cup": 10, "book": 20}])
def test_no_tips_if_nothing_lowers_the_score(counts):
    """There are no tips if clearing any one type of object wouldn't help."""
    assert tips.get_cleanup_tips(counts) == []
