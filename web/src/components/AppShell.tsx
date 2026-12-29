import {
  CalendarDays,
  CheckSquare,
  Flame,
  Grid2X2,
  LogOut,
  Moon,
  Settings,
  Sun,
  Volume2,
  VolumeX,
} from "lucide-react";
import { type ReactNode, useState } from "react";
import type { AuthMeResponse } from "../api/client";
import { isSoundEnabled, setSoundEnabled } from "../theme/sound";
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

const NAV_ITEMS: { id: NavTab; label: string; shortLabel: string; icon: typeof CheckSquare }[] = [
  { id: "tasks", label: "Tasks", shortLabel: "Tasks", icon: CheckSquare },
  { id: "matrix", label: "Eisenhower Matrix", shortLabel: "Matrix", icon: Grid2X2 },
  { id: "calendar", label: "Calendar", shortLabel: "Calendar", icon: CalendarDays },
  { id: "habits", label: "Habits", shortLabel: "Habits", icon: Flame },
  { id: "settings", label: "Sync & Import", shortLabel: "Sync", icon: Settings },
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
  const [soundOn, setSoundOn] = useState(() => isSoundEnabled());
  const initial = (me.user.display_name || "U").trim().charAt(0).toUpperCase();

  function handleToggleSound() {
    const next = !soundOn;
    setSoundOn(next);
    setSoundEnabled(next);
  }

  return (
    <div className={s.shell}>
      <aside className={s.rail} aria-label="Navigation rail">
        <div className={s.railTop}>
          <div className={s.brandDot} title="OpenTick">
            <CheckSquare size={16} strokeWidth={2.5} />
          </div>
          <nav className={s.navList} aria-label="Primary">
            {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                className={s.navButton}
                data-active={activeTab === id}
                title={label}
                aria-label={label}
                aria-current={activeTab === id ? "page" : undefined}
                onClick={() => onTabChange(id)}
              >
                <Icon size={19} strokeWidth={activeTab === id ? 2.2 : 1.8} />
              </button>
            ))}
          </nav>
        </div>

        <div className={s.railFooter}>
          <button
            type="button"
            className={s.iconBtn}
            onClick={handleToggleSound}
            title={soundOn ? "Mute completion chime" : "Enable completion chime"}
            aria-label={soundOn ? "Mute completion chime" : "Enable completion chime"}
          >
            {soundOn ? <Volume2 size={17} /> : <VolumeX size={17} />}
          </button>
          <button
            type="button"
            className={s.iconBtn}
            onClick={onToggleTheme}
            title={dark ? "Switch to light mode" : "Switch to dark mode"}
            aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
          >
            {dark ? <Sun size={17} /> : <Moon size={17} />}
          </button>
          <div
            className={s.avatar}
            title={`${me.user.display_name} · ${me.household_name} (${me.role})`}
          >
            {initial}
          </div>
          <button
            type="button"
            className={s.iconBtn}
            onClick={onLogout}
            title="Sign out"
            aria-label="Sign out"
          >
            <LogOut size={16} />
          </button>
        </div>
      </aside>

      <header className={s.mobileHeader}>
        <div className={s.mobileHeaderLeft}>
          <div className={s.brandDot} style={{ width: 26, height: 26 }}>
            <CheckSquare size={14} strokeWidth={2.5} />
          </div>
          <span className={s.mobileBrandText}>OpenTick</span>
        </div>
        <div className={s.mobileHeaderRight}>
          <button
            type="button"
            className={s.iconBtn}
            onClick={handleToggleSound}
            aria-label={soundOn ? "Mute completion chime" : "Enable completion chime"}
          >
            {soundOn ? <Volume2 size={17} /> : <VolumeX size={17} />}
          </button>
          <button
            type="button"
            className={s.iconBtn}
            onClick={onToggleTheme}
            aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
          >
            {dark ? <Sun size={17} /> : <Moon size={17} />}
          </button>
          <button
            type="button"
            className={s.iconBtn}
            onClick={onLogout}
            aria-label="Sign out"
          >
            <LogOut size={16} />
          </button>
        </div>
      </header>

      <main className={s.main}>{children}</main>

      <nav className={s.mobileBar} aria-label="Mobile navigation">
        {NAV_ITEMS.map(({ id, shortLabel, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={s.mobileTab}
            data-active={activeTab === id}
            onClick={() => onTabChange(id)}
          >
            <Icon size={18} strokeWidth={activeTab === id ? 2.2 : 1.8} />
            <span>{shortLabel}</span>
          </button>
        ))}
      </nav>
    </div>
  );
}
