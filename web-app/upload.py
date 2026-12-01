"""Upload route"""

import os
import random
import base64
from flask import flash, request, redirect
from pymongo import MongoClient
from bson.objectid import ObjectId

def get_db():
    client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
    return client[os.getenv("MONGO_DBNAME", "rate_my_desk")]

def upload_to_db(db, file_bytes):
    scan = {
        "status": "pending",
        "image": file_bytes
    }
    result = db.scans.insert_one(scan)
    return str(result.inserted_id)

def register_upload(app, db):
    """Add the capture page to the app."""
    
    @app.post("/upload")
    def upload():
        app.config['MAX_CONTENT_LENGTH'] = 10 * 1000 * 1000 # 10MB
        if request.method == 'POST':
            
            if not request.json:
                flash('No file')
                return redirect(request.url)
            # file = request.file
            # base64 decode first
            file = base64.b64decode(request.json['file'].replace('data:image/png;base64,', ''))
            filename = hex(random.getrandbits(128))[2:] + '.png'
            print(f"Uploading file: {filename}")
            if file:
                upload_id = upload_to_db(db, file)
                flash('File successfully uploaded')
                return {"status": "ok", "uploadId": upload_id}
            
    @app.route('/images/<path:path>')
    def uploaded_file(path):
        scan = db.scans.find_one({"_id": ObjectId(path)})
        if scan:
            return scan["image"], 200, {'Content-Type': 'image/png'}
        return "File not found", 404