# IntelliWatch: AI-Based Real-Time Surveillance System

## Overview
IntelliWatch is an AI-powered surveillance system designed to transform traditional CCTV into an intelligent monitoring solution. It processes video feeds from a webcam or recorded source to detect people, track movement, identify camera tampering, detect weapons, compute threat levels, and trigger automated email alerts in real time. The system is built as an end-to-end pipeline combining computer vision with rule-based decision logic.

## Features
The system performs real-time object detection using YOLOv8, focusing on person detection for surveillance scenarios. It includes a custom-trained weapon detection model developed using Roboflow to detect knives and guns. Multi-person tracking is implemented using a centroid-based approach, assigning unique IDs and maintaining identity across frames. The system also detects camera tampering using three techniques: brightness analysis for blackout detection, Laplacian variance for blur detection, and frame difference analysis for freeze detection. A rule-based threat scoring system evaluates risk levels based on detected events and model confidence. Email alerts are triggered for high and critical threats with a cooldown mechanism to prevent spamming. The system also maintains structured event logs for monitoring and analysis.

## Core Logic

### Mathematical Threat Scoring
Threat scoring is computed using a weighted and confidence-adjusted formula:

Final Score = min(W × C, 100)

Where:
- W = predefined weight of detected event
- C = model confidence (0 to 1)

Example:
- Knife detected → W = 90  
- Confidence → C = 0.8  

Final Score = 90 × 0.8 = 72

### Threat Level Classification
The computed score is mapped to semantic threat levels:

0–30: Low  
30–60: Moderate  
60–80: High  
80–100: Critical  

This conversion allows numerical scores to be interpreted easily in real-world scenarios.

### Detection and Spatial Logic
Person detection is performed using YOLO with confidence filtering. Tracking assigns unique IDs, and the number of active tracked IDs represents the total person count. Line crossing is detected when the centroid of a tracked person satisfies the condition:

y_prev < L ≤ y_current

where L is the predefined boundary line.

Zone intrusion detection is implemented using a point-in-rectangle condition:

x1 < cx < x2 AND y1 < cy < y2

where (cx, cy) represents the centroid of the detected person.

### Weapon Detection
Weapon detection uses a custom-trained YOLOv8 model. The threat score is computed using confidence-weighted scoring, ensuring that higher certainty leads to higher threat values.

### Tamper Detection
Tamper detection is performed using three mathematical approaches:

Brightness Detection:
Brightness = mean(pixel values)  
If brightness < threshold → blackout detected

Blur Detection:
Blur = variance(Laplacian(image))  
If blur < threshold → image is blurred

Freeze Detection:
Change = mean(|frame_t − frame_t−1|)  
If change < threshold over multiple frames → feed is frozen

## Architecture
The system follows a sequential pipeline: video input is processed frame by frame using OpenCV, followed by object detection using YOLOv8. The detections are passed to a tracking module, then analyzed for weapon presence and tamper conditions. The threat scoring engine evaluates the scene, and based on the severity, alerts are triggered via email. All events are logged for further analysis.

## Tech Stack
The system is implemented in Python using Flask for the backend. OpenCV is used for video processing, YOLOv8 for object detection, and a custom centroid-based method for tracking. Email alerts are implemented using SMTP. Explainable AI is achieved using Grad-CAM. The weapon detection model is trained using Roboflow.

## Project Structure
The project consists of a data directory for input videos, a src directory containing modules such as detection, tracking, tamper detection, and alert handling, an outputs directory for storing results, a Flask application file, a requirements file, and the README.

## Installation
Clone the repository, navigate to the project directory, create a virtual environment, activate it, and install dependencies using the requirements file.

## Usage
Run the Flask application and access the system through the browser. The system will process video input, display detections, track individuals, detect tampering, compute threat levels, and send alerts when necessary.

## Testing
The system can be tested using scenarios such as normal activity (walking individuals), suspicious movement (running or crowd formation), weapon detection (knife or gun presence), and tamper conditions (covering the camera, blurring the lens, or freezing the feed).

Example:
- Knife detected (90)
- Confidence = 0.8  
→ Score = 72 → HIGH



### Threat Levels
prev_y < line_y AND current_y ≥ line_y

| Score | Level |
|------|------|
| 0–30 | LOW |
| 30–60 | MODERATE |
| 60–80 | HIGH |
| 80–100 | CRITICAL |

### Line Crossing

## Innovation
This project converts passive CCTV systems into intelligent, proactive systems capable of real-time analysis and response. It integrates detection, tracking, tamper detection, threat scoring. The inclusion of a custom-trained weapon detection model and tamper detection makes it a strong real-world application.
# Demo video
https://drive.google.com/file/d/1T5d2HnOBQDb7fSe4hkH2EsB3_oAw9qfp/view?usp=sharing

https://drive.google.com/file/d/1VONH_lXIA-tQaR-mVmbdGo-cSlnpdDP0/view?usp=sharing
## Conclusion
IntelliWatch demonstrates how AI can enhance surveillance systems by making them proactive, intelligent, and reliable. It showcases a complete pipeline from perception to decision-making and automated response, making it suitable for real-world security applications.
##
cd IntelliWatch
python -m venv intelli_env
intelli_env\Scripts\activate
pip install -r requirements.txt
python src/final_detection.py