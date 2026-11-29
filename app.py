"""Help Desk Ticketing System: a small Flask app used as a DevOps learning project."""
import os
import secrets
import sqlite3

from flask import Flask, abort, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.config["DATABASE"] = os.getenv("DATABASE_PATH", "tickets.db")
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

PORT = int(os.getenv("PORT", "8083"))
PRIORITIES = ("Low", "Medium", "High")
STATUSES = ("Open", "Closed")
MAX_TITLE_LENGTH = 120
MAX_DESCRIPTION_LENGTH = 1000


def get_db():
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the table and upgrade older databases in place (safe on every start)."""
    folder = os.path.dirname(app.config["DATABASE"])
    if folder:
        os.makedirs(folder, exist_ok=True)

    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'Medium',
                created_at TEXT
            )
            """
        )
        # Databases created by the first version of the app only have four columns
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(tickets)")}
        if "priority" not in columns:
            conn.execute("ALTER TABLE tickets ADD COLUMN priority TEXT NOT NULL DEFAULT 'Medium'")
        if "created_at" not in columns:
            conn.execute("ALTER TABLE tickets ADD COLUMN created_at TEXT")


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def verify_csrf():
    sent = request.form.get("_csrf", "").encode()
    expected = session.get("_csrf", "").encode()
    if not expected or not secrets.compare_digest(sent, expected):
        abort(400, "Invalid or missing CSRF token")


app.jinja_env.globals["csrf_token"] = csrf_token


def current_filter():
    value = request.values.get("status", "")
    return value if value in STATUSES else None


def back_to_list():
    flt = request.form.get("filter", "")
    return redirect(url_for("index", status=flt) if flt in STATUSES else url_for("index"))


def render_index(error=None, status_code=200):
    flt = current_filter()
    with get_db() as conn:
        if flt:
            rows = conn.execute(
                "SELECT * FROM tickets WHERE status = ? ORDER BY id DESC", (flt,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
        counts = dict(conn.execute("SELECT status, COUNT(*) FROM tickets GROUP BY status"))

    page = render_template(
        "index.html",
        tickets=rows,
        current_filter=flt,
        priorities=PRIORITIES,
        open_count=counts.get("Open", 0),
        closed_count=counts.get("Closed", 0),
        error=error,
    )
    return page, status_code


@app.route("/")
def index():
    return render_index()


@app.route("/add", methods=["POST"])
def add_ticket():
    verify_csrf()
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "Medium")

    error = None
    if not title or not description:
        error = "Title and description are required."
    elif len(title) > MAX_TITLE_LENGTH:
        error = f"Title must be at most {MAX_TITLE_LENGTH} characters."
    elif len(description) > MAX_DESCRIPTION_LENGTH:
        error = f"Description must be at most {MAX_DESCRIPTION_LENGTH} characters."
    elif priority not in PRIORITIES:
        error = "Priority must be Low, Medium or High."

    if error:
        return render_index(error=error, status_code=400)

    with get_db() as conn:
        conn.execute(
            "INSERT INTO tickets (title, description, status, priority, created_at) "
            "VALUES (?, ?, 'Open', ?, datetime('now'))",
            (title, description, priority),
        )
    return back_to_list()


def change_ticket(sql, ticket_id):
    verify_csrf()
    with get_db() as conn:
        cursor = conn.execute(sql, (ticket_id,))
    if cursor.rowcount == 0:
        abort(404)
    return back_to_list()


@app.route("/close/<int:ticket_id>", methods=["POST"])
def close_ticket(ticket_id):
    return change_ticket("UPDATE tickets SET status = 'Closed' WHERE id = ?", ticket_id)


@app.route("/reopen/<int:ticket_id>", methods=["POST"])
def reopen_ticket(ticket_id):
    return change_ticket("UPDATE tickets SET status = 'Open' WHERE id = ?", ticket_id)


@app.route("/delete/<int:ticket_id>", methods=["POST"])
def delete_ticket(ticket_id):
    return change_ticket("DELETE FROM tickets WHERE id = ?", ticket_id)


@app.route("/healthz")
def healthz():
    """Liveness/readiness endpoint used by Docker, CI and the deploy step."""
    try:
        with get_db() as conn:
            conn.execute("SELECT 1 FROM tickets LIMIT 1")
    except sqlite3.Error:
        return {"status": "unhealthy"}, 503
    return {"status": "ok"}


init_db()

if __name__ == "__main__":
    # Local development only. In containers the app runs under gunicorn (see Dockerfile).
    app.run(host="127.0.0.1", port=PORT, debug=True)
