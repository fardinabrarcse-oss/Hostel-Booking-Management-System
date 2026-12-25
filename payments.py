import re
import sqlite3
from datetime import datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from auth import admin_required, student_required
from database import get_db, query_db

bp = Blueprint("payments", __name__)

MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _eligible_students():
    try:
        return query_db(
            """
            SELECT u.id, u.name, u.email, r.room_number, r.fare
            FROM users u
            JOIN (
                SELECT user_id, MIN(room_id) AS room_id
                FROM bookings
                WHERE status = ?
                GROUP BY user_id
                HAVING COUNT(*) = 1
            ) approved ON approved.user_id = u.id
            JOIN rooms r ON r.id = approved.room_id
            WHERE u.role = ?
            ORDER BY u.name, u.id
            """,
            ("Approved", "student"),
        )
    except sqlite3.Error:
        current_app.logger.exception("Could not load eligible payment students.")
        raise


def _render_payment_form(student_id="", month=None, amount=""):
    try:
        students = _eligible_students()
    except sqlite3.Error:
        return (
            render_template(
                "payment_form.html",
                students=[],
                student_id=str(student_id),
                month=month or datetime.now().strftime("%Y-%m"),
                amount=amount,
                read_error=True,
            ),
            503,
        )
    return render_template(
        "payment_form.html",
        students=students,
        student_id=str(student_id),
        month=month or datetime.now().strftime("%Y-%m"),
        amount=amount,
        read_error=False,
    )


@bp.route("/payments")
@admin_required
def list_payments():
    try:
        payments = query_db(
            """
            SELECT p.id, p.user_id, u.name AS student_name, u.email AS student_email,
                   p.room_id, r.room_number, r.room_type, p.month, p.fare,
                   p.paid_amount, p.fare - p.paid_amount AS due_amount,
                   p.payment_date, p.status
            FROM payments p
            LEFT JOIN users u ON u.id = p.user_id
            LEFT JOIN rooms r ON r.id = p.room_id
            ORDER BY p.month DESC, u.name, p.id DESC
            """
        )
    except sqlite3.Error:
        current_app.logger.exception("Could not load payment records for Admin.")
        return render_template("payments_admin.html", payments=[], read_error=True), 503
    return render_template("payments_admin.html", payments=payments, read_error=False)


@bp.route("/payments/add", methods=["GET", "POST"])
@admin_required
def add_payment():
    if request.method == "GET":
        return _render_payment_form()

    student_id_value = request.form.get("student_id", "").strip()
    month = request.form.get("month", "").strip()
    amount_value = request.form.get("amount", "").strip()

    try:
        student_id = int(student_id_value)
    except ValueError:
        student_id = 0

    try:
        amount = Decimal(amount_value)
    except InvalidOperation:
        amount = Decimal("NaN")

    if student_id <= 0:
        flash("Select a valid student.", "danger")
        return _render_payment_form(student_id_value, month, amount_value)
    valid_month = bool(MONTH_PATTERN.fullmatch(month))
    if valid_month:
        try:
            datetime.strptime(month, "%Y-%m")
        except ValueError:
            valid_month = False
    if not valid_month:
        flash("Enter a valid payment month in YYYY-MM format.", "danger")
        return _render_payment_form(student_id_value, month, amount_value)
    if not amount.is_finite() or amount <= 0:
        flash("Payment amount must be a positive number.", "danger")
        return _render_payment_form(student_id_value, month, amount_value)
    if amount.as_tuple().exponent < -2:
        flash("Payment amount cannot have more than two decimal places.", "danger")
        return _render_payment_form(student_id_value, month, amount_value)

    conn = None
    error_message = None
    try:
        conn = get_db()
        conn.execute("BEGIN IMMEDIATE")

        student = conn.execute(
            "SELECT id FROM users WHERE id = ? AND role = ?",
            (student_id, "student"),
        ).fetchone()
        if student is None:
            error_message = "The selected student does not exist."
        else:
            approved_bookings = conn.execute(
                """
                SELECT b.room_id, r.fare
                FROM bookings b
                JOIN rooms r ON r.id = b.room_id
                WHERE b.user_id = ? AND b.status = ?
                """,
                (student_id, "Approved"),
            ).fetchall()

            if len(approved_bookings) == 0:
                error_message = "This student does not have an approved room booking."
            elif len(approved_bookings) > 1:
                error_message = (
                    "This student has multiple approved bookings. Resolve the room "
                    "assignment before recording payment."
                )
            else:
                room_id = approved_bookings[0]["room_id"]
                existing_payments = conn.execute(
                    """
                    SELECT id, room_id, fare, paid_amount
                    FROM payments
                    WHERE user_id = ? AND month = ?
                    ORDER BY id
                    """,
                    (student_id, month),
                ).fetchall()

                if len(existing_payments) > 1:
                    error_message = (
                        "Multiple payment records already exist for this student "
                        "and month. Resolve the duplicate records first."
                    )
                elif existing_payments and existing_payments[0]["room_id"] != room_id:
                    error_message = (
                        "The approved room differs from the room on this month's "
                        "existing payment. Resolve the room assignment before adding payment."
                    )
                else:
                    existing = existing_payments[0] if existing_payments else None
                    fare = Decimal(str(existing["fare"] if existing else approved_bookings[0]["fare"]))
                    if not fare.is_finite() or fare < 0:
                        error_message = "The applicable monthly room fare is invalid."
                    else:
                        previous_paid = Decimal(str(existing["paid_amount"])) if existing else Decimal("0")
                        if not previous_paid.is_finite() or previous_paid < 0 or previous_paid > fare:
                            error_message = "The existing payment total is inconsistent with the monthly fare."
                        else:
                            total_paid = previous_paid + amount
                            if total_paid > fare:
                                remaining_due = fare - previous_paid
                                error_message = (
                                    "Payment exceeds the remaining due amount of "
                                    f"{remaining_due:.2f}."
                                )
                            else:
                                due_amount = fare - total_paid
                                status = "Paid" if due_amount == 0 else "Partial"
                                payment_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                                if existing:
                                    conn.execute(
                                        """
                                        UPDATE payments
                                        SET paid_amount = ?, due_amount = ?, payment_date = ?, status = ?
                                        WHERE id = ?
                                        """,
                                        (float(total_paid), float(due_amount), payment_date, status, existing["id"]),
                                    )
                                else:
                                    conn.execute(
                                        """
                                        INSERT INTO payments
                                            (user_id, room_id, month, fare, paid_amount, due_amount, payment_date, status)
                                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                                        """,
                                        (
                                            student_id,
                                            room_id,
                                            month,
                                            float(fare),
                                            float(total_paid),
                                            float(due_amount),
                                            payment_date,
                                            status,
                                        ),
                                    )
                                conn.commit()
    except sqlite3.Error:
        if conn is not None:
            conn.rollback()
        current_app.logger.exception("Could not record hostel payment.")
        flash("The payment could not be recorded. Please try again.", "danger")
        return redirect(url_for("payments.add_payment"))
    finally:
        if conn is not None:
            conn.close()

    if error_message:
        flash(error_message, "danger")
        return _render_payment_form(student_id_value, month, amount_value)

    flash("Payment recorded successfully.", "success")
    return redirect(url_for("payments.list_payments"))


@bp.route("/payments/my")
@student_required
def my_payments():
    try:
        payments = query_db(
            """
            SELECT p.month, p.paid_amount, p.fare - p.paid_amount AS due_amount,
                   p.status, p.payment_date, r.room_number
            FROM payments p
            LEFT JOIN rooms r ON r.id = p.room_id
            WHERE p.user_id = ?
            ORDER BY p.month DESC, p.id DESC
            """,
            (session["user_id"],),
        )
    except sqlite3.Error:
        current_app.logger.exception("Could not load payment history for student.")
        return render_template("payments_my.html", payments=[], read_error=True), 503
    return render_template("payments_my.html", payments=payments, read_error=False)
