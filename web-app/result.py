"""Result polling page"""

from flask import render_template
from pymongo import MongoClient, ReturnDocument
from bson.objectid import ObjectId
import base64


def get_db():
    client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
    return client[os.getenv("MONGO_DBNAME", "rate_my_desk")]


def register_result(app, db):
    @app.route("/result/<uploadId>")
    def result(uploadId):
        if len(uploadId) != 24:
            return "Invalid upload ID", 400
        scan = db.scans.find_one({"_id": ObjectId(uploadId)})
        if scan:
            if scan["status"] == "done":
                results = {
                    "negative_space": scan["negative_space"],
                    "objects": scan["objects"],
                    "score": scan["score"],
                    "tier": scan["tier"],
                    "total_objects": scan["total_objects"],
                    "status": scan["status"],
                    "processed_at": scan["processed_at"],
                    "image": "data:image/png;base64," + base64.b64encode(scan["image"]).decode("utf-8"),
                    "done": True
                }
            else:
                results = {
                    "status": scan["status"],
                    "image": "data:image/png;base64," + base64.b64encode(scan["image"]).decode("utf-8"),
                    "done": False
                }
        else:
            return "Scan not found", 404
        
        return render_template("result.html", result=results)
