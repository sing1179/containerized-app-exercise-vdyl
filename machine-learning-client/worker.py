"""Background worker that scores pending desk scans saved by the web app"""

import logging
import os
import time
from datetime import datetime, timezone

from pymongo import MongoClient, ReturnDocument
from pymongo.errors import PyMongoError

from detector import analyze_desk, get_model
from scoring import compute_score, get_score_breakdown, get_tier
from tips import get_cleanup_tips

POLL_INTERVAL = float(os.getenv("POLL_INTERVAL", "2"))
ERROR_MESSAGE = "We couldn't read this photo. Try uploading it again."

logger = logging.getLogger(__name__)


def get_db():
    """Connect to MongoDB using the same settings as the web app"""
    client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
    return client[os.getenv("MONGO_DBNAME", "rate_my_desk")]


def requeue_stuck_scans(db):
    """Put scans left half-finished by a crash back in the queue"""
    return db.scans.update_many(
        {"status": "processing"}, {"$set": {"status": "pending"}}
    ).modified_count


def claim_next_scan(db):
    """Mark the oldest pending scan as processing and return it.

    Doing both in one step means two workers can never grab the same scan.
    """
    return db.scans.find_one_and_update(
        {"status": "pending"},
        {"$set": {"status": "processing"}},
        sort=[("created_at", 1)],
        return_document=ReturnDocument.AFTER,
    )


def process_scan(db, scan, analyze=analyze_desk):
    """Analyze one scan and save its score, or mark it as an error"""
    try:
        result = analyze(scan["image"])
        score = compute_score(result["objects"], result["negative_space"])
        update = {
            "status": "done",
            "objects": result["objects"],
            "total_objects": sum(result["objects"].values()),
            "negative_space": result["negative_space"],
            "score": score,
            "tier": get_tier(score),
            "breakdown": get_score_breakdown(
                result["objects"], result["negative_space"]
            ),
            "tips": get_cleanup_tips(result["objects"], result["negative_space"]),
        }
    # a bad photo should fail that one scan, not stop the worker
    except Exception as error:  # pylint: disable=broad-exception-caught
        logger.warning("Scan %s failed: %r", scan["_id"], error)
        update = {"status": "error", "error": ERROR_MESSAGE}

    update["processed_at"] = datetime.now(timezone.utc)
    db.scans.update_one({"_id": scan["_id"]}, {"$set": update})
    return update


def run_once(db, analyze=analyze_desk):
    """Process the next pending scan. Return False if there was nothing to do"""
    scan = claim_next_scan(db)
    if scan is None:
        return False
    result = process_scan(db, scan, analyze)
    logger.info("Scan %s finished with status %s", scan["_id"], result["status"])
    return True


def run(db, analyze=analyze_desk, sleep=time.sleep, keep_running=lambda: True):
    """Keep processing scans, waiting when the queue is empty or the database fails.

    Stuck scans are requeued at startup and after a database error.
    """
    needs_requeue = True
    while keep_running():
        try:
            if needs_requeue:
                requeue_stuck_scans(db)
                needs_requeue = False
            if not run_once(db, analyze):
                sleep(POLL_INTERVAL)
        except PyMongoError as error:
            logger.warning("Database error, trying again: %r", error)
            needs_requeue = True
            sleep(POLL_INTERVAL)


def main():
    """Start the worker."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    logger.info("Worker started, checking for scans every %s seconds", POLL_INTERVAL)
    get_model()
    run(get_db())


if __name__ == "__main__":
    main()
