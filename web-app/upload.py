"""Upload route"""

import base64
from datetime import datetime, timezone

from bson.objectid import ObjectId
from bson.errors import InvalidId
from flask import request, session, redirect, url_for


def upload_to_db(db, file_bytes, username, shared=False):
    """Save the photo as a pending scan for this user."""
    scan = {
        "user": username,
        "status": "pending",
        "image": file_bytes,
        "shared": shared,
        "created_at": datetime.now(timezone.utc),
    }
    result = db.scans.insert_one(scan)
    return str(result.inserted_id)


def register_upload(app, db):
    """Add the upload and image routes to the app."""

    @app.post("/upload")
    def upload():
        app.config["MAX_CONTENT_LENGTH"] = 10 * 1000 * 1000  # 10MB
        if "user" not in session:
            return {"status": "error", "message": "Log in first"}, 401
        if not request.json or "file" not in request.json:
            return {"status": "error", "message": "No file"}, 400
        file = base64.b64decode(
            request.json["file"].replace("data:image/png;base64,", "")
        )
        shared = bool(request.json.get("shared"))
        upload_id = upload_to_db(db, file, session["user"], shared)
        return {"status": "ok", "uploadId": upload_id}

    @app.route("/images/<path:path>")
    def uploaded_file(path):
        scan = db.scans.find_one({"_id": ObjectId(path)})
        if scan and (scan.get("shared") or scan.get("user") == session.get("user")):
            return scan["image"], 200, {"Content-Type": "image/png"}
        return "File not found", 404

    @app.route("/scans/delete/<scan_id>", methods=["POST"])
    def delete_scan(scan_id):
        if "user" not in session:
            return redirect(url_for("login"))
        try:
            scan_id = ObjectId(scan_id)
        except InvalidId:
            return "Invalid scan ID.", 400

        # only the scan's owner can delete it
        db.scans.delete_one({"_id": scan_id, "user": session["user"]})
        return redirect(url_for("history"))
