import cv2
import math
from ultralytics import YOLO
from deep_sort_realtime.deepsort_tracker import DeepSort

# ---------------- LOAD MODELS ----------------
model = YOLO("yolov8n.pt")
tracker = DeepSort(max_age=30)

# ---------------- VIDEO ----------------
cap = cv2.VideoCapture("../data/line_cross_test.mp4")

# ---------------- LINE ----------------
line_y = 250

# ---------------- ZONE ----------------
zone_x1, zone_y1 = 200, 100
zone_x2, zone_y2 = 450, 350

# ---------------- STORAGE ----------------
previous_positions = {}      # for line crossing
previous_x_positions = {}   # for direction
previous_centers = {}       # for speed
crossed_ids = set()
zone_ids = set()

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    frame = cv2.resize(frame, (640, 480))

    # Draw line
    cv2.line(frame, (0, line_y), (640, line_y), (0, 0, 255), 2)

    # Draw zone
    cv2.rectangle(frame,
                  (zone_x1, zone_y1),
                  (zone_x2, zone_y2),
                  (0, 0, 255), 2)

    # ---------------- DETECTION ----------------
    results = model(frame)
    detections = []

    for r in results:
        for box in r.boxes:
            cls = int(box.cls[0])
            conf = float(box.conf[0])
            label = model.names[cls]

            if label == "person" and conf > 0.5:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                w = x2 - x1
                h = y2 - y1

                detections.append(([x1, y1, w, h], conf, 'person'))

    # ---------------- TRACKING ----------------
    tracks = tracker.update_tracks(detections, frame=frame)

    for track in tracks:
        if not track.is_confirmed():
            continue

        track_id = track.track_id
        l, t, r, b = map(int, track.to_ltrb())

        # Center
        cx = int((l + r) / 2)
        cy = int((t + b) / 2)

        # Draw box
        cv2.rectangle(frame, (l, t), (r, b), (0, 255, 0), 2)
        cv2.putText(frame, f"ID {track_id}",
                    (l, t - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 255, 0), 2)

        cv2.circle(frame, (cx, cy), 5, (255, 0, 0), -1)

        # ---------------- DIRECTION ----------------
        direction = ""
        if track_id in previous_x_positions:
            prev_x = previous_x_positions[track_id]

            if abs(cx - prev_x) > 5:
                if cx > prev_x:
                    direction = "RIGHT →"
                else:
                    direction = "← LEFT"

        previous_x_positions[track_id] = cx

        cv2.putText(frame, direction,
                    (l, b + 20),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (255, 255, 0), 2)

        # ---------------- LINE CROSSING ----------------
        if track_id in previous_positions:
            prev_y = previous_positions[track_id]

            if prev_y < line_y and cy >= line_y:
                if track_id not in crossed_ids:
                    print(f"ID {track_id} crossed DOWN ↓")
                    crossed_ids.add(track_id)

            elif prev_y > line_y and cy <= line_y:
                if track_id not in crossed_ids:
                    print(f"ID {track_id} crossed UP ↑")
                    crossed_ids.add(track_id)

        previous_positions[track_id] = cy

        # ---------------- SPEED ----------------
        speed = 0
        if track_id in previous_centers:
            px, py = previous_centers[track_id]
            distance = math.hypot(cx - px, cy - py)
            speed = distance

        previous_centers[track_id] = (cx, cy)

        cv2.putText(frame, f"Speed: {int(speed)}",
                    (l, b + 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (0, 255, 255), 2)

        if speed > 20:
            cv2.putText(frame, "FAST!",
                        (l, b + 60),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5, (0, 0, 255), 2)

        # ---------------- ZONE DETECTION ----------------
        if zone_x1 < cx < zone_x2 and zone_y1 < cy < zone_y2:
            if track_id not in zone_ids:
                print(f"ID {track_id} entered zone")
                zone_ids.add(track_id)

            cv2.putText(frame, "IN ZONE!",
                        (l, t - 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (0, 0, 255), 2)

    # ---------------- DISPLAY ----------------
    cv2.imshow("Week3 System (Line + Direction + Speed + Zone)", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()