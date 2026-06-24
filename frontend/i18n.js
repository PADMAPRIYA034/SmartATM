const I18N = {
  en: { speechLang: "en-IN", caption: "Listening for your gesture…" },
  hi: { speechLang: "hi-IN", caption: "आपके इशारे की प्रतीक्षा…" },
  ta: { speechLang: "ta-IN", caption: "உங்கள் சைகைக்காக காத்திருக்கிறது…" },
};

let availableVoices = [];
function loadVoices() {
  availableVoices = window.speechSynthesis.getVoices();
}
window.speechSynthesis.onvoiceschanged = loadVoices;
loadVoices();

// UPGRADED ASYNC SPEAK FUNCTION
async function speak(text, langCode) {
  if (!text || !("speechSynthesis" in window)) return;
  
  // Clear any previously stuck audio
  window.speechSynthesis.cancel(); 

  const targetLang = (I18N[langCode] || I18N.en).speechLang;
  if (availableVoices.length === 0) loadVoices();
  
  let voice = availableVoices.find(v => v.lang === targetLang && v.name.includes("Google")) || 
              availableVoices.find(v => v.lang.startsWith(targetLang.split('-')[0]));

  // THE FIX: Split long text into smaller sentences using punctuation.
  // This completely bypasses Chrome's 15-second audio cutoff bug!
  const chunks = text.match(/[^.?!]+[.?!]*/g) || [text];

  for (const chunk of chunks) {
    if (!chunk.trim()) continue; // Skip empty spaces
    
    await new Promise((resolve) => {
      const utter = new SpeechSynthesisUtterance(chunk.trim());
      utter.lang = targetLang;
      if (voice) utter.voice = voice;
      
      utter.onend = resolve;
      utter.onerror = resolve;
      
      window.speechSynthesis.speak(utter);
    });
  }
}