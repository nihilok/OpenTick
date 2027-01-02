import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckSquare,
  Clock,
  Flame,
  Loader2,
  Mic,
  MicOff,
  Send,
  Sparkles,
  Undo2,
  X,
} from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { components } from "../api/schema";
import {
  getDefaultAIProvider,
  isAIConfirmModeEnabled,
  setDefaultAIProvider,
} from "../features/AISettingsCard";
import { isNativeAndroid, recognizeNativeSpeech } from "../native/reminders";
import { playCaptureCompleteSound, triggerHaptic } from "../theme/sound";
import * as s from "./AICaptureSheet.css";
import type { NavTab } from "./AppShell";
import * as ui from "./ui.css";

type ActionReceipt = components["schemas"]["AIActionReceipt"];
type CaptureMessage = components["schemas"]["AICaptureMessage"];

interface BrowserSpeechRecognition {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: SpeechResultEvent) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

interface SpeechResultEvent {
  results: ArrayLike<{
    isFinal: boolean;
    [index: number]: { transcript: string };
  }>;
}

function getSpeechRecognitionCtor(): (new () => BrowserSpeechRecognition) | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: new () => BrowserSpeechRecognition;
    webkitSpeechRecognition?: new () => BrowserSpeechRecognition;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

interface AICaptureSheetProps {
  onClose: () => void;
  onNavigate: (tab: NavTab) => void;
}

export function AICaptureSheet({ onClose, onNavigate }: AICaptureSheetProps) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reply, setReply] = useState<string | null>(null);
  const [replyMeta, setReplyMeta] = useState<string | null>(null);
  const [activeProvider, setActiveProvider] = useState<"gemini" | "anthropic" | "openai" | null>(
    () => getDefaultAIProvider(),
  );
  const [receipts, setReceipts] = useState<ActionReceipt[]>([]);
  const [undoneIds, setUndoneIds] = useState<Set<string>>(new Set());
  const [history, setHistory] = useState<CaptureMessage[]>([]);
  const recognitionRef = useRef<BrowserSpeechRecognition | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);

  const isAndroid = isNativeAndroid();
  const speechSupported = isAndroid || getSpeechRecognitionCtor() !== null;

  const settingsQuery = useQuery({
    queryKey: ["ai-settings"],
    queryFn: async () => {
      const { data, error: err } = await api.GET("/ai/settings");
      if (err) throw err;
      return data;
    },
  });

  const enabledProviders = (settingsQuery.data?.providers ?? []).filter(
    (p) => p.has_api_key && p.enabled,
  );
  const hasEnabledProvider = enabledProviders.length > 0;
  const effectiveProvider =
    enabledProviders.find((p) => p.provider === activeProvider)?.provider ??
    enabledProviders[0]?.provider ??
    null;
  const confirmBeforeSend = isAIConfirmModeEnabled();

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      recognitionRef.current?.stop();
    };
  }, [onClose]);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  function toggleListening() {
    if (isAndroid) {
      if (listening) return;
      setError(null);
      setListening(true);
      triggerHaptic(22);
      void recognizeNativeSpeech(navigator.language || "en-GB")
        .then((transcript) => {
          triggerHaptic(15);
          const cleaned = transcript.trim();
          if (cleaned) {
            setText(cleaned);
            if (!confirmBeforeSend) {
              void submitCapture(cleaned);
            }
          }
        })
        .catch((err: unknown) => {
          const msg = err instanceof Error ? err.message : "Voice recognition failed.";
          setError(msg);
        })
        .finally(() => {
          setListening(false);
        });
      return;
    }
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      triggerHaptic(15);
      return;
    }
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) return;
    setError(null);
    triggerHaptic(22);
    const rec = new Ctor();
    rec.lang = navigator.language || "en-GB";
    rec.interimResults = true;
    rec.continuous = false;
    rec.onresult = (event) => {
      const parts: string[] = [];
      for (let i = 0; i < event.results.length; i++) {
        parts.push(event.results[i][0].transcript);
      }
      setText(parts.join(" ").trim());
    };
    rec.onerror = () => {
      setError(
        "Voice input unavailable in this browser. Try typing or use the updated Android app.",
      );
      setListening(false);
    };
    rec.onend = () => {
      setListening(false);
      triggerHaptic(15);
    };
    recognitionRef.current = rec;
    setListening(true);
    rec.start();
  }

  async function submitCapture(prompt: string) {
    const cleaned = prompt.trim();
    if (!cleaned || busy) return;
    recognitionRef.current?.stop();
    setListening(false);
    setBusy(true);
    setError(null);
    try {
      const { data, error: err } = await api.POST("/ai/capture", {
        body: {
          text: cleaned,
          provider: effectiveProvider ?? undefined,
          history,
        },
      });
      if (err || !data) {
        const detail =
          err && typeof err === "object" && "detail" in err && typeof err.detail === "string"
            ? err.detail
            : "Could not process your request.";
        setError(detail);
        return;
      }

      setReply(data.reply);
      setReplyMeta(`${data.provider} · ${data.model}`);
      setReceipts(data.actions ?? []);
      setUndoneIds(new Set());
      setHistory((prev) =>
        [
          ...prev,
          { role: "user" as const, text: cleaned },
          { role: "assistant" as const, text: data.reply },
        ].slice(-6),
      );
      setText("");

      if (data.actions?.length) {
        playCaptureCompleteSound();
        void qc.invalidateQueries({ queryKey: ["tasks"] });
        void qc.invalidateQueries({ queryKey: ["matrix"] });
        void qc.invalidateQueries({ queryKey: ["habits"] });
        void qc.invalidateQueries({ queryKey: ["time-trackers"] });
        void qc.invalidateQueries({ queryKey: ["time-entries"] });
      }
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void submitCapture(text);
  }

  async function handleUndo(receipt: ActionReceipt) {
    setError(null);
    try {
      if (receipt.action === "create_task") {
        await api.DELETE("/tasks/{task_id}", {
          params: { path: { task_id: receipt.entity_id } },
        });
        void qc.invalidateQueries({ queryKey: ["tasks"] });
        void qc.invalidateQueries({ queryKey: ["matrix"] });
      } else if (receipt.action === "create_habit") {
        await api.DELETE("/habits/{habit_id}", {
          params: { path: { habit_id: receipt.entity_id } },
        });
        void qc.invalidateQueries({ queryKey: ["habits"] });
      } else if (receipt.action === "log_time" && receipt.tracker_id && receipt.entry_date) {
        if (receipt.created_new) {
          await api.PUT("/time-trackers/{tracker_id}/entries/{entry_date}", {
            params: {
              path: { tracker_id: receipt.tracker_id, entry_date: receipt.entry_date },
            },
            body: { hours: 0, note: "" },
          });
        } else if (receipt.previous_hours !== null && receipt.previous_hours !== undefined) {
          await api.PUT("/time-trackers/{tracker_id}/entries/{entry_date}", {
            params: {
              path: { tracker_id: receipt.tracker_id, entry_date: receipt.entry_date },
            },
            body: {
              hours: receipt.previous_hours,
              note: receipt.previous_note ?? "",
            },
          });
        }
        void qc.invalidateQueries({ queryKey: ["time-trackers"] });
        void qc.invalidateQueries({ queryKey: ["time-entries"] });
      }
      setUndoneIds((prev) => new Set(prev).add(receipt.entity_id));
    } catch {
      setError("Could not undo that action.");
    }
  }

  function openReceiptTab(receipt: ActionReceipt) {
    if (receipt.action === "create_task") onNavigate("tasks");
    else if (receipt.action === "create_habit") onNavigate("habits");
    else onNavigate("time");
    onClose();
  }

  return (
    <div
      className={s.backdrop}
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <form
        className={s.sheet}
        role="dialog"
        aria-modal="true"
        aria-label="AI Quick Capture"
        onSubmit={handleSubmit}
      >
        <div className={s.header}>
          <div className={s.titleRow}>
            <Sparkles size={17} />
            <h2 className={s.heading}>AI Capture</h2>
          </div>
          <button type="button" className={s.closeBtn} onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        {!settingsQuery.isLoading && !hasEnabledProvider ? (
          <div className={s.setupPrompt}>
            <span>Add a Gemini API key in Settings to enable voice & AI capture.</span>
            <button
              type="button"
              className={ui.primaryBtn}
              onClick={() => {
                onNavigate("settings");
                onClose();
              }}
            >
              Open Settings
            </button>
          </div>
        ) : (
          <>
            <div className={s.inputRow}>
              <textarea
                ref={inputRef}
                className={s.textarea}
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void submitCapture(text);
                  }
                }}
                placeholder='Try "Buy milk tomorrow 5pm", "New daily habit: stretch morning and afternoon", or "Log 2h on Overtime"'
                disabled={busy}
              />
              {speechSupported && (
                <button
                  type="button"
                  className={s.micBtn}
                  data-listening={listening}
                  onClick={toggleListening}
                  aria-label={listening ? "Stop listening" : "Start voice input"}
                >
                  {listening ? <MicOff size={18} /> : <Mic size={18} />}
                </button>
              )}
            </div>

            <div className={s.footerRow}>
              <p className={s.hint}>
                {listening
                  ? "Listening… speak naturally, then press Send."
                  : enabledProviders.length > 1
                    ? "Using:"
                    : "Enter to send · saved immediately with Undo."}
              </p>
              {enabledProviders.length > 1 && !listening && (
                <div style={{ display: "flex", gap: "4px", marginRight: "auto" }}>
                  {enabledProviders.map((p) => (
                    <button
                      key={p.provider}
                      type="button"
                      className={s.smallActionBtn}
                      style={
                        effectiveProvider === p.provider
                          ? { fontWeight: 600, color: "inherit" }
                          : undefined
                      }
                      onClick={() => {
                        setActiveProvider(p.provider);
                        setDefaultAIProvider(p.provider);
                      }}
                    >
                      {p.provider}
                    </button>
                  ))}
                </div>
              )}
              <button type="submit" className={ui.primaryBtn} disabled={!text.trim() || busy}>
                {busy ? <Loader2 size={14} /> : <Send size={14} />}
                {busy ? "Thinking…" : "Send"}
              </button>
            </div>
          </>
        )}

        {error && <div className={s.errorBox}>{error}</div>}
        {reply && (
          <div className={s.replyBox}>
            <div>{reply}</div>
            {replyMeta && (
              <div style={{ marginTop: "6px", fontSize: "11px", opacity: 0.7 }}>{replyMeta}</div>
            )}
          </div>
        )}

        {receipts.length > 0 && (
          <div className={s.receiptsList}>
            {receipts.map((receipt) => {
              const isUndone = undoneIds.has(receipt.entity_id);
              const Icon =
                receipt.action === "create_task"
                  ? CheckSquare
                  : receipt.action === "create_habit"
                    ? Flame
                    : Clock;
              const label =
                receipt.action === "create_task"
                  ? "Task created"
                  : receipt.action === "create_habit"
                    ? "Habit created"
                    : "Time logged";
              return (
                <div key={`${receipt.action}-${receipt.entity_id}`} className={s.receiptCard}>
                  <div className={s.receiptMeta}>
                    <span className={s.receiptBadge}>
                      <Icon size={14} />
                    </span>
                    <div className={s.receiptText}>
                      <span className={s.receiptType}>
                        {isUndone ? `${label} (undone)` : label}
                      </span>
                      <span className={s.receiptSummary}>{receipt.summary}</span>
                    </div>
                  </div>
                  <div className={s.receiptActions}>
                    <button
                      type="button"
                      className={s.smallActionBtn}
                      disabled={isUndone}
                      onClick={() => void handleUndo(receipt)}
                    >
                      <Undo2 size={12} />
                      Undo
                    </button>
                    <button
                      type="button"
                      className={s.smallActionBtn}
                      disabled={isUndone}
                      onClick={() => openReceiptTab(receipt)}
                    >
                      View
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </form>
    </div>
  );
}
