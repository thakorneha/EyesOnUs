function setMode(mode) {
    fetch("/set_mode", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({mode})
    }).then(() => {
        const cam = document.getElementById("camera");
        cam.src = "";
        setTimeout(() => cam.src = "/video_feed", 300);
        document.getElementById("status").innerText = "Mode: " + mode;
    });
}

function stop() {
    fetch("/stop", { method: "POST" });
    document.getElementById("camera").src = "";
    document.getElementById("status").innerText = "Stopped";
}
