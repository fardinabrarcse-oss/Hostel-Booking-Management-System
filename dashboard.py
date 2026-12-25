# dashboard.py  (Afroza)
# কাজ: Admin ও Student dashboard। প্রতিটা সংখ্যা একটা করে SQL COUNT / SUM।

from flask import Blueprint, render_template, session

from auth import login_required
from database import query_db

bp = Blueprint("dashboard", __name__)


def count(sql, args=()):
    """যে query একটা সংখ্যা ফেরত দেয় তার জন্য ছোট helper।"""
    return query_db(sql, args, one=True)[0]


@bp.route("/dashboard")
@login_required
def index():                      # নামটা "index"ই হতে হবে (app.py এটা খোঁজে)
    latest_notices = query_db("SELECT * FROM notices ORDER BY id DESC LIMIT 5")

    # ---------- Admin: পুরো হোস্টেলের সংখ্যা ----------
    if session["role"] == "admin":
        stats = {
            "Total students":      count("SELECT COUNT(*) FROM users WHERE role = 'student'"),
            "Total rooms":         count("SELECT COUNT(*) FROM rooms"),
            "Available rooms":     count("SELECT COUNT(*) FROM rooms WHERE status = 'Available'"),
            "Booked (full) rooms": count("SELECT COUNT(*) FROM rooms WHERE status = 'Full'"),
            "Pending bookings":    count("SELECT COUNT(*) FROM bookings WHERE status = 'Pending'"),
            # payment না থাকলে SUM খালি (NULL) দেয়, COALESCE তখন 0 বসায়
            "Total payment collected": count("SELECT COALESCE(SUM(paid_amount), 0) FROM payments"),
            "Total due payment":   count("SELECT COALESCE(SUM(due_amount), 0) FROM payments"),
            "Pending complaints":  count("SELECT COUNT(*) FROM complaints WHERE status = 'Pending'"),
        }
        return render_template("admin_dashboard.html", stats=stats, notices=latest_notices)

    # ---------- Student: শুধু নিজের তথ্য (প্রতিটা query-তে user_id দিয়ে ছাঁকা) ----------
    uid = session["user_id"]
    my_room = query_db(
        "SELECT r.* FROM bookings b JOIN rooms r ON r.id = b.room_id "
        "WHERE b.user_id = ? AND b.status = 'Approved'", (uid,), one=True)
    last_booking = query_db("SELECT * FROM bookings WHERE user_id = ? ORDER BY id DESC LIMIT 1",
                            (uid,), one=True)
    payment_rows = query_db("SELECT * FROM payments WHERE user_id = ?", (uid,))
    complaints = query_db("SELECT * FROM complaints WHERE user_id = ? ORDER BY id DESC LIMIT 5", (uid,))

    return render_template(
        "student_dashboard.html",
        my_room=my_room,
        booking_status=last_booking["status"] if last_booking else "No booking yet",
        has_payments=len(payment_rows) > 0,
        total_due=sum(p["due_amount"] for p in payment_rows),
        payment_status=("Paid" if payment_rows and all(p["status"] == "Paid" for p in payment_rows)
                        else "Due" if payment_rows else "No payment record"),
        complaints=complaints,
        notices=latest_notices,
    )