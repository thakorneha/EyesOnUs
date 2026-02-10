/* =====================================================
   GLOBAL STATE
===================================================== */

let cameraActive = false;
let currentMode = null;
let activeTimer = null;   // "streak" | "task" | null
let monitorMode = null;  // "offscreen" | "security" | null


/* =====================================================
   ELEMENT REFERENCES (SAFE)
===================================================== */

const statusText = document.getElementById("status");
const camera = document.getElementById("camera");
const stopBtn = document.getElementById("stopBtn");

/* --- Study elements --- */
const streakTimerEl = document.getElementById("streakTimer");
const startStreakBtn = document.getElementById("startStreakBtn");

const taskTimerEl = document.getElementById("taskTimer");
const taskTimeSelect = document.getElementById("taskTime");
const startTaskBtn = document.getElementById("startTaskBtn");

const onscreenBtn = document.getElementById("onscreenBtn");

/* --- Monitor elements --- */
const offscreenBtn = document.getElementById("offscreenBtn");
const securityBtn = document.getElementById("securityBtn");


/* =====================================================
   INITIAL STATE
===================================================== */

if (startStreakBtn) startStreakBtn.disabled = true;
if (startTaskBtn) startTaskBtn.disabled = true;
if (onscreenBtn) onscreenBtn.disabled = false;


/* =====================================================
   MODE CONTROL (COMMON)
===================================================== */

function setMode(mode) {
  currentMode = mode;

  fetch("/set_mode", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode })
  })
  .then(() => {
    cameraActive = true;
    activeTimer = null;

    if (camera) {
      camera.classList.remove("hidden");
      camera.src = "";
      setTimeout(() => camera.src = "/video_feed", 300);
    }

    if (stopBtn) stopBtn.classList.remove("hidden");

    if (statusText) {
      statusText.innerText = "Mode: " + mode.toUpperCase();
      statusText.className = "status success";
    }

    /* 🔒 On-screen button not allowed once camera starts */
    if (onscreenBtn) onscreenBtn.disabled = true;

    /* Enable study buttons only in onscreen */
    if (mode === "onscreen") {
      if (startStreakBtn) startStreakBtn.disabled = false;
      if (startTaskBtn) startTaskBtn.disabled = false;
    }
  });
}

function stopDetection() {
  fetch("/stop", { method: "POST" }).catch(() => {});

  cameraActive = false;
  currentMode = null;
  activeTimer = null;
  monitorMode = null;

  if (camera) {
    camera.src = "";
    camera.classList.add("hidden");
  }

  if (stopBtn) stopBtn.classList.add("hidden");

  if (statusText) {
    statusText.innerText = "Detection stopped";
    statusText.className = "status info";
  }

  /* ✅ Allow starting on-screen again */
  if (onscreenBtn) onscreenBtn.disabled = false;

  resetStudy();
  resetMonitor();
}


/* =====================================================
   STUDY: STREAK
===================================================== */

const STREAK_TIME = 3600;
let streakRemaining = STREAK_TIME;
let streakInterval = null;

function startStreak() {
  if (!cameraActive || currentMode !== "onscreen") return;
  if (activeTimer) return;

  activeTimer = "streak";

  if (startStreakBtn) startStreakBtn.disabled = true;
  if (startTaskBtn) startTaskBtn.disabled = true;

  streakRemaining = STREAK_TIME;

  if (streakTimerEl) {
    streakTimerEl.classList.remove("hidden");
    updateStreakTimer(); // 🔥 IMMEDIATE UPDATE
  }

  fetch("/reset_siren");

  streakInterval = setInterval(() => {

    // 🔥 Always tick first (never block UI)
    streakRemaining--;
    updateStreakTimer();

    // 🔍 Non-blocking siren check
    fetch("/siren_status")
      .then(res => res.json())
      .then(data => {
        if (data.siren_played) {
          streakRemaining = STREAK_TIME;
          updateStreakTimer();
          /* 🔥 FINAL ADDITION: COUNT DISTRACTION */
          fetch("/api/session/distraction", { method: "POST" });

          fetch("/reset_siren");
        }
      });

    if (streakRemaining <= 0) {
      clearInterval(streakInterval);
      streakInterval = null;
      finishStreak();
    }

  }, 1000);
}

function updateStreakTimer() {
  if (!streakTimerEl) return;
  const h = String(Math.floor(streakRemaining / 3600)).padStart(2, "0");
  const m = String(Math.floor((streakRemaining % 3600) / 60)).padStart(2, "0");
  const s = String(streakRemaining % 60).padStart(2, "0");
  streakTimerEl.innerText = `${h}:${m}:${s}`;
}

function finishStreak() {
  activeTimer = null;

  if (startStreakBtn) startStreakBtn.disabled = false;
  if (startTaskBtn) startTaskBtn.disabled = false;

  // 🔥 Update streak in SYSTEM JSON
  fetch("/api/streak/complete", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      completed_at: new Date().toISOString()
    })
  }).catch(() => {});

  alert("🔥 Daily Focus Streak Completed!");
}



/* =====================================================
   STUDY: TASK
===================================================== */

let taskInterval = null;
let taskRemaining = 0;

function startTask() {
  if (!cameraActive || currentMode !== "onscreen") return;
  if (activeTimer) return;

  activeTimer = "task";

  if (startStreakBtn) startStreakBtn.disabled = true;
  if (startTaskBtn) startTaskBtn.disabled = true;

  taskRemaining = parseInt(taskTimeSelect.value);
  updateTaskTimer();

  taskInterval = setInterval(() => {
    taskRemaining--;
    updateTaskTimer();

    if (taskRemaining <= 0) {
      clearInterval(taskInterval);
      taskInterval = null;

      activeTimer = null;
      if (startStreakBtn) startStreakBtn.disabled = false;
      if (startTaskBtn) startTaskBtn.disabled = false;

   // 🎉 SHOW SUCCESS CARD
  const card = document.getElementById("taskSuccessCard");
  if (card) card.classList.remove("hidden");

  // 📡 SEND SESSION DATA TO BACKEND
  fetch("/api/session/task_complete", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      mode: "onscreen",
      task_duration: parseInt(taskTimeSelect.value),
      completion_time: new Date().toISOString()
    })
    })}
  }, 1000);
}

function closeTaskSuccess() {
  const card = document.getElementById("taskSuccessCard");
  if (card) card.classList.add("hidden");
  // camera continues, nothing else resets
}

function updateTaskTimer() {
  if (!taskTimerEl) return;
  const m = String(Math.floor(taskRemaining / 60)).padStart(2, "0");
  const s = String(taskRemaining % 60).padStart(2, "0");
  taskTimerEl.innerText = `${m}:${s}`;
}

function resetStudy() {
  clearInterval(streakInterval);
  clearInterval(taskInterval);

  streakInterval = null;
  taskInterval = null;
  activeTimer = null;

  if (streakTimerEl) streakTimerEl.classList.add("hidden");

  if (startStreakBtn) startStreakBtn.disabled = true;
  if (startTaskBtn) startTaskBtn.disabled = true;
}


/* =====================================================
   MONITOR: OFFSCREEN / SECURITY
===================================================== */

function startOffScreen() {
  if (monitorMode) return;

  monitorMode = "offscreen";

  if (offscreenBtn) offscreenBtn.disabled = true;
  if (securityBtn) securityBtn.disabled = true;

  setMode("offscreen");
}

function startSecurity() {
  if (monitorMode) return;

  monitorMode = "security";

  if (offscreenBtn) offscreenBtn.disabled = true;
  if (securityBtn) securityBtn.disabled = true;

  setMode("security");
}

function resetMonitor() {
  if (offscreenBtn) offscreenBtn.disabled = false;
  if (securityBtn) securityBtn.disabled = false;
}
/* =====================================================
   DASHBOARD: STREAK VALUE (FROM CALENDAR DATA)
===================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const streakEl = document.getElementById("streakValue");
  if (!streakEl) return; // not on dashboard page

  fetch("/api/streak")
  .then(res => res.json())
  .then(data => {
    streakEl.textContent = `${data.current} Days`;
  })
  .catch(err => {
      console.error("Failed to load dashboard streak", err);
    });
});
/* =====================================================
   DASHBOARD: LIVE DATA (PERFORMANCE / CREDIT / FOCUS)
   Uses /api/dashboard
===================================================== */

document.addEventListener("DOMContentLoaded", () => {
  // If not on dashboard page, do nothing
  const performanceEl = document.getElementById("performanceValue");
  const creditEl = document.getElementById("creditValue");
  const focusEl = document.getElementById("focusValue");

  if (!performanceEl && !creditEl && !focusEl) return;

  fetch("/api/dashboard")
    .then(res => res.json())
    .then(data => {
      // PERFORMANCE → total sessions
      if (performanceEl) {
        performanceEl.innerText = data.performance ?? 0;
      }

      // CREDIT SCORE → average of all sessions
      if (creditEl) {
        creditEl.innerText = `${data.credit_score ?? 0}%`;
      }

      // TOTAL FOCUS → total session time
      if (focusEl) {
        const seconds = data.total_focus ?? 0;
        const h = Math.floor(seconds / 3600);
        const m = Math.floor((seconds % 3600) / 60);
        focusEl.innerText = `${h}h ${m}m`;
      }
    })
    .catch(err => {
      console.error("❌ Failed to load dashboard data", err);
    });
});
camera_stream.py
import cv2
from backend.live_emotion_test import process_frame as onscreen_process
from backend.live_emotion_test import stop_siren as stop_siren

cap = None
MODE = {"current": "onscreen"}

def set_mode(mode):
    MODE["current"] = mode
    print("🔥 ACTIVE MODE =", mode)

def stop_camera():
    global cap
    stop_siren()
    stop_siren()

    if cap:
        cap.release()
        cap = None

def generate_frames():
    global cap

    if cap is None:
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

    while True:
        success, frame = cap.read()
        if not success:
            break

        mode = MODE["current"]

        # 🚫 STRICT MODE ISOLATION
        if mode == "onscreen":
            frame, _ = onscreen_process(frame, "onscreen")

        elif mode == "offscreen":
            frame, _ = onscreen_process(frame, "offscreen")

        elif mode == "security":
            frame, _ = onscreen_process(frame, "security")

        ret, buffer = cv2.imencode(".jpg", frame)
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + buffer.tobytes()
            + b"\r\n"
        )
