import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, KeyRound, Sparkles, Trash2 } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import * as ui from "../components/ui.css";
import * as s from "./SettingsView.css";

type AIProviderName = "gemini" | "anthropic" | "openai";

const PROVIDER_META: { id: AIProviderName; label: string; keyPlaceholder: string }[] = [
  { id: "gemini", label: "Gemini", keyPlaceholder: "Gemini API key (AIza...)" },
  { id: "anthropic", label: "Anthropic", keyPlaceholder: "Anthropic API key (sk-ant-...)" },
  { id: "openai", label: "OpenAI", keyPlaceholder: "OpenAI API key (sk-...)" },
];

export const AI_CONFIRM_MODE_KEY = "opentick.ai_confirm_mode";
export const AI_DEFAULT_PROVIDER_KEY = "opentick.ai_default_provider";

export function isAIConfirmModeEnabled(): boolean {
  if (typeof window === "undefined") return false;
  return window.localStorage.getItem(AI_CONFIRM_MODE_KEY) === "true";
}

export function getDefaultAIProvider(): AIProviderName | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(AI_DEFAULT_PROVIDER_KEY);
  return raw === "gemini" || raw === "anthropic" || raw === "openai" ? raw : null;
}

export function setDefaultAIProvider(provider: AIProviderName): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(AI_DEFAULT_PROVIDER_KEY, provider);
}

interface AISettingsCardProps {
  role: string;
}

export function AISettingsCard({ role }: AISettingsCardProps) {
  const qc = useQueryClient();
  const [selectedProvider, setSelectedProvider] = useState<AIProviderName>("gemini");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [modelInput, setModelInput] = useState("");
  const [shareWithHousehold, setShareWithHousehold] = useState(false);
  const [confirmMode, setConfirmMode] = useState(() => isAIConfirmModeEnabled());
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const settingsQuery = useQuery({
    queryKey: ["ai-settings"],
    queryFn: async () => {
      const { data, error } = await api.GET("/ai/settings");
      if (error) throw error;
      return data;
    },
  });

  const activeMeta = PROVIDER_META.find((p) => p.id === selectedProvider) ?? PROVIDER_META[0];
  const current = settingsQuery.data?.providers.find((p) => p.provider === selectedProvider);
  const encryptionReady = settingsQuery.data?.encryption_configured ?? true;
  const isOwner = role === "owner";

  function selectProvider(next: AIProviderName) {
    setSelectedProvider(next);
    setDefaultAIProvider(next);
    setApiKeyInput("");
    setModelInput("");
    setShareWithHousehold(false);
    setMessage(null);
    setErrorMsg(null);
  }

  function toggleConfirmMode(next: boolean) {
    setConfirmMode(next);
    window.localStorage.setItem(AI_CONFIRM_MODE_KEY, String(next));
  }

  async function handleSave() {
    setErrorMsg(null);
    setMessage(null);
    const trimmedKey = apiKeyInput.trim();
    if (!current?.has_api_key && !trimmedKey) {
      setErrorMsg(`Enter a ${activeMeta.label} API key to save.`);
      return;
    }
    setSaving(true);
    try {
      const { error } = await api.PUT("/ai/settings/{provider}", {
        params: { path: { provider: selectedProvider } },
        body: {
          api_key: trimmedKey || undefined,
          model: modelInput.trim() || undefined,
          share_with_household: isOwner ? shareWithHousehold : undefined,
          enabled: true,
        },
      });
      if (error) {
        const detail =
          typeof error === "object" && "detail" in error && typeof error.detail === "string"
            ? error.detail
            : "Failed to save AI settings.";
        setErrorMsg(detail);
        return;
      }
      setApiKeyInput("");
      setDefaultAIProvider(selectedProvider);
      setMessage(`${activeMeta.label} AI settings saved and set as active provider.`);
      void qc.invalidateQueries({ queryKey: ["ai-settings"] });
    } finally {
      setSaving(false);
    }
  }

  async function handleTest() {
    setErrorMsg(null);
    setMessage(null);
    setTesting(true);
    try {
      const { data, error } = await api.POST("/ai/settings/{provider}/test", {
        params: { path: { provider: selectedProvider } },
      });
      if (error || !data) {
        setErrorMsg("Could not test connection.");
        return;
      }
      if (data.ok) setMessage(data.message);
      else setErrorMsg(data.message);
    } finally {
      setTesting(false);
    }
  }

  async function handleRemove() {
    setErrorMsg(null);
    setMessage(null);
    const { error } = await api.DELETE("/ai/settings/{provider}", {
      params: { path: { provider: selectedProvider } },
    });
    if (error) {
      setErrorMsg("Could not remove your saved key.");
      return;
    }
    setMessage(`Removed saved ${activeMeta.label} API key.`);
    setModelInput("");
    setShareWithHousehold(false);
    void qc.invalidateQueries({ queryKey: ["ai-settings"] });
  }

  return (
    <section className={ui.card}>
      <h2 className={s.sectionTitle}>
        <Sparkles size={15} style={{ verticalAlign: "-2px", marginRight: "6px" }} />
        AI Assistant &amp; Voice Capture
      </h2>
      <p className={s.sectionSub}>
        Bring your own API key to create tasks, habits, and time entries — or check today&apos;s
        tasks, streaks, and hours — with voice or text. Text you send (plus list, tracker, and
        member names) is sent directly to your chosen provider.
      </p>

      <div className={s.actions} style={{ marginBottom: "12px" }}>
        {PROVIDER_META.map((item) => {
          const configured = settingsQuery.data?.providers.some(
            (p) => p.provider === item.id && p.has_api_key,
          );
          return (
            <button
              key={item.id}
              type="button"
              className={selectedProvider === item.id ? ui.primaryBtn : ui.ghostBtn}
              onClick={() => selectProvider(item.id)}
            >
              {item.label}
              {configured ? " ✓" : ""}
            </button>
          );
        })}
      </div>

      {!encryptionReady && (
        <div className={s.summaryBox}>
          Server admin needs to set <code>OPENTICK_ENCRYPTION_KEY</code> (generate with{" "}
          <code>uv run opentick generate-key</code>) before API keys can be stored.
        </div>
      )}

      {current?.has_api_key && (
        <div className={s.summaryBox}>
          <CheckCircle2 size={14} style={{ verticalAlign: "-2px", marginRight: "6px" }} />
          <strong>{activeMeta.label}</strong>{" "}
          {current.is_shared_from_household
            ? "(shared by household owner)"
            : `(${current.api_key_hint})`}
          {" · "}
          model: <code>{current.model || current.default_model}</code>
        </div>
      )}

      <div className={s.row}>
        <input
          type="password"
          className={ui.input}
          placeholder={
            current?.has_api_key && !current.is_shared_from_household
              ? `Paste new ${activeMeta.label} API key to replace`
              : activeMeta.keyPlaceholder
          }
          value={apiKeyInput}
          onChange={(e) => setApiKeyInput(e.target.value)}
          style={{ flex: 1, minWidth: "220px" }}
          autoComplete="off"
        />
        <input
          type="text"
          className={ui.input}
          placeholder={`Model (${current?.default_model ?? ""})`}
          value={modelInput}
          onChange={(e) => setModelInput(e.target.value)}
          style={{ minWidth: "190px" }}
        />
      </div>

      {isOwner && (
        <label
          style={{
            display: "flex",
            alignItems: "center",
            gap: "8px",
            fontSize: "13px",
            cursor: "pointer",
            marginBottom: "8px",
          }}
        >
          <input
            type="checkbox"
            checked={shareWithHousehold}
            onChange={(e) => setShareWithHousehold(e.target.checked)}
          />
          <span>Share this key with other household members who don&apos;t set their own</span>
        </label>
      )}

      <label
        style={{
          display: "flex",
          alignItems: "center",
          gap: "8px",
          fontSize: "13px",
          cursor: "pointer",
        }}
      >
        <input
          type="checkbox"
          checked={confirmMode}
          onChange={(e) => toggleConfirmMode(e.target.checked)}
        />
        <span>Review voice transcript before sending (off = auto-send with Undo)</span>
      </label>

      <div className={s.row}>
        <button
          type="button"
          className={ui.primaryBtn}
          disabled={saving || !encryptionReady}
          onClick={() => void handleSave()}
        >
          <KeyRound size={14} />
          {saving ? "Saving…" : "Save key"}
        </button>
        {current?.has_api_key && (
          <button
            type="button"
            className={ui.ghostBtn}
            disabled={testing}
            onClick={() => void handleTest()}
          >
            {testing ? "Testing…" : "Test key"}
          </button>
        )}
        {current?.has_api_key && !current.is_shared_from_household && (
          <button type="button" className={ui.ghostBtn} onClick={() => void handleRemove()}>
            <Trash2 size={14} />
            Remove
          </button>
        )}
      </div>

      {message && <div className={s.summaryBox}>{message}</div>}
      {errorMsg && <div className={s.summaryBox}>{errorMsg}</div>}
    </section>
  );
}
