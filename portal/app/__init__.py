import os
import time

from flask import Flask, render_template

from . import accounts, auth, db, guides, lab, tickets
from .directory import Directory, DirectoryError


def ago(ts):
    seconds = int(time.time()) - ts
    future, s = seconds < 0, abs(seconds)
    if s < 60:
        return "in a moment" if future else "just now"
    for size, unit, limit in ((60, "min", 3600), (3600, "h", 172800), (86400, "days", None)):
        if limit is None or s < limit:
            break
    n = round(s / size) if future else s // size
    return f"in {n} {unit}" if future else f"{n} {unit} ago"


def create_app(config=None, directory=None):
    app = Flask(__name__)
    app.config.update(
        DATABASE=os.environ.get("DATABASE", "/data/tickets.db"),
        MAX_CONTENT_LENGTH=64 * 1024,
        # Refusing other host names stops DNS rebinding from reaching the lab.
        TRUSTED_HOSTS=["localhost", "127.0.0.1"],
        # Only signs one-time messages, so a new key on each start is fine.
        SECRET_KEY=os.urandom(32),
        SESSION_COOKIE_SAMESITE="Lax",
    )
    app.config.update(config or {})
    app.directory = directory or Directory(
        os.environ.get("LDAP_HOST", "dc1.corp.lab.test"),
        os.environ.get("LDAP_CA", "/secrets/ca.pem"),
        os.environ.get("LDAP_PASSWORD_FILE", "/secrets/svc-password"))

    conn = db.connect(app.config["DATABASE"])
    conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript(db.SCHEMA)
    lab.seed(conn)
    conn.close()

    app.teardown_appcontext(db.close_db)
    app.before_request(auth.load_session)
    app.before_request(auth.check_csrf)
    for module in (auth, tickets, accounts, guides):
        app.register_blueprint(module.bp)

    app.jinja_env.filters["ago"] = ago
    app.jinja_env.filters["utc"] = lambda ts: time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(ts))
    app.jinja_env.globals.update(
        PRIORITIES=tickets.PRIORITIES, STATUSES=tickets.STATUSES, now=lambda: int(time.time()))

    @app.get("/healthz")
    def healthz():
        return "ok"

    @app.after_request
    def headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; "
            "form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        if not response.headers.get("Content-Type", "").startswith(("text/css", "font/")):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(DirectoryError)
    def directory_down(e):
        app.logger.error("directory error: %s (%s)", e, e.__cause__)
        return render_template("error.html", title="Can't reach the domain", message=str(e)), 503

    messages = {
        403: ("Not allowed", "Your account can't do that. If the page was open for a long time, go back and reload it."),
        404: ("Nothing here", "That page doesn't exist, or it isn't yours to see."),
        409: ("Already changed", "Someone changed this ticket first. Go back and reload it."),
    }
    for code, (title, message) in messages.items():
        app.register_error_handler(
            code, lambda e, t=title, m=message: (render_template("error.html", title=t, message=m), e.code))
    return app
