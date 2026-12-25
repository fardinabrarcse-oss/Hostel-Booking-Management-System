# rooms.py  (Fardin)
# কাজ: Room Management: admin রুম যোগ, দেখা, edit ও delete করে।
# মূল সূত্র: খালি bed = capacity - occupied

from flask import Blueprint, render_template, request, redirect, url_for, flash, session

from auth import admin_required, student_required
from database import get_db, query_db, execute_db

bp = Blueprint("rooms", __name__)


def update_room_status(conn, room_id):
    """occupied >= capacity হলে Full, নাহলে Available করে দেয়।
    (পরে bookings.py-ও এটা ব্যবহার করবে)"""
    conn.execute(
        "UPDATE rooms SET status = CASE WHEN occupied >= capacity THEN 'Full' ELSE 'Available' END "
        "WHERE id = ?",
        (room_id,),
    )


def read_room_form():
    """ফর্ম থেকে room-এর তথ্য পড়ে। ঠিক থাকলে (data, None), ভুল থাকলে (None, error)।"""
    room_number = request.form.get("room_number", "").strip()
    room_type = request.form.get("room_type", "").strip()
    try:
        capacity = int(request.form.get("capacity", ""))
        fare = float(request.form.get("fare", ""))
    except ValueError:
        return None, "Capacity and fare must be numbers."
    if not room_number or not room_type:
        return None, "Room number and type are required."
    if capacity < 1:
        return None, "Capacity must be at least 1."
    if fare < 0:
        return None, "Fare cannot be negative."
    return (room_number, room_type, capacity, fare), None


# ---------- Admin: সব রুমের তালিকা ----------
@bp.route("/rooms")
@admin_required
def list_rooms():
    rooms = query_db("SELECT * FROM rooms ORDER BY room_number")
    return render_template("rooms_admin.html", rooms=rooms)


# ---------- Admin: নতুন রুম ----------
@bp.route("/rooms/add", methods=["GET", "POST"])
@admin_required
def add_room():
    if request.method == "POST":
        data, error = read_room_form()
        if error:
            flash(error, "danger")
        elif query_db("SELECT id FROM rooms WHERE room_number = ?", (data[0],), one=True):
            flash("This room number already exists.", "danger")
        else:
            execute_db(
                "INSERT INTO rooms (room_number, room_type, capacity, fare) VALUES (?, ?, ?, ?)",
                data,
            )
            flash("Room added.", "success")
            return redirect(url_for("rooms.list_rooms"))
    return render_template("room_form.html", room=None)


# ---------- Admin: রুম edit ----------
@bp.route("/rooms/<int:room_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_room(room_id):
    room = query_db("SELECT * FROM rooms WHERE id = ?", (room_id,), one=True)
    if not room:
        flash("Room not found.", "danger")
        return redirect(url_for("rooms.list_rooms"))

    if request.method == "POST":
        data, error = read_room_form()
        if error:
            flash(error, "danger")
        elif query_db("SELECT id FROM rooms WHERE room_number = ? AND id != ?",
                      (data[0], room_id), one=True):
            flash("Another room already has this number.", "danger")
        elif data[2] < room["occupied"]:
            flash("Capacity cannot be less than the beds already occupied.", "danger")
        else:
            execute_db(
                "UPDATE rooms SET room_number=?, room_type=?, capacity=?, fare=? WHERE id=?",
                data + (room_id,),
            )
            # capacity বদলালে Full/Available ঠিক করা
            conn = get_db()
            update_room_status(conn, room_id)
            conn.commit()
            conn.close()
            flash("Room updated.", "success")
            return redirect(url_for("rooms.list_rooms"))
    return render_template("room_form.html", room=room)


# ---------- Admin: রুম delete ----------
@bp.route("/rooms/<int:room_id>/delete", methods=["POST"])
@admin_required
def delete_room(room_id):
    used = query_db(
        "SELECT (SELECT COUNT(*) FROM bookings WHERE room_id = ?) + "
        "(SELECT COUNT(*) FROM payments WHERE room_id = ?) AS n",
        (room_id, room_id), one=True,
    )
    if used["n"] > 0:
        flash("Cannot delete: this room has bookings or payments.", "danger")
    else:
        execute_db("DELETE FROM rooms WHERE id = ?", (room_id,))
        flash("Room deleted.", "success")
    return redirect(url_for("rooms.list_rooms"))


# ---------- Student: খালি bed আছে এমন রুম ----------
@bp.route("/rooms/available")
@student_required
def available_rooms():
    room_type = request.args.get("type", "").strip()
    sql = "SELECT * FROM rooms WHERE capacity - occupied > 0"   # খালি bed > 0
    args = ()
    if room_type:                       # ঐচ্ছিক filter: type অনুযায়ী
        sql += " AND room_type = ?"
        args = (room_type,)
    rooms = query_db(sql + " ORDER BY room_number", args)
    types = query_db("SELECT DISTINCT room_type FROM rooms ORDER BY room_type")
    # student-এর আগে থেকে Pending/Approved booking আছে কিনা (থাকলে Book বাটন বন্ধ)
    active = query_db(
        "SELECT id FROM bookings WHERE user_id = ? AND status IN ('Pending', 'Approved')",
        (session["user_id"],), one=True,
    )
    return render_template("rooms_available.html", rooms=rooms, types=types,
                           selected=room_type, has_active=active is not None)