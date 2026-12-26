from flask import Blueprint, abort, current_app, flash, g, make_response, redirect, render_template, request, url_for

from .auth import tech_required
from .db import audit, get_db
from .directory import DirectoryError

bp = Blueprint("accounts", __name__, url_prefix="/accounts")


def ticket_number():
    """The ticket this change belongs to, if a real one was given."""
    number = request.values.get("ticket", type=int)
    if number and get_db().execute("SELECT 1 FROM tickets WHERE id = ?", (number,)).fetchone():
        return number
    return None


@bp.get("")
@tech_required
def index():
    q = request.args.get("q", "")[:100]
    return render_template("accounts.html", users=current_app.directory.users(q), q=q, ticket=ticket_number())


@bp.get("/<username>")
@tech_required
def show(username):
    return page(username)


def page(username, password=None):
    user = current_app.directory.user(username) or abort(404)
    history = get_db().execute("SELECT * FROM audit WHERE target = ? ORDER BY id DESC LIMIT 15",
                               (user.username,)).fetchall()
    response = make_response(render_template(
        "account.html", u=user, groups=current_app.directory.groups(), history=history,
        password=password, ticket=ticket_number()))
    return response


@bp.route("/new", methods=["GET", "POST"])
@tech_required
def new():
    form = {k: request.form.get(k, "").strip()[:64] for k in ("username", "first", "last", "department", "title")}
    if request.method == "POST":
        if not (form["username"] and form["first"] and form["last"]):
            flash("First name, last name and username are needed.", "error")
        else:
            try:
                password = current_app.directory.create(**form)
            except DirectoryError as e:
                audit(g.user, "Created account", form["username"], "refused", ticket_number())
                flash(str(e), "error")
            else:
                audit(g.user, "Created account", form["username"], ticket_id=ticket_number())
                flash("Account created. Now add the groups they need.", "ok")
                return page(form["username"], password)
    return render_template("new_account.html", form=form, ticket=ticket_number())


@bp.post("/<username>/<action>")
@tech_required
def change(username, action):
    d = current_app.directory
    user = d.user(username) or abort(404)
    group = request.form.get("group", "")
    if action in ("add-group", "remove-group") and group not in d.groups():
        abort(400)
    actions = {
        "unlock": ("Unlocked account", lambda: d.unlock(user.username)),
        "reset": ("Reset password", lambda: d.reset_password(user.username)),
        "enable": ("Enabled account", lambda: d.set_enabled(user.username, True)),
        "disable": ("Disabled account", lambda: d.set_enabled(user.username, False)),
        "add-group": (f"Added to {group}", lambda: d.set_membership(user.username, group, True)),
        "remove-group": (f"Removed from {group}", lambda: d.set_membership(user.username, group, False)),
    }
    if action not in actions:
        abort(404)
    label, run = actions[action]
    try:
        password = run()
    except DirectoryError as e:
        audit(g.user, label, user.username, "refused", ticket_number())
        flash(str(e), "error")
    else:
        audit(g.user, label, user.username, ticket_id=ticket_number())
        flash(f"{label}.", "ok")
        if action == "reset":
            # Shown once in this response; never stored or logged.
            return page(user.username, password)
    return redirect(url_for(".show", username=user.username, ticket=ticket_number()))
