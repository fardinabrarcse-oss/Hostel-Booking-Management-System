from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, session

from auth import student_required
from database import execute_db, query_db

bp = Blueprint("bookings", __name__)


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