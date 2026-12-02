from flask import Flask, render_template, request, Response, jsonify, redirect, session, send_from_directory

import sqlite3

import camera

from camera import generate_frames

from datetime import datetime


app = Flask(__name__)

app.secret_key = "driver-safety-secret-key"


# ---------------- DATABASE ----------------

def get_db():
    conn = sqlite3.connect("safety_monitor.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():

    conn = get_db()

    # Users table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            name TEXT NOT NULL,

            email TEXT UNIQUE NOT NULL,

            password TEXT NOT NULL
        )
    """)

    # Monitoring sessions table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER NOT NULL,

            date TEXT NOT NULL,

            duration TEXT NOT NULL,

            eye_alerts INTEGER DEFAULT 0,

            yawn_alerts INTEGER DEFAULT 0,

            average_score INTEGER DEFAULT 0,

            status TEXT DEFAULT 'Completed',

            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Drowsiness alerts table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS alerts (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER NOT NULL,

            session_id INTEGER NOT NULL,

            event_type TEXT NOT NULL,

            timestamp TEXT NOT NULL,

            ear REAL,

            mar REAL,

            image_path TEXT,

            FOREIGN KEY (user_id) REFERENCES users(id),

            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)

    conn.commit()
    conn.close()


init_db()


# ---------------- LOGIN ----------------

@app.route("/")
def login():

    return render_template("login.html")


@app.route("/login", methods=["POST"])
def login_user():

    email = request.form.get("email")

    password = request.form.get("password")

    conn = get_db()

    user = conn.execute(
        "SELECT * FROM users WHERE email = ? AND password = ?",
        (email, password)
    ).fetchone()

    conn.close()

    if user:

        session["user_id"] = user["id"]

        session["user_name"] = user["name"]

        session["user_email"] = user["email"]

        return redirect("/dashboard")

    return render_template(
    "login.html",
    error="Invalid email or password!"
)


# ---------------- REGISTER ----------------

@app.route("/register")
def register():

    return render_template("register.html")


@app.route("/register", methods=["POST"])
def register_user():

    name = request.form.get("name")

    email = request.form.get("email")

    password = request.form.get("password")

    if not name or not email or not password:

        return "Please fill all fields"

    conn = get_db()

    try:

        conn.execute(
            "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
            (name, email, password)
        )

        conn.commit()

        conn.close()

        return redirect("/")

    except sqlite3.IntegrityError:

        conn.close()

        return "Email already registered"


# ---------------- DASHBOARD ----------------

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:

        return redirect("/")

    conn = get_db()

    user_id = session["user_id"]

    # Total alerts
    total_alerts = conn.execute("""
        SELECT
            COALESCE(SUM(eye_alerts + yawn_alerts), 0)
        FROM sessions
        WHERE user_id = ?
    """, (user_id,)).fetchone()[0]


    # Total session time
    sessions = conn.execute("""
        SELECT duration
        FROM sessions
        WHERE user_id = ?
    """, (user_id,)).fetchall()

    total_seconds = 0

    for row in sessions:

        if row["duration"]:

            minutes, seconds = map(
                int,
                row["duration"].split(":")
            )

            total_seconds += (minutes * 60) + seconds


    # Convert total seconds to HH:MM:SS
    hours = total_seconds // 3600

    minutes = (total_seconds % 3600) // 60

    seconds = total_seconds % 60

    total_session_time = f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    print("TOTAL SECONDS:", total_seconds)

    print("TOTAL SESSION TIME:", total_session_time)


    # Recent alerts
    recent_alerts = conn.execute("""
        SELECT *
        FROM alerts
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 4
    """, (user_id,)).fetchall()


    # Graph data
    graph_data = conn.execute("""
        SELECT
            id,
            eye_alerts,
            yawn_alerts
        FROM sessions
        WHERE user_id = ?
        ORDER BY id ASC
        LIMIT 10
    """, (user_id,)).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",

        user_name=session["user_name"],

        total_alerts=total_alerts,

        total_session_time=total_session_time,

        recent_alerts=[dict(alert) for alert in recent_alerts],

        graph_data=[dict(row) for row in graph_data]
    )


# ---------------- MONITOR ----------------

@app.route("/monitor")
def monitor():

    if "user_id" not in session:

        return redirect("/")

    return render_template(
        "monitor.html",

        user_name=session["user_name"]
    )


# ---------------- HISTORY ----------------

@app.route("/history")
def history():

    if "user_id" not in session:

        return redirect("/")

    conn = get_db()

    sessions = conn.execute("""
        SELECT *
        FROM sessions
        WHERE user_id = ?
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()


    alerts = conn.execute("""
        SELECT *
        FROM alerts
        WHERE user_id = ?
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()

    conn.close()

    alerts = [dict(alert) for alert in alerts]

    return render_template(
        "history.html",

        sessions=sessions,

        alerts=[dict(alert) for alert in alerts],

        user_name=session["user_name"]
    )


# ---------------- PROFILE ----------------

@app.route("/profile")
def profile():

    if "user_id" not in session:

        return redirect("/")

    return render_template(
        "profile.html",

        user_name=session["user_name"],

        user_email=session["user_email"]
    )


# ---------------- UPDATE PROFILE ----------------

@app.route("/update-profile", methods=["POST"])
def update_profile():

    if "user_id" not in session:

        return redirect("/")

    name = request.form.get("name", "").strip()

    email = request.form.get("email", "").strip()


    if not name or not email:

        return redirect("/profile")


    conn = get_db()

    try:

        conn.execute(
            """
            UPDATE users
            SET name = ?, email = ?
            WHERE id = ?
            """,
            (
                name,
                email,
                session["user_id"]
            )
        )

        conn.commit()


        # Update current session
        session["user_name"] = name

        session["user_email"] = email


    except sqlite3.IntegrityError:

        conn.close()

        return "Email already registered"


    conn.close()

    return redirect("/profile")


# ---------------- EVIDENCE IMAGES ----------------

@app.route("/evidence/<path:filename>")
def evidence_file(filename):

    return send_from_directory(
        "evidence",
        filename
    )


# ---------------- VIDEO ----------------

@app.route("/video_feed")
def video_feed():

    return Response(
        generate_frames(),

        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


# ---------------- STATUS ----------------

@app.route("/status")
def status():

    print(
        "STATUS CHECK:",
        camera.current_status,

        "MONITORING:",
        camera.monitoring_active
    )

    return jsonify({

        "status": camera.current_status,

        "ear": round(camera.current_ear, 2),

        "mar": round(camera.current_mar, 2),

        "combined_alert_count": camera.combined_alert_count
    })


# ---------------- START MONITORING ----------------

@app.route("/start")
def start_monitoring():

    camera.score_values = []

    camera.pending_alerts = []

    camera.combined_alert_count = 0

    camera.monitoring_active = True

    camera.session_start_time = datetime.now()

    return jsonify({

        "message": "Monitoring started"
    })


# ---------------- STOP MONITORING ----------------

@app.route("/stop")
def stop_monitoring():

    camera.monitoring_active = False

    if hasattr(camera, "session_start_time"):

        duration = datetime.now() - camera.session_start_time

        total_seconds = int(duration.total_seconds())

        minutes = total_seconds // 60

        seconds = total_seconds % 60


        # Calculate average score
        if camera.score_values:

            score = sum(camera.score_values) / len(
                camera.score_values
            )

        else:

            score = 0

        score = round(score)


        # ---------------- SAVE SESSION ----------------

        conn = get_db()

        cursor = conn.execute("""
            INSERT INTO sessions
            (
                user_id,
                date,
                duration,
                eye_alerts,
                yawn_alerts,
                average_score,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (

            session["user_id"],

            datetime.now().strftime(
                "%d %b %Y"
            ),

            f"{minutes:02d}:{seconds:02d}",

            camera.eye_alert_count,

            camera.yawn_alert_count,

            score,

            "Completed"
        ))


        # Get the newly created session ID
        session_id = cursor.lastrowid


        # ---------------- SAVE ALERT EVIDENCE ----------------

        for alert in camera.pending_alerts:

            conn.execute("""
                INSERT INTO alerts
                (
                    user_id,
                    session_id,
                    event_type,
                    timestamp,
                    ear,
                    mar,
                    image_path
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (

                session["user_id"],

                session_id,

                alert["event_type"],

                alert["timestamp"],

                alert["ear"],

                alert["mar"],

                alert["image_path"]
            ))


        conn.commit()

        conn.close()


        # ---------------- RESET SESSION ----------------

        camera.session_start_time = None

        camera.eye_alert_count = 0

        camera.yawn_alert_count = 0

        camera.combined_alert_count = 0

        camera.score_values = []

        camera.pending_alerts = []


    camera.current_status = "READY"

    camera.current_ear = 0.0

    camera.current_mar = 0.0

    return jsonify({

        "message": "Monitoring stopped"
    })


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/")


# ---------------- RUN APP ----------------

if __name__ == "__main__":

    app.run(
        debug=True,
        use_reloader=False
    )