# app.py
# কাজ: Flask app চালু করা এবং সব module (blueprint) জোড়া লাগানো।
# চালানোর নিয়ম:  python app.py   (তারপর browser-এ http://127.0.0.1:5000)

from flask import Flask, render_template, redirect, url_for, session

from database import init_db, query_db
import auth, rooms, bookings, payments, complaints, notices, dashboard

# সাইটের নাম এক জায়গায় রাখা: বদলাতে হলে শুধু এখানে
UNIVERSITY = "Eastern University"
SITE_NAME = UNIVERSITY + " Hostel Booking Management"

app = Flask(__name__)
app.secret_key = "change-this-secret-key"   # session ঠিক রাখতে লাগে

# প্রতিটা module-এর নিজের blueprint আছে
for module in (auth, rooms, bookings, payments, complaints, notices, dashboard):
    app.register_blueprint(module.bp)

init_db()   # table, admin account ও sample room তৈরি (না থাকলে)


@app.context_processor
def inject_site_names():
    """UNIVERSITY ও SITE_NAME সব HTML পেজে ব্যবহার করা যাবে ({{ SITE_NAME }})।"""
    return {"UNIVERSITY": UNIVERSITY, "SITE_NAME": SITE_NAME}


@app.route("/")
def home():
    # login না থাকলে Home page (স্বাগতম পেজ)
    if "user_id" not in session:
        return render_template("home.html")
    # dashboard পেজ তৈরি হয়ে গেলে সেখানে পাঠাবে
    if "dashboard.index" in app.view_functions:
        return redirect(url_for("dashboard.index"))
    # এখনো dashboard নেই, তাই সাময়িক welcome পেজ
    rooms_list = query_db("SELECT * FROM rooms ORDER BY room_number")
    return render_template("index.html", rooms=rooms_list)


if __name__ == "__main__":
    app.run(debug=True)