def decide_state(attentive, emotion, bored_time):
    if not attentive:
        return "distracted"

    if bored_time > 10:
        return "bored"

    if emotion in ["happy", "neutral"]:
        return "focused"

    return "bored"
