"""Capture Page"""

from flask import render_template


def register_capture(app, db):
    """Add the capture page to the app."""

    @app.route("/capture")
    def capture():
        return render_template(
            "capture.html",
        )
