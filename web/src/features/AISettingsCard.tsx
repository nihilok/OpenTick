import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, KeyRound, Sparkles, Trash2 } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import * as ui from "../components/ui.css";
import * as s from "./SettingsView.css";

interface AISettingsCardProps {
  role: string;
}

export function AISettingsCard({ role }: AISettingsCardProps) {
  const qc = useQueryClient();
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [modelInput, setModelInput] = useState("");
  const [shareWithHousehold, setShareWithHousehold] = useState(false);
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

  const gemini = settingsQuery.data?.providers.find((p) => p.provider === "gemini");
  const encryptionReady = settingsQuery.data?.encryption_configured ?? true;
  const isOwner = role === "owner";

  async function handleSave() {
    setErrorMsg(null);
    setMessage(null);
    const trimmedKey = apiKeyInput.trim();
    if (!gemini?.has_api_key && !trimmedKey) {
      setErrorMsg("Enter a Gemini API key to save.");
      return;
    }
    setSaving(true);
    try {
      const { error } = await api.PUT("/ai/settings/{provider}", {
        params: { path: { provider: "gemini" } },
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
      setMessage("Gemini AI settings saved.");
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
        params: { path: { provider: "gemini" } },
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
      params: { path: { provider: "gemini" } },
    });
    if (error) {
      setErrorMsg("Could not remove your saved key.");
      return;
    }
    setMessage("Removed saved Gemini API key.");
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
        Bring your own API key to create tasks, habits, and time entries with voice or text. Text
        you send (plus list, tracker, and member names) is sent directly to your chosen provider.
      </p>

      {!encryptionReady && (
        <div className={s.summaryBox}>
          Server admin needs to set <code>OPENTICK_ENCRYPTION_KEY</code> (generate with{" "}
          <code>uv run opentick generate-key</code>) before API keys can be stored.
        </div>
      )}

      {gemini?.has_api_key && (
        <div className={s.summaryBox}>
          <CheckCircle2 size={14} style={{ verticalAlign: "-2px", marginRight: "6px" }} />
          <strong>Gemini</strong>{" "}
          {gemini.is_shared_from_household
            ? "(shared by household owner)"
            : `(${gemini.api_key_hint})`}
          {" · "}
          model: <code>{gemini.model || gemini.default_model}</code>
        </div>
      )}

      <div className={s.row}>
        <input
          type="password"
          className={ui.input}
          placeholder={
            gemini?.has_api_key && !gemini.is_shared_from_household
              ? "Paste new Gemini API key to replace"
              : "Gemini API key (AIza...)"
          }
          value={apiKeyInput}
          onChange={(e) => setApiKeyInput(e.target.value)}
          style={{ flex: 1, minWidth: "220px" }}
          autoComplete="off"
        />
        <input
          type="text"
          className={ui.input}
          placeholder={`Model (${gemini?.default_model ?? "gemini-3.5-flash-lite"})`}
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
        {gemini?.has_api_key && (
          <button
            type="button"
            className={ui.ghostBtn}
            disabled={testing}
            onClick={() => void handleTest()}
          >
            {testing ? "Testing…" : "Test key"}
          </button>
        )}
        {gemini?.has_api_key && !gemini.is_shared_from_household && (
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
