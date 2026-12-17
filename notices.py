# notices.py  (Afroza)
# কাজ: Notice Board (notice দেখা, admin-এর notice publish ও delete)।

from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for

from auth import admin_required, login_required
from database import execute_db, query_db

bp = Blueprint("notices", __name__)


# ---------- Notice list (student ও admin দুজনেই দেখতে পারবে) ----------
@bp.route("/notices")
@login_required
def notices_list():
    # Newest notice first; id DESC breaks ties if two notices have the same timestamp.
    notices = query_db(
        """
        SELECT id, title, content, posted_date
        FROM notices
        ORDER BY posted_date DESC, id DESC
        """
    )
    return render_template("notices.html", notices=notices)


# ---------- Admin notice creation ----------
@bp.route("/notices/new", methods=["GET", "POST"])
@admin_required
def new_notice():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()

        # Server-side validation: both fields are required.
        if not title or not content:
            if not title:
                flash("Title is required.", "danger")
            if not content:
                flash("Content is required.", "danger")
            return render_template("notice_form.html", title=title, content=content)

        posted_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Existing notices table uses posted_date as the publication date column.
        execute_db(
            "INSERT INTO notices (title, content, posted_date) VALUES (?, ?, ?)",
            (title, content, posted_date),
        )
        flash("Notice published successfully.", "success")
        return redirect(url_for("notices.notices_list"))

    return render_template("notice_form.html", title="", content="")


# ---------- Admin notice deletion (POST only) ----------
@bp.route("/notices/<int:notice_id>/delete", methods=["POST"])
@admin_required
def delete_notice(notice_id):
    notice = query_db(
        "SELECT id FROM notices WHERE id = ?", (notice_id,), one=True
    )
    if notice is None:
        flash("Notice not found.", "danger")
        return redirect(url_for("notices.notices_list"))

    execute_db("DELETE FROM notices WHERE id = ?", (notice_id,))
    flash("Notice deleted successfully.", "success")
    return redirect(url_for("notices.notices_list"))
