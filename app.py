"""Admin Panel - Flask web app.
Data is kept in plain Python lists, so it is cleared whenever the server restarts.
Default login: admin / admin123
"""
import os
import re
from datetime import datetime

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

USERS = {os.environ.get("ADMIN_USER", "admin"): os.environ.get("ADMIN_PASSWORD", "admin123")}
DATA = {"employees": [], "departments": [], "tasks": []}
NEXT_ID = {"employees": 1, "departments": 1, "tasks": 1}   # auto-generated IDs
STATUS = ["Pending", "Completed"]

# Each module: title, and its fields. type: text | email | date | status | link
MODULES = {
    "employees": {"title": "Employees", "singular": "Employee", "fields": [
        {"name": "name", "label": "Name","type": "person", "required": True},
        {"name": "email", "label": "Email", "type": "email"},
        {"name": "position", "label": "Position"},
        {"name": "department_id", "label": "Department", "type": "link",
         "ref": "departments", "required": True}]},
    "departments": {"title": "Departments", "singular": "Department", "fields": [
        {"name": "name", "label": "Name", "required": True},
        {"name": "location", "label": "Location"}]},
    "tasks": {"title": "Tasks", "singular": "Task", "fields": [
        {"name": "title", "label": "Title", "required": True},
        {"name": "description", "label": "Description"},
        {"name": "status", "label": "Status", "type": "status"},
        {"name": "due_date", "label": "Due date", "type": "date"},
        {"name": "employee_id", "label": "Assigned to", "type": "link",
         "ref": "employees", "required": True}]},
}


# ---------- helpers ----------
def find(table, rid):
    return next((r for r in DATA[table] if r["id"] == rid), None)


def name_of(table, rid):
    rec = find(table, rid)
    return rec["name"] if rec else ""


def get_module(key):
    if key not in MODULES:
        abort(404)
    return MODULES[key]


def valid_date(value):
    try:
        if not re.fullmatch(r"\d{2}/\d{2}/\d{2}", value):
            return False
        datetime.strptime(value, "%d/%m/%y")   # rejects impossible dates like 31/02/26
        return True
    except ValueError:
        return False


def valid_person_name(value):
    """Letters, spaces and . ' - only (no digits), and must start with a letter."""
    return value[0].isalpha() and all(ch.isalpha() or ch in " .'-" for ch in value)


def missing_parent(m):
    """A required link (department/employee) needs at least one record to pick."""
    for f in m["fields"]:
        if f.get("type") == "link" and not DATA[f["ref"]]:
            flash(f"Add a {MODULES[f['ref']]['singular'].lower()} first.", "error")
            return True
    return False


def validate(key, form, rid=None):
    values, errors = {}, {}
    for f in MODULES[key]["fields"]:
        n, t = f["name"], f.get("type", "text")
        v = form.get(n, "").strip()
        if not v:
            if t == "status":
                v = "Pending"
            elif f.get("required"):
                errors[n] = "This field is required."
            values[n] = v or None
            continue
        if t == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            errors[n] = "Enter a valid email (example: name@gmail.com)."
        elif t == "person" and not valid_person_name(v):
            errors[n] = "Name can only contain letters, spaces, . ' and -"
        elif t == "date" and not valid_date(v):
            errors[n] = "Enter a valid date as dd/mm/yy (example: 31/12/26)."
        elif t == "status" and v not in STATUS:
            errors[n] = "Choose Pending or Completed."
        elif t == "link":
            if v.isdigit() and find(f["ref"], int(v)):
                v = int(v)
            else:
                errors[n] = f"No record with ID {v} in {f['ref']}."
        elif n == "name" and any(r["name"].lower() == v.lower() and r["id"] != rid
                                 for r in DATA[key]):
            errors[n] = f"A record named '{v}' already exists."
        values[n] = v
    return values, errors


@app.context_processor
def inject_modules():
    return {"modules": MODULES}


@app.before_request
def require_login():
    if request.endpoint not in ("login", "static") and "user" not in session:
        return redirect(url_for("login"))


# ---------- login / dashboard ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        user = request.form.get("username", "").strip()
        if USERS.get(user) == request.form.get("password", ""):
            session["user"] = user
            return redirect(url_for("dashboard"))
        error = "Invalid username or password."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def dashboard():
    return render_template("dashboard.html", counts={k: len(v) for k, v in DATA.items()})


# ---------- CRUD (same code for all 3 modules) ----------
@app.route("/<key>")
def module_list(key):
    m = get_module(key)
    heads = ["ID"] + [f["label"] for f in m["fields"]]
    rows = []
    for rec in DATA[key]:
        cells = [rec["id"]]
        for f in m["fields"]:
            v = rec[f["name"]]
            cells.append(name_of(f["ref"], v) if f.get("type") == "link" else (v or ""))
        rows.append((rec["id"], cells))
    return render_template("list.html", key=key, m=m, heads=heads, rows=rows)


@app.route("/<key>/add", methods=["GET", "POST"])
def add(key):
    m = get_module(key)
    if missing_parent(m):
        return redirect(url_for("module_list", key=key))
    values, errors = {"status": "Pending"}, {}
    if request.method == "POST":
        values, errors = request.form, None
        clean, errors = validate(key, request.form)
        if not errors:
            DATA[key].append({"id": NEXT_ID[key], **clean})
            NEXT_ID[key] += 1
            flash(f"{m['singular']} added.", "ok")
            return redirect(url_for("module_list", key=key))
    return render_template("form.html", key=key, m=m, mode="Add", values=values,
                           errors=errors, data=DATA)


@app.route("/<key>/<int:rid>/edit", methods=["GET", "POST"])
def edit(key, rid):
    m = get_module(key)
    rec = find(key, rid) or abort(404)
    if missing_parent(m):
        return redirect(url_for("module_list", key=key))
    values, errors = rec, {}
    if request.method == "POST":
        values = request.form
        clean, errors = validate(key, request.form, rid)
        if not errors:
            rec.update(clean)
            flash(f"{m['singular']} updated.", "ok")
            return redirect(url_for("module_list", key=key))
    return render_template("form.html", key=key, m=m, mode="Edit", values=values,
                           errors=errors, data=DATA)


@app.route("/<key>/<int:rid>/delete", methods=["POST"])
def delete(key, rid):
    m = get_module(key)
    rec = find(key, rid) or abort(404)
    DATA[key].remove(rec)
    # anything that pointed to this record now has a blank link
    for other_key, other in MODULES.items():
        for f in other["fields"]:
            if f.get("type") == "link" and f["ref"] == key:
                for r in DATA[other_key]:
                    if r[f["name"]] == rid:
                        r[f["name"]] = None
    flash(f"{m['singular']} deleted.", "ok")
    return redirect(url_for("module_list", key=key))


if __name__ == "__main__":
    app.run(debug=True)
