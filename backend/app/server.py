from flask import Flask, jsonify, Response, request
from backend.app.camera_stream import generate_frames, set_mode, stop_camera

app = Flask(__name__, static_folder="../../frontend", static_url_path="")

@app.route("/")
def index():
    return app.send_static_file("index.html")

@app.route("/set_mode", methods=["POST"])
def set_mode_api():
    mode = request.json.get("mode")
    stop_camera()
    set_mode(mode)
    return jsonify({"mode": mode})

@app.route("/stop", methods=["POST"])
def stop():
    stop_camera()
    return jsonify({"status": "stopped"})

@app.route("/video_feed")
def video_feed():
    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=8000,
        debug=True,
        threaded=False
    )
