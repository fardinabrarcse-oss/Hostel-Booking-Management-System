# Shakil's Booking and Payment Module Documentation

**Project:** Hostel Booking Management System\
**Module Owner:** A.K. MD. Shakil Hossain\
**Stack:** Python Flask, SQLite, HTML, CSS, Jinja2

## 1. Booking Activity Diagram

```mermaid
flowchart TD
    A([Start]) --> B[Student logs in]
    B --> C[Opens available rooms and selects a room]
    C --> D{Room exists and has a free bed?}
    D -- No --> E[Show unavailable message]
    E --> Z([End])
    D -- Yes --> F{Student has Pending or Approved booking?}
    F -- Yes --> G[Block request and show warning]
    G --> Z
    F -- No --> H[Create booking with Pending status]
    H --> I[Student views My Bookings]
    I --> J[Admin opens booking requests]
    J --> K{Admin decision}
    K -- Reject --> L[Set status to Rejected]
    L --> M[Do not change room occupancy]
    M --> Z
    K -- Approve --> N{Room still has a free bed?}
    N -- No --> O[Keep Pending; show full-room message]
    O --> Z
    N -- Yes --> P{Student already has another Approved booking?}
    P -- Yes --> Q[Keep this booking Pending; show warning]
    Q --> Z
    P -- No --> R[Increase room occupied by 1]
    R --> S{Occupied reaches capacity?}
    S -- Yes --> T[Set room status to Full]
    S -- No --> U[Keep room status Available]
    T --> V[Set booking status to Approved]
    U --> V
    V --> W[Student views Approved status]
    W --> Z
```

### Booking business rules
1. Only a logged-in student can request a booking.
2. The room must exist and have at least one free bed.
3. A student cannot request another room while having a Pending or Approved booking.
4. A new booking starts with `Pending` status.
5. Only an Admin can approve or reject.
6. Approval requires a free bed and no other Approved booking for that student.
7. Successful approval increases `rooms.occupied` by exactly 1.
8. Room status becomes `Full` when occupied reaches capacity; otherwise `Available`.
9. Rejection sets status to `Rejected` and does not change occupancy.
10. Approval uses a database transaction to prevent overbooking and partial updates.

## 2. Payment Activity Diagram

```mermaid
flowchart TD
    A([Start]) --> B[Admin logs in]
    B --> C[Opens Add Payment]
    C --> D[Selects student]
    D --> E{Student has exactly one Approved booking?}
    E -- No --> F[Reject entry and show validation message]
    F --> Z([End])
    E -- Yes --> G[Load approved room and monthly fare]
    G --> H[Select payment month and enter amount]
    H --> I{Amount is valid and greater than zero?}
    I -- No --> J[Show validation error]
    J --> Z
    I -- Yes --> K{Existing payment for this student and month?}
    K -- No --> L[Use approved room fare]
    K -- Yes --> M[Load existing payment and fare]
    L --> N[Calculate new total paid]
    M --> N
    N --> O{New total paid exceeds fare?}
    O -- Yes --> P[Reject overpayment]
    P --> Z
    O -- No --> Q[Calculate due = fare - total paid]
    Q --> R{Due equals zero?}
    R -- Yes --> S[Set status to Paid]
    R -- No --> T{Has any amount been paid?}
    T -- Yes --> U[Set status to Partial]
    T -- No --> V[Set status to Due]
    S --> W[Save or update payment record]
    U --> W
    V --> W
    W --> X[Student views own payment history]
    X --> Z
```

### Payment business rules
1. Only an Admin can create or update payment records.
2. Payment entry requires exactly one Approved booking for the student.
3. The approved room's monthly fare is used as the total fare.
4. `due_amount = fare - paid_amount`.
5. Status is `Due` when nothing is paid, `Partial` when some amount remains due, and `Paid` when due is zero.
6. A repeated payment for the same student and month is added to the existing record.
7. Payment cannot exceed the fare.
8. A student can view only their own payment history.
9. Payment writes use a database transaction.
10. This is Admin-entered payment record management, not direct bKash, Nagad, card, or online-gateway processing.

### Pending team decisions
- The current workflow does not automatically create a `Due` record for a month with no payment. The team/teacher should decide whether monthly due records are created manually, automatically, or only when a payment is first entered.
- Room fare precision should be consistent between Room Management and Payment validation. Confirm accepted decimal precision before changing shared code.

## 3. Booking Test List

| ID | Test scenario | Expected result |
|---|---|---|
| BKG-01 | Student requests an existing room with a free bed and has no active booking | Booking created as `Pending` |
| BKG-02 | Student requests a nonexistent room | Request rejected; room-not-found message |
| BKG-03 | Student requests a full room | Request rejected; no booking created |
| BKG-04 | Student already has a Pending booking and requests another | Second request blocked |
| BKG-05 | Student already has an Approved booking and requests another | New request blocked |
| BKG-06 | Student opens My Bookings | Only own bookings displayed |
| BKG-07 | Admin opens booking management | Booking list displayed |
| BKG-08 | Student opens Admin booking page | Access denied or redirected |
| BKG-09 | Admin approves Pending booking with available capacity | Status becomes `Approved`; occupied increases by 1 |
| BKG-10 | Approval fills the last bed | Occupied reaches capacity; room becomes `Full` |
| BKG-11 | Admin approves booking for a full room | Approval refused; booking remains Pending; occupancy unchanged |
| BKG-12 | Admin rejects a Pending booking | Status becomes `Rejected`; occupancy unchanged |
| BKG-13 | Admin approves an already Approved or Rejected booking | Action refused; occupancy unchanged |
| BKG-14 | Admin rejects an already Approved or Rejected booking | Action refused; occupancy unchanged |
| BKG-15 | Two approvals compete for the final bed | At most one is approved; no overbooking |
| BKG-16 | Database error occurs during approval | Transaction rolls back; booking and occupancy unchanged |
| BKG-17 | Student has two Pending bookings from legacy/manual data; Admin approves both sequentially | First can be Approved; second remains Pending and its room occupancy does not increase |

## 4. Payment Test List

| ID | Test scenario | Expected result |
|---|---|---|
| PAY-01 | Admin opens payment list | Payment records displayed |
| PAY-02 | Admin opens Add Payment | Eligible students with an Approved booking are available |
| PAY-03 | Student opens Admin payment page | Access denied or redirected |
| PAY-04 | Student opens My Payments | Only own payment records displayed |
| PAY-05 | Admin records valid payment for student with one Approved booking | Payment saved |
| PAY-06 | Student has no Approved booking | Payment entry rejected |
| PAY-07 | Student has multiple Approved bookings due to inconsistent/legacy data | Entry rejected rather than guessing a room |
| PAY-08 | Admin enters zero or negative amount | Validation error; no payment saved |
| PAY-09 | Admin enters malformed/non-numeric amount | Validation error; no payment saved |
| PAY-10 | Amount is less than monthly fare | Due calculated correctly; status `Partial` |
| PAY-11 | Amount equals monthly fare | Due is zero; status `Paid` |
| PAY-12 | Amount exceeds remaining payable amount | Overpayment rejected |
| PAY-13 | Admin records another payment for same student and month | Amount added to existing record |
| PAY-14 | Repeated payment makes total paid equal to fare | Existing record updated; status `Paid` |
| PAY-15 | Existing student/month payment is linked to a different room | Entry rejected |
| PAY-16 | Database write fails | Transaction rolls back; no partial update |
| PAY-17 | Payment list/history encounters a database read error | Controlled error handling; raw database details not exposed |
| PAY-18 | Student attempts to view another student's payment | Only logged-in student's records returned |

## 5. Test Evidence and Scope Notes

- The persistent Payment automated test suite was reported as **23 passing tests**.
- A separate isolated Booking-to-Payment integration check passed: approving a booking made the student eligible for payment entry; payment entry and student history worked; a subsequent booking for the same student remained Pending without increasing occupancy.
- Booking approval checks covered capacity validation, duplicate approval prevention, concurrent approval for the final bed, and transaction rollback.
- Tests used isolated temporary SQLite databases, not the live/project database.
- These diagrams describe the implemented workflow. They do not describe an external payment gateway.
