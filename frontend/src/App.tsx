/**
 * Field Mechanic – Gemini-style AI assistant
 *
 * UX contract:
 *  • Mic always on — backend handles VAD & interruptions
 *  • No tap-to-interrupt anywhere
 *  • Bottom waveform shows speaking/listening state (Gemini voice mode style)
 *  • Transcripts fly-up and fade — never pile up on screen
 *  • End session requires a deliberate long-press (1.5 s) to prevent accidents
 */

import React, {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import "./App.css";

/* ── Types ───────────────────────────────────────────────── */
type SessionState =
  | "idle"
  | "agent_speaking"
  | "interruption_detected"
  | "waiting_for_user_input"
  | "completed";

interface FlashMsg {
  id: number;
  role: "user" | "agent";
  text: string;
  exiting: boolean;  // triggers fly-away animation
}

/* ── Helpers ─────────────────────────────────────────────── */
function stateLabel(s: SessionState): string {
  switch (s) {
    case "agent_speaking": return "Speaking…";
    case "interruption_detected": return "Interrupted";
    case "waiting_for_user_input": return "Listening…";
    case "completed": return "Complete";
    default: return "Ready";
  }
}

function stateClass(s: SessionState): string {
  switch (s) {
    case "agent_speaking": return "speaking";
    case "interruption_detected": return "interrupted";
    case "waiting_for_user_input": return "listening";
    case "completed": return "completed";
    default: return "idle";
  }
}

const API_BASE = process.env.REACT_APP_API_URL || "http://localhost:8000";
const WAVE_BARS = 28;   // number of bars in the wave visualizer
const FLASH_TTL = 3200; // ms each flash message stays before flying away
const HOLD_MS = 1500; // ms to hold end button before triggering

let msgId = 0;

/* ── Wave bar heights (pseudo-random fixed pattern) ─────── */
const BAR_HEIGHTS = Array.from({ length: WAVE_BARS }, (_, i) =>
  Math.sin((i / WAVE_BARS) * Math.PI * 3 + 1) * 0.5 + 0.5
);

/* ── Component ───────────────────────────────────────────── */
const App: React.FC = () => {
  /* Setup */
  const [phase, setPhase] = useState<"setup" | "active">("setup");
  const [modelId, setModelId] = useState("honda_civic_2018");

  /* Session */
  const [state, setState] = useState<SessionState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [cameraReady, setCameraReady] = useState(false);
  const [interimText, setInterimText] = useState("");

  /* Flash messages (fly-away) */
  const [flashes, setFlashes] = useState<FlashMsg[]>([]);

  /* End-session confirmation sheet */
  const [showEndSheet, setShowEndSheet] = useState(false);

  /* Hold-to-end progress (0–1) */
  const [holdPct, setHoldPct] = useState(0);

  /* Refs */
  const videoRef = useRef<HTMLVideoElement>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const wsMsgQueue = useRef<string[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const recognitionRef = useRef<any>(null);
  const recActiveRef = useRef(false);
  const holdTimer = useRef<ReturnType<typeof setInterval> | null>(null);
  const holdStarted = useRef(false);
  const vadFiredRef = useRef(false);
  const cameraIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  /* ── Flash message helpers ──────────────────────────────── */
  const addFlash = useCallback((role: "user" | "agent", text: string) => {
    const id = ++msgId;
    setFlashes(prev => [...prev, { id, role, text, exiting: false }]);

    // After TTL, mark exiting (CSS fly-away plays)
    setTimeout(() => {
      setFlashes(prev =>
        prev.map(f => (f.id === id ? { ...f, exiting: true } : f))
      );
      // Remove from DOM after animation finishes
      setTimeout(() => {
        setFlashes(prev => prev.filter(f => f.id !== id));
      }, 600);
    }, FLASH_TTL);
  }, []);

  /* ── Safe WS send ───────────────────────────────────────── */
  const wsSend = useCallback((payload: object) => {
    const str = JSON.stringify(payload);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(str);
    } else {
      wsMsgQueue.current.push(str);
    }
  }, []);

  const flushQueue = useCallback((ws: WebSocket) => {
    while (wsMsgQueue.current.length > 0) {
      const msg = wsMsgQueue.current.shift()!;
      if (ws.readyState === WebSocket.OPEN) ws.send(msg);
    }
  }, []);

  /* ── Mic – always on ────────────────────────────────────── */
  const startMic = useCallback(() => {
    const rec = recognitionRef.current;
    if (!rec || recActiveRef.current) return;
    try {
      rec.start();
      recActiveRef.current = true;
    } catch (_) { }
  }, []);

  useEffect(() => {
    const SR =
      (window as any).SpeechRecognition ||
      (window as any).webkitSpeechRecognition;
    if (!SR) return;

    const rec = new SR();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = "en-US";

    rec.onstart = () => { recActiveRef.current = true; };
    rec.onend = () => {
      recActiveRef.current = false;
      setInterimText("");
      if (wsRef.current) setTimeout(() => startMic(), 300);
    };

    rec.onresult = (ev: any) => {
      let interim = "";
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        const t = ev.results[i][0].transcript;
        if (ev.results[i].isFinal) {
          const finalStr = t.trim().toLowerCase();
          // Voice command to end session
          if (finalStr.match(/^(end|stop|close|finish|quit)\s+(the\s+)?session\.?$/i) || finalStr === "end session." || finalStr === "end session") {
            addFlash("user", t);
            setInterimText("");
            vadFiredRef.current = false;
            wsSend({ type: "repair_complete", summary: "Session ended by voice command", duration_minutes: 0 });
            setShowEndSheet(false);
            return;
          }
          wsSend({ type: "user_transcribed", content: t });
          addFlash("user", t);
          setInterimText("");
          vadFiredRef.current = false;
        } else {
          interim += t;
        }
      }
      if (interim) {
        setInterimText(interim);
        if (!vadFiredRef.current) {
          vadFiredRef.current = true;
          wsSend({ type: "vad_detected" });
        }
      }
    };

    rec.onerror = (ev: any) => {
      recActiveRef.current = false;
      if (["aborted", "no-speech"].includes(ev.error)) return;
      console.warn("Speech error:", ev.error);
    };

    recognitionRef.current = rec;
    return () => { rec.abort(); recActiveRef.current = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* ── Camera ─────────────────────────────────────────────── */
  const startCamera = useCallback(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: "environment",
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        setCameraReady(true);
        if (cameraIntervalRef.current) clearInterval(cameraIntervalRef.current);
        cameraIntervalRef.current = setInterval(() => {
          if (!videoRef.current) return;
          const canvas = document.createElement("canvas");
          canvas.width = 640;
          canvas.height = 360;
          const ctx = canvas.getContext("2d");
          if (!ctx) return;
          ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
          wsSend({ type: "camera_frame", image: canvas.toDataURL("image/jpeg", 0.5) });
        }, 2000);
      }
    } catch {
      // Non-fatal – continue without camera
    }
  }, [wsSend]);

  /* ── WebSocket ───────────────────────────────────────────── */
  const connectWS = useCallback((sid: string) => {
    const proto = API_BASE.startsWith("https") ? "wss:" : "ws:";
    const wsHost = API_BASE.replace(/^https?:\/\//, "");
    const ws = new WebSocket(`${proto}//${wsHost}/repair/stream`);

    ws.onopen = () => {
      ws.send(JSON.stringify({ session_id: sid }));
      flushQueue(ws);
    };

    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      switch (msg.type) {
        case "agent_message":
          addFlash("agent", msg.content);
          if ("speechSynthesis" in window) {
            speechSynthesis.cancel(); // Stop talking immediately if conveying a new message
            const utt = new SpeechSynthesisUtterance(msg.content);
            utt.rate = 1.05;
            speechSynthesis.speak(utt);
          }
          break;
        case "state_change":
          setState(msg.state as SessionState);
          if (msg.state === "interruption_detected" || msg.state === "waiting_for_user_input") {
            if ("speechSynthesis" in window) {
              speechSynthesis.cancel(); // Stop talking when user interrupts
            }
          }
          break;
        case "session_saved":
          addFlash("agent", msg.summary ?? "Session saved.");
          setState("completed");
          streamRef.current?.getTracks().forEach(t => t.stop());
          recognitionRef.current?.abort();
          speechSynthesis.cancel();
          recActiveRef.current = false;
          vadFiredRef.current = false;
          if (cameraIntervalRef.current) {
            clearInterval(cameraIntervalRef.current);
            cameraIntervalRef.current = null;
          }
          setCameraReady(false);
          break;
        default:
          break;
      }
    };

    ws.onerror = () => setError("Connection error – check backend");
    ws.onclose = () => { };
    wsRef.current = ws;
  }, [flushQueue, addFlash]);

  /* ── Start session ───────────────────────────────────────── */
  const startSession = useCallback(async () => {
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/session/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model_id: modelId, user_id: "demo_user" }),
      });
      if (!res.ok) throw new Error(`Server error: ${res.status}`);
      const data = await res.json();
      setState("agent_speaking");
      setFlashes([]);
      setPhase("active");
      connectWS(data.session_id);
      await startCamera();
      startMic();
    } catch (err) {
      setError(String(err));
    }
  }, [modelId, connectWS, startCamera, startMic]);

  /* ── Full reset ──────────────────────────────────────────── */
  const reset = useCallback(() => {
    wsRef.current?.close();
    streamRef.current?.getTracks().forEach(t => t.stop());
    recognitionRef.current?.abort();
    speechSynthesis.cancel();
    wsMsgQueue.current = [];
    recActiveRef.current = false;
    vadFiredRef.current = false;
    if (cameraIntervalRef.current) {
      clearInterval(cameraIntervalRef.current);
      cameraIntervalRef.current = null;
    }
    setCameraReady(false);
    setState("idle");
    setFlashes([]);
    setPhase("setup");
    setError(null);
    setInterimText("");
    setShowEndSheet(false);
    setHoldPct(0);
  }, []);

  /* ── End session (called after confirmation) ─────────────── */
  const endSession = useCallback(() => {
    wsSend({ type: "repair_complete", summary: "Session ended by user", duration_minutes: 0 });
    setShowEndSheet(false);
  }, [wsSend]);


  /* ── Hold-to-end logic ───────────────────────────────────── */
  const onHoldStart = useCallback(() => {
    if (holdStarted.current) return;
    holdStarted.current = true;
    const start = Date.now();
    holdTimer.current = setInterval(() => {
      const pct = Math.min((Date.now() - start) / HOLD_MS, 1);
      setHoldPct(pct);
      if (pct >= 1) {
        clearInterval(holdTimer.current!);
        holdTimer.current = null;
        holdStarted.current = false;
        setHoldPct(0);
        setShowEndSheet(true);
      }
    }, 16);
  }, []);

  const onHoldEnd = useCallback(() => {
    if (holdTimer.current) {
      clearInterval(holdTimer.current);
      holdTimer.current = null;
    }
    holdStarted.current = false;
    setHoldPct(0);
  }, []);

  /* ── Cleanup ─────────────────────────────────────────────── */
  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach(t => t.stop());
      wsRef.current?.close();
      recognitionRef.current?.abort();
      speechSynthesis.cancel();
      if (holdTimer.current) clearInterval(holdTimer.current);
      if (cameraIntervalRef.current) clearInterval(cameraIntervalRef.current);
    };
  }, []);

  /* ══════════════════════════════════════════════════════════ */
  /* RENDER: Setup splash                                        */
  /* ══════════════════════════════════════════════════════════ */
  if (phase === "setup") {
    return (
      <div className="app-shell">
        {error && <div className="error-toast">⚠️ {error}</div>}
        <div className="splash-screen">
          <div className="splash-logo">🔧</div>
          <h1 className="splash-title">Field Mechanic</h1>
          <p className="splash-subtitle">
            AI-guided real-time repair assistance.<br />
            Microphone &amp; camera access required.
          </p>

          <div className="car-selector">
            <label htmlFor="vehicle-select">Select your vehicle</label>
            <select
              id="vehicle-select"
              value={modelId}
              onChange={e => setModelId(e.target.value)}
            >
              <option value="honda_civic_2018">Honda Civic (2015–2020)</option>
              <option value="toyota_corolla_2015">Toyota Corolla (2010–2020)</option>
              <option value="ford_focus_2012">Ford Focus (2010–2020)</option>
            </select>
          </div>

          <button
            id="start-session-btn"
            className="start-btn"
            onClick={startSession}
          >
            Start repair session
          </button>
        </div>
      </div>
    );
  }

  /* ══════════════════════════════════════════════════════════ */
  /* RENDER: Active session                                      */
  /* ══════════════════════════════════════════════════════════ */
  const isAgentSpeaking = state === "agent_speaking";
  const isListening = state === "waiting_for_user_input";

  return (
    <div className="app-shell">

      {/* ── Camera background ─────────────────────────────── */}
      <div className="camera-layer">
        <video ref={videoRef} autoPlay playsInline muted />
        {!cameraReady && (
          <div className="camera-placeholder">
            <div className="camera-placeholder-icon">📷</div>
            <p className="camera-placeholder-text">Camera starting…</p>
          </div>
        )}
        <div className="camera-overlay-gradient" />
      </div>

      {/* ── Error toast ───────────────────────────────────── */}
      {error && (
        <div className="error-toast" onClick={() => setError(null)}>
          ⚠️ {error}
        </div>
      )}

      {/* ── Top bar ──────────────────────────────────────── */}
      <div className="top-bar">
        <span className="app-name">Field Mechanic</span>
        <div className="state-pill">
          <span className={`state-dot ${stateClass(state)}`} />
          {stateLabel(state)}
        </div>
      </div>

      {/* ── Hold-to-end button (top-right) ───────────────── */}
      {state !== "completed" && (
        <div className="end-btn-wrap">
          <button
            className="end-btn"
            aria-label="Hold to end session"
            onMouseDown={onHoldStart}
            onMouseUp={onHoldEnd}
            onMouseLeave={onHoldEnd}
            onTouchStart={onHoldStart}
            onTouchEnd={onHoldEnd}
          >
            {/* SVG ring progress */}
            <svg className="end-ring" viewBox="0 0 40 40">
              <circle cx="20" cy="20" r="17" className="end-ring-track" />
              <circle
                cx="20" cy="20" r="17"
                className="end-ring-fill"
                style={{
                  strokeDashoffset: `${(1 - holdPct) * 106.81}px`,
                }}
              />
            </svg>
            <span className="end-btn-icon">■</span>
          </button>
          <span className="end-btn-hint">Hold to end</span>
        </div>
      )}

      {/* ── Fly-away transcript flashes ───────────────────── */}
      <div className="flash-layer" aria-live="polite">
        {flashes.map(f => (
          <div
            key={f.id}
            className={`flash-bubble ${f.role} ${f.exiting ? "exiting" : ""}`}
          >
            <span className="flash-role">
              {f.role === "agent" ? "Mechanic" : "You"}
            </span>
            {f.text}
          </div>
        ))}
      </div>

      {/* ── Interim speech text (live) ────────────────────── */}
      {interimText && (
        <div className="interim-transcript">"{interimText}"</div>
      )}

      {/* ── Bottom wave visualizer ────────────────────────── */}
      {state !== "completed" && (
        <div className={`wave-zone ${stateClass(state)}`}>
          <div className="wave-bars">
            {BAR_HEIGHTS.map((h, i) => (
              <div
                key={i}
                className="wave-bar"
                style={{
                  animationDelay: `${(i / WAVE_BARS) * -1.6}s`,
                  "--bar-base": h,
                } as React.CSSProperties}
              />
            ))}
          </div>
          <p className="wave-label">
            {isAgentSpeaking ? "Mechanic is speaking" : isListening ? "Listening" : ""}
          </p>
        </div>
      )}

      {/* ── Session complete overlay ──────────────────────── */}
      {state === "completed" && (
        <div className="completed-overlay">
          <div className="completed-icon">✅</div>
          <p className="completed-text">Repair complete!</p>
          <p className="completed-sub">Great work. Your session has been saved.</p>
          <button className="restart-btn" onClick={reset}>
            Start new session
          </button>
        </div>
      )}

      {/* ── End-session confirmation sheet ───────────────── */}
      {showEndSheet && (
        <div className="sheet-backdrop" onClick={() => setShowEndSheet(false)}>
          <div className="end-sheet" onClick={e => e.stopPropagation()}>
            <div className="end-sheet-handle" />
            <p className="end-sheet-title">End this session?</p>
            <p className="end-sheet-sub">
              The session will be saved and the repair guidance will stop.
            </p>
            <div className="end-sheet-actions">
              <button
                className="sheet-btn cancel"
                onClick={() => setShowEndSheet(false)}
              >
                Cancel
              </button>
              <button className="sheet-btn confirm" onClick={endSession}>
                End session
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
};

export default App;
