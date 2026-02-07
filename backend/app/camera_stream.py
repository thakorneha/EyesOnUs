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
