import cv2

cap = cv2.VideoCapture("../data/weapon.mp4")

while True:
    ret, frame = cap.read()
    if not ret:
        print("Not reading")
        break

    cv2.imshow("test", frame)

    if cv2.waitKey(1)==ord('q'):
        break