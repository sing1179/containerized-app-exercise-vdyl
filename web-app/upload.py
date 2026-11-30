"""Upload route"""

from flask import render_template, Flask, flash, request, redirect, url_for, send_from_directory
import os
from werkzeug.utils import secure_filename
import random
import base64
from pymongo import MongoClient, ReturnDocument

def get_db():
    client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
    return client[os.getenv("MONGO_DBNAME", "rate_my_desk")]

# db.scans.push({"status": "pending", "image": buffer})

def upload_to_db(db, fileBytes):
    scan = {
        "status": "pending",
        "image": fileBytes
    }
    result = db.scans.insert_one(scan)
    return result.inserted_id

def register_upload(app, db):
    """Add the capture page to the app."""
    
    @app.post("/upload")
    def upload():
        UPLOAD_FOLDER = '/app/uploads'
        app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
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
                print(f"Saving file to: {os.path.join(app.config['UPLOAD_FOLDER'], filename)}")
                # file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                with open(os.path.join(app.config['UPLOAD_FOLDER'], filename), 'wb') as f:
                    f.write(file)
                upload_to_db(db, file)
                flash('File successfully uploaded')
                # return redirect(url_for('uploaded_file', path=filename))
                return {"status": "ok", "filename": filename}
            
    @app.route('/images/<path:path>')
    def uploaded_file(path):
        return send_from_directory(app.config['UPLOAD_FOLDER'], path)