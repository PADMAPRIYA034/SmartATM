const API = ""; // same-origin: FastAPI serves this frontend directly

const els = {
  promptText: document.getElementById("promptText"),
  promptSub: document.getElementById("promptSub"),
  voiceRing: document.getElementById("voiceRing"),
  video: document.getElementById("video"),
  overlay: document.getElementById("overlay"),
  cameraBadge: document.getElementById("cameraBadge"),
  captureCardBtn: document.getElementById("captureCardBtn"),
  enrollFaceBtn: document.getElementById("enrollFaceBtn"),
  verifyFaceBtn: document.getElementById("verifyFaceBtn"),
  steps: document.getElementById("steps"),
  judgeToggle: document.getElementById("judgeToggle"),
  judgeLog: document.getElementById("judgeLog"),
};

let sessionId = null;
let language = "en";
let currentState = "LANGUAGE_SELECT"; 

// GESTURE STATES: Defines which states are allowed to listen for 1-4 finger gestures
const GESTURE_STATES = new Set(["LANGUAGE_SELECT", "MAIN_MENU"]);
const TERMINAL_SUBSTATES = new Set(["WITHDRAW_DONE", "BALANCE_READ", "STATEMENT_READ", "HELP"]);

let fiveHoldStart = null;
const DURESS_HOLD_MS = 2500;
let duressArmed = true; 

function log(...args) {
  const line = args.map((a) => (typeof a === "string" ? a : JSON.stringify(a))).join(" ");
  els.judgeLog.textContent += line + "\n";
  els.judgeLog.scrollTop = els.judgeLog.scrollHeight;
  console.log("[SmartATM]", ...args);
}

async function api(path, opts = {}) {
  const res = await fetch(`${API}/api/session/${sessionId}${path}`, opts);
  if (!res.ok) throw new Error(`${path} -> ${res.status}`);
  return res.json();
}

function updateSteps(state) {
  const order = ["LANGUAGE_SELECT", "CARD_INSERT", "AUTH_PIN", "FACE_VERIFY", "MAIN_MENU", "DONE"];
  const effective = TERMINAL_SUBSTATES.has(state) || state === "WITHDRAW_AMOUNT" ? "MAIN_MENU" : state;
  const idx = order.indexOf(effective);
  [...els.steps.children].forEach((li, i) => {
    li.classList.toggle("active", i === idx);
    li.classList.toggle("done", i < idx);
  });
}

function showStateControls(state) {
  els.captureCardBtn.hidden = state !== "CARD_INSERT";
  els.enrollFaceBtn.hidden = state !== "FACE_VERIFY";
  els.verifyFaceBtn.hidden = state !== "FACE_VERIFY";

  // Clean up old dynamic buttons
  document.getElementById("pinBtn")?.remove();
  document.getElementById("pinInput")?.remove();
  document.getElementById("amountBtn")?.remove();
  document.getElementById("amountInput")?.remove();
  document.getElementById("finishBtn")?.remove(); // NEW: Clean up finish button

  // Create UI for PIN Entry
  // Create UI for PIN Entry
  if (state === "AUTH_PIN") {
    const input = document.createElement("input");
    input.type = "password"; input.id = "pinInput"; input.placeholder = "Enter 4-digit PIN";
    input.className = "ghost-input";
    
    const btn = document.createElement("button");
    btn.id = "pinBtn"; btn.className = "ghost-btn"; btn.textContent = "Submit PIN";
    btn.onclick = async () => {
      if(input.value.length >= 4) {
        
        // THE FIX: Save the data returned from Python, and immediately apply it!
        const data = await api("/pin-complete", { method: "POST" });
        FaceEngine.resetLivenessWindow();
        await applyPromptResponse(data); 
        
      }
    };
    els.video.closest(".camera-panel").querySelector(".camera-actions").append(input, btn);
  }
  
  // Create UI for Withdrawal Entry
  if (state === "WITHDRAW_AMOUNT") {
    const input = document.createElement("input");
    input.type = "number"; input.id = "amountInput"; input.placeholder = "Amount (₹)";
    input.className = "ghost-input";
    
    const btn = document.createElement("button");
    btn.id = "amountBtn"; btn.className = "ghost-btn"; btn.textContent = "Withdraw";
    btn.onclick = async () => {
      const amt = parseInt(input.value);
      if(amt > 0) {
        const res = await fetch(`${API}/api/session/${sessionId}/withdraw`, {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({ amount: amt })
        });
        await applyPromptResponse(await res.json());
      }
    };
    els.video.closest(".camera-panel").querySelector(".camera-actions").append(input, btn);
  }

  // NEW: Create the Red "Finish" Button for the Main Menu
  if (state === "MAIN_MENU" || TERMINAL_SUBSTATES.has(state)) {
    const btn = document.createElement("button");
    btn.id = "finishBtn"; btn.className = "ghost-btn"; 
    btn.style.borderColor = "#ef4444"; // Red color
    btn.style.color = "#ef4444";
    btn.textContent = "Finish Transaction";
    btn.onclick = onFinish; // Automatically calls your onFinish API
    els.video.closest(".camera-panel").querySelector(".camera-actions").append(btn);
  }
}

async function applyPromptResponse(data) {
  currentState = data.state;
  language = data.language || language;
  els.promptText.textContent = data.prompt;
  els.promptSub.textContent = (I18N[language] || I18N.en).caption;
  updateSteps(currentState);
  showStateControls(currentState);
  log(currentState, data);

  els.voiceRing.classList.add("speaking");
  await speak(data.prompt, language);
  els.voiceRing.classList.remove("speaking");

  // THE AUTO-LOOP FIX!
  // If we hit a dead-end state (like checking balance), wait 2 seconds, then auto-return to main menu.
  if (TERMINAL_SUBSTATES.has(currentState)) {
      setTimeout(async () => {
          const nextData = await api("/return-to-menu", { method: "POST" });
          await applyPromptResponse(nextData);
      }, 2000);
  }

  if (currentState === "DONE") {
    setTimeout(restart, 4000);
  }
}

async function startSession() {
  const res = await fetch(`${API}/api/session/start`, { method: "POST" });
  const data = await res.json();
  sessionId = data.session_id;
  await applyPromptResponse(data);
}

async function restart() {
  GestureEngine.resetDebounce();
  fiveHoldStart = null;
  duressArmed = true;
  await startSession();
}

async function onCaptureCard() {
  const blob = await FaceEngine.captureFrameBlob(els.video);
  const form = new FormData();
  form.append("frame", blob, "card.jpg");
  
  const res = await fetch(`${API}/api/session/${sessionId}/card-orientation`, { method: "POST", body: form });
  const data = await res.json();
  
  els.cameraBadge.textContent = `card: ${data.orientation}`;
  await applyPromptResponse(data);

  // Auto-retry loop for card orientation
  if (data.orientation !== "chip_up") {
      setTimeout(onCaptureCard, 4000); 
  }
}

async function onPinComplete() {
  const data = await api("/pin-complete", { method: "POST" });
  FaceEngine.resetLivenessWindow();
  await applyPromptResponse(data);
}

async function onEnrollFace() {
  els.promptSub.textContent = "Scanning face... please hold still.";
  const blob = await FaceEngine.captureFrameBlob(els.video);
  const form = new FormData();
  form.append("photo", blob, "kyc.jpg");

  try {
    const res = await fetch(`${API}/api/session/${sessionId}/enroll-face`, { method: "POST", body: form });
    
    if (!res.ok) {
       els.promptSub.textContent = "❌ Enrollment failed. Ensure your face is clearly visible and try again.";
       return;
    }
    
    FaceEngine.resetLivenessWindow(); 
    els.promptSub.textContent = "✅ KYC photo enrolled! Now blink deeply once, then tap Verify face.";
    
  } catch (e) {
    els.promptSub.textContent = "Network error during enrollment.";
  }
}

async function onVerifyFace() {
  const blob = await FaceEngine.captureFrameBlob(els.video);
  const form = new FormData();
  form.append("frame", blob, "live.jpg");
  form.append("liveness_passed", String(FaceEngine.hasLiveBlink()));
  const res = await fetch(`${API}/api/session/${sessionId}/verify-face`, { method: "POST", body: form });
  const data = await res.json();
  log("face verify", data);
  await applyPromptResponse(data);
}

async function onFinish() {
  const data = await api("/finish", { method: "POST" });
  await applyPromptResponse(data);
}

async function submitGesture(fingers) {
  const data = await api("/gesture", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ fingers }),
  });
  GestureEngine.resetDebounce();
  await applyPromptResponse(data);
}

async function sendDuressAlert() {
  try {
    await api("/duress", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ gesture: "open_hand_hold" }),
    });
  } catch (e) { }
}

els.captureCardBtn.addEventListener("click", onCaptureCard);
els.enrollFaceBtn.addEventListener("click", onEnrollFace);
els.verifyFaceBtn.addEventListener("click", onVerifyFace);
els.judgeToggle.addEventListener("click", () => els.judgeLog.classList.toggle("open"));

async function main() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false });
    els.video.srcObject = stream;
    await new Promise((r) => (els.video.onloadedmetadata = r));
  } catch (e) {
    els.promptText.textContent = "Camera access is required for SmartATM.";
    log("camera error", e.message);
    return;
  }

  await Promise.all([GestureEngine.init(), FaceEngine.init()]);

  GestureEngine.start(els.video, els.overlay, {
    onLiveCount: (count) => {
      els.cameraBadge.textContent = `gesture: ${count ?? "—"}`;

      if (count === 5) {
        if (fiveHoldStart === null) fiveHoldStart = performance.now();
        else if (duressArmed && performance.now() - fiveHoldStart >= DURESS_HOLD_MS) {
          duressArmed = false;
          sendDuressAlert();
        }
      } else {
        fiveHoldStart = null;
        duressArmed = true;
      }
    },
    onStableGesture: (count) => {
      if (GESTURE_STATES.has(currentState) && count >= 1 && count <= 4) {
        submitGesture(count);
      }
    },
  });

  FaceEngine.start(els.video, {});

  await startSession();
}

main();