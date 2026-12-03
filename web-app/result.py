"""Result polling page"""

import base64

from bson.objectid import ObjectId
from flask import render_template, session


def register_result(app, db):
    """Add the result page to the app."""

    @app.route("/result/<upload_id>")
    def result(upload_id):
        if len(upload_id) != 24:
            return "Invalid upload ID", 400
        scan = db.scans.find_one({"_id": ObjectId(upload_id)})
        if not scan:
            return "Scan not found", 404
        if not scan.get("shared") and scan.get("user") != session.get("user"):
            return "Scan not found", 404
        image = "data:image/png;base64," + base64.b64encode(scan["image"]).decode()
        if scan["status"] == "done":
            results = {
                "negative_space": scan["negative_space"],
                "objects": scan["objects"],
                "score": scan["score"],
                "tier": scan["tier"],
                "total_objects": scan["total_objects"],
                "status": scan["status"],
                "processed_at": scan["processed_at"],
                "breakdown": scan.get("breakdown"),
                "tips": scan.get("tips"),
                "image": image,
                "done": True,
            }
        else:
            results = {
                "status": scan["status"],
                "error": scan.get("error"),
                "image": image,
                "done": False,
            }
        return render_template("result.html", result=results)
