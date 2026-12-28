import {
  CalendarDays,
  CheckSquare,
  Flame,
  Grid2X2,
  LogOut,
  Moon,
  Settings,
  Sun,
} from "lucide-react";
import type { ReactNode } from "react";
import type { AuthMeResponse } from "../api/client";
import * as s from "./AppShell.css";

export type NavTab = "tasks" | "matrix" | "calendar" | "habits" | "settings";

interface AppShellProps {
  activeTab: NavTab;
  onTabChange: (tab: NavTab) => void;
  me: AuthMeResponse;
  dark: boolean;
  onToggleTheme: () => void;
  onLogout: () => void;
  children: ReactNode;
}

const NAV_ITEMS: { id: NavTab; label: string; icon: typeof CheckSquare }[] = [
  { id: "tasks", label: "Tasks", icon: CheckSquare },
  { id: "matrix", label: "Matrix", icon: Grid2X2 },
  { id: "calendar", label: "Calendar", icon: CalendarDays },
  { id: "habits", label: "Habits", icon: Flame },
  { id: "settings", label: "Sync & Import", icon: Settings },
];

export function AppShell({
  activeTab,
  onTabChange,
  me,
  dark,
  onToggleTheme,
  onLogout,
  children,
}: AppShellProps) {
  return (
    <div className={s.shell}>
      <aside className={s.sidebar}>
        <div>
          <div className={s.brand}>
            <span className={s.brandDot}>
              <CheckSquare size={14} strokeWidth={2.5} />
            </span>
            OpenTick
          </div>
          <nav className={s.navList} aria-label="Primary">
            {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                className={s.navButton}
                data-active={activeTab === id}
                onClick={() => onTabChange(id)}
              >
                <Icon size={16} />
                {label}
              </button>
            ))}
          </nav>
        </div>

        <div className={s.sidebarFooter}>
          <div className={s.userCard}>
            <span className={s.userName}>{me.user.display_name}</span>
            <span className={s.userMeta}>
              {me.household_name} · {me.role}
            </span>
          </div>
          <div className={s.footerActions}>
            <button
              type="button"
              className={s.iconBtn}
              onClick={onToggleTheme}
              title="Toggle theme"
            >
              {dark ? <Sun size={14} /> : <Moon size={14} />}
              {dark ? "Light" : "Dark"}
            </button>
            <button
              type="button"
              className={s.iconBtn}
              onClick={onLogout}
              title="Sign out"
            >
              <LogOut size={14} />
              Sign out
            </button>
          </div>
        </div>
      </aside>

      <main className={s.main}>{children}</main>

      <nav className={s.mobileBar} aria-label="Mobile navigation">
        {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={s.mobileTab}
            data-active={activeTab === id}
            onClick={() => onTabChange(id)}
          >
            <Icon size={18} />
            <span>{label}</span>
          </button>
        ))}
      </nav>
    </div>
  );
}
