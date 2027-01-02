import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2, UserPlus, Users } from "lucide-react";
import { type FormEvent, useState } from "react";
import { api } from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import * as ui from "../components/ui.css";
import * as s from "./SettingsView.css";

interface HouseholdMembersCardProps {
  role: string;
}

export function HouseholdMembersCard({ role }: HouseholdMembersCardProps) {
  const qc = useQueryClient();
  const isOwner = role === "owner";
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [memberRole, setMemberRole] = useState<"member" | "owner">("member");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [removing, setRemoving] = useState<{ user_id: string; display_name: string } | null>(null);

  const meQuery = useQuery({
    queryKey: ["auth-me"],
    queryFn: async () => {
      const { data, error } = await api.GET("/auth/me");
      if (error) throw error;
      return data;
    },
  });

  const membersQuery = useQuery({
    queryKey: ["household-members"],
    queryFn: async () => {
      const { data, error } = await api.GET("/household/members");
      if (error) throw error;
      return data;
    },
  });

  async function handleAddMember(e: FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setMessage(null);
    if (!displayName.trim() || !email.trim() || password.length < 8) {
      setErrorMsg("Enter a name, valid email, and password (min 8 characters).");
      return;
    }
    setBusy(true);
    try {
      const { data, error } = await api.POST("/household/members", {
        body: {
          display_name: displayName.trim(),
          email: email.trim().toLowerCase(),
          password,
          role: memberRole,
        },
      });
      if (error || !data) {
        const detail =
          error &&
          typeof error === "object" &&
          "detail" in error &&
          typeof error.detail === "string"
            ? error.detail
            : "Could not add household member.";
        setErrorMsg(detail);
        return;
      }
      setDisplayName("");
      setEmail("");
      setPassword("");
      setMemberRole("member");
      setMessage(`Added ${data.display_name} (${data.email}).`);
      void qc.invalidateQueries({ queryKey: ["household-members"] });
    } finally {
      setBusy(false);
    }
  }

  async function handleRemoveMember(userId: string) {
    setErrorMsg(null);
    setMessage(null);
    const { error } = await api.DELETE("/household/members/{user_id}", {
      params: { path: { user_id: userId } },
    });
    setRemoving(null);
    if (error) {
      const detail =
        error && typeof error === "object" && "detail" in error && typeof error.detail === "string"
          ? error.detail
          : "Could not remove member.";
      setErrorMsg(detail);
      return;
    }
    setMessage("Member removed from household.");
    void qc.invalidateQueries({ queryKey: ["household-members"] });
  }

  return (
    <section className={ui.card}>
      <h2 className={s.sectionTitle}>
        <Users size={15} style={{ verticalAlign: "-2px", marginRight: "6px" }} />
        Household Members
      </h2>
      <p className={s.sectionSub}>
        {isOwner
          ? "Manage members in your household. Public sign-up remains disabled."
          : "People in your household workspace."}
      </p>

      {(membersQuery.data ?? []).map((member) => {
        const isSelf = meQuery.data?.user.id === member.user_id;
        return (
          <div key={member.user_id} className={s.row}>
            <div className={s.info}>
              <span className={s.providerName}>
                {member.display_name}
                {isSelf ? " (you)" : ""}
              </span>
              <span className={s.sectionSub} style={{ margin: 0 }}>
                {member.email} · {member.role}
              </span>
            </div>
            {isOwner && !isSelf && (
              <button
                type="button"
                className={ui.ghostBtn}
                onClick={() =>
                  setRemoving({ user_id: member.user_id, display_name: member.display_name })
                }
              >
                <Trash2 size={14} />
                Remove
              </button>
            )}
          </div>
        );
      })}

      {isOwner && (
        <form onSubmit={(e) => void handleAddMember(e)} style={{ marginTop: "14px" }}>
          <div className={s.row}>
            <input
              type="text"
              className={ui.input}
              placeholder="Display name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              style={{ flex: 1, minWidth: "150px" }}
              required
            />
            <input
              type="email"
              className={ui.input}
              placeholder="Email address"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              style={{ flex: 1, minWidth: "200px" }}
              required
            />
          </div>
          <div className={s.row}>
            <input
              type="password"
              className={ui.input}
              placeholder="Temporary password (min 8 chars)"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              style={{ flex: 1, minWidth: "220px" }}
              autoComplete="new-password"
              minLength={8}
              required
            />
            <select
              className={ui.input}
              value={memberRole}
              onChange={(e) => setMemberRole(e.target.value as "member" | "owner")}
              aria-label="Member role"
            >
              <option value="member">Member</option>
              <option value="owner">Owner</option>
            </select>
            <button type="submit" className={ui.primaryBtn} disabled={busy}>
              <UserPlus size={14} />
              {busy ? "Adding…" : "Add member"}
            </button>
          </div>
        </form>
      )}

      {message && <div className={s.summaryBox}>{message}</div>}
      {errorMsg && <div className={s.summaryBox}>{errorMsg}</div>}

      {removing && (
        <ConfirmDialog
          title="Remove member?"
          message={`Remove ${removing.display_name} from this household?`}
          confirmLabel="Remove"
          onConfirm={() => void handleRemoveMember(removing.user_id)}
          onCancel={() => setRemoving(null)}
        />
      )}
    </section>
  );
}
