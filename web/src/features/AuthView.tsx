import { CheckSquare } from "lucide-react";
import { type FormEvent, useState } from "react";
import {
  api,
  getApiBaseUrl,
  getStoredServerUrl,
  isBundledNative,
  normalizeServerUrl,
  setStoredServerUrl,
  setStoredToken,
} from "../api/client";
import * as s from "./AuthView.css";

interface AuthViewProps {
  onSignedIn: () => void;
}

export function AuthView({ onSignedIn }: AuthViewProps) {
  const showServerField = isBundledNative();
  const [serverUrl, setServerUrl] = useState(() => getStoredServerUrl() ?? "");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    if (showServerField) {
      const normalized = normalizeServerUrl(serverUrl);
      if (!normalized) {
        setError("Enter your OpenTick server URL.");
        return;
      }
      try {
        new URL(normalized);
      } catch {
        setError("Enter a valid server URL (e.g. https://opentick.example.com).");
        return;
      }
      setStoredServerUrl(normalized);
    }

    setLoading(true);
    try {
      const { data, error: apiErr } = await api.POST("/auth/login", {
        body: { email, password },
      });
      if (apiErr || !data) {
        setError("Invalid email or password.");
        return;
      }
      setStoredToken(data.access_token);
      onSignedIn();
    } catch (err) {
      const detail = err instanceof Error && err.message ? ` (${err.message})` : "";
      setError(`Could not reach ${getApiBaseUrl() || "the server"}.${detail}`);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className={s.page}>
      <div className={s.card}>
        <div className={s.header}>
          <div className={s.logoRow}>
            <span className={s.logoMark}>
              <CheckSquare size={16} strokeWidth={2.5} />
            </span>
            OpenTick
          </div>
          <p className={s.subtitle}>Sign in to your household workspace</p>
        </div>

        <form className={s.form} onSubmit={handleSubmit}>
          {showServerField && (
            <label className={s.field}>
              <span className={s.label}>Server URL</span>
              <input
                type="url"
                className={s.input}
                value={serverUrl}
                onChange={(e) => setServerUrl(e.target.value)}
                placeholder="https://opentick.example.com"
                autoComplete="url"
                autoCapitalize="none"
                spellCheck={false}
                required
              />
            </label>
          )}

          <label className={s.field}>
            <span className={s.label}>Email</span>
            <input
              type="email"
              className={s.input}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              autoComplete="email"
              required
            />
          </label>

          <label className={s.field}>
            <span className={s.label}>Password</span>
            <input
              type="password"
              className={s.input}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </label>

          {error && <div className={s.errorBox}>{error}</div>}

          <button type="submit" className={s.submit} disabled={loading}>
            {loading ? "Signing in..." : "Sign in"}
          </button>
        </form>
      </div>
    </div>
  );
}
