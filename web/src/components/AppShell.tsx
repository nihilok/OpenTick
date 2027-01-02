import {
  CalendarDays,
  CheckSquare,
  ChevronDown,
  ChevronUp,
  Clock,
  Flame,
  Grid2X2,
  LogOut,
  Moon,
  MoreHorizontal,
  Settings,
  SlidersHorizontal,
  Sparkles,
  Sun,
  Timer,
  Volume2,
  VolumeX,
} from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import type { AuthMeResponse } from "../api/client";
import { isSoundEnabled, setSoundEnabled } from "../theme/sound";
import { AICaptureSheet } from "./AICaptureSheet";
import * as aiStyles from "./AICaptureSheet.css";
import * as s from "./AppShell.css";

export type NavTab = "tasks" | "matrix" | "calendar" | "habits" | "time" | "focus" | "settings";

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
  { id: "time", label: "Time Trackers", shortLabel: "Time", icon: Clock },
  { id: "focus", label: "Focus Timer", shortLabel: "Focus", icon: Timer },
  { id: "settings", label: "Sync & Import", shortLabel: "Sync", icon: Settings },
];

const NAV_BY_ID = new Map(NAV_ITEMS.map((item) => [item.id, item]));
const DEFAULT_MOBILE_PINS: NavTab[] = ["tasks", "matrix", "calendar", "habits"];
const MOBILE_NAV_STORAGE_KEY = "opentick.mobile_nav";
const MIN_PINS = 2;
const MAX_PINS = 4;

function loadMobilePins(): NavTab[] {
  try {
    const raw = localStorage.getItem(MOBILE_NAV_STORAGE_KEY);
    if (!raw) return DEFAULT_MOBILE_PINS;
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return DEFAULT_MOBILE_PINS;
    const valid = parsed.filter(
      (id): id is NavTab => typeof id === "string" && NAV_BY_ID.has(id as NavTab),
    );
    const deduped = [...new Set(valid)].slice(0, MAX_PINS);
    return deduped.length >= MIN_PINS ? deduped : DEFAULT_MOBILE_PINS;
  } catch {
    return DEFAULT_MOBILE_PINS;
  }
}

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
  const [mobilePins, setMobilePins] = useState<NavTab[]>(loadMobilePins);
  const [moreOpen, setMoreOpen] = useState(false);
  const [customizing, setCustomizing] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  const initial = (me.user.display_name || "U").trim().charAt(0).toUpperCase();

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setAiOpen((open) => !open);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    localStorage.setItem(MOBILE_NAV_STORAGE_KEY, JSON.stringify(mobilePins));
  }, [mobilePins]);

  function handleToggleSound() {
    const next = !soundOn;
    setSoundOn(next);
    setSoundEnabled(next);
  }

  function togglePin(id: NavTab) {
    setMobilePins((prev) => {
      if (prev.includes(id)) {
        if (prev.length <= MIN_PINS) return prev;
        return prev.filter((item) => item !== id);
      }
      if (prev.length >= MAX_PINS) return prev;
      return [...prev, id];
    });
  }

  function movePin(id: NavTab, dir: -1 | 1) {
    setMobilePins((prev) => {
      const idx = prev.indexOf(id);
      const nextIdx = idx + dir;
      if (idx === -1 || nextIdx < 0 || nextIdx >= prev.length) return prev;
      const copy = [...prev];
      const [moved] = copy.splice(idx, 1);
      copy.splice(nextIdx, 0, moved);
      return copy;
    });
  }

  const pinnedItems = mobilePins
    .map((id) => NAV_BY_ID.get(id))
    .filter((item): item is (typeof NAV_ITEMS)[number] => Boolean(item));
  const unpinnedItems = NAV_ITEMS.filter((item) => !mobilePins.includes(item.id));
  const activeInMore = unpinnedItems.some((item) => item.id === activeTab);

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
          <button type="button" className={s.iconBtn} onClick={onLogout} aria-label="Sign out">
            <LogOut size={16} />
          </button>
        </div>
      </header>

      <main className={s.main}>{children}</main>

      <nav className={s.mobileBar} aria-label="Mobile navigation">
        {pinnedItems.map(({ id, shortLabel, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={s.mobileTab}
            data-active={activeTab === id}
            onClick={() => {
              onTabChange(id);
              setMoreOpen(false);
            }}
          >
            <Icon size={18} strokeWidth={activeTab === id ? 2.2 : 1.8} />
            <span>{shortLabel}</span>
          </button>
        ))}
        <button
          type="button"
          className={s.mobileTab}
          data-active={moreOpen || activeInMore}
          onClick={() => {
            setCustomizing(false);
            setMoreOpen((open) => !open);
          }}
        >
          <MoreHorizontal size={18} strokeWidth={moreOpen || activeInMore ? 2.2 : 1.8} />
          <span>More</span>
        </button>
      </nav>

      {moreOpen && (
        <div
          className={s.moreBackdrop}
          role="presentation"
          onClick={() => {
            setMoreOpen(false);
            setCustomizing(false);
          }}
        >
          <div
            className={s.moreSheet}
            role="dialog"
            aria-label={customizing ? "Customize bottom bar" : "More navigation"}
            onClick={(e) => e.stopPropagation()}
          >
            <div className={s.moreHandle} />
            <div className={s.moreHeader}>
              <h2 className={s.moreTitle}>{customizing ? "Customize Bottom Bar" : "More"}</h2>
              <button
                type="button"
                className={s.moreLinkBtn}
                onClick={() => setCustomizing((c) => !c)}
              >
                <SlidersHorizontal size={12} />
                <span>{customizing ? "Done" : "Customize"}</span>
              </button>
            </div>

            {customizing ? (
              <>
                <p className={s.customHint}>
                  Pick {MIN_PINS}–{MAX_PINS} tabs to pin ({mobilePins.length}/{MAX_PINS} selected).
                  The rest stay in More.
                </p>
                {pinnedItems.map((item, idx) => {
                  const Icon = item.icon;
                  return (
                    <div key={item.id} className={s.customRow}>
                      <label className={s.customLabel}>
                        <input
                          type="checkbox"
                          checked
                          disabled={mobilePins.length <= MIN_PINS}
                          onChange={() => togglePin(item.id)}
                        />
                        <Icon size={16} />
                        <span>{item.label}</span>
                      </label>
                      <div className={s.customOrderBtns}>
                        <button
                          type="button"
                          className={s.customOrderBtn}
                          disabled={idx === 0}
                          aria-label={`Move ${item.label} up`}
                          onClick={() => movePin(item.id, -1)}
                        >
                          <ChevronUp size={14} />
                        </button>
                        <button
                          type="button"
                          className={s.customOrderBtn}
                          disabled={idx === pinnedItems.length - 1}
                          aria-label={`Move ${item.label} down`}
                          onClick={() => movePin(item.id, 1)}
                        >
                          <ChevronDown size={14} />
                        </button>
                      </div>
                    </div>
                  );
                })}
                {unpinnedItems.map((item) => {
                  const Icon = item.icon;
                  return (
                    <div key={item.id} className={s.customRow}>
                      <label className={s.customLabel}>
                        <input
                          type="checkbox"
                          checked={false}
                          disabled={mobilePins.length >= MAX_PINS}
                          onChange={() => togglePin(item.id)}
                        />
                        <Icon size={16} />
                        <span>{item.label}</span>
                      </label>
                    </div>
                  );
                })}
              </>
            ) : (
              <div className={s.moreGrid}>
                {unpinnedItems.map(({ id, label, icon: Icon }) => (
                  <button
                    key={id}
                    type="button"
                    className={s.moreNavBtn}
                    data-active={activeTab === id}
                    onClick={() => {
                      onTabChange(id);
                      setMoreOpen(false);
                    }}
                  >
                    <Icon size={16} />
                    <span>{label}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      <button
        type="button"
        className={aiStyles.fab}
        aria-label="AI Quick Capture (Cmd/Ctrl+K)"
        title="AI Quick Capture (Cmd/Ctrl+K)"
        onClick={() => setAiOpen(true)}
      >
        <Sparkles size={21} />
      </button>

      {aiOpen && <AICaptureSheet onClose={() => setAiOpen(false)} onNavigate={onTabChange} />}
    </div>
  );
}
