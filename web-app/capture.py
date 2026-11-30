"""Capture Page"""

from flask import redirect, render_template, session, url_for


def register_capture(app, _db):
    """Add the capture page to the app."""

    @app.route("/capture")
    def capture():
        if "user" not in session:
            return redirect(url_for("login"))
        return render_template(
            "capture.html",
        )
