import cv2

cap = cv2.VideoCapture(0)

prev_gray = None
freeze_count = 0

while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame = cv2.resize(frame, (640, 480))

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    brightness = gray.mean()
    blur_value = cv2.Laplacian(gray, cv2.CV_64F).var()

    # Freeze detection
    if prev_gray is not None:
        diff = cv2.absdiff(prev_gray, gray)
        change = diff.mean()

        if change < 2:
            freeze_count += 1
        else:
            freeze_count = 0

    prev_gray = gray

    alert = None

    if brightness < 70:
        alert = "⚠️ DARK TAMPERING"

    elif blur_value < 80:
        alert = "⚠️ BLUR TAMPERING"

    elif freeze_count > 30:
        alert = "⚠️ FREEZE TAMPERING"

    # Debug info
    cv2.putText(frame, f"B:{int(brightness)} Blur:{int(blur_value)}",
                (10, 450),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5, (255,255,255), 1)

    if alert:
        cv2.putText(frame, alert, (50, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1, (0, 0, 255), 3)

    cv2.imshow("Tamper Detection", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()