from flask import Flask, jsonify, Response, request
from backend.app.camera_stream import generate_frames, set_mode, stop_camera
import json
import os
from datetime import datetime,date, timedelta
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(
    __name__,
    static_folder="../../frontend",
    static_url_path=""
)

# ==========================
# GLOBAL STATE
# ==========================

USERS_FILE = os.path.join(os.path.dirname(__file__), "users.json")

# ==========================
# HELPERS (JSON STORAGE)
# ==========================

def read_users():
    if not os.path.exists(USERS_FILE):
        return {"users": []}
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def write_users(data):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

# ==========================
# FRONTEND ROUTE
# ==========================

@app.route("/")
def index():
    return app.send_static_file("index.html")

# ==========================
# CAMERA / DETECTION ROUTES
# ==========================
@app.route("/set_mode", methods=["POST"])
def set_mode_api():
    mode = request.json.get("mode")
    stop_camera()
    set_mode(mode)

    if mode == "onscreen":
        users_data = read_users()
        if users_data["users"]:
            user = users_data["users"][0]
            sessions = user.setdefault("sessions", [])

            # ✅ CREATE NEW SESSION ONLY IF LAST SESSION IS CLOSED
            if not sessions or sessions[-1].get("end_datetime") is not None:
                today_str = datetime.now().date().isoformat()
                streak_days = user.get("streak", {}).get("streak_days", [])

                sessions.append({
                    "start_datetime": datetime.now().isoformat(),
                    "end_datetime": None,
                    "total_session_time": None,

                    # focus / distraction data (unchanged)
                    "total_focus_time": 0,
                    "total_distracted_time": 0,
                    "distraction_active": False,
                    "distraction_started_at": None,

                    # 🔥 KEY LINE
                    "streak_completed": today_str in streak_days,

                    # other
                    "distraction_count": 0,
                    "task_completed": False,
                    "credit_score": 100
                })

            write_users(users_data)

    return jsonify({"mode": mode})

@app.route("/stop", methods=["POST"])
def stop():
    stop_camera()
    users_data = read_users()

    if users_data["users"] and users_data["users"][0].get("sessions"):
        session = users_data["users"][0]["sessions"][-1]
        
        # ⏹️ close distraction if active
        if session.get("distraction_active"):
            now = datetime.now().timestamp()
            elapsed = now - session["distraction_started_at"]
            session["total_distracted_time"] += elapsed
            session["distraction_active"] = False
            session["distraction_started_at"] = None

        session["end_datetime"] = datetime.now().isoformat()

        start = datetime.fromisoformat(session["start_datetime"])
        end = datetime.fromisoformat(session["end_datetime"])
        session["total_session_time"] = int((end - start).total_seconds())

        d = session.get("distraction_count", 0)
        session["credit_score"] = max(0, 100 - (d * 10))
        session["total_focus_time"] = max(
    0,
    session["total_session_time"] - int(session["total_distracted_time"])
)

        write_users(users_data)

    return jsonify({"status": "stopped"})

@app.route("/video_feed")
def video_feed():
    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )

@app.route("/siren_status")
def siren_status():
    return jsonify({"siren_played": siren_played})

@app.route("/reset_siren", methods=["POST"])
def reset_siren():
    global siren_played
    siren_played = False
    return jsonify({"ok": True})


# ==========================
# 🔥 FOCUS TRACKING (FINAL)
# ==========================
@app.route("/api/session/focus", methods=["POST"])
def update_focus():
    data = request.json
    is_focused = data.get("focused")

    users_data = read_users()
    user = users_data["users"][0]
    session = user["sessions"][-1]

    now = datetime.now().timestamp()

    # CASE 1: user becomes distracted → start timer
    if not is_focused and not session["distraction_active"]:
        session["distraction_active"] = True
        session["distraction_started_at"] = now
        session["distraction_count"] += 1
        session["credit_score"] = max(
            0, 100 - session["distraction_count"] * 10
        )

    # CASE 2: user refocuses → stop distraction timer
    elif is_focused and session["distraction_active"]:
        elapsed = now - session["distraction_started_at"]
        session["total_distracted_time"] += elapsed
        session["distraction_active"] = False
        session["distraction_started_at"] = None

    write_users(users_data)

    return jsonify({"ok": True})

# ==========================
# AUTH: SIGNUP (HASHED PASSWORD)
# ==========================

@app.route("/api/signup", methods=["POST"])
def signup():
    data = request.json
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    if not name or not email or not password:
        return jsonify({"error": "All fields are required"}), 400

    users_data = read_users()

    for user in users_data["users"]:
        if user["email"] == email:
            return jsonify({"error": "User already exists"}), 400

    hashed_password = generate_password_hash(password)

    users_data["users"].append({
        "id": len(users_data["users"]) + 1,
        "name": name,
        "email": email,
        "password": hashed_password,
        "sessions": [],
        "streak": {
            "current": 0,
            "total": 0, 
            "last_streak_date": None,
            "streak_days": []
        },
        "badges": []
    })
    write_users(users_data)

    return jsonify({"message": "Signup successful"})

# ==========================
# AUTH: LOGIN (HASH CHECK)
# ==========================

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    email = data.get("email")
    password = data.get("password")

    users_data = read_users()

    for user in users_data["users"]:
        if user["email"] == email and check_password_hash(user["password"], password):
            return jsonify({
                "message": "Login successful",
                "user": {
                    "id": user["id"],
                    "name": user["name"],
                    "email": user["email"]
                }
            })

    return jsonify({"error": "Invalid email or password"}), 401

# ==========================
# TASK COMPLETION (SESSION UPDATE)
# ==========================

@app.route("/api/session/task_complete", methods=["POST"])
def task_complete():
    data = request.json
    task_duration = data.get("task_duration")
    completion_time = data.get("completion_time")

    users_data = read_users()
    if not users_data["users"]:
        return jsonify({"error": "No user found"}), 400

    user = users_data["users"][0]

    # 🔒 Ensure session exists
    if "sessions" not in user or not user["sessions"]:
        user["sessions"] = [{
            "start_datetime": completion_time,
            "end_datetime": None,
            "total_session_time": None,
            "total_focus_time": 0,
            "distraction_count": 0,
            "task_completed": False,
            "streak_completed": False,
            "credit_score": 100
        }]

    session = user["sessions"][-1]

    session["task_completed"] = True
    session["task_duration"] = task_duration
    session["task_completed_time"] = completion_time

    write_users(users_data)

    return jsonify({"ok": True})

# ==========================
# DASHBOARD
# ==========================
@app.route("/api/dashboard")
def dashboard():
    users_data = read_users()

    if not users_data["users"]:
        return jsonify({
            "performance": 0,
            "credit_score": 0,
            "total_focus": 0,
            "streak": 0,
            "total_streak": 0
        })

    user = users_data["users"][0]
    sessions = user.get("sessions", [])

    # 🔥 FORCE sessions to be a list (never None / broken)
    if not isinstance(sessions, list):
        sessions = []

    # 1️⃣ PERFORMANCE → total sessions opened
    performance = len(sessions)

    # 2️⃣ CREDIT SCORE → average credit score
    credit_scores = [
        s.get("credit_score", 100)
        for s in sessions
        if s.get("credit_score") is not None
    ]

    avg_credit_score = round(
        sum(credit_scores) / len(credit_scores), 2
    ) if credit_scores else 0

    # 3️⃣ TOTAL FOCUS → only completed sessions
    total_focus = int(sum(
        s.get("total_focus_time", 0)
        for s in sessions
    ))


    # 4️⃣ STREAK → LIVE calculation from streak_days
    streak_data = user.get("streak", {})
    streak_days = sorted(streak_data.get("streak_days", []))

    current_streak = 0
    if streak_days:
        current_streak = 1
        prev_date = datetime.fromisoformat(streak_days[-1]).date()

        for d in reversed(streak_days[:-1]):
            d_date = datetime.fromisoformat(d).date()
            if prev_date - d_date == timedelta(days=1):
                current_streak += 1
                prev_date = d_date
            else:
                break

    total_streak = max(streak_data.get("total", 0), len(streak_days))

    return jsonify({
        "performance": performance,
        "credit_score": avg_credit_score,
        "total_focus": total_focus,
        "streak": current_streak,
        "total_streak": total_streak   # 🔥 ADD
    })

# ==========================
# SESSION: DISTRACTION
# ==========================
@app.route("/api/streak", methods=["GET"])
def get_streak():
    users_data = read_users()

    if not users_data["users"]:
        return jsonify({
            "current": 0,
            "total": 0,
            "streak_days": []
        })

    user = users_data["users"][0]
    streak = user.get("streak", {})
    days = sorted(streak.get("streak_days", []))

    if not days:
        return jsonify({
            "current": 0,
            "total": 0,
            "streak_days": []
        })

    # 🔥 LIVE CURRENT STREAK (from last streak day)
    current = 1
    prev = datetime.fromisoformat(days[-1]).date()

    for d in reversed(days[:-1]):
        d_date = datetime.fromisoformat(d).date()
        if prev - d_date == timedelta(days=1):
            current += 1
            prev = d_date
        else:
            break

    return jsonify({
        "current": current,
        "total": max(streak.get("total", 0), len(days)),
        "streak_days": days
    })

@app.route("/api/streak/complete", methods=["POST"])
def complete_streak():
    users_data = read_users()
    if not users_data["users"]:
        return jsonify({"ok": False})

    user = users_data["users"][0]
    streak = user["streak"]

    today_date = datetime.now().date()
    today_str = today_date.isoformat()

    # 1️⃣ Record streak day (only once)
    if today_str not in streak["streak_days"]:
        streak["streak_days"].append(today_str)
        streak["current"] += 1
        streak["last_streak_date"] = today_str
        streak["total"] = max(streak.get("total", 0), streak["current"])


    # 2️⃣ Mark ALL sessions of TODAY
    for session in user.get("sessions", []):
        start_dt = session.get("start_datetime")
        if not start_dt:
            continue

        try:
            session_date = datetime.fromisoformat(start_dt).date()
        except Exception:
            continue

        if session_date == today_date:
            session["streak_completed"] = True

    write_users(users_data)
    return jsonify({"ok": True})


@app.route("/api/sessions")
def get_sessions():
    users_data = read_users()
    if not users_data["users"]:
        return jsonify([])

    return jsonify(
        users_data["users"][0].get("sessions", [])[::-1]
    )

# ==========================
# RUN SERVER
# ==========================

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=8000,
        debug=True,
        threaded=False
    )
