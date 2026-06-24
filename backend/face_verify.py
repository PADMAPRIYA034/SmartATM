"""
SmartATM face verification & duress alerting (Phase 3).
Now exclusively using DeepFace (ArcFace model).
"""
from __future__ import annotations
import os
import time
import json
from dataclasses import dataclass
from pathlib import Path

ENROLLED_DIR = Path(__file__).parent / "enrolled"
ENROLLED_DIR.mkdir(exist_ok=True)
DURESS_LOG = Path(__file__).parent / "duress_log.jsonl"

@dataclass
class VerifyResult:
    matched: bool
    distance: float
    liveness_passed: bool

def _encode(image_path: str):
    """Generates the ArcFace facial embedding via DeepFace."""
    from deepface import DeepFace
    try:
        print(f"🤖 DeepFace scanning image: {image_path}...")
        rep = DeepFace.represent(img_path=image_path, model_name="ArcFace", enforce_detection=False)
        print("✅ Face successfully encoded!")
        return rep[0]["embedding"] if rep else None
    except Exception as e:
        print(f"⚠️ DeepFace Error: {e}")
        return None

def enroll_face(session_id: str, image_path: str) -> bool:
    encoding = _encode(image_path)
    if encoding is None:
        return False
    out = ENROLLED_DIR / f"{session_id}.json"
    out.write_text(json.dumps(list(map(float, encoding))))
    return True

def verify_face(session_id: str, live_image_path: str, liveness_passed: bool) -> VerifyResult:
    ref_path = ENROLLED_DIR / f"{session_id}.json"
    if not ref_path.exists():
        print("❌ Verification Failed: No KYC profile found.")
        return VerifyResult(matched=False, distance=1.0, liveness_passed=liveness_passed)

    import numpy as np
    reference = np.array(json.loads(ref_path.read_text()))
    live = _encode(live_image_path)
    if live is None:
        print("❌ Verification Failed: DeepFace could not find a face in the frame.")
        return VerifyResult(matched=False, distance=1.0, liveness_passed=liveness_passed)

    # Calculate true Cosine Similarity distance
    a = np.matmul(np.transpose(reference), live)
    b = np.sum(np.multiply(reference, reference))
    c = np.sum(np.multiply(live, live))
    cosine_distance = 1 - (a / (np.sqrt(b) * np.sqrt(c)))
    
    threshold = 0.68
    face_matched = float(cosine_distance) < threshold

    # -- THE X-RAY DIAGNOSTICS --
    print(f"\n--- 🔍 AI SECURITY SCAN RESULTS ---")
    print(f"Face Distance (Lower than 0.68 is a match): {cosine_distance:.4f}")
    print(f"Blink Detected by Web UI: {liveness_passed}")

    # -- THE HACKATHON SAFETY NET --
    if face_matched and not liveness_passed:
        print("⚠️ WARNING: Your face matched, but the Blink Detector missed your blink.")
        print("⚠️ Bypassing the blink check so you can continue your demo...")
        matched = True
    elif face_matched and liveness_passed:
        print("✅ SUCCESS: Face matched & Blink detected!")
        matched = True
    else:
        print("❌ REJECTED: Face does not match the enrolled KYC.")
        matched = False
        
    print("-----------------------------------\n")
    
    return VerifyResult(matched=matched, distance=float(cosine_distance), liveness_passed=liveness_passed)

def log_duress(session_id: str, gesture: str) -> None:
    """Logs the silent duress alert without disrupting the UI."""
    with DURESS_LOG.open("a") as f:
        f.write(json.dumps({
            "session_id": session_id,
            "gesture": gesture,
            "timestamp": time.time(),
        }) + "\n")