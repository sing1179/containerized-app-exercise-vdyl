"""Leaderboard of the cleanest and messiest rated desks."""

from flask import render_template


def top_scans(db, messiest=False, limit=10):
    """Return each user's cleanest (or messiest) finished scan, ranked by score."""
    order = -1 if messiest else 1
    seen = set()
    ranked = []
    for scan in db.scans.find({"status": "done"}).sort("score", order):
        if scan["user"] not in seen:
            seen.add(scan["user"])
            ranked.append(scan)
    return ranked[:limit]


def register_leaderboard(app, db):
    """Add the leaderboard page to the app."""

    @app.route("/leaderboard")
    def leaderboard():
        return render_template(
            "leaderboard.html",
            cleanest=top_scans(db),
            messiest=top_scans(db, messiest=True),
        )
