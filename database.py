# database.py
# কাজ: SQLite database-এর connection, table তৈরি, admin account ও sample room বানানো।
# এই ফাইল সরাসরি চালানো যায়:  python database.py

import os
import sqlite3
from werkzeug.security import generate_password_hash

# database ফাইলের জায়গা (টেস্টের জন্য environment variable দিয়ে বদলানো যায়)
DB_PATH = os.environ.get(
    "HOSTEL_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "hostel.db")
)


def get_db():
    """নতুন database connection খোলে।"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row          # row-কে column নাম দিয়ে পড়া যায় (row["name"])
    conn.execute("PRAGMA foreign_keys = ON")  # foreign key নিয়ম চালু
    return conn


def query_db(sql, args=(), one=False):
    """SELECT চালায়। one=True হলে একটা row (বা None), নাহলে সব row-এর list।"""
    conn = get_db()
    try:
        rows = conn.execute(sql, args).fetchall()
    finally:
        conn.close()
    if one:
        return rows[0] if rows else None
    return rows


def execute_db(sql, args=()):
    """INSERT / UPDATE / DELETE চালিয়ে save করে। নতুন row-এর id ফেরত দেয়।"""
    conn = get_db()
    try:
        cur = conn.execute(sql, args)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name     TEXT NOT NULL,
    email    TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,                -- hash করা password
    role     TEXT NOT NULL DEFAULT 'student',  -- 'admin' বা 'student'
    student_id_no TEXT NOT NULL DEFAULT '',    -- বিশ্ববিদ্যালয়ের Student ID
    department    TEXT NOT NULL DEFAULT ''     -- বিভাগ (যেমন CSE)
);

CREATE TABLE IF NOT EXISTS rooms (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    room_number TEXT NOT NULL UNIQUE,
    room_type   TEXT NOT NULL,             -- Single / Double / Triple
    capacity    INTEGER NOT NULL,          -- মোট bed
    occupied    INTEGER NOT NULL DEFAULT 0,-- নেওয়া bed
    fare        REAL NOT NULL,             -- প্রতি student-এর মাসিক ভাড়া
    status      TEXT NOT NULL DEFAULT 'Available'  -- Available / Full
);

CREATE TABLE IF NOT EXISTS bookings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    room_id      INTEGER NOT NULL,
    booking_date TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'Pending',  -- Pending / Approved / Rejected
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (room_id) REFERENCES rooms(id)
);

CREATE TABLE IF NOT EXISTS payments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    room_id      INTEGER NOT NULL,
    month        TEXT NOT NULL,            -- যেমন 2026-12
    fare         REAL NOT NULL,            -- ওই মাসের ভাড়ার কপি
    paid_amount  REAL NOT NULL DEFAULT 0,
    due_amount   REAL NOT NULL,            -- fare - paid_amount
    payment_date TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'Due',  -- Due / Partial / Paid
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (room_id) REFERENCES rooms(id)
);

CREATE TABLE IF NOT EXISTS complaints (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    title       TEXT NOT NULL,
    description TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'Pending',  -- Pending / In Progress / Solved
    created_at  TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS notices (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    content     TEXT NOT NULL,
    posted_date TEXT NOT NULL
);
"""

# (room_number, room_type, capacity, fare)
SAMPLE_ROOMS = [
    ("101", "Single", 1, 6000),
    ("102", "Double", 2, 4500),
    ("103", "Double", 2, 4500),
    ("201", "Triple", 3, 3500),
    ("202", "Triple", 3, 3500),
    ("203", "Single", 1, 6000),
]

# পুরোনো hostel.db-তে যে column নেই, সেগুলো নিজে থেকে যোগ হবে (database মুছতে হবে না)
NEW_USER_COLUMNS = {
    "student_id_no": "TEXT NOT NULL DEFAULT ''",
    "department": "TEXT NOT NULL DEFAULT ''",
}


def add_missing_columns(conn):
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(users)")}
    for column, definition in NEW_USER_COLUMNS.items():
        if column not in existing:
            conn.execute("ALTER TABLE users ADD COLUMN " + column + " " + definition)
    
def init_db():
    """table বানায়; admin ও sample room না থাকলে যোগ করে।"""
    conn = get_db()
    try:
        conn.executescript(SCHEMA)
                conn.executescript(SCHEMA)
        add_missing_columns(conn)

        if conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, 'admin')",
                ("Admin", "admin@hostel.com", generate_password_hash("admin123")),
            )

        if conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO rooms (room_number, room_type, capacity, fare) VALUES (?, ?, ?, ?)",
                SAMPLE_ROOMS,
            )
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    print("Database ready:", DB_PATH)
    print("Admin login -> email: admin@hostel.com  password: admin123")