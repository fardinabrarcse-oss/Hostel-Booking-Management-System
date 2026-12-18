# complaints.py  (Afroza)
# কাজ: Complaint Management (student submission, student list, admin management)।

from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from auth import admin_required, login_required, student_required
from database import execute_db, query_db

bp = Blueprint("complaints", __name__)

# Admin can only set these complaint statuses.
ALLOWED_STATUSES = ("Pending", "In Progress", "Solved")


# ---------- Complaint list (role অনুযায়ী আলাদা page) ----------
@bp.route("/complaints")
@login_required
def complaints_list():
    role = session.get("role")

    # Admin sees every complaint with the student's information.
    if role == "admin":
        complaints = query_db(
            """
            SELECT c.id, c.user_id, c.title, c.description, c.status, c.created_at,
                   u.name AS student_name, u.email AS student_email
            FROM complaints c
            LEFT JOIN users u ON u.id = c.user_id
            ORDER BY c.created_at DESC, c.id DESC
            """
        )
        return render_template(
            "complaints_admin.html",
            complaints=complaints,
            allowed_statuses=ALLOWED_STATUSES,
        )

    # A student sees only their own complaints (user_id comes from the session).
    if role == "student":
        complaints = query_db(
            """
            SELECT id, title, description, status, created_at
            FROM complaints
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (session["user_id"],),
        )
        return render_template("complaints_student.html", complaints=complaints)

    # Safety fallback for an unexpected role in the session.
    flash("You do not have access to complaints.", "danger")
    return redirect(url_for("home"))


# ---------- Student complaint submission ----------
@bp.route("/complaints/new", methods=["GET", "POST"])
@student_required
def new_complaint():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()

        # Server-side validation: both fields are required.
        if not title or not description:
            if not title:
                flash("Title is required.", "danger")
            if not description:
                flash("Description is required.", "danger")
            return render_template(
                "complaint_form.html", title=title, description=description
            )

        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # The logged-in student's id is always taken from the session.
        execute_db(
            """
            INSERT INTO complaints (user_id, title, description, status, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session["user_id"], title, description, "Pending", created_at),
        )
        flash("Complaint submitted successfully.", "success")
        return redirect(url_for("complaints.complaints_list"))

    return render_template("complaint_form.html", title="", description="")


# ---------- Admin status update (POST only) ----------
@bp.route("/complaints/<int:complaint_id>/status", methods=["POST"])
@admin_required
def update_complaint_status(complaint_id):
    new_status = request.form.get("status", "").strip()

    # Only the three allowed statuses may be saved.
    if new_status not in ALLOWED_STATUSES:
        flash("Invalid complaint status.", "danger")
        return redirect(url_for("complaints.complaints_list"))

    complaint = query_db(
        "SELECT id FROM complaints WHERE id = ?", (complaint_id,), one=True
    )
    if complaint is None:
        flash("Complaint not found.", "danger")
        return redirect(url_for("complaints.complaints_list"))

    execute_db(
        "UPDATE complaints SET status = ? WHERE id = ?",
        (new_status, complaint_id),
    )
    flash("Complaint status updated.", "success")
    return redirect(url_for("complaints.complaints_list"))
