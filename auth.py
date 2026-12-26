# auth.py  (Fardin)
# কাজ: Register, Login, Logout এবং role check (admin / student)।

from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

from database import query_db, execute_db

bp = Blueprint("auth", __name__)


# ---------- Role check: অন্য module এগুলো import করে ব্যবহার করবে ----------
def login_required(view):
    """login না থাকলে login পেজে পাঠায়।"""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    """শুধু admin ঢুকতে পারবে।"""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("auth.login"))
        if session.get("role") != "admin":
            flash("Only the admin can open that page.", "danger")
            return redirect(url_for("home"))
        return view(*args, **kwargs)
    return wrapped


def student_required(view):
    """শুধু student ঢুকতে পারবে।"""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("auth.login"))
        if session.get("role") != "student":
            flash("That page is for students only.", "danger")
            return redirect(url_for("home"))
        return view(*args, **kwargs)
    return wrapped


# ---------- Student-এর তথ্য (register ও profile দুই জায়গায় একই যাচাই) ----------
def read_profile_form(user_id=None):
    """ফর্ম থেকে Student ID ও Department পড়ে। ঠিক থাকলে (data, None), ভুল থাকলে (None, error)।"""
    student_id_no = request.form.get("student_id_no", "").strip()
    department = request.form.get("department", "").strip()

    if not student_id_no or not department:
        return None, "Student ID and department are required."
    if not (student_id_no.replace("-", "").isalnum() and 4 <= len(student_id_no) <= 20):
        return None, "Student ID must be 4 to 20 letters or digits."
    # একই Student ID দুজন ব্যবহার করতে পারবে না (নিজেরটা বাদ)
    other = query_db("SELECT id FROM users WHERE student_id_no = ? AND id != ?",
                     (student_id_no, user_id or 0), one=True)
    if other:
        return None, "This Student ID is already registered."
    return (student_id_no, department), None


def profile_complete(user_id):
    """student-এর Student ID ও department দেওয়া আছে কিনা (booking-এর আগে যাচাই)।"""
    user = query_db("SELECT student_id_no, department FROM users WHERE id = ?", (user_id,), one=True)
    return bool(user and user["student_id_no"] and user["department"])


# ---------- Register ----------
@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        details, detail_error = read_profile_form()

        if not name or not email or not password:
            flash("Name, email and password are required.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
        elif query_db("SELECT id FROM users WHERE email = ?", (email,), one=True):
            flash("This email is already used.", "danger")
        elif detail_error:
            flash(detail_error, "danger")
        else:
            execute_db(
                "INSERT INTO users (name, email, password, role, student_id_no, department) "
                "VALUES (?, ?, ?, 'student', ?, ?)",
                (name, email, generate_password_hash(password)) + details,
            )
            flash("Account created. Please log in.", "success")
            return redirect(url_for("auth.login"))
    return render_template("register.html")


# ---------- Student: নিজের profile দেখা ও বদলানো ----------
@bp.route("/profile", methods=["GET", "POST"])
@student_required
def profile():
    user = query_db("SELECT * FROM users WHERE id = ?", (session["user_id"],), one=True)
    if request.method == "POST":
        details, error = read_profile_form(session["user_id"])
        if error:
            flash(error, "danger")
        else:
            execute_db("UPDATE users SET student_id_no=?, department=? WHERE id=?",
                       details + (session["user_id"],))
            flash("Profile saved.", "success")
            return redirect(url_for("home"))
    return render_template("profile.html", user=user)

# ---------- Login ----------
@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = query_db("SELECT * FROM users WHERE email = ?", (email,), one=True)

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]      # session-এ id, নাম, role রাখা হয়
            session["name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("home"))
        flash("Wrong email or password.", "danger")
    return render_template("login.html")


# ---------- Logout ----------
@bp.route("/logout")
def logout():
    session.clear()
    flash("You are logged out.", "success")
    return redirect(url_for("auth.login"))