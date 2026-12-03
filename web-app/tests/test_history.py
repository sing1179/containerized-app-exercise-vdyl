"""Tests for the history page."""

from datetime import datetime

import mongomock
import pytest

from app import create_app
from history import score_stats, user_scans


@pytest.fixture(name="db")
def fixture_db():
    """Provide an in-memory database with scans from two users."""
    db = mongomock.MongoClient()["history_test"]
    db.scans.insert_many(
        [
            {
                "user": "veer",
                "status": "done",
                "score": 70,
                "tier": "Chaos",
                "created_at": datetime(2026, 11, 20),
            },
            {
                "user": "veer",
                "status": "done",
                "score": 30,
                "tier": "Tidy",
                "created_at": datetime(2026, 11, 24),
            },
            {"user": "veer", "status": "pending", "created_at": datetime(2026, 11, 25)},
            {
                "user": "yusef",
                "status": "done",
                "score": 90,
                "tier": "Crime Scene",
                "created_at": datetime(2026, 11, 22),
            },
        ]
    )
    return db


def logged_in_client(db, username):
    """Return a test client with the given user already logged in."""
    client = create_app(db).test_client()
    with client.session_transaction() as sess:
        sess["user"] = username
    return client


def test_user_scans_newest_first(db):
    """A user's finished scans come back newest first, without pending ones."""
    assert [scan["score"] for scan in user_scans(db, "veer")] == [30, 70]


def test_user_scans_only_that_user(db):
    """Only the given user's scans are returned."""
    assert [scan["score"] for scan in user_scans(db, "yusef")] == [90]


def test_history_requires_login(db):
    """Logged-out visitors are sent to the login page."""
    response = create_app(db).test_client().get("/history")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_history_shows_own_scans(db):
    """The history page lists the user's scans and not other users'."""
    response = logged_in_client(db, "veer").get("/history")
    assert response.status_code == 200
    assert b"Nov 24, 2026" in response.data
    assert b"Tidy" in response.data
    assert b"Crime Scene" not in response.data


def test_history_empty(db):
    """A user with no scans sees a message."""
    response = logged_in_client(db, "levi").get("/history")
    assert b"No scans yet." in response.data


def test_score_stats():
    """Stats give the rounded average, the lowest score and the count."""
    scans = [{"score": 30}, {"score": 70}, {"score": 50}]
    assert score_stats(scans) == {"average": 50, "best": 30, "total": 3}


def test_score_stats_empty():
    """There are no stats without scans."""
    assert score_stats([]) is None


def test_history_shows_stats_and_chart(db):
    """The history page shows stats and charts scores oldest first."""
    response = logged_in_client(db, "veer").get("/history")
    assert b"Average score: 50" in response.data
    assert b"Cleanest score: 30" in response.data
    assert b"Total scans: 2" in response.data
    assert b'["Nov 20", "Nov 24"]' in response.data
    assert b"[70, 30]" in response.data


def test_deleted_scan_not_in_history(db):
    """The history page will not show a scan that is deleted"""
    scan_id = db.scans.find_one({"user": "veer", "tier": "Chaos"})["_id"]
    response = logged_in_client(db, "veer").post(f"/scans/delete/{scan_id}")
    assert db.scans.find_one({"_id": scan_id}) is None
    assert b"70" not in response.data
    assert b"Chaos" not in response.data


def test_deleted_scan_empty_history(db):
    """The history page will show no stats if all scans are deleted"""
    scan_id = db.scans.find_one({"user": "veer", "tier": "Chaos"})["_id"]
    scan_id2 = db.scans.find_one({"user": "veer", "tier": "Tidy"})["_id"]
    logged_in_client(db, "veer").post(f"/scans/delete/{scan_id}")
    response = logged_in_client(db, "veer").post(
        f"/scans/delete/{scan_id2}", follow_redirects=True
    )
    assert db.scans.find_one({"_id": scan_id}) is None
    assert db.scans.find_one({"_id": scan_id2}) is None
    assert b"No scans yet." in response.data


def test_delete_requires_login(db):
    """Logged-out visitors can't delete scans."""
    scan_id = db.scans.find_one({"user": "veer", "tier": "Chaos"})["_id"]
    response = create_app(db).test_client().post(f"/scans/delete/{scan_id}")
    assert response.headers["Location"].endswith("/login")
    assert db.scans.find_one({"_id": scan_id}) is not None


def test_cannot_delete_another_users_scan(db):
    """Users can only delete their own scans."""
    scan_id = db.scans.find_one({"user": "yusef"})["_id"]
    logged_in_client(db, "veer").post(f"/scans/delete/{scan_id}")
    assert db.scans.find_one({"_id": scan_id}) is not None


def test_delete_with_invalid_id(db):
    """A malformed scan ID is rejected."""
    response = logged_in_client(db, "veer").post("/scans/delete/not-an-id")
    assert response.status_code == 400
    assert db.scans.count_documents({}) == 4
