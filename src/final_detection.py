import cv2
import math
import threading
import time
import smtplib
import json
import os
import platform
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from ultralytics import YOLO
from deep_sort_realtime.deepsort_tracker import DeepSort
from flask import Flask, jsonify, request
from flask_cors import CORS
import base64

# ─────────────────────────────────────────────
#  SETTINGS
# ─────────────────────────────────────────────
VIDEO_SOURCE  = "data/line_cross_test.mp4"
WEAPON_SOURCE = "data/weapon.mp4"
WEBCAM_SOURCE = 0
ALARM_FILE    = "src/alarm.wav"

EMAIL_SENDER   = "praharshithailla@gmail.com"
EMAIL_PASSWORD = "pzyp anbg fzmt fexz"
EMAIL_RECEIVER = "praharshithailla@gmail.com"

EMAIL_COOLDOWN = 60  # seconds between emails
ALARM_COOLDOWN = 3    # seconds between alarm plays

# ─────────────────────────────────────────────
#  THREAT CLASSIFICATION
#  Score 0-100 based on what was detected
# ─────────────────────────────────────────────
THREAT_WEIGHTS = {
    "knife":     90,
    "gun":       95,
    "pistol":    95,
    "rifle":     95,
    "sword":     85,
    "weapon":    80,
    "scissors":  50,
    "line_cross": 40,
    "zone_alert": 35,
    "tamper":    60,
    "freeze":    55,
    "blur":      30,
    "dark":      45,
}

THREAT_LEVELS = {
    (0,  30):  ("LOW",      "#22c55e"),
    (30, 60):  ("MODERATE", "#f59e0b"),
    (60, 80):  ("HIGH",     "#ef4444"),
    (80, 101): ("CRITICAL", "#7c3aed"),
}

def classify_threat(score: int) -> dict:
    for (lo, hi), (label, color) in THREAT_LEVELS.items():
        if lo <= score < hi:
            return {"score": score, "level": label, "color": color}
    return {"score": score, "level": "CRITICAL", "color": "#7c3aed"}

# ─────────────────────────────────────────────
#  SHARED STATE (thread-safe via simple lock)
# ─────────────────────────────────────────────
state_lock = threading.Lock()
shared_state = {
    "events":        [],   # list of alert dicts
    "threat":        classify_threat(0),
    "person_count":  0,
    "weapon_count":  0,
    "tamper_active": False,
    "running":       True,
    "frames": {
        "video":  None,
        "weapon": None,
        "tamper": None,
    }
}

last_email_time = 0
last_alarm_time = 0

# ─────────────────────────────────────────────
#  LOAD MODELS
# ─────────────────────────────────────────────
person_model = YOLO("models/yolov8n.pt")
weapon_model = YOLO("models/best.pt")
tracker      = DeepSort(max_age=30)

# ─────────────────────────────────────────────
#  ALARM  (cross-platform)
# ─────────────────────────────────────────────
def play_alarm(force: bool = False):
    """Play alarm immediately. Set force=True to bypass cooldown (weapon detected)."""
    global last_alarm_time
    now = time.time()
    if not force and (now - last_alarm_time < ALARM_COOLDOWN):
        return
    last_alarm_time = now

    def _play():
        try:
            if platform.system() == "Windows":
                import winsound
                winsound.PlaySound(ALARM_FILE, winsound.SND_FILENAME | winsound.SND_ASYNC)
            else:
                # Linux / Mac
                os.system(f"aplay '{ALARM_FILE}' &> /dev/null &")  # Linux
        except Exception as e:
            print(f"[ALARM ERROR] {e}")

    threading.Thread(target=_play, daemon=True).start()

# ─────────────────────────────────────────────
#  EMAIL ALERT
# ─────────────────────────────────────────────
def send_email_alert(subject: str, body: str, threat: dict):
    global last_email_time
    if time.time() - last_email_time < EMAIL_COOLDOWN:
        return

    def _send():
        global last_email_time
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"🚨 IntelliWatch ALERT — {subject}"
            msg["From"]    = EMAIL_SENDER
            msg["To"]      = EMAIL_RECEIVER

            html = f"""
            <html><body style="font-family:Arial;background:#0f172a;color:#f1f5f9;padding:24px">
              <h2 style="color:#ef4444">⚠ IntelliWatch Security Alert</h2>
              <table style="border-collapse:collapse;width:100%">
                <tr><td style="padding:8px;color:#94a3b8">Event</td>
                    <td style="padding:8px"><b>{subject}</b></td></tr>
                <tr><td style="padding:8px;color:#94a3b8">Details</td>
                    <td style="padding:8px">{body}</td></tr>
                <tr><td style="padding:8px;color:#94a3b8">Threat Level</td>
                    <td style="padding:8px;color:{threat['color']}">
                      <b>{threat['level']} ({threat['score']}/100)</b></td></tr>
                <tr><td style="padding:8px;color:#94a3b8">Time</td>
                    <td style="padding:8px">{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</td></tr>
              </table>
              <p style="color:#64748b;font-size:12px">IntelliWatch Surveillance System</p>
            </body></html>
            """
            msg.attach(MIMEText(html, "html"))

            srv = smtplib.SMTP("smtp.gmail.com", 587)
            srv.starttls()
            srv.login(EMAIL_SENDER, EMAIL_PASSWORD)
            srv.send_message(msg)
            srv.quit()

            last_email_time = time.time()
            print(f"[EMAIL ✓] {subject}")
        except Exception as e:
            print(f"[EMAIL ERROR] {e}")

    threading.Thread(target=_send, daemon=True).start()

# ─────────────────────────────────────────────
#  LOG EVENT
# ─────────────────────────────────────────────
def log_event(event_type: str, detail: str, score: int):
    threat = classify_threat(score)
    entry = {
        "id":        int(time.time() * 1000),
        "type":      event_type,
        "detail":    detail,
        "threat":    threat,
        "time":      datetime.now().strftime("%H:%M:%S"),
        "timestamp": time.time(),
    }
    with state_lock:
        shared_state["events"].insert(0, entry)
        if len(shared_state["events"]) > 100:
            shared_state["events"].pop()
        shared_state["threat"] = threat  # update global threat

    # Determine if alarm/email needed
    is_weapon = event_type in ("WEAPON", "KNIFE", "GUN")
    play_alarm(force=is_weapon)
    send_email_alert(
        subject=f"{event_type} — {detail}",
        body=detail,
        threat=threat,
    )
    print(f"[ALERT] [{threat['level']}] {event_type}: {detail} | Score: {score}")

# ─────────────────────────────────────────────
#  VIDEO ANALYSIS  (line cross + zone)
# ─────────────────────────────────────────────
def video_analysis(source):
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        print("[ERROR] Cannot open video source")
        return

    line_y = 150
    zone   = (120, 60, 300, 220)
    prev_pos = {}

    while shared_state["running"]:
        ret, frame = cap.read()
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # loop video
            continue

        frame = cv2.resize(frame, (400, 300))
        cv2.line(frame, (0, line_y), (400, line_y), (0, 0, 255), 2)
        cv2.rectangle(frame, (zone[0], zone[1]), (zone[2], zone[3]), (0, 165, 255), 2)
        cv2.putText(frame, "RESTRICTED ZONE", (zone[0], zone[1] - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 165, 255), 1)

        results    = person_model(frame, verbose=False)
        detections = []

        for r in results:
            for box in r.boxes:
                cls  = int(box.cls[0])
                conf = float(box.conf[0])
                if person_model.names[cls] == "person" and conf > 0.4:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    detections.append(([x1, y1, x2 - x1, y2 - y1], conf, "person"))

        tracks = tracker.update_tracks(detections, frame=frame)
        count  = 0

        for track in tracks:
            if not track.is_confirmed():
                continue
            count += 1
            tid = track.track_id
            l, t, r, b = map(int, track.to_ltrb())
            cx, cy = (l + r) // 2, (t + b) // 2

            side = "LEFT" if cx < 200 else "RIGHT"
            cv2.rectangle(frame, (l, t), (r, b), (0, 255, 0), 2)
            cv2.putText(frame, f"ID:{tid} {side}", (l, t - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1)

            # LINE CROSSING
            if tid in prev_pos and prev_pos[tid] < line_y <= cy:
                log_event("LINE_CROSS", f"Person ID {tid} crossed boundary line", 40)

            prev_pos[tid] = cy

            # ZONE ALERT
            if zone[0] < cx < zone[2] and zone[1] < cy < zone[3]:
                cv2.putText(frame, "⚠ ZONE ALERT", (l, t - 22),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 1)
                log_event("ZONE_ALERT", f"Person ID {tid} entered restricted zone", 35)

        with state_lock:
            shared_state["person_count"] = count
            _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
            shared_state["frames"]["video"] = base64.b64encode(buf).decode()

        cv2.imshow("Video Analysis", frame)
        cv2.moveWindow("Video Analysis", 0, 0)
        if cv2.waitKey(1) == ord("q"):
            shared_state["running"] = False
            break

    cap.release()

# ─────────────────────────────────────────────
#  WEAPON DETECTION  (immediate alarm)
# ─────────────────────────────────────────────
def weapon_detection(source):
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        print("[ERROR] Cannot open weapon video source")
        return

    while shared_state["running"]:
        ret, frame = cap.read()
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            continue

        frame   = cv2.resize(frame, (400, 300))
        results = weapon_model(frame, verbose=False)
        w_count = 0

        for r in results:
            for box in r.boxes:
                conf  = float(box.conf[0])
                label = weapon_model.names[int(box.cls[0])].lower()
                if conf > 0.45:
                    w_count += 1
                    x1, y1, x2, y2 = map(int, box.xyxy[0])

                    # Get weight for this weapon type
                    score = THREAT_WEIGHTS.get(label, THREAT_WEIGHTS["weapon"])
                    # Adjust by confidence
                    score = int(score * conf)
                    score = min(score, 100)

                    threat = classify_threat(score)
                    color  = tuple(int(threat["color"].lstrip("#")[i:i+2], 16)
                                   for i in (4, 2, 0))  # BGR

                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                    cv2.putText(frame, f"{label.upper()} {conf:.0%}",
                                (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                    cv2.putText(frame, f"THREAT:{score}", (x1, y2 + 15),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)

                    log_event("WEAPON", f"{label.capitalize()} detected (conf {conf:.0%})", score)

        with state_lock:
            shared_state["weapon_count"] = w_count
            _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
            shared_state["frames"]["weapon"] = base64.b64encode(buf).decode()

        cv2.imshow("Weapon Detection", frame)
        cv2.moveWindow("Weapon Detection", 420, 0)
        if cv2.waitKey(1) == ord("q"):
            shared_state["running"] = False
            break

    cap.release()

# ─────────────────────────────────────────────
#  TAMPER DETECTION
# ─────────────────────────────────────────────
def tamper_detection(source):
    cap      = cv2.VideoCapture(source)
    prev_gray    = None
    freeze_count = 0

    while shared_state["running"]:
        ret, frame = cap.read()
        if not ret:
            break

        frame = cv2.resize(frame, (400, 300))
        gray  = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        brightness = gray.mean()
        blur_var   = cv2.Laplacian(gray, cv2.CV_64F).var()
        alert      = None

        if brightness < 70:
            alert = "DARK"
        elif blur_var < 80:
            alert = "BLUR"

        if prev_gray is not None:
            diff   = cv2.absdiff(prev_gray, gray)
            change = diff.mean()
            freeze_count = freeze_count + 1 if change < 2 else 0
            if freeze_count > 20:
                alert = "FREEZE"

        prev_gray = gray

        if alert:
            score = THREAT_WEIGHTS.get(alert.lower(), 50)
            cv2.putText(frame, f"⚠ TAMPER: {alert}", (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            with state_lock:
                shared_state["tamper_active"] = True
            log_event("TAMPER", f"Camera tamper detected: {alert}", score)
        else:
            with state_lock:
                shared_state["tamper_active"] = False

        with state_lock:
            _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
            shared_state["frames"]["tamper"] = base64.b64encode(buf).decode()

        cv2.imshow("Tamper Detection", frame)
        cv2.moveWindow("Tamper Detection", 840, 0)
        if cv2.waitKey(1) == ord("q"):
            shared_state["running"] = False
            break

    cap.release()

# ─────────────────────────────────────────────
#  FLASK API  (serves state to dashboard)
# ─────────────────────────────────────────────
app = Flask(__name__)
CORS(app)

@app.route("/api/state")
def api_state():
    with state_lock:
        return jsonify({
            "threat":        shared_state["threat"],
            "person_count":  shared_state["person_count"],
            "weapon_count":  shared_state["weapon_count"],
            "tamper_active": shared_state["tamper_active"],
            "events":        shared_state["events"][:30],
        })

@app.route("/api/frames")
def api_frames():
    with state_lock:
        return jsonify(shared_state["frames"])

@app.route("/api/clear", methods=["POST"])
def api_clear():
    with state_lock:
        shared_state["events"] = []
        shared_state["threat"] = classify_threat(0)
    return jsonify({"ok": True})

def run_flask():
    app.run(host="0.0.0.0", port=5050, debug=False, use_reloader=False)

# ─────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("🚀 IntelliWatch starting…")
    print("📊 Dashboard API → http://localhost:5050")

    threads = [
        threading.Thread(target=run_flask,       daemon=True),
        threading.Thread(target=video_analysis,  args=(VIDEO_SOURCE,),  daemon=True),
        threading.Thread(target=weapon_detection,args=(WEAPON_SOURCE,), daemon=True),
        threading.Thread(target=tamper_detection,args=(WEBCAM_SOURCE,), daemon=True),
    ]

    for i, t in enumerate(threads):
        t.start()
        time.sleep(0.8)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        shared_state["running"] = False
        print("\n[STOPPED]")