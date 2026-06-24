"""
SmartATM state machine.
Updated: Language-First Flow & Full Translations
"""
from __future__ import annotations
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional

# Comprehensive translations for every state
PROMPTS = {
    "en": {
        "LANGUAGE_SELECT": "Welcome to SmartATM. Show 1 finger for English, 2 for Hindi, 3 for Tamil.",
        "CARD_INSERT": "Language selected. Please insert your card, chip facing up.",
        "CARD_ORIENT_BAD": "Card not recognized. {correction}",
        "CARD_ORIENT_OK": "Card accepted.",
        "AUTH_PIN": "Please enter your four digit PIN on the keypad.",
        "FACE_VERIFY": "Please look at the camera for a quick security check.",
        "FACE_FAIL": "We could not verify your identity. Please try again or ask for help.",
        "MAIN_MENU": "Main menu. 1 finger: withdraw cash. 2 fingers: check balance. 3 fingers: mini statement. 4 fingers: help.",
        "WITHDRAW_AMOUNT": "Withdrawal selected. Please enter the amount using the keypad.",
        "WITHDRAW_DONE": "Transaction successful. Your new balance is {balance} rupees. Please collect your cash.",
        "WITHDRAW_FAIL": "Insufficient funds for this transaction.",
        "BALANCE_READ": "Your available balance is {balance} rupees.",
        "STATEMENT_READ": "Your recent transactions are: {history}.",
        "HELP": "Calling a human assistant now. Please wait.",
        "DONE": "Thank you for banking with SmartATM. Please take your card.",
    },
    "hi": {
        "LANGUAGE_SELECT": "स्मार्ट एटीएम में आपका स्वागत है। अंग्रेजी के लिए 1, हिंदी के लिए 2, तमिल के लिए 3 उंगलियां दिखाएं।",
        "CARD_INSERT": "भाषा चुनी गई। कृपया अपना कार्ड डालें, चिप ऊपर की ओर हो।",
        "CARD_ORIENT_BAD": "कार्ड की पहचान नहीं हो सकी। {correction}",
        "CARD_ORIENT_OK": "कार्ड स्वीकार कर लिया गया।",
        "AUTH_PIN": "कृपया कीपैड पर अपना 4 अंकों का पिन दर्ज करें।",
        "FACE_VERIFY": "सुरक्षा जांच के लिए कृपया कैमरे की ओर देखें।",
        "FACE_FAIL": "हम आपकी पहचान सत्यापित नहीं कर सके। कृपया पुनः प्रयास करें।",
        "MAIN_MENU": "मुख्य मेनू। 1 उंगली: नकद निकासी। 2 उंगलियां: शेष राशि। 3 उंगलियां: मिनी स्टेटमेंट। 4 उंगलियां: मदद।",
        "WITHDRAW_AMOUNT": "निकासी चुनी गई। कृपया कीपैड का उपयोग करके राशि दर्ज करें।",
        "WITHDRAW_DONE": "लेनदेन सफल। आपका नया बैलेंस {balance} रुपये है। कृपया अपनी नकदी ले लें।",
        "WITHDRAW_FAIL": "इस लेनदेन के लिए अपर्याप्त धनराशि।",
        "BALANCE_READ": "आपका उपलब्ध बैलेंस {balance} रुपये है।",
        "STATEMENT_READ": "आपके हाल के लेनदेन हैं: {history}।",
        "HELP": "मानव सहायक को कॉल किया जा रहा है। कृपया प्रतीक्षा करें।",
        "DONE": "स्मार्ट एटीएम का उपयोग करने के लिए धन्यवाद।",
    },
    "ta": {
        "LANGUAGE_SELECT": "SmartATMக்கு வரவேற்கிறோம். ஆங்கிலத்திற்கு 1, இந்திக்கு 2, தமிழுக்கு 3 விரல்களைக் காட்டுங்கள்.",
        "CARD_INSERT": "மொழி தேர்ந்தெடுக்கப்பட்டது. தயவுசெய்து உங்கள் கார்டை செருகவும், சிப் மேல்நோக்கி.",
        "CARD_ORIENT_BAD": "கார்டு அங்கீகரிக்கப்படவில்லை. {correction}",
        "CARD_ORIENT_OK": "கார்டு ஏற்றுக்கொள்ளப்பட்டது.",
        "AUTH_PIN": "கீபேடில் உங்கள் 4 இலக்க பின்னை உள்ளிடவும்.",
        "FACE_VERIFY": "பாதுகாப்பு சோதனைக்கு கேமராவைப் பார்க்கவும்.",
        "FACE_FAIL": "உங்கள் அடையாளத்தை சரிபார்க்க முடியவில்லை. மீண்டும் முயற்சிக்கவும்.",
        "MAIN_MENU": "முதன்மை மெனு. 1 விரல்: பணம் எடுக்க. 2 விரல்கள்: இருப்பு. 3 விரல்கள்: அறிக்கை. 4 விரல்கள்: உதவி.",
        "WITHDRAW_AMOUNT": "பணம் எடுக்க தேர்ந்தெடுக்கப்பட்டது. கீபேடை பயன்படுத்தி தொகையை உள்ளிடவும்.",
        "WITHDRAW_DONE": "பரிவர்த்தனை வெற்றி. உங்கள் புதிய இருப்பு {balance} ரூபாய். பணத்தை எடுத்துக்கொள்ளவும்.",
        "WITHDRAW_FAIL": "இந்த பரிவர்த்தனைக்கு போதிய பணம் இல்லை.",
        "BALANCE_READ": "உங்கள் தற்போதைய இருப்பு {balance} ரூபாய்.",
        "STATEMENT_READ": "உங்கள் சமீபத்திய பரிவர்த்தனைகள்: {history}.",
        "HELP": "உதவியாளரை அழைக்கிறோம். காத்திருக்கவும்.",
        "DONE": "SmartATM ஐ பயன்படுத்தியதற்கு நன்றி.",
    }
}

TRANSITIONS = {
    "MAIN_MENU": {1: "WITHDRAW_AMOUNT", 2: "BALANCE_READ", 3: "STATEMENT_READ", 4: "HELP"}
}

LANGUAGE_BY_GESTURE = {1: "en", 2: "hi", 3: "ta"}

@dataclass
class Session:
    id: str
    state: str = "LANGUAGE_SELECT" # Starts here now!
    language: str = "en"
    balance: int = 24500
    history: list[str] = field(default_factory=lambda: ["Account opened: ₹24500"]) # Real history
    card_orientation_ok: bool = False
    face_verified: bool = False
    duress_flagged: bool = False
    created_at: float = field(default_factory=time.time)
    last_update: float = field(default_factory=time.time)

    def prompt(self, key: Optional[str] = None, **fmt) -> str:
        key = key or self.state
        table = PROMPTS.get(self.language, PROMPTS["en"])
        text = table.get(key) or PROMPTS["en"].get(key, "")
        try:
            return text.format(**fmt)
        except (KeyError, IndexError):
            return text

SESSIONS: dict[str, Session] = {}

def new_session() -> Session:
    sid = str(uuid.uuid4())[:8]
    s = Session(id=sid)
    SESSIONS[sid] = s
    return s

def get_session(sid: str) -> Optional[Session]:
    return SESSIONS.get(sid)

def advance_with_gesture(session: Session, fingers: int) -> Session:
    session.last_update = time.time()
    
    # 1. Handle initial language selection
    if session.state == "LANGUAGE_SELECT" and fingers in LANGUAGE_BY_GESTURE:
        session.language = LANGUAGE_BY_GESTURE[fingers]
        session.state = "CARD_INSERT"
        return session

    # 2. Handle main menu routing
    next_state = TRANSITIONS.get(session.state, {}).get(fingers)
    if next_state:
        session.state = next_state

    return session