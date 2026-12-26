from datetime import datetime
import sqlite3

from flask import Blueprint, current_app, flash, redirect, render_template, session

from auth import admin_required, student_required, profile_complete
from database import execute_db, get_db, query_db

bp = Blueprint("bookings", __name__)


@bp.route("/bookings", methods=["GET"])
@bp.route("/bookings/admin", methods=["GET"])
@admin_required
def admin_bookings():
    bookings = query_db(
        """
       SELECT b.id, u.name AS student_name, u.student_id_no, u.department,
               r.room_number, r.room_type,
               b.booking_date, b.status
        FROM bookings b
        JOIN users u ON u.id = b.user_id
        JOIN rooms r ON r.id = b.room_id
        WHERE b.status IN (?, ?, ?)
        ORDER BY b.booking_date DESC, b.id DESC
        """,
        ("Pending", "Approved", "Rejected"),
    )
    return render_template("bookings_admin.html", bookings=bookings)


@bp.route("/bookings/admin/approve/<int:booking_id>", methods=["POST"])
@admin_required
def approve_booking(booking_id):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        booking = conn.execute(
            "SELECT id, user_id, room_id, status FROM bookings WHERE id = ?",
            (booking_id,),
        ).fetchone()
        if booking is None:
            conn.rollback()
            flash("Booking not found.", "danger")
            return redirect("/bookings/admin")
        if booking["status"] != "Pending":
            conn.rollback()
            flash("Only pending bookings can be approved.", "danger")
            return redirect("/bookings/admin")

        approved_booking = conn.execute(
            """
            SELECT id FROM bookings
            WHERE user_id = ? AND status = ? AND id != ?
            LIMIT 1
            """,
            (booking["user_id"], "Approved", booking_id),
        ).fetchone()
        if approved_booking is not None:
            conn.rollback()
            flash(
                "This student already has an approved booking. "
                "The pending booking cannot be approved.",
                "danger",
            )
            return redirect("/bookings/admin")

        room = conn.execute(
            "SELECT id, capacity, occupied FROM rooms WHERE id = ?",
            (booking["room_id"],),
        ).fetchone()
        if room is None:
            conn.rollback()
            flash("The room for this booking was not found.", "danger")
            return redirect("/bookings/admin")
        if room["capacity"] <= room["occupied"]:
            conn.rollback()
            flash("This room is full. The booking cannot be approved.", "danger")
            return redirect("/bookings/admin")

        room_update = conn.execute(
            """
            UPDATE rooms
            SET occupied = occupied + 1,
                status = CASE
                    WHEN occupied + 1 >= capacity THEN 'Full'
                    ELSE 'Available'
                END
            WHERE id = ? AND occupied < capacity
            """,
            (booking["room_id"],),
        )
        if room_update.rowcount != 1:
            conn.rollback()
            flash("This room is full. The booking cannot be approved.", "danger")
            return redirect("/bookings/admin")

        booking_update = conn.execute(
            "UPDATE bookings SET status = ? WHERE id = ? AND status = ?",
            ("Approved", booking_id, "Pending"),
        )
        if booking_update.rowcount != 1:
            conn.rollback()
            flash("Only pending bookings can be approved.", "danger")
            return redirect("/bookings/admin")

        conn.commit()
        flash("Booking approved successfully.", "success")
        return redirect("/bookings/admin")
    except sqlite3.Error:
        if conn.in_transaction:
            conn.rollback()
        current_app.logger.exception("Failed to approve booking %s", booking_id)
        flash("Could not approve the booking because of a database error.", "danger")
    finally:
        conn.close()

    return redirect("/bookings/admin")


@bp.route("/bookings/admin/reject/<int:booking_id>", methods=["POST"])
@admin_required
def reject_booking(booking_id):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        booking = conn.execute(
            "SELECT id, status FROM bookings WHERE id = ?",
            (booking_id,),
        ).fetchone()
        if booking is None:
            conn.rollback()
            flash("Booking not found.", "danger")
            return redirect("/bookings/admin")
        if booking["status"] != "Pending":
            conn.rollback()
            flash("Only pending bookings can be rejected.", "danger")
            return redirect("/bookings/admin")

        booking_update = conn.execute(
            "UPDATE bookings SET status = ? WHERE id = ? AND status = ?",
            ("Rejected", booking_id, "Pending"),
        )
        if booking_update.rowcount != 1:
            conn.rollback()
            flash("Only pending bookings can be rejected.", "danger")
            return redirect("/bookings/admin")
        conn.commit()
        flash("Booking rejected successfully.", "success")
        return redirect("/bookings/admin")
    except sqlite3.Error:
        if conn.in_transaction:
            conn.rollback()
        current_app.logger.exception("Failed to reject booking %s", booking_id)
        flash("Could not reject the booking because of a database error.", "danger")
    finally:
        conn.close()

    return redirect("/bookings/admin")


@bp.route("/bookings/my", methods=["GET"])
@student_required
def my_bookings():
    # লগইন করা শিক্ষার্থীর আইডি দিয়ে শুধু তার নিজের বুকিংগুলো খোঁজা হয়।
    user_id = session["user_id"]
    bookings = query_db(
        """
        SELECT r.room_number, r.room_type, r.fare, b.booking_date, b.status
        FROM bookings b
        JOIN rooms r ON r.id = b.room_id
        WHERE b.user_id = ?
        ORDER BY b.booking_date DESC, b.id DESC
        """,
        (user_id,),
    )
    return render_template("bookings_my.html", bookings=bookings)


@bp.route("/bookings/request/<int:room_id>", methods=["POST"])
@student_required
def request_booking(room_id):
    # শিক্ষার্থীর আইডি ফর্ম থেকে নেওয়া হয় না; লগইন সেশনের আইডিই ব্যবহার করা হয়।
    user_id = session["user_id"]

    # booking-এর আগে student-এর Student ID ও department থাকতে হবে
    if not profile_complete(user_id):
        flash("Please complete your profile before booking a room.", "warning")
        return redirect("/profile")

    room = query_db(
        "SELECT id, capacity, occupied FROM rooms WHERE id = ?",
        (room_id,),
        one=True,
    )
    if room is None:
        flash("Room not found.", "danger")
        return redirect("/bookings/my")

    # ধারণক্ষমতার চেয়ে দখলকৃত শয্যা কম থাকলেই কক্ষটি খালি হিসেবে গণ্য হবে।
    if room["capacity"] <= room["occupied"]:
        flash("This room is full.", "danger")
        return redirect("/bookings/my")

    # অন্য কোনো কক্ষে অপেক্ষমাণ বা অনুমোদিত বুকিং থাকলেও নতুন অনুরোধ গ্রহণ করা হবে না।
    active_booking = query_db(
        "SELECT id FROM bookings WHERE user_id = ? AND status IN (?, ?) LIMIT 1",
        (user_id, "Pending", "Approved"),
        one=True,
    )
    if active_booking is not None:
        flash("You already have a pending or approved booking.", "warning")
        return redirect("/bookings/my")

    booking_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    execute_db(
        """
        INSERT INTO bookings (user_id, room_id, booking_date, status)
        VALUES (?, ?, ?, ?)
        """,
        (user_id, room_id, booking_date, "Pending"),
    )
    flash("Booking request submitted successfully.", "success")
    return redirect("/bookings/my")