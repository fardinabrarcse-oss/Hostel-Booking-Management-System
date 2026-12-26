# Eastern University Hostel Booking Management

A web-based Hostel Booking Management System for **Eastern University**. It manages hostel rooms and bed availability, room booking requests, monthly payments and dues, student complaints and a notice board. The admin manages the hostel; students register with their Student ID and department, look for free rooms, request a booking, track their payments, submit complaints and read notices.

**Course:** Software Engineering Lab, Department of CSE, Eastern University
**Instructor:** Nishat Tasnim Sithy

## Team Members

| Name | Student ID | Modules |
|---|---|---|
| Fardin Abrar (Team lead) | 241400053 | Authentication and student profile, Room Management, Room Vacancy, Dashboards, Home page and site design |
| A.K. MD. Shakil Hossain | 241400043 | Room Booking (request, approve, reject), Payment |
| Afroza Binte Ansarul | 241400042 | Complaint, Notice Board |

## Technologies and Tools

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, Jinja2 templates |
| Backend | Python 3, Flask (Werkzeug for password hashing) |
| Database | SQLite (through Python's `sqlite3`) |
| Version control | Git and GitHub (feature branches, pull requests, code review) |
| Editor | Visual Studio Code |

## How to Install and Run

These steps are for Windows (PowerShell). Python 3.9 or newer and Git must be installed.

1. Clone the repository and open the folder:
   ```powershell
   git clone https://github.com/fardinabrarcse-oss/Hostel-Booking-Management-System.git
   cd Hostel-Booking-Management-System
   ```
2. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```
   The prompt must now start with `(venv)`. If PowerShell says that running scripts is disabled, run this once and activate again:
   ```powershell
   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
   ```
   On Linux or macOS use `source venv/bin/activate` instead.
3. Install the requirements:
   ```powershell
   pip install -r requirements.txt
   ```
4. Start the application:
   ```powershell
   python app.py
   ```
   The database file `hostel.db` is created automatically on the first run, together with the admin account and six sample rooms. No other configuration is needed.
5. Open **http://127.0.0.1:5000** in the browser. The Home page opens.

### Login details

| Role | How to log in |
|---|---|
| Admin | Email `admin@hostel.com`, password `admin123` |
| Student | Click **Register**, enter name, Student ID, department, email and a password (at least 6 characters), then log in. The university is always Eastern University. |

To reset all data, stop the application, delete `hostel.db` and start it again.

## Implemented Features

| Module | What it does |
|---|---|
| Home page and design | A Home page for visitors with Login and Register buttons. The site name "Eastern University Hostel Booking Management" appears in the menu, the page title and the footer, and every page uses the same background. |
| Authentication | Student registration (name, Student ID, department, email, password) with the university fixed to Eastern University, login and logout. Passwords are stored as hashes. Pages are protected by role (admin or student). A Student ID cannot be used twice. |
| Student profile | A student can view and update the Student ID and department. A profile must be complete before a booking can be requested. |
| Room Management | The admin adds, edits and deletes rooms (number, type, capacity, monthly fare). A room that has bookings or payments cannot be deleted. |
| Room Vacancy | Available beds = capacity - occupied. A room becomes **Full** automatically when no bed is left. Students see only rooms with a free bed and can filter them by type. |
| Room Booking | A student requests a room (status **Pending**). Only one Pending or Approved booking is allowed per student, and a full room cannot be booked. The admin sees the student's name, Student ID and department and approves or rejects the request. Approving adds one to the occupied beds of the room. |
| Payment | The admin records a payment for a student with an approved booking. Due = fare - paid. Status is **Due**, **Partial** or **Paid**. Students see their own payments and total due. |
| Complaint | A student submits a complaint. The admin changes its status: **Pending**, **In Progress**, **Solved**. Students see the current status of their own complaints. |
| Notice Board | The admin posts and deletes notices. Everyone can read them, newest first. |
| Dashboards | The admin sees totals (students, rooms, available and full rooms, pending bookings, payment collected and due, pending complaints). A student sees his or her own room, booking status, payment status, due amount, complaints and notices. |

### Business rules

- A booking needs at least one free bed, a complete student profile, and the student must not have another Pending or Approved booking.
- An approval is checked again against the free beds, so two students cannot take the last bed.
- A student can only see his or her own bookings, payments and complaints. Management pages are for the admin only.
- The room fare is the monthly fare of one student.

## Project Structure

```
Hostel-Booking-Management-System/
├── app.py            starts the Flask app, joins all modules, home page route
├── database.py       table definitions, admin account, sample rooms, query helpers
├── auth.py           register, login, logout, student profile, role checks
├── rooms.py          room management and room vacancy
├── bookings.py       booking requests, approval and rejection
├── payments.py       payments, due amount and status
├── complaints.py     complaints and their status
├── notices.py        notice board
├── dashboard.py      admin and student dashboards
├── templates/        HTML pages (Jinja2)
├── static/           style.css
├── docs/             project report and diagrams
├── screenshots/      images used in this README
├── requirements.txt  Python packages
└── README.md
```

Every module is a Flask Blueprint in its own file, so each team member works on separate files and merges through pull requests.

## Screenshots

| Page | Screenshot |
|---|---|
| Home | ![Home](screenshots/home.png) |
| Register | ![Register](screenshots/register.png) |
| Login | ![Login](screenshots/login.png) |
| Student profile | ![Profile](screenshots/profile.png) |
| Admin dashboard | ![Admin dashboard](screenshots/admin_dashboard.png) |
| Student dashboard | ![Student dashboard](screenshots/student_dashboard.png) |
| Room management | ![Rooms](screenshots/rooms.png) |
| Available rooms (student) | ![Available rooms](screenshots/available_rooms.png) |
| Booking requests (admin) | ![Bookings](screenshots/bookings_admin.png) |
| My bookings (student) | ![My bookings](screenshots/my_bookings.png) |
| Payments (admin) | ![Payments](screenshots/payments_admin.png) |
| My payments (student) | ![My payments](screenshots/my_payments.png) |
| Complaints | ![Complaints](screenshots/complaints.png) |
| Notice board | ![Notices](screenshots/notices.png) |

## Video Demonstration

<!-- TODO: put the video link here before submission -->
Demo video: _link to be added_

## Documentation

The project proposal and report, with the use case diagram, activity diagrams and E-R diagram, are in the `docs/` folder.

## Limitations

- No online payment gateway. The admin records payments by hand.
- No email or SMS notifications. A student sees a changed complaint or booking status after logging in.
- A student profile contains name, email, Student ID and department only.
- One hostel only, web version only.

## Version Control

The `main` branch always holds the working version. Every module was developed on its own feature branch (for example `feature/auth`, `feature/rooms`, `feature/booking`, `feature/complaint`, `feature/notice`, `feature/dashboard`) and merged into `main` through a pull request. The commit history and the Contributors page show each member's work.