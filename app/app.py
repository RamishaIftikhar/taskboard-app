"""TaskBoard - a small Flask task manager backed by PostgreSQL.

Used as the system-under-test for CSC418 Assignment 3 (Selenium + Jenkins).
"""
import os
import time

import psycopg2
import psycopg2.extras
from flask import Flask, flash, g, jsonify, redirect, render_template, request, url_for

PRIORITIES = ("Low", "Medium", "High")
MAX_TITLE = 100

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "taskboard-dev-secret")

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "db"),
    "port": int(os.environ.get("DB_PORT", "5432")),
    "dbname": os.environ.get("DB_NAME", "taskboard"),
    "user": os.environ.get("DB_USER", "taskboard"),
    "password": os.environ.get("DB_PASSWORD", "taskboard"),
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id          SERIAL PRIMARY KEY,
    title       VARCHAR(100) NOT NULL,
    description TEXT         NOT NULL DEFAULT '',
    priority    VARCHAR(10)  NOT NULL DEFAULT 'Medium',
    done        BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMP    NOT NULL DEFAULT NOW()
);
"""


def connect(retries=30, delay=2):
    last = None
    for _ in range(retries):
        try:
            return psycopg2.connect(**DB_CONFIG)
        except psycopg2.OperationalError as exc:  # DB container may still be starting
            last = exc
            time.sleep(delay)
    raise last


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    conn = connect()
    with conn, conn.cursor() as cur:
        cur.execute(SCHEMA)
    conn.close()


def query(sql, params=(), one=False, commit=False):
    db = get_db()
    with db.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall() if cur.description else None
    if commit:
        db.commit()
    if rows is None:
        return None
    return (rows[0] if rows else None) if one else rows


def validate(title, priority):
    title = (title or "").strip()
    if not title:
        return None, "Title is required."
    if len(title) > MAX_TITLE:
        return None, f"Title must be at most {MAX_TITLE} characters."
    if priority not in PRIORITIES:
        return None, "Invalid priority."
    return title, None


@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "all")
    sql, params = "SELECT * FROM tasks WHERE 1=1", []
    if q:
        sql += " AND title ILIKE %s"
        params.append(f"%{q}%")
    if status == "open":
        sql += " AND done = FALSE"
    elif status == "done":
        sql += " AND done = TRUE"
    sql += " ORDER BY id DESC"
    tasks = query(sql, params)
    return render_template("index.html", tasks=tasks, q=q, status=status, priorities=PRIORITIES)


@app.route("/tasks", methods=["POST"])
def create_task():
    title, error = validate(request.form.get("title"), request.form.get("priority", "Medium"))
    if error:
        flash(error, "error")
        return redirect(url_for("index"))
    query(
        "INSERT INTO tasks (title, description, priority) VALUES (%s, %s, %s)",
        (title, request.form.get("description", "").strip(), request.form["priority"]),
        commit=True,
    )
    flash(f'Task "{title}" added.', "success")
    return redirect(url_for("index"))


@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
def edit_task(task_id):
    task = query("SELECT * FROM tasks WHERE id = %s", (task_id,), one=True)
    if task is None:
        return render_template("404.html"), 404
    if request.method == "POST":
        title, error = validate(request.form.get("title"), request.form.get("priority", "Medium"))
        if error:
            flash(error, "error")
            return redirect(url_for("edit_task", task_id=task_id))
        query(
            "UPDATE tasks SET title=%s, description=%s, priority=%s WHERE id=%s",
            (title, request.form.get("description", "").strip(), request.form["priority"], task_id),
            commit=True,
        )
        flash("Task updated.", "success")
        return redirect(url_for("index"))
    return render_template("edit.html", task=task, priorities=PRIORITIES)


@app.route("/tasks/<int:task_id>/toggle", methods=["POST"])
def toggle_task(task_id):
    query("UPDATE tasks SET done = NOT done WHERE id = %s", (task_id,), commit=True)
    return redirect(request.referrer or url_for("index"))


@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
def delete_task(task_id):
    query("DELETE FROM tasks WHERE id = %s", (task_id,), commit=True)
    flash("Task deleted.", "success")
    return redirect(url_for("index"))


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/health")
def health():
    try:
        query("SELECT 1 AS ok", one=True)
        return jsonify(status="ok", database="up")
    except Exception as exc:  # pragma: no cover
        return jsonify(status="error", database="down", detail=str(exc)), 503


@app.errorhandler(404)
def not_found(_e):
    return render_template("404.html"), 404


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
