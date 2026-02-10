#run : python -m backend.app.server
import cv2
import time
import os
import pygame
import numpy as np 
import mediapipe as mp
import threading
from collections import deque, Counter

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

from backend.app.ai.face_detection import detect_face
from backend.app.ai.emotion import detect_emotion

# ================= MEDIAPIPE HAND =================
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    max_num_hands=2,
    min_detection_confidence=0.6,
    min_tracking_confidence=0.6
)

# ================= MEDIAPIPE POSE (SAFE) =================
mp_pose = mp.solutions.pose
_pose = mp_pose.Pose(
    static_image_mode=False,
    model_complexity=1,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)

pose_lock = threading.Lock()  # 🔒 REQUIRED on Windows

# ================= BUFFERS =================
emotion_buffer = deque(maxlen=10)

# ================= TIMERS =================

lookaway_start = None
object_start = None
last_siren = 0
no_face_start = None
no_person_start = None

# ================= CONSTANTS =================

DISTRACTION_TIME = 10.0
RECOVERY_TOLERANCE = 1.0
SIREN_INTERVAL = 1.0
NO_FACE_TIME = 10.0
OFFSCREEN_DELAY = 10.0

# ================= AUDIO INIT =================
pygame.mixer.init()

SIREN_PATH = os.path.join(
    os.path.dirname(__file__),
    "assets",
    "siren.mp3"
)

pygame.mixer.music.load(SIREN_PATH)

# ================= SIREN CONTROL =================
siren_lock = threading.Lock()

def play_siren():
    with siren_lock:
        if not pygame.mixer.music.get_busy():
            pygame.mixer.music.play(-1)

def stop_siren():
    with siren_lock:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()

# ---------- EYE LANDMARK GROUPS ----------
LEFT_EYE_IDX = [33, 160, 158, 133, 153, 144]
RIGHT_EYE_IDX = [362, 385, 387, 263, 373, 380]

EYE_CLOSED_EAR = 0.18
DOWN_LOOK_TOLERANCE = 0.035
DOWN_LOOK_DISTRACTION = 0.07

def eye_aspect_ratio(landmarks, eye_idx):
    p = landmarks.landmark

    def dist(a, b):
        return ((p[a].x - p[b].x)**2 + (p[a].y - p[b].y)**2) ** 0.5

    vertical_1 = dist(eye_idx[1], eye_idx[5])
    vertical_2 = dist(eye_idx[2], eye_idx[4])
    horizontal = dist(eye_idx[0], eye_idx[3])

    if horizontal == 0:
        return 0

    return (vertical_1 + vertical_2) / (2.0 * horizontal)

# ================= HEAD / EYE DISTRACTION =================

def head_or_eye_distracted(landmarks):
    # ================= EYE CLOSED =================
    left_ear = eye_aspect_ratio(landmarks, LEFT_EYE_IDX)
    right_ear = eye_aspect_ratio(landmarks, RIGHT_EYE_IDX)
    avg_ear = (left_ear + right_ear) / 2.0

    if avg_ear < EYE_CLOSED_EAR:
        return True   # 👁️ eyes closed → distraction

    # ================= LEFT / RIGHT LOOK =================
    try:
        left_eye_x = landmarks.landmark[33].x
        right_eye_x = landmarks.landmark[133].x
        iris_x = landmarks.landmark[468].x

        eye_width = right_eye_x - left_eye_x
        if eye_width > 0:
            lr_ratio = (iris_x - left_eye_x) / eye_width
            if lr_ratio < 0.35 or lr_ratio > 0.65:
                return True
    except:
        pass

    # ================= DOWN LOOK (KEYBOARD SAFE) =================
    left_eye_y = landmarks.landmark[33].y
    right_eye_y = landmarks.landmark[133].y
    iris_y = landmarks.landmark[468].y

    eye_center_y = (left_eye_y + right_eye_y) / 2
    down_ratio = iris_y - eye_center_y

    # 🔹 slight down → keyboard → ignore
    if down_ratio < DOWN_LOOK_TOLERANCE:
        pass

    # 🔥 strong down → distraction
    elif down_ratio > DOWN_LOOK_DISTRACTION:
        return True

    # ================= HEAD MOVEMENT (IMPROVED) =================
    nose = landmarks.landmark[1]
    left_face = landmarks.landmark[234]
    right_face = landmarks.landmark[454]
    forehead = landmarks.landmark[10]
    chin = landmarks.landmark[152]

    head_x = abs(nose.x - ((left_face.x + right_face.x) / 2))
    head_y = abs(nose.y - ((forehead.y + chin.y) / 2))

    # 🟢 ignore micro head motion (natural posture)
    if head_x < 0.03 and head_y < 0.04:
        return False

    # 🔥 clear left / right head turn
    if head_x > 0.085:
        return True

    # 🔥 strong head down / up (not keyboard)
    if head_y > 0.11:
        return True

    return False

def object_in_hand(frame, debug=False):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb)
    if not results.multi_hand_landmarks:
        return False

    h, w, _ = frame.shape

    # Tunable thresholds
    PEN_MAX_AREA = 2500
    PAPER_MIN_AREA = 10000
    OBJECT_MIN_AREA = 1800
    EDGE_DENSITY_OBJ = 0.008
    VOLUME_SCORE_OBJ = 3500
    SOLIDITY_PAPER = 0.92
    EXTENT_PAPER = 0.75

    for hand_landmarks in results.multi_hand_landmarks:
        xs = [int(lm.x * w) for lm in hand_landmarks.landmark]
        ys = [int(lm.y * h) for lm in hand_landmarks.landmark]

        x1, y1 = max(min(xs) - 8, 0), max(min(ys) - 8, 0)
        x2, y2 = min(max(xs) + 8, w), min(max(ys) + 8, h)

        roi = frame[y1:y2, x1:x2]
        if roi.size == 0:
            continue

        roi_h, roi_w = roi.shape[:2]
        area = max(1, roi_w * roi_h)
        min_dim = min(roi_w, roi_h)
        max_dim = max(roi_w, roi_h)
        aspect = max_dim / float(min_dim + 1)
        volume_score = roi_w * roi_h

        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        _, th = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        edges = cv2.Canny(blur, 50, 150)

        edge_pixels = np.count_nonzero(edges)
        edge_density = edge_pixels / float(area)

        cnts, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            cnts, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if cnts:
            contour = max(cnts, key=cv2.contourArea)
            contour_area = cv2.contourArea(contour)
            peri = cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, 0.02 * peri, True) if peri > 0 else []
            approx_len = len(approx)
            hull = cv2.convexHull(contour)
            hull_area = max(1.0, cv2.contourArea(hull))
            solidity = contour_area / hull_area
            x_r, y_r, w_r, h_r = cv2.boundingRect(contour)
            rect_area = max(1.0, w_r * h_r)
            extent = contour_area / float(rect_area)
            rect = cv2.minAreaRect(contour)
            (rw, rh) = rect[1]
            if rw == 0 or rh == 0:
                rect_ratio = 1.0
            else:
                rect_ratio = max(rw, rh) / (min(rw, rh) + 1e-6)
        else:
            contour_area = 0
            approx_len = 0
            solidity = 0
            extent = 0
            rect_ratio = 1.0

        # PEN heuristic: thin/elongated or very small -> ignore
        pen_like = (
            (contour_area > 0 and contour_area < PEN_MAX_AREA and (rect_ratio > 6.0 or aspect > 6.0 or min_dim < 20))
            or (contour_area < 1200 and volume_score < 2500)
        )
        if pen_like:
            if debug:
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0,180,255), 2)
                cv2.putText(frame, "pen-like (ignored)", (x1, max(y1 - 6, 10)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1)
            continue

        # PAPER heuristic: large, rectangular, high solidity -> ignore
        paper_like = (
            contour_area >= PAPER_MIN_AREA
            and approx_len >= 4 and approx_len <= 8
            and extent >= EXTENT_PAPER
            and solidity >= SOLIDITY_PAPER
            and rect_ratio < 3.5
            and edge_density < 0.02
        )
        if paper_like:
            if debug:
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0,180,255), 2)
                cv2.putText(frame, "paper-like (ignored)", (x1, max(y1 - 6, 10)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1)
            continue

        # OBJECT detection: solid/large/textured that's not pen/paper
        object_like = (
            contour_area > OBJECT_MIN_AREA
            or edge_density > EDGE_DENSITY_OBJ
            or volume_score > VOLUME_SCORE_OBJ
            or (solidity > 0.90 and extent > 0.5)
        )

        if object_like:
            if debug:
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0,255,0), 2)
                desc = f"A:{int(contour_area)} eD:{edge_density:.3f} asp:{aspect:.2f} sol:{solidity:.2f} ext:{extent:.2f}"
                cv2.putText(frame, desc, (x1, max(y1 - 6, 10)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255,255,255), 1)
            return True

        if debug:
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0,120,255), 2)
            cv2.putText(frame, "no-match (ignored)", (x1, max(y1 - 6, 10)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255,255,255), 1)
        continue

    return False

# ================= PERSON PRESENCE =================
def is_person_present(frame):
    """
    Detects person even if:
    - back side
    - head only
    - standing / sitting
    """
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    with pose_lock:
        result = _pose.process(rgb)
    return result.pose_landmarks is not None

# ================= MAIN PROCESSOR =================
def process_frame(frame, mode):
    global lookaway_start, object_start, no_face_start, last_siren, no_person_start

    # 🔑 unified person detection (same as offline)
    person_present = is_person_present(frame)
    
    now = time.time()
    h, w, _ = frame.shape

    landmarks = detect_face(frame)

    status = "FOCUSED"
    color = (0, 255, 0)

    distracted_eye = False
    distracted_object = False
    
    # =====================================================
    # 🟢 ONSCREEN MODE
    # =====================================================
    if mode == "onscreen":

        # ✅ NO PERSON ONLY IF PERSON NOT PRESENT (POSE-BASED)
        if not person_present:
            if no_face_start is None:
                no_face_start = now

            elapsed = int(now - no_face_start)
            remaining = max(0, int(NO_FACE_TIME - elapsed))

            cv2.putText(frame, f"NO PERSON: {remaining}s",
                        (30, 80), cv2.FONT_HERSHEY_SIMPLEX,
                        0.9, (0, 0, 255), 2)

            if elapsed >= NO_FACE_TIME:
                status = "NO PERSON DETECTED"
                color = (0, 0, 255)

        else:
            # 👤 PERSON PRESENT (FACE MAY OR MAY NOT BE VISIBLE)
            no_face_start = None

            # ⚠️ If face not found → treat as distraction
            if not landmarks:
                distracted_eye = True
                distracted_object = False
            else:
                distracted_eye = head_or_eye_distracted(landmarks)
                distracted_object = object_in_hand(frame)

            # ---------- STABLE TIMERS (UNCHANGED) ----------
            if distracted_eye:
                if lookaway_start is None:
                    lookaway_start = now
            else:
                if lookaway_start and now - lookaway_start < RECOVERY_TOLERANCE:
                    pass
                else:
                    lookaway_start = None

            if distracted_object:
                if object_start is None:
                    object_start = now
            else:
                if object_start and now - object_start < RECOVERY_TOLERANCE:
                    pass
                else:
                    object_start = None

            # ---------- STATUS (STRUCTURAL FIX) ----------
            if lookaway_start and now - lookaway_start >= DISTRACTION_TIME:
                status = "LOOKING AWAY"
                color = (0, 0, 255)

            if object_start and now - object_start >= DISTRACTION_TIME:
                status = "OBJECT DISTRACTION"
                color = (0, 0, 255)


            # ---------- FACE / EMOTION DRAW (UNCHANGED) ----------
            if landmarks:
                xs = [int(lm.x * w) for lm in landmarks.landmark]
                ys = [int(lm.y * h) for lm in landmarks.landmark]
                x1, y1 = max(min(xs), 0), max(min(ys), 0)
                x2, y2 = min(max(xs), w), min(max(ys), h)

                face_crop = frame[y1:y2, x1:x2]
                if face_crop.size:
                    emotion_buffer.append(detect_emotion(face_crop))

                emotion = Counter(emotion_buffer).most_common(1)[0][0]

                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

                cv2.putText(frame, f"EMOTION: {emotion.upper()}",
                            (30, 80), cv2.FONT_HERSHEY_SIMPLEX,
                            0.8, (255, 255, 255), 2)

                cv2.putText(frame, f"EYE/HEAD: {distracted_eye}",
                        (30, 120), cv2.FONT_HERSHEY_SIMPLEX,
                        0.6, (255, 255, 0), 2)

                cv2.putText(frame, f"OBJECT: {distracted_object}",
                        (30, 150), cv2.FONT_HERSHEY_SIMPLEX,
                        0.6, (255, 255, 0), 2)

            # 🔔 STRUCTURAL MOVE (NOT REMOVED)
            if status == "FOCUSED":
                stop_siren()
    # =====================================================
    # 🟡 OFFSCREEN MODE
    # =====================================================
    elif mode == "offscreen":

        if person_present:
            no_person_start = None
            stop_siren()
        else:
            if no_person_start is None:
                no_person_start = now

            elapsed = now - no_person_start
            remaining = max(0, int(OFFSCREEN_DELAY - elapsed))

            cv2.putText(
                frame,
                f"NO PERSON: {remaining}s",
                (30, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (0, 0, 255),
                2
            )

            if elapsed >= OFFSCREEN_DELAY:
                status = "OFF-SCREEN ALERT"
                color = (0, 0, 255)

    # =====================================================
    # 🔴 SECURITY MODE
    # =====================================================
    elif mode == "security":

        if person_present:
            status = "SECURITY ALERT"
            color = (0, 0, 255)
        else:
            stop_siren()

    # =====================================================
    # 🔔 SIREN CONTROL (GLOBAL)
    # =====================================================
    if status != "FOCUSED":
        if now - last_siren >= SIREN_INTERVAL:
            play_siren()
            last_siren = now
    else:
        last_siren = 0
        stop_siren()

    cv2.putText(frame, status, (30, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)

    return frame, status
