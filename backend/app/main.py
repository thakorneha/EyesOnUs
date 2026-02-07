from fastapi import FastAPI
from app.utils.camera import Camera
from app.ai.attention import analyze_attention
from app.ai.decision import DecisionEngine
from app.utils.audio import play_siren, stop_siren

app = FastAPI()

camera = Camera()
engine = DecisionEngine()

@app.get("/")
def get_status():
    frame = camera.get_frame()
    if frame is None:
        return {"status": "camera_error"}

    state, reason = analyze_attention(frame)
    decision = engine.decide(state)

    if decision == "ALERT":
        play_siren(level=3)
    else:
        stop_siren()

    return {
        "state": state,
        "reason": reason,
        "decision": decision
    }
