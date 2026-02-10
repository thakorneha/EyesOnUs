import cv2
import time
import requests
from backend.live_emotion_test import process_frame

camera = None
current_mode = None
camera_running = False

# ===============================
# FOCUS API CONFIG
# ===============================
FOCUS_API = "http://127.0.0.1:8000/api/session/focus"
FOCUS_PING_INTERVAL = 1.5  # seconds
last_focus_ping = 0


def set_mode(mode):
    global current_mode
    current_mode = mode


def stop_camera():
    global camera_running, camera
    camera_running = False
    if camera:
        camera.release()
        camera = None


def generate_frames():
    global camera, camera_running, last_focus_ping

    if camera is None:
        camera = cv2.VideoCapture(0)

    camera_running = True

    while camera_running:
        success, frame = camera.read()
        if not success:
            break

        # 🔥 AI PROCESSING
        frame, status = process_frame(frame, current_mode)

        # ===============================
        # 🔥 SEND FOCUS STATE (STEP 4)
        # ===============================
        now = time.time()
        if now - last_focus_ping >= FOCUS_PING_INTERVAL:
            is_focused = (status == "FOCUSED")
            try:
                requests.post(
                    "http://127.0.0.1:8000/api/session/focus",
                    json={"focused": is_focused},
                    timeout=0.3
                )
            except:
                pass
            last_focus_ping = now

        # ===============================
        # STREAM FRAME
        # ===============================
        ret, buffer = cv2.imencode(".jpg", frame)
        frame_bytes = buffer.tobytes()

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
        )

    stop_camera()
