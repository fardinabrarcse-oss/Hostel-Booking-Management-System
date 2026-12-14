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


# ---------- Register ----------
@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("All fields are required.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
        elif query_db("SELECT id FROM users WHERE email = ?", (email,), one=True):
            flash("This email is already used.", "danger")
        else:
            execute_db(
                "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, 'student')",
                (name, email, generate_password_hash(password)),   # password hash করে save
            )
            flash("Account created. Please log in.", "success")
            return redirect(url_for("auth.login"))
    return render_template("register.html")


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