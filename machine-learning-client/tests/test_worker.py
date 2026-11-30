"""Tests for worker.py, using an in-memory MongoDB and a fake analyzer"""

from datetime import datetime
from unittest.mock import MagicMock, patch

import mongomock
import pytest
from pymongo.errors import PyMongoError

import worker
from detector import analyze_desk
from scoring import compute_score, get_score_breakdown, get_tier
from tips import get_cleanup_tips


@pytest.fixture(name="db")
def fixture_db():
    """Provide an empty in-memory database."""
    return mongomock.MongoClient()["worker_test"]


def add_scan(db, day, status="pending", image=b"photo"):
    """Insert a scan created on the given day of November and return its id"""
    scan = {
        "user": "denise",
        "status": status,
        "image": image,
        "created_at": datetime(2026, 11, day),
    }
    return db.scans.insert_one(scan).inserted_id


def fake_analyze(objects, negative_space):
    """Return a stand-in for analyze_desk that always gives the same result."""
    return MagicMock(
        return_value={"objects": objects, "negative_space": negative_space}
    )


def test_get_db_uses_environment(monkeypatch):
    """get_db connects with MONGO_URI and picks the MONGO_DBNAME database"""
    monkeypatch.setenv("MONGO_URI", "mongodb://example:27017")
    monkeypatch.setenv("MONGO_DBNAME", "desks")
    with patch.object(worker, "MongoClient") as client:
        db = worker.get_db()
    client.assert_called_once_with("mongodb://example:27017")
    assert db is client.return_value.__getitem__.return_value
    client.return_value.__getitem__.assert_called_once_with("desks")


def test_claim_takes_oldest_pending_scan(db):
    """The oldest pending scan is claimed first and marked as processing"""
    newer = add_scan(db, 25)
    older = add_scan(db, 20)
    add_scan(db, 10, status="done")
    claimed = worker.claim_next_scan(db)
    assert claimed["_id"] == older
    assert claimed["status"] == "processing"
    assert db.scans.find_one({"_id": newer})["status"] == "pending"


def test_claim_returns_none_when_queue_empty(db):
    """There is nothing to claim when no scans are pending"""
    add_scan(db, 20, status="done")
    assert worker.claim_next_scan(db) is None


def test_process_scan_saves_score_and_tier(db):
    """A successful scan gets its objects, score and tier saved"""
    scan_id = add_scan(db, 20)
    analyze = fake_analyze({"cup": 2, "book": 1}, 0.5)
    worker.process_scan(db, db.scans.find_one({"_id": scan_id}), analyze)

    saved = db.scans.find_one({"_id": scan_id})
    expected_score = compute_score({"cup": 2, "book": 1}, 0.5)
    assert saved["status"] == "done"
    assert saved["objects"] == {"cup": 2, "book": 1}
    assert saved["total_objects"] == 3
    assert saved["negative_space"] == 0.5
    assert saved["score"] == expected_score
    assert saved["tier"] == get_tier(expected_score)
    assert "processed_at" in saved
    analyze.assert_called_once_with(b"photo")


def test_process_scan_saves_score_breakdown(db):
    """A successful scan gets its score breakdown saved"""
    scan_id = add_scan(db, 20)
    analyze = fake_analyze({"cup": 2, "book": 1}, 0.5)
    worker.process_scan(db, db.scans.find_one({"_id": scan_id}), analyze)

    saved = db.scans.find_one({"_id": scan_id})
    expected = get_score_breakdown({"cup": 2, "book": 1}, 0.5)
    assert saved["breakdown"] == expected


def test_process_scan_saves_cleanup_tips(db):
    """A successful scan gets its cleanup tips saved in order"""
    scan_id = add_scan(db, 20)
    analyze = fake_analyze({"book": 1, "cup": 2}, 0.5)
    worker.process_scan(db, db.scans.find_one({"_id": scan_id}), analyze)

    saved = db.scans.find_one({"_id": scan_id})
    expected = get_cleanup_tips({"book": 1, "cup": 2}, 0.5)
    assert [tuple(tip) for tip in saved["tips"]] == expected


def test_empty_desk_is_done_not_an_error(db):
    """A photo with no objects is still a valid scan"""
    scan_id = add_scan(db, 20)
    worker.process_scan(db, db.scans.find_one({"_id": scan_id}), fake_analyze({}, 1.0))
    saved = db.scans.find_one({"_id": scan_id})
    assert saved["status"] == "done"
    assert saved["tier"] == "Monk"


def test_unlisted_objects_are_scored_from_clutter(db):
    """A photo with only unlisted objects is done and scored from its clutter"""
    scan_id = add_scan(db, 20)
    analyze = fake_analyze({"laptop": 1}, 0.75)
    worker.process_scan(db, db.scans.find_one({"_id": scan_id}), analyze)

    saved = db.scans.find_one({"_id": scan_id})
    assert saved["status"] == "done"
    assert saved["objects"] == {"laptop": 1}
    assert saved["total_objects"] == 1
    assert saved["score"] == 10
    assert saved["tier"] == "Monk"


def test_corrupt_image_marks_scan_as_error(db):
    """A file that isn't a real image fails that scan without crashing"""
    scan_id = add_scan(db, 20, image=b"not an image")
    worker.process_scan(db, db.scans.find_one({"_id": scan_id}), analyze_desk)
    saved = db.scans.find_one({"_id": scan_id})
    assert saved["status"] == "error"
    assert saved["error"] == worker.ERROR_MESSAGE
    assert "score" not in saved


def test_empty_image_marks_scan_as_error(db):
    """An empty upload fails that scan without crashing"""
    scan_id = add_scan(db, 20, image=b"")
    worker.process_scan(db, db.scans.find_one({"_id": scan_id}), analyze_desk)
    assert db.scans.find_one({"_id": scan_id})["status"] == "error"


def test_missing_image_marks_scan_as_error(db):
    """A scan saved without an image fails cleanly"""
    scan_id = db.scans.insert_one({"user": "denise", "status": "processing"})
    scan = db.scans.find_one({"_id": scan_id.inserted_id})
    worker.process_scan(db, scan, fake_analyze({}, 1.0))
    saved = db.scans.find_one({"_id": scan_id.inserted_id})
    assert saved["status"] == "error"
    assert saved["error"] == worker.ERROR_MESSAGE


def test_run_once_processes_one_scan(db):
    """run_once handles a single pending scan and reports that it did"""
    first = add_scan(db, 20)
    second = add_scan(db, 21)
    assert worker.run_once(db, fake_analyze({"cup": 1}, 0.8)) is True
    assert db.scans.find_one({"_id": first})["status"] == "done"
    assert db.scans.find_one({"_id": second})["status"] == "pending"


def test_run_once_handles_missing_created_at(db):
    """A scan without created_at is processed and other scans don't change"""
    other = add_scan(db, 20)
    before = db.scans.find_one({"_id": other})
    scan = {"status": "pending", "image": b"photo"}
    scan_id = db.scans.insert_one(scan).inserted_id

    assert worker.run_once(db, fake_analyze({"cup": 1}, 0.8)) is True
    assert db.scans.find_one({"_id": scan_id})["status"] == "done"
    assert db.scans.find_one({"_id": other}) == before


def test_run_once_with_nothing_to_do(db):
    """run_once reports when the queue is empty"""
    assert worker.run_once(db, fake_analyze({}, 1.0)) is False


def test_requeue_stuck_scans(db):
    """Scans stuck in processing go back to pending"""
    stuck = add_scan(db, 20, status="processing")
    add_scan(db, 21, status="done")
    assert worker.requeue_stuck_scans(db) == 1
    assert db.scans.find_one({"_id": stuck})["status"] == "pending"


def test_run_processes_queue_then_waits(db):
    """run works through every pending scan, then sleeps when the queue is empty"""
    add_scan(db, 20)
    add_scan(db, 21, status="processing")
    sleep = MagicMock()
    loops = iter([True, True, True, False])

    worker.run(db, fake_analyze({"cup": 1}, 0.8), sleep, lambda: next(loops))

    assert db.scans.count_documents({"status": "done"}) == 2
    sleep.assert_called_once_with(worker.POLL_INTERVAL)


def test_run_continues_after_detection_error(db):
    """A detection error fails one scan, but the next one is still processed"""
    failed = add_scan(db, 20)
    finished = add_scan(db, 21)
    result = {"objects": {"cup": 1}, "negative_space": 0.8}
    analyze = MagicMock(side_effect=[RuntimeError("detection failed"), result])
    loops = iter([True, True, False])

    worker.run(db, analyze, MagicMock(), lambda: next(loops))

    failed_scan = db.scans.find_one({"_id": failed})
    assert failed_scan["status"] == "error"
    assert failed_scan["error"] == worker.ERROR_MESSAGE
    assert "processed_at" in failed_scan
    assert db.scans.find_one({"_id": finished})["status"] == "done"


def test_run_retries_after_startup_database_error(db):
    """A database error at startup doesn't stop the worker"""
    scan_id = add_scan(db, 20)
    sleep = MagicMock()
    loops = iter([True, True, False])

    with patch.object(
        worker, "requeue_stuck_scans", side_effect=[PyMongoError("down"), 0]
    ) as requeue:
        worker.run(db, fake_analyze({"cup": 1}, 0.8), sleep, lambda: next(loops))

    assert requeue.call_count == 2
    assert db.scans.find_one({"_id": scan_id})["status"] == "done"
    sleep.assert_called_once_with(worker.POLL_INTERVAL)


def test_run_retries_scan_after_database_error(db):
    """A scan interrupted by a database error is requeued and tried again"""
    scan_id = add_scan(db, 20)
    sleep = MagicMock()
    loops = iter([True, True, False])

    with patch.object(
        worker, "process_scan", side_effect=[PyMongoError("down"), {"status": "done"}]
    ) as process:
        worker.run(db, sleep=sleep, keep_running=lambda: next(loops))

    tried = [call.args[1]["_id"] for call in process.call_args_list]
    assert tried == [scan_id, scan_id]
    sleep.assert_called_once_with(worker.POLL_INTERVAL)


def test_main_loads_model_and_starts_worker():
    """main loads the model, connects to the database and starts the loop"""
    with (
        patch.object(worker, "get_model") as get_model,
        patch.object(worker, "get_db") as get_db,
        patch.object(worker, "run") as run,
    ):
        worker.main()
    get_model.assert_called_once_with()
    run.assert_called_once_with(get_db.return_value)


def test_main_does_not_start_if_model_fails_to_load():
    """No scans are processed if the model can't be loaded"""
    with (
        patch.object(worker, "get_model", side_effect=RuntimeError),
        patch.object(worker, "get_db"),
        patch.object(worker, "run") as run,
    ):
        with pytest.raises(RuntimeError):
            worker.main()
    run.assert_not_called()
