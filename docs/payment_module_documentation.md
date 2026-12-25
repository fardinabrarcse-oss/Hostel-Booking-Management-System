# Payment Management Module

## Overview

The Payment Management module records monthly room payments, tracks the remaining
balance, and provides students with a private view of their payment history. It
uses the existing Flask `payments` Blueprint, authentication decorators, SQLite
helpers, and shared `base.html` layout.

## Routes

| Method | URL | Access | Purpose |
|---|---|---|---|
| GET | `/payments` | Admin | List all payment records, student and room details, fare, total paid, due, date, and status. |
| GET | `/payments/add` | Admin | Show the payment form and students with exactly one approved room booking. |
| POST | `/payments/add` | Admin | Validate and record a payment transactionally. |
| GET | `/payments/my` | Student | Show only the signed-in student's payment records. |

## Database tables and relationships

The module uses the existing tables without schema changes:

- `users(id, name, email, role)` identifies students and administrators.
- `rooms(id, room_number, room_type, fare)` provides the monthly per-student fare.
- `bookings(id, user_id, room_id, booking_date, status)` links a student to a room.
- `payments(id, user_id, room_id, month, fare, paid_amount, due_amount, payment_date, status)` stores the month's fare snapshot and payment totals.

An eligible payment assignment is found through an `Approved` booking:
`bookings.user_id` identifies the student, and `bookings.room_id` identifies
the room whose `rooms.fare` applies. Since the schema does not enforce at most
one approved booking per student, payment entry rejects students with zero or
multiple approved bookings rather than guessing which room is current.

The schema also has no unique constraint on `(user_id, month)`. Payment entry
checks for duplicate existing records and rejects that inconsistent state.
Its `BEGIN IMMEDIATE` transaction serializes this module's read/modify/write
operation. Repeated requests update the existing record instead of inserting a
second record.

## Calculations and statuses

- Due amount is calculated as `fare - paid_amount`.
- A new payment uses the approved room's current `fare`.
- A repeated payment uses the existing payment's stored `fare` snapshot and
  requires its `room_id` to match the student's single approved booking.
- If no amount has been paid, the status is `Due`.
- If some but not all of the fare has been paid, the status is `Partial`.
- When paid amount equals the fare, the status is `Paid`.
- A payment that would make the total exceed the remaining due is rejected.
- Amounts must be positive and may have no more than two decimal places.

## Validation and security

- Admin endpoints use the existing `admin_required` decorator; the student
  endpoint uses `student_required`.
- The admin-submitted student ID is validated against `users` with `role =
  'student'` and must have exactly one approved booking.
- Student history uses `session["user_id"]` in a parameterized query; it does
  not accept a student identity from request parameters.
- SQL values use placeholders.
- Payment writes use the existing `get_db()` helper and a single SQLite
  transaction because `execute_db()` commits each statement independently.
- SQLite write failures are logged, rolled back, and reported with a generic
  flash message.
- SQLite read failures on the student selector and payment lists are logged and
  return a generic page with HTTP 503; SQLite details are not shown to users.

## Tests and results

Run the persistent suite from the repository root with:

```text
python -m unittest discover -s tests -v
```

All 23 payment tests passed using Flask's test client and a fresh isolated
temporary SQLite database per test, created from the project's schema. These
are real SQLite integration tests, not mocked database tests. The repository's
`hostel.db` is never used for test writes.

| # | Test | Result |
|---:|---|---|
| 1 | Unauthenticated access to the admin payment list is blocked | PASS |
| 2 | A student cannot access the admin payment list | PASS |
| 3 | A student cannot access Add Payment | PASS |
| 4 | An admin can access the payment list and its empty state | PASS |
| 5 | An admin can access the form and see an eligible student | PASS |
| 6 | A valid payment is recorded with the correct student, room, total, due, and status | PASS |
| 7 | A nonexistent student ID is rejected | PASS |
| 8 | A zero payment is rejected | PASS |
| 9 | A negative payment is rejected | PASS |
| 10 | A malformed payment amount is rejected | PASS |
| 11 | A repeated payment updates the existing monthly record | PASS |
| 12 | Status changes from Due to Partial | PASS |
| 13 | Status changes from Partial to Paid | PASS |
| 14 | An overpayment is rejected without changing the existing record | PASS |
| 15 | A student sees only their own payment records | PASS |
| 16 | A tampered `user_id` query parameter does not expose another student's history | PASS |
| 17 | Multiple approved bookings are rejected as ambiguous | PASS |
| 18 | An invalid payment month is rejected | PASS |
| 19 | The admin list displays student, room, month, fare, paid, calculated due, and status | PASS |
| 20 | The student payment page displays its empty state | PASS |
| 21 | A read failure in the student selector returns a generic logged error | PASS |
| 22 | A read failure in the Admin list returns a generic logged error | PASS |
| 23 | A read failure in the student history returns a generic logged error | PASS |

Python syntax validation and Jinja template parsing also passed, as did
`git diff --check`.

## Monetary precision limitation

The Payment form currently accepts no more than two decimal places. However,
the existing Room form parses `fare` as a Python `float` and only rejects
negative fares; its server-side validation does not enforce two decimal places.
A fare such as `3000.005` can therefore be accepted by the Room backend but
cannot be settled exactly through the Payment form, which rejects that amount
precision. Payment amounts are not silently rounded.

A safe policy needs approval from the Room module owner. One option is to
enforce a two-decimal maximum in Room fare validation and check existing fares
before adopting that policy. The other is a coordinated monetary-storage and
validation change so both fares and payments support the same precision. This
module does not change `rooms.py` or the database schema.

## Due-record creation recommendation

The Payment routes do not create a monthly record before a payment is made.
Consequently, a `Due` row must currently be created by another approved
workflow or existing data before it can be updated by a later payment.

The simplest future workflow is a separate, explicit Admin action to generate
monthly dues for students with exactly one approved booking. In one transaction
it would snapshot `room_id` and `rooms.fare`, insert `paid_amount = 0`,
`due_amount = fare`, and `status = 'Due'`, and skip records already created for
that student and month. To make this safely idempotent across callers, the
schema should enforce a unique `(user_id, month)` key after existing duplicate
records are resolved. The required `payment_date` field also needs a defined
meaning for an unpaid record (for example, the due-generation date), or the
schema should add a separate due-created date.

Automatic monthly initialization would additionally require a scheduler,
which the current Flask application does not provide. No due-generation route
or automatic job is implemented.

## Integration limitation

Actual payment entry depends on the Booking Approval workflow being available
in the integrated application. The inspected `origin/main` `bookings.py`
contains only its Blueprint and does not provide a booking approval route, so
approved booking rows must be created by that workflow before students appear
in the Admin payment form. The Payment module does not modify the Booking
module.
