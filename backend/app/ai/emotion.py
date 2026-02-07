from deepface import DeepFace


def detect_emotion(frame):
    """
    Enhanced emotion detection:
    - Boosts HAPPY and SURPRISE
    - Keeps SAD and ANGRY accurate
    - Stable for webcam usage
    """

    try:
        result = DeepFace.analyze(
            frame,
            actions=["emotion"],
            enforce_detection=False
        )

        emotions = result[0]["emotion"]

        happy = emotions.get("happy", 0)
        surprise = emotions.get("surprise", 0)
        sad = emotions.get("sad", 0)
        angry = emotions.get("angry", 0)
        neutral = emotions.get("neutral", 0)
        fear = emotions.get("fear", 0)
        disgust = emotions.get("disgust", 0)

        # ---------- SURPRISE ----------
        # Surprise often has high surprise + fear
        if surprise > 18 and (surprise + fear) > neutral:
            return "surprise"

        # ---------- HAPPY ----------
        # Happy often low score but consistent
        if happy > 20 and happy > neutral - 10:
            return "happy"

        # ---------- ANGRY ----------
        if angry > 18 and angry > sad and angry > neutral:
            return "angry"

        # ---------- SAD ----------
        if sad > 25 and sad > happy and sad > angry:
            return "sad"

        # ---------- FALLBACK ----------
        return max(emotions, key=emotions.get)

    except Exception:
        return "neutral"
