def detect_attention(landmarks, frame_width, frame_height):
    """
    Simple attention logic:
    - Face present = attentive
    - (Later we add eye / head pose)
    """
    if landmarks:
        return True
    return False
