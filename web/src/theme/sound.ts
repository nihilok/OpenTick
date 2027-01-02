const SOUND_STORAGE_KEY = "opentick.sound";

let sharedCtx: AudioContext | null = null;

function getAudioContext(): AudioContext | null {
  if (typeof window === "undefined") return null;
  const AudioCtx =
    window.AudioContext ??
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AudioCtx) return null;
  if (!sharedCtx) {
    sharedCtx = new AudioCtx();
  }
  if (sharedCtx.state === "suspended") {
    void sharedCtx.resume();
  }
  return sharedCtx;
}

export function isSoundEnabled(): boolean {
  if (typeof window === "undefined") return false;
  const saved = window.localStorage.getItem(SOUND_STORAGE_KEY);
  return saved === null ? true : saved === "true";
}

export function setSoundEnabled(enabled: boolean): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(SOUND_STORAGE_KEY, String(enabled));
}

function playTone(
  ctx: AudioContext,
  frequency: number,
  startOffset: number,
  duration: number,
  gainPeak: number,
  type: OscillatorType = "sine",
): void {
  const now = ctx.currentTime + startOffset;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(frequency, now);
  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.exponentialRampToValueAtTime(gainPeak, now + 0.012);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + duration + 0.02);
}

/** Crisp two-note "ping-ding" chime when checking off a task. */
export function playTaskCompleteSound(): void {
  if (!isSoundEnabled()) return;
  try {
    const ctx = getAudioContext();
    if (!ctx) return;
    playTone(ctx, 880, 0, 0.14, 0.08, "sine"); // A5
    playTone(ctx, 1318.5, 0.06, 0.24, 0.09, "triangle"); // E6 shimmer
  } catch {
    // ignore audio errors
  }
}

/** Slightly brighter rising triad chime when completing a daily habit. */
export function playHabitCompleteSound(): void {
  if (!isSoundEnabled()) return;
  try {
    const ctx = getAudioContext();
    if (!ctx) return;
    playTone(ctx, 784, 0, 0.14, 0.07, "sine"); // G5
    playTone(ctx, 1046.5, 0.055, 0.16, 0.08, "sine"); // C6
    playTone(ctx, 1568, 0.11, 0.28, 0.08, "triangle"); // G6 sparkle
  } catch {
    // ignore audio errors
  }
}

/** Soft single-step chime when AI capture finishes an action. */
export function playCaptureCompleteSound(): void {
  if (!isSoundEnabled()) return;
  try {
    const ctx = getAudioContext();
    if (!ctx) return;
    playTone(ctx, 987.77, 0, 0.12, 0.06, "sine"); // B5
    playTone(ctx, 1318.5, 0.055, 0.2, 0.07, "triangle"); // E6
  } catch {
    // ignore audio errors
  }
}

/** Subtle vibration pulse for voice listen start/stop (no-op if unsupported). */
export function triggerHaptic(ms = 20): void {
  try {
    if (typeof navigator !== "undefined" && typeof navigator.vibrate === "function") {
      navigator.vibrate(ms);
    }
  } catch {
    // ignore unsupported haptic errors
  }
}
