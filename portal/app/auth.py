import functools
import hashlib
import hmac
import secrets
import time

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for

from .db import audit, get_db
from .directory import DirectoryError

bp = Blueprint("auth", __name__)
COOKIE = "helpdesk_session"
IDLE = 30 * 60
ABSOLUTE = 8 * 3600
CHANGE_WINDOW = 10 * 60
ROLE_TTL = 30


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(response, username, purpose, is_tech):
    now, token = int(time.time()), secrets.token_urlsafe(32)
    db = get_db()
    db.execute("DELETE FROM sessions WHERE created_at < ? OR seen_at < ?", (now - ABSOLUTE, now - IDLE))
    db.execute("INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?)",
               (_hash(token), username, purpose, secrets.token_urlsafe(32), int(is_tech), now, now, now))
    db.commit()
    # Not marked Secure because the lab is served over http on localhost.
    response.set_cookie(COOKIE, token, httponly=True, samesite="Lax")
    return response


def end_session():
    get_db().execute("DELETE FROM sessions WHERE token_hash = ?", (_hash(request.cookies.get(COOKIE, "")),))
    get_db().commit()


def load_session():
    g.session, g.user, g.is_tech = None, None, False
    token = request.cookies.get(COOKIE)
    if token and request.endpoint not in ("static", "healthz"):
        db, now = get_db(), int(time.time())
        s = db.execute("SELECT * FROM sessions WHERE token_hash = ?", (_hash(token),)).fetchone()
        if s:
            lifetime = CHANGE_WINDOW if s["purpose"] == "change_password" else ABSOLUTE
            if now - s["created_at"] > lifetime or now - s["seen_at"] > IDLE:
                end_session()
            else:
                g.session = dict(s)
                # Ask the domain again now and then, so a disabled account or a
                # removed technician loses access without waiting for sign-out.
                if s["purpose"] == "login" and now - s["role_checked_at"] > ROLE_TTL:
                    role = current_app.directory.role(s["username"])
                    if role is None:
                        end_session()
                        g.session = None
                    else:
                        g.session["is_tech"] = int(role == "tech")
                        g.session["role_checked_at"] = now
                if g.session:
                    db.execute("UPDATE sessions SET seen_at=?, is_tech=?, role_checked_at=? WHERE token_hash=?",
                               (now, g.session["is_tech"], g.session["role_checked_at"], s["token_hash"]))
                    db.commit()
    g.user = g.session["username"] if g.session and g.session["purpose"] == "login" else None
    g.is_tech = bool(g.user and g.session["is_tech"])


def check_csrf():
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if request.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
        abort(403)
    if g.session and not hmac.compare_digest(request.form.get("csrf", ""), g.session["csrf"]):
        abort(403)


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def tech_required(view):
    @functools.wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not g.is_tech:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return redirect(url_for("tickets.index")) if g.user else render_template("login.html")
    username = request.form.get("username", "").strip().lower()[:64]
    directory = current_app.directory
    result = directory.authenticate(username, request.form.get("password", ""))
    if result == "ok":
        role = directory.role(username)
        if role:
            audit(username, "Signed in", username)
            return start_session(redirect(url_for("tickets.index")), username, "login", role == "tech")
    if result == "must_change":
        return start_session(redirect(url_for("auth.change_password")), username, "change_password", False)
    audit(username or "(blank)", "Signed in", username or "(blank)", "refused")
    flash("That username and password didn't work. After 5 wrong tries the account locks, "
          "and the help desk has to unlock it.", "error")
    return render_template("login.html", username=username), 401


@bp.route("/password", methods=["GET", "POST"])
def change_password():
    if not g.session or g.session["purpose"] != "change_password":
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        new = request.form.get("new", "")
        if new != request.form.get("again", ""):
            flash("The two passwords don't match.", "error")
        else:
            username = g.session["username"]
            try:
                current_app.directory.set_password(username, new)
            except DirectoryError as e:
                flash(str(e), "error")
            else:
                audit(username, "Chose a new password", username)
                end_session()
                flash("Password changed. Sign in with the new one.", "ok")
                return redirect(url_for("auth.login"))
    return render_template("password.html")


@bp.post("/logout")
def logout():
    end_session()
    response = redirect(url_for("auth.login"))
    response.delete_cookie(COOKIE)
    return response
