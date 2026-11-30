"""Tests for scoring.py. Fixed weights keep these tests separate from the real ones."""

import pytest

import scoring

TEST_WEIGHTS = {"cup": 10, "book": 5}


@pytest.fixture(name="weights", autouse=True)
def fixture_weights(monkeypatch):
    """Replace the real object weights with the test weights."""
    monkeypatch.setattr(scoring, "OBJECT_WEIGHTS", TEST_WEIGHTS)


def test_object_points_multiply_count_by_weight():
    """Each object's points are its count multiplied by its weight."""
    points = scoring.get_object_points({"cup": 2, "book": 3})
    assert points == {"cup": 20, "book": 15}


def test_object_points_leave_out_unlisted_objects():
    """Objects without a weight are left out of the points."""
    assert scoring.get_object_points({"cup": 1, "laptop": 4}) == {"cup": 10}


def test_score_adds_count_times_weight():
    """Each object's count is multiplied by its weight and added up."""
    assert scoring.compute_score({"cup": 2, "book": 3}) == 35


def test_no_objects_scores_zero():
    """Empty counts score 0 when there is no negative space value."""
    assert scoring.compute_score({}) == 0


def test_unlisted_objects_add_zero():
    """Objects without a weight don't change the score."""
    assert scoring.compute_score({"cup": 1, "laptop": 4}) == 10


def test_only_unlisted_objects_still_include_clutter():
    """A desk with only unlisted objects is scored from its clutter."""
    assert scoring.compute_score({"laptop": 1}, negative_space=0.75) == 10


def test_object_points_are_capped():
    """Object points can reach 100 but not go over it."""
    assert scoring.compute_score({"cup": 10}) == 100
    assert scoring.compute_score({"cup": 11}) == 100


def test_object_points_are_capped_before_adding_clutter():
    """The cap applies before object points are combined with clutter."""
    assert scoring.compute_score({"cup": 20}, negative_space=1.0) == 60


def test_score_combines_objects_and_clutter():
    """The score is 60% object points and 40% clutter, rounded down here."""
    assert scoring.compute_score({"cup": 2}, negative_space=0.72) == 23


def test_score_rounds_up_to_nearest_whole_number():
    """A score of 16.8 is rounded up to 17."""
    assert scoring.compute_score({"cup": 1}, negative_space=0.73) == 17


def test_zero_negative_space_is_full_clutter():
    """A negative space of 0 counts as full clutter, unlike None."""
    assert scoring.compute_score({}, negative_space=0.0) == 40


def test_score_reaches_both_limits():
    """The combined score can be as low as 0 and as high as 100."""
    assert scoring.compute_score({}, negative_space=1.0) == 0
    assert scoring.compute_score({"cup": 10}, negative_space=0.0) == 100


def test_breakdown_uses_object_share():
    """With negative space, each object adds 60% of its points."""
    breakdown = scoring.get_score_breakdown({"cup": 2, "book": 2}, negative_space=0.5)
    assert breakdown["objects"] == pytest.approx({"cup": 12, "book": 6})


def test_breakdown_without_negative_space_uses_full_points():
    """Without negative space, listed objects add all of their points."""
    breakdown = scoring.get_score_breakdown({"cup": 2, "laptop": 1})
    assert breakdown["objects"] == pytest.approx({"cup": 20})


@pytest.mark.parametrize(
    "negative_space, expected",
    [
        (None, {"cup": 75, "book": 25}),
        (1.0, {"cup": 45, "book": 15}),
    ],
)
def test_breakdown_scales_points_over_the_cap(negative_space, expected):
    """Object points over the cap are scaled down evenly."""
    breakdown = scoring.get_score_breakdown({"cup": 15, "book": 10}, negative_space)
    assert breakdown["objects"] == pytest.approx(expected)


def test_breakdown_with_no_objects_is_empty():
    """No objects means there are no object points to show."""
    breakdown = scoring.get_score_breakdown({}, negative_space=0.5)
    assert breakdown["objects"] == {}


@pytest.mark.parametrize(
    "negative_space, expected",
    [(None, 0), (1.0, 0), (0.75, 10), (0.0, 40)],
)
def test_breakdown_includes_clutter(negative_space, expected):
    """Clutter adds up to 40 points, or 0 without negative space."""
    breakdown = scoring.get_score_breakdown({}, negative_space)
    assert breakdown["clutter"] == pytest.approx(expected)


@pytest.mark.parametrize(
    "counts, negative_space",
    [
        ({"cup": 2, "book": 1}, None),
        ({"cup": 2}, 0.72),
        ({"cup": 15, "book": 10}, 0.25),
        ({"laptop": 1}, 0.75),
    ],
)
def test_breakdown_adds_up_to_score(counts, negative_space):
    """The object and clutter points add up to the score after rounding."""
    breakdown = scoring.get_score_breakdown(counts, negative_space)
    total = sum(breakdown["objects"].values()) + breakdown["clutter"]
    assert round(total) == scoring.compute_score(counts, negative_space)


@pytest.mark.parametrize(
    "score, tier",
    [
        (0, "Monk"),
        (14, "Monk"),
        (15, "Monk"),
        (16, "Tidy"),
        (34, "Tidy"),
        (35, "Tidy"),
        (36, "Lived-in"),
        (59, "Lived-in"),
        (60, "Lived-in"),
        (61, "Chaos"),
        (79, "Chaos"),
        (80, "Chaos"),
        (81, "Crime Scene"),
        (99, "Crime Scene"),
        (100, "Crime Scene"),
    ],
)
def test_tier_cutoffs(score, tier):
    """Scores on and around each cutoff get the right tier."""
    assert scoring.get_tier(score) == tier


@pytest.mark.parametrize("score", [-1, 101])
def test_tier_rejects_scores_out_of_range(score):
    """Scores below 0 or above 100 raise an error."""
    with pytest.raises(ValueError):
        scoring.get_tier(score)
