from flask import render_template

def register_capture(app, db):
    @app.route("/capture", methods=["GET"])
    def capture():
        return render_template("capture.html")