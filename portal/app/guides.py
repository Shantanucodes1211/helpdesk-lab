from pathlib import Path

import markdown
from flask import Blueprint, abort, render_template, request
from markupsafe import Markup

from .auth import login_required

bp = Blueprint("guides", __name__, url_prefix="/guides")
FOLDER = Path(__file__).parent / "kb"


def _load():
    """Guides are Markdown files in the repository; the first line is the title."""
    guides = {}
    for path in sorted(FOLDER.glob("*.md")):
        heading, _, body = path.read_text(encoding="utf-8").partition("\n")
        guides[path.stem] = {"slug": path.stem, "title": heading.lstrip("# ").strip(), "body": body.strip()}
    return guides


@bp.get("")
@login_required
def index():
    q = request.args.get("q", "").strip()[:100]
    found = [a for a in _load().values() if q.lower() in (a["title"] + a["body"]).lower()]
    return render_template("guides.html", guides=found, q=q)


@bp.get("/<slug>")
@login_required
def show(slug):
    guide = _load().get(slug) or abort(404)
    return render_template("guide.html", guide=guide, body=Markup(markdown.markdown(guide["body"])))
