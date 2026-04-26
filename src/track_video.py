import cv2
import math
import threading
import smtplib
from email.mime.text import MIMEText
from ultralytics import YOLO
from deep_sort_realtime.deepsort_tracker import DeepSort
import pygame
import time

# ---------------- LOAD MODELS ----------------
model = YOLO("yolov8n.pt")
weapon_model = YOLO("models/best.pt")
tracker = DeepSort(max_age=30)

# ---------------- SOUND ----------------
pygame.mixer.init()
pygame.mixer.music.load("alarm.wav")

def play_alarm():
    if not pygame.mixer.music.get_busy():
        pygame.mixer.music.play()

# ---------------- EMAIL ----------------
last_email_time = 0

def send_email():
    global last_email_time

    if time.time() - last_email_time < 30:
        return

    try:
        msg = MIMEText("🚨 ALERT: Weapon Detected!")
        msg["Subject"] = "Security Alert"
        msg["From"] = "praharshithailla@gmail.com"
        msg["To"] = "praharshithailla@gmail.com"

        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login("praharshithailla@gmail.com", "pzyp anbg fzmt fexz")
        server.send_message(msg)
        server.quit()

        last_email_time = time.time()
        print("📧 Email sent!")

    except Exception as e:
        print("Email failed:", e)

# ---------------- VIDEO ANALYSIS ----------------
def video_analysis(source):
    cap = cv2.VideoCapture(source)

    line_y = 250
    zone_x1, zone_y1 = 200, 100
    zone_x2, zone_y2 = 450, 350

    prev_pos = {}
    prev_center = {}
    prev_x = {}
    fall_counter = {}

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame = cv2.resize(frame, (640, 480))

        cv2.line(frame, (0, line_y), (640, line_y), (0,0,255), 2)
        cv2.rectangle(frame,(zone_x1,zone_y1),(zone_x2,zone_y2),(0,0,255),2)

        results = model(frame)
        detections = []

        for r in results:
            for box in r.boxes:
                if int(box.cls[0]) == 0:
                    x1,y1,x2,y2 = map(int, box.xyxy[0])
                    w,h = x2-x1,y2-y1
                    detections.append(([x1,y1,w,h],0.9,'person'))

        tracks = tracker.update_tracks(detections, frame=frame)

        for track in tracks:
            if not track.is_confirmed():
                continue

            threat_score = 0
            track_id = track.track_id
            l,t,r,b = map(int, track.to_ltrb())

            cx = (l+r)//2
            cy = (t+b)//2

            # Draw
            cv2.rectangle(frame,(l,t),(r,b),(0,255,0),2)
            cv2.circle(frame,(cx,cy),5,(255,0,0),-1)

            # LEFT / RIGHT MOVEMENT
            direction = ""
            if track_id in prev_x:
                if cx > prev_x[track_id]:
                    direction = "RIGHT"
                elif cx < prev_x[track_id]:
                    direction = "LEFT"

            prev_x[track_id] = cx

            # LINE CROSS
            if track_id in prev_pos:
                if prev_pos[track_id] < line_y and cy >= line_y:
                    threat_score += 2
            prev_pos[track_id] = cy

            # SPEED
            if track_id in prev_center:
                px,py = prev_center[track_id]
                speed = math.hypot(cx-px, cy-py)
                if speed > 20:
                    threat_score += 2
            prev_center[track_id] = (cx,cy)

            # ZONE
            if zone_x1 < cx < zone_x2 and zone_y1 < cy < zone_y2:
                threat_score += 3

            # FALL
            w_box,h_box = r-l,b-t
            if track_id not in fall_counter:
                fall_counter[track_id] = 0

            if w_box/h_box > 1.2:
                fall_counter[track_id] += 1
            else:
                fall_counter[track_id] = 0

            if fall_counter[track_id] > 10:
                threat_score += 10

            label = "NORMAL"
            color = (0,255,0)

            if threat_score >= 10:
                label = "EMERGENCY"
                color = (0,0,255)
            elif threat_score >= 6:
                label = "HIGH ALERT"
                color = (0,165,255)
            elif threat_score >= 3:
                label = "SUSPICIOUS"
                color = (0,255,255)

            cv2.putText(frame,f"ID {track_id} {label} {direction}",
                        (l,t-10),
                        cv2.FONT_HERSHEY_SIMPLEX,0.6,color,2)

        cv2.imshow("Video Analysis", frame)
        cv2.moveWindow("Video Analysis", 650, 0)

        if cv2.waitKey(1)==ord('q'):
            break

# ---------------- WEAPON ----------------
def weapon_detection(source):
    cap = cv2.VideoCapture(source)

    fourcc = cv2.VideoWriter_fourcc(*'XVID')
    out = cv2.VideoWriter("weapon_alert.avi", fourcc, 20.0, (640,480))

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame = cv2.resize(frame,(640,480))

        results = weapon_model(frame)

        for r in results:
            for box in r.boxes:
                if float(box.conf[0]) > 0.5:
                    x1,y1,x2,y2 = map(int, box.xyxy[0])

                    cv2.rectangle(frame,(x1,y1),(x2,y2),(0,0,255),2)
                    cv2.putText(frame,"WEAPON",(x1,y1-10),
                                cv2.FONT_HERSHEY_SIMPLEX,0.6,(0,0,255),2)

                    play_alarm()
                    send_email()
                    out.write(frame)

        cv2.imshow("Weapon Detection", frame)
        cv2.moveWindow("Weapon Detection", 300, 500)

        if cv2.waitKey(1)==ord('q'):
            break

# ---------------- TAMPER ----------------
def tamper_detection(source):
    cap = cv2.VideoCapture(source)

    prev_gray = None
    freeze_count = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame = cv2.resize(frame,(640,480))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        brightness = gray.mean()
        blur = cv2.Laplacian(gray, cv2.CV_64F).var()

        if prev_gray is not None:
            diff = cv2.absdiff(prev_gray, gray)
            change = diff.mean()

            if change < 2:
                freeze_count += 1
            else:
                freeze_count = 0

        prev_gray = gray

        if brightness < 70:
            alert = "DARK"
        elif blur < 80:
            alert = "BLUR"
        elif freeze_count > 30:
            alert = "FREEZE"
        else:
            alert = None

        if alert:
            cv2.putText(frame,f"TAMPER: {alert}",
                        (50,50),
                        cv2.FONT_HERSHEY_SIMPLEX,1,(0,0,255),3)

        cv2.imshow("Tamper Detection", frame)
        cv2.moveWindow("Tamper Detection", 0, 0)

        if cv2.waitKey(1)==ord('q'):
            break

# ---------------- MAIN ----------------
if __name__ == "__main__":

    t1 = threading.Thread(target=video_analysis, args=("../data/line_cross_test.mp4",))
    t2 = threading.Thread(target=tamper_detection, args=(0,))
    t3 = threading.Thread(target=weapon_detection, args=("../data/weapon.mp4",))

    t1.start()
    cv2.waitKey(500)
    t2.start()
    cv2.waitKey(500)
    t3.start()

    t1.join()
    t2.join()
    t3.join()