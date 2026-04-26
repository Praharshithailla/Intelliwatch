from ultralytics import YOLO
import cv2
model = YOLO("yolov8n.pt")
img=cv2.imread("../data/test.jpg")
results = model(img)
for r in results:
    for box in r.boxes:
        cls=int(box.cls[0])
        conf=float(box.conf[0])
        label=model.names[cls]
        if label=="person" and conf>0.5:
              x1, y1, x2, y2 = map(int, box.xyxy[0])
              cv2.rectangle(img, (x1,y1), (x2,y2), (0,255,0), 2)
              cv2.putText(img, f"{label} {conf:.2f}",
                        (x1, y1-10),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6, (0,255,0), 2)
cv2.imshow("Filtered Detection",img)
cv2.waitKey(0)
cv2.destroyAllWindows()

