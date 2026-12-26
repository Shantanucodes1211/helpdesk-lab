import time

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for

from . import lab
from .auth import login_required, tech_required
from .db import get_db

bp = Blueprint("tickets", __name__)
CATEGORIES = ["Account", "Access", "Hardware", "Software", "Network", "Security"]
PRIORITIES = {1: "Urgent", 2: "High", 3: "Normal", 4: "Low"}
STATUSES = {"open": "Open", "in_progress": "In progress", "waiting": "Waiting for user", "resolved": "Resolved"}


def fetch(ticket_id):
    """Load a ticket the current person may see. Others look the same as missing."""
    row = get_db().execute(
        "SELECT * FROM tickets WHERE id = ? AND (? OR requester = ?)",
        (ticket_id, g.is_tech, g.user)).fetchone()
    return row or abort(404)


def add_note(ticket_id, body, internal=False):
    get_db().execute("INSERT INTO notes (ticket_id, author, body, internal, created_at) VALUES (?,?,?,?,?)",
                     (ticket_id, g.user, body, int(internal), int(time.time())))


@bp.get("/")
@login_required
def index():
    view = request.args.get("view", "active")
    where, args = ["(? OR requester = ?)"], [g.is_tech, g.user]
    if view == "mine" and g.is_tech:
        where.append("assignee = ? AND status != 'resolved'")
        args.append(g.user)
    elif view == "resolved":
        where.append("status = 'resolved'")
    else:
        view = "active"
        where.append("status != 'resolved'")
    q = request.args.get("q", "").strip()[:100]
    if q:
        where.append("(instr(lower(title), lower(?)) OR instr(lower(description), lower(?)) OR requester = lower(?))")
        args += [q, q, q]
    order = "resolved_at DESC" if view == "resolved" else "priority, due_at, id"
    rows = get_db().execute(
        f"SELECT * FROM tickets WHERE {' AND '.join(where)} ORDER BY {order} LIMIT 200", args).fetchall()
    return render_template("tickets.html", tickets=rows, view=view, q=q)


@bp.route("/tickets/new", methods=["GET", "POST"])
@login_required
def new():
    form = request.form
    if request.method == "POST":
        title, description = form.get("title", "").strip(), form.get("description", "").strip()
        category, impact = form.get("category"), form.get("impact")
        # Staff describe the impact; the priority follows from it.
        priority = {"many": 1, "blocked": 2, "slowed": 3, "question": 4}.get(impact)
        if not title or not description or len(title) > 120 or len(description) > 4000:
            flash("Add a short summary and describe what happens.", "error")
        elif category not in CATEGORIES or not priority:
            flash("Choose what the problem is about and how it affects you.", "error")
        else:
            now = int(time.time())
            cur = get_db().execute(
                "INSERT INTO tickets (title, description, category, priority, requester, created_at, due_at)"
                " VALUES (?,?,?,?,?,?,?)",
                (title, description, category, priority, g.user, now, now + lab.SLA_HOURS[priority] * 3600))
            get_db().commit()
            flash(f"Ticket {cur.lastrowid} sent to the help desk.", "ok")
            return redirect(url_for(".show", ticket_id=cur.lastrowid))
    return render_template("new_ticket.html", categories=CATEGORIES, form=form)


@bp.get("/tickets/<int:ticket_id>")
@login_required
def show(ticket_id):
    ticket = fetch(ticket_id)
    db = get_db()
    notes = db.execute("SELECT * FROM notes WHERE ticket_id = ? AND (? OR internal = 0) ORDER BY id",
                       (ticket_id, g.is_tech)).fetchall()
    actions = db.execute("SELECT * FROM audit WHERE ticket_id = ? ORDER BY id",
                         (ticket_id,)).fetchall() if g.is_tech else []
    return render_template("ticket.html", t=ticket, notes=notes, actions=actions,
                           checked=ticket["scenario"] in lab.CHECKS)


@bp.post("/tickets/<int:ticket_id>/notes")
@login_required
def note(ticket_id):
    ticket = fetch(ticket_id)
    body = request.form.get("body", "").strip()
    if not body or len(body) > 4000:
        flash("Write something first (up to 4,000 characters).", "error")
    else:
        add_note(ticket_id, body, internal=g.is_tech and request.form.get("internal") == "1")
        if ticket["status"] == "waiting" and not g.is_tech:
            get_db().execute("UPDATE tickets SET status = 'in_progress' WHERE id = ?", (ticket_id,))
        get_db().commit()
    return redirect(url_for(".show", ticket_id=ticket_id))


@bp.post("/tickets/<int:ticket_id>/update")
@tech_required
def update(ticket_id):
    ticket = fetch(ticket_id)
    if ticket["status"] == "resolved":
        abort(409)
    status = request.form.get("status")
    priority = request.form.get("priority", type=int)
    if status not in ("open", "in_progress", "waiting") or priority not in PRIORITIES:
        abort(400)
    due = ticket["created_at"] + lab.SLA_HOURS[priority] * 3600
    get_db().execute("UPDATE tickets SET status=?, priority=?, due_at=?, assignee=COALESCE(assignee, ?) WHERE id=?",
                     (status, priority, due, g.user if status != "open" else None, ticket_id))
    get_db().commit()
    flash("Ticket updated.", "ok")
    return redirect(url_for(".show", ticket_id=ticket_id))


@bp.post("/tickets/<int:ticket_id>/take")
@tech_required
def take(ticket_id):
    fetch(ticket_id)
    get_db().execute("UPDATE tickets SET assignee=?, status='in_progress' WHERE id=? AND status != 'resolved'",
                     (g.user, ticket_id))
    get_db().commit()
    return redirect(url_for(".show", ticket_id=ticket_id))


@bp.post("/tickets/<int:ticket_id>/resolve")
@tech_required
def resolve(ticket_id):
    ticket = fetch(ticket_id)
    resolution = request.form.get("resolution", "").strip()
    if ticket["status"] == "resolved":
        abort(409)
    if len(resolution) < 20 or len(resolution) > 4000:
        flash("Explain the cause and the fix in at least 20 characters, so the next technician can use it.", "error")
        return redirect(url_for(".show", ticket_id=ticket_id))
    still_wrong = lab.problem(current_app.directory, ticket)
    if still_wrong:
        flash(f"Not fixed yet. {still_wrong}", "error")
        return redirect(url_for(".show", ticket_id=ticket_id))
    get_db().execute(
        "UPDATE tickets SET status='resolved', resolution=?, resolved_at=?, assignee=? WHERE id=?",
        (resolution, int(time.time()), g.user, ticket_id))
    get_db().commit()
    flash("Ticket resolved.", "ok")
    return redirect(url_for(".show", ticket_id=ticket_id))


@bp.post("/tickets/<int:ticket_id>/reopen")
@login_required
def reopen(ticket_id):
    ticket = fetch(ticket_id)
    if ticket["status"] != "resolved":
        abort(409)
    add_note(ticket_id, f"Reopened. Earlier resolution: {ticket['resolution']}"[:4000])
    get_db().execute("UPDATE tickets SET status='open', resolution=NULL, resolved_at=NULL WHERE id=?", (ticket_id,))
    get_db().commit()
    return redirect(url_for(".show", ticket_id=ticket_id))


@bp.get("/report")
@tech_required
def report():
    db, now = get_db(), int(time.time())
    totals = db.execute(
        "SELECT count(*) AS total, sum(status != 'resolved') AS active, sum(status = 'resolved') AS resolved,"
        " sum(status != 'resolved' AND due_at < ?) AS overdue, sum(resolved_at <= due_at) AS on_time,"
        " avg(resolved_at - created_at) AS avg_seconds FROM tickets", (now,)).fetchone()
    categories = db.execute("SELECT category, count(*) AS total, sum(status = 'resolved') AS resolved FROM tickets"
                            " GROUP BY category ORDER BY total DESC, category").fetchall()
    actions = db.execute("SELECT action, count(*) AS n FROM audit WHERE outcome='done' AND action NOT IN"
                         " ('Signed in','Chose a new password') GROUP BY action ORDER BY n DESC, action").fetchall()
    return render_template("report.html", totals=totals, categories=categories, actions=actions)
