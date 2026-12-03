"""Tests for the capture, upload and result pages."""

import base64
from datetime import datetime

from bson.objectid import ObjectId
import mongomock
import pytest

from app import create_app


@pytest.fixture(name="db")
def fixture_db():
    """Provide an in-memory MongoDB database."""
    return mongomock.MongoClient()["upload_test"]


@pytest.fixture(name="app")
def fixture_app(db):
    """Provide the Flask app backed by the in-memory database."""
    return create_app(db)


def log_in(client):
    """Log the test client in as veer."""
    with client.session_transaction() as sess:
        sess["user"] = "veer"


def photo():
    """Return a fake photo the way the capture page sends it."""
    return "data:image/png;base64," + base64.b64encode(b"photo").decode()


def test_upload_requires_login(client, db):
    """Logged-out uploads are refused."""
    assert client.post("/upload", json={"file": photo()}).status_code == 401
    assert db.scans.count_documents({}) == 0


def test_upload_saves_scan_for_user(client, db):
    """An upload is saved as a pending scan with the user and date."""
    log_in(client)
    response = client.post("/upload", json={"file": photo()})
    scan = db.scans.find_one({"_id": ObjectId(response.get_json()["uploadId"])})
    assert scan["user"] == "veer"
    assert scan["status"] == "pending"
    assert scan["image"] == b"photo"
    assert scan["created_at"] is not None
    assert scan["shared"] is False


def test_upload_without_file(client):
    """An upload with no file is refused."""
    log_in(client)
    assert client.post("/upload", json={}).status_code == 400


def test_uploaded_image(client, db):
    """Shared photos are public and private ones only show to their owner."""
    shared = db.scans.insert_one({"image": b"photo", "shared": True}).inserted_id
    private = db.scans.insert_one({"image": b"secret", "user": "veer"}).inserted_id
    assert client.get(f"/images/{shared}").data == b"photo"
    assert client.get(f"/images/{private}").status_code == 404
    log_in(client)
    assert client.get(f"/images/{private}").data == b"secret"
    assert client.get("/images/" + "0" * 24).status_code == 404


def test_upload_can_share(client, db):
    """An upload marked as shared is saved as shared."""
    log_in(client)
    response = client.post("/upload", json={"file": photo(), "shared": True})
    scan = db.scans.find_one({"_id": ObjectId(response.get_json()["uploadId"])})
    assert scan["shared"] is True


def test_capture_requires_login(client):
    """Logged-out visitors are sent to login."""
    assert client.get("/capture").headers["Location"].endswith("/login")
    log_in(client)
    assert client.get("/capture").status_code == 200


def add_done_scan(db, **fields):
    """Insert a finished scan with any extra fields and return its id."""
    scan = {
        "status": "done",
        "image": b"photo",
        "negative_space": 0.4,
        "objects": {"cup": 2},
        "score": 42,
        "tier": "Lived-in",
        "total_objects": 2,
        "processed_at": datetime(2026, 11, 30),
        **fields,
    }
    return db.scans.insert_one(scan).inserted_id


def test_result_pages(client, db):
    """Result pages load for pending and done scans."""
    pending = db.scans.insert_one({"status": "pending", "image": b"photo"})
    done = add_done_scan(db)
    assert client.get(f"/result/{pending.inserted_id}").status_code == 200
    assert b"Lived-in" in client.get(f"/result/{done}").data
    assert client.get("/result/abc").status_code == 400
    assert client.get("/result/" + "0" * 24).status_code == 404


def test_result_is_private_unless_shared(client, db):
    """Unshared results only show to their owner and shared ones show to everyone."""
    mine = add_done_scan(db, user="veer")
    other = add_done_scan(db, user="levi")
    shared = add_done_scan(db, user="levi", shared=True)
    assert client.get(f"/result/{mine}").status_code == 404
    assert client.get(f"/result/{shared}").status_code == 200
    log_in(client)
    assert client.get(f"/result/{mine}").status_code == 200
    assert client.get(f"/result/{other}").status_code == 404


def test_result_shows_breakdown(client, db):
    """The result page shows rounded points for objects and clutter."""
    breakdown = {"objects": {"cup": 9.6}, "clutter": 24.04}
    scan_id = add_done_scan(db, breakdown=breakdown)
    page = client.get(f"/result/{scan_id}").text
    assert "Cup: 9.6 points" in page
    assert "Clutter: 24.0 points" in page


def test_result_without_breakdown(client, db):
    """Older scans without a breakdown still load."""
    page = client.get(f"/result/{add_done_scan(db)}").text
    assert "Lived-in" in page
    assert "Score breakdown" not in page


def test_result_shows_tips_in_order(client, db):
    """The result page keeps the saved order of the cleanup tips."""
    scan_id = add_done_scan(db, tips=[["cup", 10], ["book", 2]])
    page = client.get(f"/result/{scan_id}").text
    cup_tip = page.index("Cup: Clear to lower your score by 10")
    book_tip = page.index("Book: Clear to lower your score by 2")
    assert cup_tip < book_tip


def test_result_explains_when_there_are_no_tips(client, db):
    """The result page explains why there are no tips."""
    scan_id = add_done_scan(db, tips=[])
    page = client.get(f"/result/{scan_id}").text
    assert "Clearing just one type of object won't lower your score." in page


def test_result_without_saved_tips(client, db):
    """Older scans without saved tips don't show the tips section."""
    page = client.get(f"/result/{add_done_scan(db)}").text
    assert "Lived-in" in page
    assert "Tips for Cleanup" not in page


def test_failed_result_shows_error_without_reloading(client, db):
    """A failed scan shows its error and stops reloading."""
    scan = {"status": "error", "image": b"photo", "error": "Try another photo."}
    scan_id = db.scans.insert_one(scan).inserted_id
    page = client.get(f"/result/{scan_id}").text
    assert "Try another photo." in page
    assert "still being processed" not in page
    assert "window.location.reload" not in page


@pytest.mark.parametrize("status", ["pending", "processing"])
def test_unfinished_result_keeps_reloading(client, db, status):
    """Pending and processing scans keep reloading until they finish."""
    scan = {"status": status, "image": b"photo"}
    scan_id = db.scans.insert_one(scan).inserted_id
    page = client.get(f"/result/{scan_id}").text
    assert "still being processed" in page
    assert "window.location.reload" in page
