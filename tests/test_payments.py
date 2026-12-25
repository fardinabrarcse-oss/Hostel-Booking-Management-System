import sqlite3
import tempfile
import unittest
from pathlib import Path

from flask import Flask

import auth
import database
import payments


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class PaymentRoutesTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="hostel-payment-tests-")
        self.addCleanup(self.temp_dir.cleanup)
        original_db_path = database.DB_PATH
        database.DB_PATH = str(Path(self.temp_dir.name) / "payments-test.db")
        self.addCleanup(setattr, database, "DB_PATH", original_db_path)
        self._create_database()

        self.app = Flask(
            __name__,
            template_folder=str(PROJECT_ROOT / "templates"),
            static_folder=str(PROJECT_ROOT / "static"),
        )
        self.app.secret_key = "payment-tests-only"
        self.app.config["TESTING"] = True
        self.app.register_blueprint(auth.bp)
        self.app.register_blueprint(payments.bp)
        self.app.add_url_rule("/", "home", lambda: "home")

    def _connect(self):
        connection = sqlite3.connect(database.DB_PATH)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _create_database(self):
        connection = self._connect()
        try:
            connection.executescript(database.SCHEMA)
            connection.executemany(
                """
                INSERT INTO users (id, name, email, password, role)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    (1, "Admin", "admin@example.test", "test", "admin"),
                    (2, "Student One", "one@example.test", "test", "student"),
                    (3, "Student Two", "two@example.test", "test", "student"),
                ),
            )
            connection.executemany(
                """
                INSERT INTO rooms
                    (id, room_number, room_type, capacity, occupied, fare, status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    (10, "101", "Single", 1, 1, 3000, "Full"),
                    (20, "202", "Double", 2, 1, 4500, "Available"),
                ),
            )
            connection.executemany(
                """
                INSERT INTO bookings (id, user_id, room_id, booking_date, status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    (1, 2, 10, "2026-12-01 09:00:00", "Approved"),
                    (2, 3, 20, "2026-12-02 09:00:00", "Approved"),
                ),
            )
            connection.commit()
        finally:
            connection.close()

    def _client_as(self, user_id=None, role=None):
        client = self.app.test_client()
        if user_id is not None:
            with client.session_transaction() as session:
                session["user_id"] = user_id
                session["role"] = role
                session["name"] = "Test User"
        return client

    def _reset_payments(self, rows=()):
        connection = self._connect()
        try:
            connection.execute("DELETE FROM payments")
            connection.executemany(
                """
                INSERT INTO payments
                    (user_id, room_id, month, fare, paid_amount, due_amount, payment_date, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            connection.commit()
        finally:
            connection.close()

    def _payment_rows(self):
        connection = self._connect()
        try:
            return connection.execute(
                """
                SELECT id, user_id, room_id, month, fare, paid_amount, due_amount, status
                FROM payments
                ORDER BY id
                """
            ).fetchall()
        finally:
            connection.close()

    def _post_payment(self, amount, month="2026-12", student_id="2"):
        return self._client_as(1, "admin").post(
            "/payments/add",
            data={
                "student_id": student_id,
                "amount": str(amount),
                "month": month,
            },
        )

    def _drop_table(self, table_name):
        connection = self._connect()
        try:
            connection.execute("DROP TABLE {}".format(table_name))
            connection.commit()
        finally:
            connection.close()

    def test_unauthenticated_admin_payment_list_is_blocked(self):
        response = self._client_as().get("/payments")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))

    def test_student_cannot_access_admin_payment_list(self):
        response = self._client_as(2, "student").get("/payments")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/"))

    def test_student_cannot_access_add_payment(self):
        response = self._client_as(2, "student").get("/payments/add")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/"))

    def test_admin_payment_list_shows_empty_state(self):
        response = self._client_as(1, "admin").get("/payments")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"No payment records", response.data)

    def test_admin_can_open_add_payment_form(self):
        response = self._client_as(1, "admin").get("/payments/add")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"one@example.test", response.data)

    def test_valid_payment_is_recorded(self):
        response = self._post_payment(1000)
        rows = self._payment_rows()

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/payments"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["user_id"], 2)
        self.assertEqual(rows[0]["room_id"], 10)
        self.assertEqual(rows[0]["paid_amount"], 1000)
        self.assertEqual(rows[0]["due_amount"], 2000)
        self.assertEqual(rows[0]["status"], "Partial")

    def test_nonexistent_student_id_is_rejected(self):
        response = self._post_payment(100, student_id="999")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"does not exist", response.data)
        self.assertEqual(self._payment_rows(), [])

    def test_zero_payment_is_rejected(self):
        response = self._post_payment(0)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"positive number", response.data)
        self.assertEqual(self._payment_rows(), [])

    def test_negative_payment_is_rejected(self):
        response = self._post_payment(-1)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"positive number", response.data)
        self.assertEqual(self._payment_rows(), [])

    def test_malformed_payment_amount_is_rejected(self):
        response = self._post_payment("not-a-number")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"positive number", response.data)
        self.assertEqual(self._payment_rows(), [])

    def test_repeated_payment_updates_existing_record(self):
        self._reset_payments(
            [(2, 10, "2026-12", 3000, 1000, 2000, "2026-12-10 10:00:00", "Partial")]
        )

        response = self._post_payment(1000)
        rows = self._payment_rows()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["paid_amount"], 2000)
        self.assertEqual(rows[0]["due_amount"], 1000)
        self.assertEqual(rows[0]["status"], "Partial")

    def test_status_changes_from_due_to_partial(self):
        self._reset_payments(
            [(2, 10, "2026-12", 3000, 0, 3000, "2026-12-01 00:00:00", "Due")]
        )

        self._post_payment(500)
        row = self._payment_rows()[0]

        self.assertEqual(row["paid_amount"], 500)
        self.assertEqual(row["due_amount"], 2500)
        self.assertEqual(row["status"], "Partial")

    def test_status_changes_from_partial_to_paid(self):
        self._reset_payments(
            [(2, 10, "2026-12", 3000, 2500, 500, "2026-12-01 00:00:00", "Partial")]
        )

        self._post_payment(500)
        row = self._payment_rows()[0]

        self.assertEqual(row["paid_amount"], 3000)
        self.assertEqual(row["due_amount"], 0)
        self.assertEqual(row["status"], "Paid")

    def test_overpayment_is_rejected_without_changing_record(self):
        original = (2, 10, "2026-12", 3000, 2800, 200, "2026-12-01 00:00:00", "Partial")
        self._reset_payments([original])

        response = self._post_payment(201)
        row = self._payment_rows()[0]

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"exceeds the remaining due amount", response.data)
        self.assertEqual(row["paid_amount"], 2800)
        self.assertEqual(row["due_amount"], 200)

    def test_student_sees_only_own_payment_records(self):
        self._reset_payments(
            [
                (2, 10, "2026-12", 3000, 1000, 2000, "2026-12-10", "Partial"),
                (3, 20, "2026-12", 4500, 2000, 2500, "2026-12-11", "Partial"),
            ]
        )

        response = self._client_as(2, "student").get("/payments/my")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b">101<", response.data)
        self.assertNotIn(b">202<", response.data)
        self.assertNotIn(b">4500.00<", response.data)

    def test_student_cannot_select_another_history_with_query_parameter(self):
        self._reset_payments(
            [
                (2, 10, "2026-12", 3000, 1000, 2000, "2026-12-10", "Partial"),
                (3, 20, "2026-12", 4500, 2000, 2500, "2026-12-11", "Partial"),
            ]
        )

        response = self._client_as(2, "student").get("/payments/my?user_id=3")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b">101<", response.data)
        self.assertNotIn(b">202<", response.data)

    def test_multiple_approved_bookings_are_rejected(self):
        connection = self._connect()
        try:
            connection.execute(
                """
                INSERT INTO bookings (user_id, room_id, booking_date, status)
                VALUES (?, ?, ?, ?)
                """,
                (2, 20, "2026-12-03", "Approved"),
            )
            connection.commit()
        finally:
            connection.close()

        response = self._post_payment(100)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"multiple approved bookings", response.data)
        self.assertEqual(self._payment_rows(), [])

    def test_invalid_payment_month_is_rejected(self):
        response = self._post_payment(100, month="2026-13")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"valid payment month", response.data)
        self.assertEqual(self._payment_rows(), [])

    def test_admin_list_displays_calculated_due_and_payment_details(self):
        self._reset_payments(
            [(2, 10, "2026-12", 3000, 1200, 999, "2026-12-10", "Partial")]
        )

        response = self._client_as(1, "admin").get("/payments")

        self.assertEqual(response.status_code, 200)
        for value in (b"Student One", b"one@example.test", b"101 (Single)", b"2026-12"):
            self.assertIn(value, response.data)
        self.assertIn(b">3000.00<", response.data)
        self.assertIn(b">1200.00<", response.data)
        self.assertIn(b">1800.00<", response.data)
        self.assertIn(b"Partial", response.data)

    def test_student_payment_page_shows_empty_state(self):
        response = self._client_as(2, "student").get("/payments/my")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"do not have any payment records", response.data)

    def test_add_payment_form_read_error_is_generic_and_logged(self):
        self._drop_table("bookings")

        with self.assertLogs(self.app.logger.name, level="ERROR"):
            response = self._client_as(1, "admin").get("/payments/add")

        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Student payment data could not be loaded", response.data)
        self.assertNotIn(b"no such table", response.data.lower())
        self.assertNotIn(b"Traceback", response.data)

    def test_admin_list_read_error_is_generic_and_logged(self):
        self._drop_table("payments")

        with self.assertLogs(self.app.logger.name, level="ERROR"):
            response = self._client_as(1, "admin").get("/payments")

        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Payment records could not be loaded", response.data)
        self.assertNotIn(b"no such table", response.data.lower())
        self.assertNotIn(b"Traceback", response.data)

    def test_student_history_read_error_is_generic_and_logged(self):
        self._drop_table("payments")

        with self.assertLogs(self.app.logger.name, level="ERROR"):
            response = self._client_as(2, "student").get("/payments/my")

        self.assertEqual(response.status_code, 503)
        self.assertIn(b"payment records could not be loaded", response.data)
        self.assertNotIn(b"no such table", response.data.lower())
        self.assertNotIn(b"Traceback", response.data)


if __name__ == "__main__":
    unittest.main()
