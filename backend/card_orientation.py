"""
SmartATM card-orientation detection heuristics.
(Strict Corner Math & Gold EMV Tracking)
"""
from __future__ import annotations
import cv2
import numpy as np
from dataclasses import dataclass

CORRECTIONS = {
    "chip_down": "Flip the card top to bottom, chip should face up.",
    "sideways": "Turn the card so the long edge is horizontal.",
    "flipped": "Turn the card over, chip side facing the camera.",
    "no_card": "Hold your card steady in front of the camera.",
}

@dataclass
class OrientationResult:
    orientation: str
    confidence: float
    correction: str | None

def _find_card_contour(frame: np.ndarray):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (7, 7), 0)
    
    # Keeps the forgiving edge detection so hands don't break the shape
    edges = cv2.Canny(blur, 20, 80)
    edges = cv2.dilate(edges, np.ones((7, 7), np.uint8), iterations=2)
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    
    if not contours:
        return None

    frame_area = frame.shape[0] * frame.shape[1]
    
    for c in sorted(contours, key=cv2.contourArea, reverse=True):
        area = cv2.contourArea(c)
        if area > 0.9 * frame_area:
            continue
        if area < 0.02 * frame_area:
            break
            
        x, y, w, h = cv2.boundingRect(c)
        aspect = w / float(max(h, 1))
        
        if 0.4 < aspect < 3.0:
            return c
            
    return None

def _find_chip(frame: np.ndarray, card_box):
    x, y, w, h = card_box
    roi = frame[y:y + h, x:x + w]
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    
    # STRICT FIX: Only look for the distinct Gold/Copper color of the EMV chip
    # This stops the AI from thinking white walls or fingers are "silver chips"
    gold = cv2.inRange(hsv, (15, 60, 80), (45, 255, 255))
    
    mask = cv2.dilate(gold, np.ones((5, 5), np.uint8), iterations=1)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    chip_candidates = []
    for c in contours:
        area = cv2.contourArea(c)
        if area < 0.003 * w * h or area > 0.35 * w * h:
            continue
            
        cx, cy, cw, ch = cv2.boundingRect(c)
        aspect = cw / max(ch, 1)
        if 0.6 < aspect < 3.5:
            chip_candidates.append((area, cx, cy, cw, ch))
            
    if not chip_candidates:
        return None
        
    chip_candidates.sort(reverse=True)
    _, cx, cy, cw, ch = chip_candidates[0]
    return cx, cy, cw, ch

def detect_orientation(frame: np.ndarray) -> OrientationResult:
    card = _find_card_contour(frame)
    
    if card is None:
        return OrientationResult("no_card", 0.0, CORRECTIONS["no_card"])

    x, y, w, h = cv2.boundingRect(card)
    sideways = w < h * 0.85 
    
    if sideways:
        return OrientationResult("sideways", 0.6, CORRECTIONS["sideways"])

    chip = _find_chip(frame, (x, y, w, h))
    if chip is None:
        # If we found the card but no chip, it is definitively flipped!
        return OrientationResult("flipped", 0.55, CORRECTIONS["flipped"])

    cx, cy, cw, ch = chip
    
    # Calculate exactly where the chip is relative to the card's dimensions
    relative_y = cy / max(h, 1)
    relative_x = cx / max(w, 1)

    # STRICT MATH: The chip MUST be in the top-left 55% of the card!
    if relative_y < 0.55 and relative_x < 0.55:
        return OrientationResult("chip_up", 0.85, None)
        
    return OrientationResult("chip_down", 0.7, CORRECTIONS["chip_down"])

def decode_image(file_bytes: bytes) -> np.ndarray:
    arr = np.frombuffer(file_bytes, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)