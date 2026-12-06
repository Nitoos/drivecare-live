// DriveCare Live — PWA client
// Connects to backend /ws using ADK Live wire protocol.
// Audio in: 16-bit PCM mono 16 kHz   Audio out: 24 kHz

// Firebase config — replace apiKey and authDomain with real values from Firebase console.
const FIREBASE_CONFIG = {
  apiKey: window.__FIREBASE_API_KEY__ || "YOUR_FIREBASE_API_KEY",
  authDomain: window.__FIREBASE_AUTH_DOMAIN__ || "drivecare-v2.firebaseapp.com",
  projectId: "drivecare-v2",
};

// ─── State ──────────────────────────────────────────────────────────────────
let firebaseApp = null;
let firebaseAuth = null;
let authToken = null;
let userId = null;
let sessionId = null;
let ws = null;
let audioCtx = null;
let micStream = null;
let micProcessor = null;
let playbackCtx = null;
let nextPlayTime = 0;
let isListening = false;
let isDemoMode = false;
let speakingTimer  = null;
let waveViz        = null;

// ─── DOM refs ────────────────────────────────────────────────────────────────
const loginScreen    = document.getElementById("login-screen");
const mainScreen     = document.getElementById("main-screen");
const phoneInput     = document.getElementById("phone-input");
const sendOtpBtn     = document.getElementById("send-otp-btn");
const otpStep        = document.getElementById("otp-step");
const otpInput       = document.getElementById("otp-input");
const verifyBtn      = document.getElementById("verify-otp-btn");
const demoBtn        = document.getElementById("demo-btn");
const phoneError     = document.getElementById("phone-error");
const otpError       = document.getElementById("otp-error");
const micBtn         = document.getElementById("mic-btn");
const endBtn         = document.getElementById("end-btn");
const statusDot      = document.getElementById("status-dot");
const transcript     = document.getElementById("transcript");
const transcriptFloat = document.getElementById("transcript-float");
const photoInput     = document.getElementById("photo-input");
const photoPreview   = document.getElementById("photo-preview");
const photoImg       = document.getElementById("photo-img");
const micHint        = document.getElementById("mic-hint");
const vehicleLabel   = document.getElementById("vehicle-label");
const waveCanvas          = document.getElementById("wave-canvas");
const statusLabelEl       = document.getElementById("status-label");
const resultCards         = document.getElementById("result-cards");

function updateStatusLabel(text) {
  if (statusLabelEl) statusLabelEl.textContent = text;
}

// ═══════════════════════════════════════════════════════════════════════════
// TYPEWRITER — animated transcript text
// ═══════════════════════════════════════════════════════════════════════════
function typewriterEffect(el, text, msPerChar) {
  el.textContent = "";
  let i = 0;
  const id = setInterval(() => {
    if (i < text.length) { el.textContent += text[i++]; }
    else clearInterval(id);
  }, msPerChar);
}

// ═══════════════════════════════════════════════════════════════════════════
// RESULT CARDS — surface tool-use outcomes visually
// ═══════════════════════════════════════════════════════════════════════════
let lastPhotoName = null;

function showResultCard(type, icon, title, lines) {
  if (!resultCards) return;
  const existing = resultCards.querySelector(`[data-card="${type}"]`);
  if (existing) existing.remove();

  const card = document.createElement("div");
  card.className = "result-card";
  card.dataset.card = type;

  const head = document.createElement("div");
  head.className = "card-head";
  head.innerHTML = `<span class="card-head-icon">${icon}</span><span>${title}</span>`;
  card.appendChild(head);

  for (const line of lines) {
    const p = document.createElement("p");
    p.className = "card-line";
    p.innerHTML = line;
    card.appendChild(p);
  }
  resultCards.appendChild(card);

  setTimeout(() => {
    card.classList.add("dismissing");
    card.addEventListener("animationend", () => card.remove(), { once: true });
  }, 8000);
}

function detectAndShowCard(text) {
  // ── Roadside dispatch ────────────────────────────────────────────────────
  const ticket = text.match(/RSA-[A-Z0-9]{4,10}/i);
  const eta    = text.match(/(\d{1,3})\s*minute/i);
  if (ticket) {
    const lines = [
      `<strong>Ticket:</strong> ${ticket[0].toUpperCase()}`,
      eta ? `<strong>ETA:</strong> ~${eta[1]} min` : "Technician en route",
    ];
    const techMatch = text.match(/(?:technician|tech)[^.]*?(?:named?\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)/i)
      || text.match(/([A-Z][a-z]+\s+[A-Z][a-z]+)\s+will\s+(?:arrive|reach)/i);
    if (techMatch) lines.push(`<strong>Tech:</strong> ${techMatch[1]}`);
    showResultCard("dispatch", "🛟", "Help Dispatched", lines);
    return;
  }
  // ── Photo analysis ───────────────────────────────────────────────────────
  if (lastPhotoName && /(severity|damage|repair|tyre|crack|dent|leak|workshop|minor|moderate|severe|critical)/i.test(text)) {
    const severity = text.match(/\b(Minor|Moderate|Severe|Critical)\b/i);
    const lines = ["Diagnosis complete"];
    if (severity) lines.push(`<strong>Severity:</strong> ${severity[1]}`);
    showResultCard("analysis", "📸", "Photo Analysed", lines);
    lastPhotoName = null;
    return;
  }
  // ── Mechanic / EV charger found ──────────────────────────────────────────
  const isCharger = /(charger|charging station|EV.*station)/i.test(text);
  if ((isCharger || /(mechanic|workshop|garage|service cent)/i.test(text)) &&
      /(found|nearest|nearby|\d+\s*km|rating|star)/i.test(text)) {
    const dist   = text.match(/(\d+(?:\.\d+)?)\s*km/i);
    const rating = text.match(/(\d+(?:\.\d+)?)\s*(?:star|\/5)/i);
    const lines  = ["Nearby location identified"];
    if (dist)   lines.push(`<strong>Distance:</strong> ${dist[0]}`);
    if (rating) lines.push(`<strong>Rating:</strong> ${rating[1]} ⭐`);
    showResultCard(
      isCharger ? "charger" : "mechanic",
      isCharger ? "⚡" : "🔧",
      isCharger ? "Charger Found" : "Mechanic Found",
      lines,
    );
  }
}


// ═══════════════════════════════════════════════════════════════════════════
// WAVE VISUALIZER
// Glossy 3D orb animation — multi-colour flowing blobs, specular highlight, ripple rings.
// ═══════════════════════════════════════════════════════════════════════════
class OrbVisualizer {
  constructor(canvas) {
    this.canvas     = canvas;
    this.ctx        = canvas.getContext("2d");
    this.t          = 0;
    this.audioLevel = 0;
    this.breathAmp  = 0;
    this.state      = "idle";
    this.raf        = null;
    // Eye / wink state
    this.eyeL       = 1;     // 1 = fully open, 0 = fully closed
    this.eyeR       = 1;
    this.winkEye    = null;  // 'both' — which eye is mid-wink
    this.winkT      = 0;     // 0→1 progress through the wink cycle
    this.winkNext   = 2.5 + Math.random() * 3; // t-units until next wink
    // Gaze — eyes look around
    this.gazeX      = 0;     // current offset (-1 to 1)
    this.gazeY      = 0;
    this.gazeTX     = 0;     // target
    this.gazeTY     = 0;
    this.gazeNext   = 1.0 + Math.random() * 2;
    // Sparkle particles
    this.particles   = [];
    this.particleNext = 0;
    this.orbCX       = 0;
    this.orbCY       = 0;
    this.orbR        = 0;
    // State-based colour tint (smooth lerp 0→1)
    this.listenTint  = 0;
    this.speakTint   = 0;
    // Listening ripple rings
    this.ripples     = [];
    this._rippleNext = 0;
    this._onResize  = this._resize.bind(this);
    window.addEventListener("resize", this._onResize);
    this._resize();
    this._tick();
  }

  _resize() {
    const dpr = window.devicePixelRatio || 1;
    this.w = this.canvas.offsetWidth;
    this.h = this.canvas.offsetHeight;
    this.canvas.width  = this.w * dpr;
    this.canvas.height = this.h * dpr;
    this.ctx.scale(dpr, dpr);
  }

  setState(state)      { this.state = state; }
  setAudioLevel(rms)   {
    const boosted = Math.min(1.0, rms * 6);
    if (boosted > this.audioLevel) this.audioLevel = boosted;
  }

  _tick() {
    this.raf = requestAnimationFrame(() => this._tick());
    const dt = this.state === "idle" ? 0.008 : 0.018;
    this.t  += dt;
    this.audioLevel *= 0.88;
    this.breathAmp = this.state === "idle"
      ? Math.pow(Math.abs(Math.sin(this.t * 0.5)), 8)
      : 0;

    // ── Wink / blink animation ────────────────────────────────────────────
    this.winkNext -= dt;
    if (this.winkNext <= 0 && this.winkEye === null) {
      this.winkEye  = "both";
      this.winkT    = 0;
      this.winkNext = 2.5 + Math.random() * 4;
    }
    if (this.winkEye !== null) {
      this.winkT += 0.07;  // controls wink speed
      const p = Math.min(1, this.winkT);
      // Phase: 0–0.35 close, 0.35–0.60 hold shut, 0.60–1.0 open
      let h;
      if      (p < 0.35) h = 1 - p / 0.35;
      else if (p < 0.60) h = 0;
      else               h = (p - 0.60) / 0.40;
      if (this.winkEye === "L" || this.winkEye === "both") this.eyeL = h;
      if (this.winkEye === "R" || this.winkEye === "both") this.eyeR = h;
      if (p >= 1) { this.eyeL = this.eyeR = 1; this.winkEye = null; }
    }

    // ── Gaze — eyes drift to random positions ────────────────────────────
    this.gazeNext -= dt;
    if (this.gazeNext <= 0) {
      if (Math.random() < 0.25) {
        // Look back to centre
        this.gazeTX = 0; this.gazeTY = 0;
      } else {
        const ang   = Math.random() * Math.PI * 2;
        const dist  = 0.4 + Math.random() * 0.6;
        this.gazeTX = Math.cos(ang) * dist;
        this.gazeTY = Math.sin(ang) * dist * 0.55; // less vertical range
      }
      this.gazeNext = 0.8 + Math.random() * 2.2;
    }
    // Smooth lerp — snappier saccade-like motion
    const gazeSpeed = Math.abs(this.gazeTX - this.gazeX) > 0.4 ? 0.12 : 0.06;
    this.gazeX += (this.gazeTX - this.gazeX) * gazeSpeed;
    this.gazeY += (this.gazeTY - this.gazeY) * gazeSpeed;

    // ── State-based colour tint lerp ──────────────────────────────────────
    this.listenTint += ((this.state === "listening" ? 1 : 0) - this.listenTint) * 0.06;
    this.speakTint  += ((this.state === "speaking"  ? 1 : 0) - this.speakTint)  * 0.06;

    // ── Sparkle particle spawn & update ───────────────────────────────────
    this.particleNext--;
    if (this.particleNext <= 0 && this.orbR > 0) {
      this.particleNext = 15 + Math.floor(Math.random() * 12);
      const count = Math.random() < 0.4 ? 2 : 1;
      for (let i = 0; i < count; i++) {
        const ang  = Math.random() * Math.PI * 2;
        const dist = this.orbR * (0.72 + Math.random() * 0.3);
        this.particles.push({
          x: this.orbCX + Math.cos(ang) * dist,
          y: this.orbCY + Math.sin(ang) * dist,
          vx: (Math.random() - 0.5) * 0.6,
          vy: -1.2 - Math.random() * 1.5,
          life: 1.0,
          size: 1.5 + Math.random() * 2.0,
        });
      }
    }
    for (const p of this.particles) { p.x += p.vx; p.y += p.vy; p.life -= 0.022; }
    this.particles = this.particles.filter(p => p.life > 0);

    // ── Listening ripple rings ────────────────────────────────────────────
    if (this.state === "listening") {
      this._rippleNext--;
      if (this._rippleNext <= 0) {
        this.ripples.push({ age: 0, maxAge: 68 });
        this._rippleNext = 85 + Math.floor(Math.random() * 25);
      }
    }
    for (const rp of this.ripples) rp.age++;
    this.ripples = this.ripples.filter(rp => rp.age < rp.maxAge);

    this._draw();
  }

  _draw() {
    const { ctx, w, h, t } = this;
    const cx = w / 2, cy = h / 2;
    ctx.clearRect(0, 0, w, h);

    // Orb radius — breathes in idle, pulses with audio when active
    const scale = this.state === "idle"
      ? 1 + this.breathAmp * 0.045
      : 1 + this.audioLevel * 0.14;
    const r = Math.min(w, h) * 0.26 * scale;
    this.orbCX = cx; this.orbCY = cy; this.orbR = r;

    // Ground ripple rings
    this._drawRings(cx, cy + r * 0.88, r);

    // Clip to sphere outline
    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.clip();

    // ── Base sphere gradient (dark blue-purple core) ──────────────────────
    const bg = ctx.createRadialGradient(cx - r * 0.1, cy - r * 0.15, r * 0.08, cx, cy, r);
    bg.addColorStop(0,   "#7030CC");
    bg.addColorStop(0.4, "#401898");
    bg.addColorStop(1,   "#16085A");
    ctx.fillStyle = bg;
    ctx.fillRect(cx - r, cy - r, r * 2, r * 2);

    // ── Colour blobs — screen-blend so they mix luminously ────────────────
    ctx.globalCompositeOperation = "screen";
    // Cyan — large flowing band (most prominent in the video)
    this._blob(ctx,
      cx + Math.cos(t * 0.40)        * r * 0.26,
      cy + Math.sin(t * 0.30)        * r * 0.20,
      r * 0.62, "#00E5FF", 0.78);
    // Magenta / hot-pink
    this._blob(ctx,
      cx + Math.cos(t * 0.35 + 2.0)  * r * 0.33,
      cy + Math.sin(t * 0.45 + 1.4)  * r * 0.28,
      r * 0.52, "#FF1493", 0.62);
    // Orange-coral
    this._blob(ctx,
      cx + Math.cos(t * 0.55 + 1.1)  * r * 0.30,
      cy + Math.sin(t * 0.28 + 3.5)  * r * 0.22,
      r * 0.44, "#FF6B35", 0.56);
    // Ice-blue highlight
    this._blob(ctx,
      cx + Math.cos(t * 0.25 + 4.2)  * r * 0.28,
      cy + Math.sin(t * 0.50 + 0.7)  * r * 0.26,
      r * 0.46, "#40C4FF", 0.50);
    // Purple accent
    this._blob(ctx,
      cx + Math.cos(t * 0.18 + 5.5)  * r * 0.22,
      cy + Math.sin(t * 0.38 + 2.8)  * r * 0.30,
      r * 0.40, "#CE93D8", 0.45);

    ctx.globalCompositeOperation = "source-over";

    // ── State tint overlay (smooth colour mood shift) ─────────────────────
    if (this.listenTint > 0.01) {
      ctx.fillStyle = `rgba(0,220,170,${this.listenTint * 0.18})`;
      ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
    }
    if (this.speakTint > 0.01) {
      ctx.fillStyle = `rgba(80,140,255,${this.speakTint * 0.18})`;
      ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
    }

    // ── Specular highlight (glossy upper-right) ───────────────────────────
    const spec = ctx.createRadialGradient(
      cx + r * 0.18, cy - r * 0.30, 0,
      cx + r * 0.22, cy - r * 0.14, r * 0.54
    );
    spec.addColorStop(0,    "rgba(255,255,255,0.54)");
    spec.addColorStop(0.35, "rgba(255,255,255,0.16)");
    spec.addColorStop(1,    "rgba(255,255,255,0)");
    ctx.fillStyle = spec;
    ctx.fillRect(cx - r, cy - r, r * 2, r * 2);

    // ── Eyes ──────────────────────────────────────────────────────────────
    this._drawEyes(ctx, cx, cy, r);

    ctx.restore();

    // ── Listening ripple rings (expand outward from orb) ─────────────────
    for (const rp of this.ripples) {
      const prog = rp.age / rp.maxAge;
      ctx.beginPath();
      ctx.arc(cx, cy, r * (1.05 + prog * 0.90), 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(0,210,160,${(1 - prog) * 0.38})`;
      ctx.lineWidth = 2;
      ctx.stroke();
    }

    // ── Sparkle particles (float up from orb surface) ─────────────────────
    for (const p of this.particles) {
      ctx.save();
      ctx.globalAlpha = p.life * p.life * 0.85;
      ctx.fillStyle = "rgba(255,255,255,0.95)";
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }

    // ── Outer glow (colour shifts with state) ─────────────────────────────
    const gc = this.state === "listening" ? "80,180,255" : "140,60,230";
    const outerGlow = ctx.createRadialGradient(cx, cy, r * 0.88, cx, cy, r * 1.55);
    outerGlow.addColorStop(0, `rgba(${gc},0.16)`);
    outerGlow.addColorStop(1, `rgba(${gc},0)`);
    ctx.fillStyle = outerGlow;
    ctx.beginPath();
    ctx.arc(cx, cy, r * 1.55, 0, Math.PI * 2);
    ctx.fill();
  }

  _blob(ctx, x, y, r, color, alpha) {
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color);
    g.addColorStop(1, "transparent");
    ctx.globalAlpha = alpha;
    ctx.fillStyle   = g;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.globalAlpha = 1;
  }

  _drawEyes(ctx, cx, cy, r) {
    const eyeW  = r * 0.088;
    const eyeH  = r * 0.20;
    const gap   = r * 0.145;
    // Apply gaze offset — eyes move together as a pair
    const ex    = cx + this.gazeX * r * 0.14;
    const ey    = cy - r * 0.12 + this.gazeY * r * 0.09;

    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = "rgba(255,255,255,0.96)";

    // Left eye
    const lh = eyeH * Math.max(0.04, this.eyeL);
    this._pill(ctx, ex - gap - eyeW / 2, ey - lh / 2, eyeW, lh);

    // Right eye
    const rh = eyeH * Math.max(0.04, this.eyeR);
    this._pill(ctx, ex + gap - eyeW / 2, ey - rh / 2, eyeW, rh);
  }

  _pill(ctx, x, y, w, h) {
    const radius = Math.min(w, h) / 2;
    ctx.beginPath();
    if (ctx.roundRect) {
      ctx.roundRect(x, y, w, h, radius);
    } else {
      // Fallback for older browsers
      ctx.moveTo(x + radius, y);
      ctx.lineTo(x + w - radius, y);
      ctx.arcTo(x + w, y,     x + w, y + radius,     radius);
      ctx.lineTo(x + w, y + h - radius);
      ctx.arcTo(x + w, y + h, x + w - radius, y + h, radius);
      ctx.lineTo(x + radius, y + h);
      ctx.arcTo(x, y + h, x, y + h - radius, radius);
      ctx.lineTo(x, y + radius);
      ctx.arcTo(x, y, x + radius, y, radius);
      ctx.closePath();
    }
    ctx.fill();
  }

  _drawRings(cx, cy, r) {
    const { ctx, t, state } = this;
    const ripple = state === "idle" ? 0 : (Math.sin(t * 3) * 0.5 + 0.5) * 0.04;
    for (let i = 0; i < 4; i++) {
      const rs    = 1.30 + i * 0.32 + ripple;
      const alpha = Math.max(0, 0.07 - i * 0.014);
      ctx.beginPath();
      ctx.ellipse(cx, cy, r * rs, r * rs * 0.20, 0, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(140,70,220,${alpha})`;
      ctx.lineWidth   = 1.5;
      ctx.stroke();
    }
  }

  destroy() {
    if (this.raf) cancelAnimationFrame(this.raf);
    window.removeEventListener("resize", this._onResize);
  }
}
// Keep alias so existing references resolve without change
const WaveVisualizer = OrbVisualizer;

// ═══════════════════════════════════════════════════════════════════════════
// FLOATING TRANSCRIPT (shows last 3 messages above controls)
// ═══════════════════════════════════════════════════════════════════════════
const MAX_FLOAT = 3;

function pushFloat(role, text) {
  if (!transcriptFloat) return;
  const existing = transcriptFloat.querySelectorAll(".tf-msg");
  existing.forEach(el => el.classList.remove("latest"));
  if (existing.length >= MAX_FLOAT) existing[0].remove();

  const div = document.createElement("div");
  div.className = `tf-msg ${role} latest`;
  transcriptFloat.appendChild(div);

  if (role === "assistant") {
    typewriterEffect(div, text, 22);
  } else if (role === "user") {
    typewriterEffect(div, text, 14);
  } else {
    div.textContent = text;
  }
}

// ─── Firebase init ───────────────────────────────────────────────────────────
function initFirebase() {
  try {
    firebaseApp  = firebase.initializeApp(FIREBASE_CONFIG);
    firebaseAuth = firebase.auth();
  } catch (e) {
    console.warn("Firebase init failed — demo mode only:", e.message);
  }
}

// ─── OTP flow ────────────────────────────────────────────────────────────────
let confirmationResult = null;

sendOtpBtn.addEventListener("click", async () => {
  phoneError.textContent = "";
  const phone = phoneInput.value.trim();
  if (!phone) { phoneError.textContent = "Enter a phone number"; return; }
  if (!firebaseAuth) { phoneError.textContent = "Firebase not configured — use Demo Mode"; return; }
  try {
    sendOtpBtn.disabled = true;
    const recaptcha = new firebase.auth.RecaptchaVerifier("recaptcha-container", { size: "invisible" });
    confirmationResult = await firebaseAuth.signInWithPhoneNumber(phone, recaptcha);
    document.getElementById("phone-step").style.display = "none";
    otpStep.classList.add("visible");
  } catch (e) {
    phoneError.textContent = e.message;
    sendOtpBtn.disabled = false;
  }
});

verifyBtn.addEventListener("click", async () => {
  otpError.textContent = "";
  const code = otpInput.value.trim();
  if (!code) { otpError.textContent = "Enter the OTP"; return; }
  try {
    verifyBtn.disabled = true;
    const result = await confirmationResult.confirm(code);
    authToken = await result.user.getIdToken();
    userId    = result.user.uid;
    enterMainScreen();
  } catch (e) {
    otpError.textContent = "Invalid OTP — try again";
    verifyBtn.disabled = false;
  }
});

// ─── Demo bypass ─────────────────────────────────────────────────────────────
const demoPassphraseRow   = document.getElementById("demo-passphrase-row");
const demoPassphraseInput = document.getElementById("demo-passphrase-input");
const demoConfirmBtn      = document.getElementById("demo-confirm-btn");

demoBtn.addEventListener("click", () => {
  demoPassphraseRow.style.display = "block";
  demoPassphraseInput.focus();
});

function startDemo() {
  const passphrase = demoPassphraseInput.value.trim();
  if (!passphrase) return;
  isDemoMode = true;
  authToken  = "demo-bypass:" + passphrase;
  userId     = "demo-" + crypto.randomUUID().slice(0, 8);
  enterMainScreen();
}

demoConfirmBtn.addEventListener("click", startDemo);
demoPassphraseInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") startDemo();
});

// ─── Enter main screen ────────────────────────────────────────────────────────
async function enterMainScreen() {
  loginScreen.classList.remove("active");
  mainScreen.classList.add("active");
  mainScreen.classList.add("entering");
  setTimeout(() => mainScreen.classList.remove("entering"), 700);

  // Boot wave visualizer now that canvas is visible
  if (waveCanvas && !waveViz) {
    waveViz = new WaveVisualizer(waveCanvas);
  }

  await startSession();
}

// ─── Session + WebSocket ──────────────────────────────────────────────────────
async function startSession() {
  setStatus("connecting");
  try {
    const res = await fetch(`/apps/drivecare/users/${userId}/sessions`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${authToken}`,
      },
      body: "{}",
    });
    if (!res.ok) throw new Error(`Session create failed: ${res.status}`);
    const data = await res.json();
    sessionId = data.id;
    if (data.user_id) userId = data.user_id;
    connectWs();
  } catch (e) {
    setStatus("error");
    addMessage("system", `Connection error: ${e.message}`);
  }
}

function connectWs() {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const url   = `${proto}//${location.host}/ws?user_id=${encodeURIComponent(userId)}&session_id=${encodeURIComponent(sessionId)}`;
  ws = new WebSocket(url);

  ws.onopen = () => {
    ws.send(JSON.stringify({ auth: { token: authToken } }));
  };

  ws.onmessage = (e) => {
    try {
      const event = JSON.parse(e.data);
      if (event.authOk) {
        setStatus("connected");
        vehicleLabel.textContent = "Connected";
        addMessage("system", "Connected — tap the mic and say hello.");
        if (navigator.geolocation) {
          const sendLocation = (pos) => {
            if (ws && ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify({
                location: { lat: pos.coords.latitude, lon: pos.coords.longitude },
              }));
            }
          };
          // Try immediately with a generous timeout
          navigator.geolocation.getCurrentPosition(sendLocation, () => {}, {
            timeout: 15000, maximumAge: 120000, enableHighAccuracy: false,
          });
          // Also watch for updates (handles permission granted after initial request)
          navigator.geolocation.watchPosition(sendLocation, () => {}, {
            timeout: 15000, maximumAge: 120000, enableHighAccuracy: false,
          });
        }
        return;
      }
      handleEvent(event);
    } catch (_) {}
  };

  ws.onerror = () => setStatus("error");

  ws.onclose = (ev) => {
    setStatus("disconnected");
    if (ev.code === 4001 || ev.code === 4003) {
      addMessage("system", "Authentication failed. Please reload and try again.");
    }
    stopMic();
  };
}

function handleEvent(event) {
  if (event.outputTranscription?.finished && event.outputTranscription?.text) {
    addMessage("assistant", event.outputTranscription.text);
    detectAndShowCard(event.outputTranscription.text);
  }
  if (event.inputTranscription?.finished && event.inputTranscription?.text) {
    addMessage("user", event.inputTranscription.text);
  }

  const audioParts = [
    ...(event.content?.parts || []),
    ...(event.serverContent?.modelTurn?.parts || []),
  ];
  let audioFound = 0;
  for (const part of audioParts) {
    if (part.inlineData?.data && part.inlineData?.mimeType?.startsWith("audio/")) {
      audioFound++;
      playPcm(part.inlineData.data);
    }
  }
  if (audioParts.length && !audioFound) {
    console.log("[dc] content event (no audio):", JSON.stringify(audioParts[0]).slice(0, 120));
  }
  if (event.errorMessage) {
    addMessage("system", `Error: ${event.errorMessage}`);
  }
}

// ─── Mic recording ────────────────────────────────────────────────────────────
micBtn.addEventListener("click", () => {
  if (isListening) stopMic(); else startMic();
});

async function startMic() {
  if (!ws || ws.readyState !== WebSocket.OPEN) {
    addMessage("system", "Not connected. Please wait…");
    return;
  }
  ensurePlaybackCtx();
  try { await playbackCtx.resume(); } catch (_) {}
  try {
    micStream   = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    audioCtx    = new AudioContext({ sampleRate: 16000 });
    const source = audioCtx.createMediaStreamSource(micStream);

    micProcessor = audioCtx.createScriptProcessor(2048, 1, 1);
    micProcessor.onaudioprocess = (e) => {
      if (!isListening || !ws || ws.readyState !== WebSocket.OPEN) return;
      const f32   = e.inputBuffer.getChannelData(0);

      // Feed RMS to wave visualizer so waves rise/fall with voice volume.
      if (waveViz) {
        let sum = 0;
        for (let i = 0; i < f32.length; i++) sum += f32[i] * f32[i];
        waveViz.setAudioLevel(Math.sqrt(sum / f32.length));
      }

      const int16 = new Int16Array(f32.length);
      for (let i = 0; i < f32.length; i++) {
        int16[i] = Math.max(-32768, Math.min(32767, f32[i] * 32768));
      }
      ws.send(JSON.stringify({ blob: { mimeType: "audio/pcm;rate=16000", data: arrayBufferToBase64(int16.buffer) } }));
    };

    source.connect(micProcessor);
    micProcessor.connect(audioCtx.destination);

    isListening = true;
    micBtn.classList.add("listening");
    micBtn.textContent = "\u{1F6D1}";
    micHint.textContent = "Listening… tap again to stop";
    if (waveViz) waveViz.setState("listening");
    updateStatusLabel("Listening…");
  } catch (e) {
    addMessage("system", `Mic error: ${e.message}`);
  }
}

function stopMic() {
  isListening = false;
  if (micProcessor) { micProcessor.disconnect(); micProcessor = null; }
  if (audioCtx)     { audioCtx.close().catch(() => {}); audioCtx = null; }
  if (micStream)    { micStream.getTracks().forEach(t => t.stop()); micStream = null; }
  micBtn.classList.remove("listening");
  micBtn.innerHTML = "&#x1F399;&#xFE0F;";
  micHint.textContent = "Tap to speak";
  if (waveViz) waveViz.setState("idle");
  updateStatusLabel("Ready");
}

// ─── Audio playback ────────────────────────────────────────────────────────────
function ensurePlaybackCtx() {
  if (!playbackCtx || playbackCtx.state === "closed") {
    playbackCtx  = new AudioContext({ sampleRate: 24000 });
    nextPlayTime = 0;
  }
}

function playPcm(base64Data) {
  ensurePlaybackCtx();
  if (playbackCtx.state !== "running") playbackCtx.resume().catch(() => {});
  try {
    // Pydantic v2 URL-safe base64 → standard base64
    const std   = base64Data.replace(/-/g, "+").replace(/_/g, "/");
    const bytes = Uint8Array.from(atob(std), c => c.charCodeAt(0));
    const int16 = new Int16Array(bytes.buffer);
    const f32   = new Float32Array(int16.length);
    let   rmsSum = 0;
    for (let i = 0; i < int16.length; i++) {
      f32[i] = int16[i] / 32768;
      rmsSum += f32[i] * f32[i];
    }
    // Drive wave height from AI speech volume.
    if (waveViz) waveViz.setAudioLevel(Math.sqrt(rmsSum / f32.length));

    const buf = playbackCtx.createBuffer(1, f32.length, 24000);
    buf.copyToChannel(f32, 0);
    const src   = playbackCtx.createBufferSource();
    src.buffer  = buf;
    src.connect(playbackCtx.destination);
    const now     = playbackCtx.currentTime;
    const startAt = Math.max(nextPlayTime, now + 0.05);
    src.start(startAt);
    nextPlayTime = startAt + buf.duration;

    // Switch wave to speaking state; revert to idle after audio trail ends
    if (waveViz && !isListening) { waveViz.setState("speaking"); updateStatusLabel("Speaking…"); }
    clearTimeout(speakingTimer);
    speakingTimer = setTimeout(() => {
      if (waveViz && !isListening) { waveViz.setState("idle"); updateStatusLabel("Ready"); }
    }, (nextPlayTime - playbackCtx.currentTime + 0.4) * 1000);

    console.log("[dc] played audio chunk, ctx state:", playbackCtx.state);
  } catch (e) {
    console.error("[dc] playPcm error:", e);
  }
}

// ─── Photo upload + vision analysis ──────────────────────────────────────────
photoInput.addEventListener("change", async () => {
  const file = photoInput.files[0];
  if (!file) return;
  lastPhotoName = file.name;

  photoImg.src = URL.createObjectURL(file);
  photoPreview.style.display = "block";
  addMessage("user", `Photo: ${file.name}`);
  addMessage("system", "Analysing photo…");

  try {
    const form = new FormData();
    form.append("file", file);
    const params = new URLSearchParams();
    if (sessionId) params.set("session_id", sessionId);
    if (userId)    params.set("user_id", userId);

    const resp = await fetch(`/analyze-photo?${params}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${authToken}` },
      body: form,
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const { analysis } = await resp.json();

    if (analysis && ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({
        content: {
          role: "user",
          parts: [{ text: `[PHOTO ANALYSIS of ${file.name}]\n${analysis}\n\nPlease explain this to me and advise what to do next.` }],
        },
      }));
    }
  } catch (err) {
    addMessage("system", "Could not analyse photo — please describe the damage.");
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({
        content: { role: "user", parts: [{ text: `I uploaded a photo (${file.name}) but analysis failed. Please ask me to describe the damage.` }] },
      }));
    }
  }
});

// ─── End session ──────────────────────────────────────────────────────────────
endBtn.addEventListener("click", () => {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ close: true }));
    ws.close();
  }
  stopMic();
  setStatus("disconnected");
  mainScreen.classList.remove("active");
  loginScreen.classList.add("active");
  if (transcriptFloat) transcriptFloat.innerHTML = "";
  transcript.innerHTML = "";
  photoPreview.style.display = "none";
  photoInput.value = "";
  sessionId = null;
  vehicleLabel.textContent = "Connecting…";
  if (waveViz) { waveViz.destroy(); waveViz = null; }
});

// ─── UI helpers ───────────────────────────────────────────────────────────────
function setStatus(state) {
  statusDot.className = "status-dot";
  if (state === "connected")   { statusDot.classList.add("connected"); updateStatusLabel("Ready"); }
  if (state === "connecting")  { updateStatusLabel("Connecting…"); }
  if (state === "disconnected") { statusDot.classList.add("error"); updateStatusLabel("Disconnected"); }
  if (state === "error")       { statusDot.classList.add("error"); updateStatusLabel("Error"); }
}

function addMessage(role, text) {
  // Hidden real transcript (accessibility)
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  if (role !== "system") {
    const r = document.createElement("div");
    r.className = "msg-role";
    r.textContent = role === "assistant" ? "DriveCare" : "You";
    div.appendChild(r);
  }
  const t = document.createElement("div");
  t.className = "msg-text";
  t.textContent = text;
  div.appendChild(t);
  transcript.appendChild(div);
  transcript.scrollTop = transcript.scrollHeight;

  // Floating visible transcript
  pushFloat(role, text);
}

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin);
}

// ─── Keyboard shortcuts ───────────────────────────────────────────────────────
document.addEventListener("keydown", (e) => {
  // Ignore when typing in an input field
  if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;
  if (e.code === "Space" && micBtn && !micBtn.disabled && mainScreen.classList.contains("active")) {
    e.preventDefault();
    micBtn.click();
  }
  if (e.code === "Escape" && endBtn && mainScreen.classList.contains("active")) {
    endBtn.click();
  }
});

// ─── Language toggle ──────────────────────────────────────────────────────────
const langToggle = document.getElementById("lang-toggle");
const langMessages = {
  english:  "Respond in plain English for the rest of this session, regardless of what language the caller uses.",
  hinglish: "Respond in Hinglish (Hindi-English mix) for the rest of this session. Use natural Hindi phrases like 'aapki gaadi mein', 'koi baat nahi', 'main check karta hoon'.",
  tanglish: "Respond in Tanglish (Tamil-English mix) for the rest of this session. Use natural Tamil phrases like 'ungal caaru-la', 'enna achu', 'konjam wait pannunga', 'sari sari'.",
};
if (langToggle) {
  langToggle.addEventListener("click", (e) => {
    const btn = e.target.closest(".lang-btn");
    if (!btn) return;
    langToggle.querySelectorAll(".lang-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    const lang = btn.dataset.lang;
    if (lang !== "auto" && ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({
        content: {
          role: "user",
          parts: [{ text: `[LANGUAGE PREFERENCE: ${langMessages[lang]}]` }],
        },
      }));
    }
  });
}

// ─── Boot ─────────────────────────────────────────────────────────────────────
initFirebase();
