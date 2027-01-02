import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, getApiBaseUrl, getStoredToken, setStoredToken } from "./api/client";
import { AppShell, type NavTab } from "./components/AppShell";
import { AuthView } from "./features/AuthView";
import { CalendarView } from "./features/CalendarView";
import { FocusView } from "./features/FocusView";
import { HabitsView } from "./features/HabitsView";
import { MatrixView } from "./features/MatrixView";
import { SettingsView } from "./features/SettingsView";
import { TasksView } from "./features/TasksView";
import { TimeTrackersView } from "./features/TimeTrackersView";
import {
  clearNativeReminderAuth,
  configureNativeReminderAuth,
  isNativeAndroid,
  syncNativeReminders,
} from "./native/reminders";
import { darkTheme, lightTheme } from "./theme/tokens.css";

const THEME_STORAGE_KEY = "opentick.theme";

export function App() {
  const qc = useQueryClient();
  const [hasToken, setHasToken] = useState(() => Boolean(getStoredToken()));
  const [activeTab, setActiveTab] = useState<NavTab>("tasks");
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem(THEME_STORAGE_KEY);
    if (saved) return saved === "dark";
    return window.matchMedia("(prefers-color-scheme: dark)").matches;
  });

  useEffect(() => {
    document.body.className = dark ? darkTheme : lightTheme;
    localStorage.setItem(THEME_STORAGE_KEY, dark ? "dark" : "light");
  }, [dark]);

  const meQuery = useQuery({
    queryKey: ["me"],
    enabled: hasToken,
    retry: false,
    queryFn: async () => {
      const { data, error, response } = await api.GET("/auth/me");
      if (response.status === 401) {
        setStoredToken(null);
        setHasToken(false);
        throw new Error("Unauthorized");
      }
      if (error || !data) throw error ?? new Error("Failed to load profile");
      return data;
    },
  });

  useEffect(() => {
    if (!hasToken || !isNativeAndroid()) return;
    const token = getStoredToken();
    const apiBaseUrl = getApiBaseUrl();
    if (token && apiBaseUrl) {
      const absoluteApiUrl = new URL(apiBaseUrl, window.location.origin).toString();
      void configureNativeReminderAuth(absoluteApiUrl, token);
    }
  }, [hasToken]);

  const nativeTasksQuery = useQuery({
    queryKey: ["tasks", "native-alarm-sync"],
    enabled: hasToken && isNativeAndroid(),
    refetchInterval: 60_000,
    queryFn: async () => {
      const [{ data: tasksData, error: tasksError }, { data: habitsData }] = await Promise.all([
        api.GET("/tasks", { params: { query: { status: "open" } } }),
        api.GET("/habits"),
      ]);
      if (tasksError || !tasksData) throw tasksError ?? new Error("Failed to sync native alarms");
      await syncNativeReminders(tasksData, habitsData ?? []);
      return tasksData;
    },
  });
  void nativeTasksQuery;

  function handleSignedIn() {
    setHasToken(true);
    void qc.invalidateQueries({ queryKey: ["me"] });
    void qc.invalidateQueries({ queryKey: ["tasks"] });
  }

  async function handleLogout() {
    try {
      await api.POST("/auth/logout");
    } catch {
      // ignore network error on logout
    }
    await clearNativeReminderAuth();
    setStoredToken(null);
    setHasToken(false);
    qc.clear();
  }

  if (!hasToken || meQuery.isError) {
    return <AuthView onSignedIn={handleSignedIn} />;
  }

  if (meQuery.isLoading || !meQuery.data) {
    return null;
  }

  const me = meQuery.data;

  return (
    <AppShell
      activeTab={activeTab}
      onTabChange={setActiveTab}
      me={me}
      dark={dark}
      onToggleTheme={() => setDark((d) => !d)}
      onLogout={() => void handleLogout()}
    >
      {activeTab === "tasks" && <TasksView />}
      {activeTab === "matrix" && <MatrixView />}
      {activeTab === "calendar" && <CalendarView />}
      {activeTab === "habits" && <HabitsView />}
      {activeTab === "time" && <TimeTrackersView />}
      {activeTab === "focus" && <FocusView />}
      {activeTab === "settings" && <SettingsView role={me.role} />}
    </AppShell>
  );
}
