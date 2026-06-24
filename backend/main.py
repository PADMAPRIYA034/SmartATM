"""
SmartATM - FastAPI Backend (Finalized Enterprise Version)
"""
from __future__ import annotations
import os
import tempfile
import uvicorn
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel

import state_machine as sm
import card_orientation as co
import face_verify as fv

app = FastAPI()

class GestureIn(BaseModel):
    fingers: int

class WithdrawIn(BaseModel):
    amount: int

class DuressIn(BaseModel):
    gesture: str

def _require_session(sid: str) -> sm.Session:
    s = sm.get_session(sid)
    if not s:
        raise HTTPException(404, "Session not found")
    return s

@app.post("/api/session/start")
def start_session():
    s = sm.new_session()
    return {"session_id": s.id, "state": s.state, "prompt": s.prompt(), "language": s.language}

# === CORE MENU & GESTURE LOGIC ===
@app.post("/api/session/{sid}/gesture")
def submit_gesture(sid: str, body: GestureIn):
    s = _require_session(sid)
    if not (1 <= body.fingers <= 4):
        raise HTTPException(400, "fingers must be 1-4")

    sm.advance_with_gesture(s, body.fingers)

    extra = {}
    if s.state == "BALANCE_READ":
        extra["balance"] = s.balance
    elif s.state == "STATEMENT_READ":
        # FIX: Reads up to 10 transactions. Uses PERIODS instead of commas 
        # so the text-to-speech engine takes a natural breath between each one!
        extra["history"] = ". ".join(s.history[:10])
        
    return {"state": s.state, "prompt": s.prompt(**extra), "language": s.language}

@app.post("/api/session/{sid}/withdraw")
def withdraw_funds(sid: str, body: WithdrawIn):
    s = _require_session(sid)
    if s.balance >= body.amount:
        s.balance -= body.amount
        s.history.insert(0, f"Withdrew {body.amount}")
        s.state = "WITHDRAW_DONE"
        spoken = s.prompt("WITHDRAW_DONE", balance=s.balance)
    else:
        s.state = "MAIN_MENU"
        spoken = s.prompt("WITHDRAW_FAIL")
        
    return {"state": s.state, "prompt": spoken, "language": s.language}

@app.post("/api/session/{sid}/return-to-menu")
def return_to_menu(sid: str):
    s = _require_session(sid)
    s.state = "MAIN_MENU"
    return {"state": s.state, "prompt": s.prompt(), "language": s.language}

@app.post("/api/session/{sid}/finish")
def finish_session(sid: str):
    s = _require_session(sid)
    s.state = "DONE"
    return {"state": s.state, "prompt": s.prompt(), "language": s.language}

@app.post("/api/session/{sid}/duress")
def trigger_duress(sid: str, body: DuressIn):
    fv.log_duress(sid, body.gesture)
    return {"status": "silent_alarm_triggered"}

# === HARDWARE & SENSOR LOGIC ===
@app.post("/api/session/{sid}/card-orientation")
async def check_card_orientation(sid: str, frame: UploadFile = File(...)):
    s = _require_session(sid)
    image_bytes = await frame.read()
    img = co.decode_image(image_bytes)
    if img is None:
        raise HTTPException(400, "could not decode image")

    result = co.detect_orientation(img)
    if result.orientation == "chip_up":
        s.card_orientation_ok = True
        s.state = "AUTH_PIN" 
        spoken = s.prompt("CARD_ORIENT_OK") + " " + s.prompt("AUTH_PIN")
    else:
        spoken = s.prompt("CARD_ORIENT_BAD", correction=result.correction)

    return {
        "orientation": result.orientation,
        "confidence": result.confidence,
        "card_orientation_ok": s.card_orientation_ok,
        "state": s.state,
        "prompt": spoken,
    }

@app.post("/api/session/{sid}/pin-complete")
def complete_pin(sid: str):
    s = _require_session(sid)
    s.state = "FACE_VERIFY"
    return {"state": s.state, "prompt": s.prompt(), "language": s.language}

def _save_temp(data: bytes) -> str:
    fd, path = tempfile.mkstemp(suffix=".jpg")
    os.close(fd) 
    with open(path, "wb") as f:
        f.write(data)
    return path

@app.post("/api/session/{sid}/enroll-face")
async def enroll_face(sid: str, photo: UploadFile = File(...)):
    s = _require_session(sid)
    path = _save_temp(await photo.read())
    try:
        ok = fv.enroll_face(sid, path)
    finally:
        os.remove(path)
    if not ok:
        raise HTTPException(422, "Face not detected/enrolled")
    return {"status": "ok"}

@app.post("/api/session/{sid}/verify-face")
async def verify_face(sid: str, frame: UploadFile = File(...), liveness_passed: bool = False):
    s = _require_session(sid)
    path = _save_temp(await frame.read())
    try:
        res = fv.verify_face(sid, path, liveness_passed)
    finally:
        os.remove(path)
        
    if res.matched:
        s.face_verified = True
        s.state = "MAIN_MENU"
        prompt = s.prompt("MAIN_MENU")
    else:
        s.state = "FACE_VERIFY"
        prompt = s.prompt("FACE_FAIL") + " " + s.prompt("FACE_VERIFY")

    return {
        "matched": res.matched,
        "distance": res.distance,
        "liveness_passed": res.liveness_passed,
        "state": s.state,
        "prompt": prompt,
        "language": s.language
    }

# === FRONTEND ROUTING ===
@app.get("/")
def serve_index():
    return FileResponse("../frontend/index.html")

@app.get("/{file_name}")
def serve_file(file_name: str):
    return FileResponse(f"../frontend/{file_name}")