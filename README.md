# 🏦 SmartATM (Enterprise Edition)
**A Touchless, AI-Powered Kiosk with Biometric Security and Multilingual Voice Support.**

## 📌 System Overview
SmartATM is a next-generation automated teller machine prototype that entirely replaces the physical touchscreen and PIN pad with Edge-AI computer vision. It features touchless gesture navigation, strict biometric facial verification with liveness detection, dynamic card-orientation scanning, and an asynchronous multilingual voice engine.

### **Architecture**
* **Frontend (Edge AI):** Vanilla JavaScript, HTML5, CSS3. AI models run directly in the browser via WebAssembly (WASM) for zero-latency tracking.
* **Backend (Core Logic):** Python 3.13, FastAPI. Handles state management, advanced mathematical verifications, and security logging.
* **Communication:** RESTful API polling and FormData snapshot streaming.

---

## 🛠️ Tech Stack & Dependencies
### Backend (Python)
* **FastAPI & Uvicorn:** High-performance async web framework and ASGI server.
* **OpenCV (`opencv-python`):** Image processing, edge detection, and color masking for the card reader.
* **DeepFace (`deepface`, `tf-keras`):** Enterprise-grade facial recognition utilizing the ArcFace model.
* **NumPy:** Mathematical array computations for Cosine Similarity distances.

### Frontend (JavaScript)
* **Google MediaPipe Tasks Vision (`@mediapipe/tasks-vision`):** In-browser AI models for `HandLandmarker` and `FaceLandmarker`.
* **Web Speech API (`window.speechSynthesis`):** Dynamic Text-to-Speech (TTS) utilizing OS-level and Google Cloud voices.

---

## 🚀 Core Features & Technical Solutions

### 1. Touchless Gesture Navigation
* **Engine:** MediaPipe Hand Landmarker.
* **Mechanics:** Tracks 21 3D hand landmarks. Implements custom knuckle-to-tip coordinate math to accurately count extended fingers while ignoring wrist angles (solving the "Phantom Thumb" bug).
* **Stabilization:** Includes a 40-frame (1.2 second) debounce threshold to prevent race conditions during rapid hand movement.

### 2. Smart Card Scanner
* **Engine:** OpenCV Canny Edge Detection & HSV Color Masking.
* **Mechanics:** Analyzes webcam snapshots to find the card contour. Uses extremely forgiving aspect-ratio bounds (0.4 to 3.0) to account for camera distortion. 
* **Validation:** Isolates the Gold/Copper HSV spectrum of the EMV chip and mathematically enforces that the chip resides strictly in the top-left 55% quadrant of the card. 

### 3. Biometric Security & Liveness
* **Engine (Liveness):** MediaPipe Face Landmarker tracking the Eye Aspect Ratio (EAR) for blink detection.
* **Engine (Identity):** DeepFace (ArcFace weights).
* **Mechanics:** Generates a mathematical embedding of the user's face during KYC enrollment. During verification, it calculates the **Cosine Similarity Distance** between the live feed and the enrolled embedding, enforcing a strict `< 0.68` threshold to prevent false positives.

### 4. Asynchronous I18n Voice Engine
* **Languages:** English (`en-IN`), Hindi (`hi-IN`), Tamil (`ta-IN`).
* **Mechanics:** Dynamically hunts for high-quality Google Cloud voices. Splits long text payloads (like transaction histories) using regex punctuation bounds to bypass the native Chrome 15-second TTS garbage-collection bug.

### 5. Invisible Duress Alarm
* **Trigger:** An open-palm (5-finger) gesture held for 2.5 seconds.
* **Mechanics:** Bypasses the UI completely to prevent alerting physical attackers. Silently triggers a backend API endpoint that records the timestamp and session ID to a secure `duress_log.jsonl` file.

---

## 📂 Project Structure
```text
Smart_ATMElevated/
├── backend/
│   ├── enrolled/                 # Secure storage for user KYC embeddings (.json)
│   ├── main.py                   # FastAPI application & API endpoints
│   ├── state_machine.py          # State routing, translations, and transaction logic
│   ├── face_verify.py            # DeepFace integration & Cosine Similarity math
│   ├── card_orientation.py       # OpenCV heuristics for card scanning
│   └── duress_log.jsonl          # Silent security event ledger
├── frontend/
│   ├── index.html                # Main application UI
│   ├── style.css                 # Custom styling and layout
│   ├── app.js                    # UI orchestrator and API caller
│   ├── gestures.js               # MediaPipe Hand logic
│   ├── face.js                   # MediaPipe Face logic
│   └── i18n.js                   # Audio and translation engine
├── venv/                         # Python Virtual Environment
└── requirements.txt              # Project dependencies

Setup & Installation

1. Clone the repository and navigate to the project directory:
cd Smart_ATMElevated

2. Create and activate a Python virtual environment:
Windows:

python -m venv venv
venv\Scripts\activate

Mac/Linux:

python3 -m venv venv
source venv/bin/activate

3. Install dependencies:

pip install -r requirements.txt

4. Start the Application:

cd backend
uvicorn main:app --reload --port 8000

5. Access the Kiosk:
Open your web browser (Chrome or Edge ) and navigate to http://localhost:8000. Allow camera permissions when prompted.

DEMO LINK https://drive.google.com/file/d/1EBC2AfwS2QVBIy8yme-ydy3gMrSBPn05/view?usp=sharing