package dev.jarv.opentick;

import android.app.AlarmManager;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.media.AudioAttributes;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.util.Log;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ReminderStore {
    private static final String TAG = "OpenTickReminders";
    private static final String PREFS = "opentick_reminders";
    private static final String KEY_API_URL = "api_base_url";
    private static final String KEY_TOKEN = "access_token";
    private static final String KEY_ALARMS = "scheduled_alarms_json";

    public static final String CHANNEL_ID = "opentick_reminders";
    public static final String EXTRA_TASK_ID = "task_id";
    public static final String EXTRA_TITLE = "title";
    public static final String EXTRA_NOTES = "notes";
    public static final String EXTRA_QUADRANT = "quadrant";
    public static final String EXTRA_DUE_AT_MS = "due_at_ms";
    public static final String EXTRA_IS_PREVIEW = "is_preview";
    public static final String ACTION_DONE = "dev.jarv.opentick.ACTION_DONE";
    public static final String ACTION_SNOOZE = "dev.jarv.opentick.ACTION_SNOOZE";
    public static final long SNOOZE_MS = 15L * 60L * 1000L;

    private static final ExecutorService IO_EXECUTOR = Executors.newSingleThreadExecutor();

    private ReminderStore() {}

    public static void ensureChannel(Context context) {
        NotificationManager nm = (NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;
        NotificationChannel existing = nm.getNotificationChannel(CHANNEL_ID);
        if (existing != null) return;

        NotificationChannel channel = new NotificationChannel(
                CHANNEL_ID,
                "Task Reminders",
                NotificationManager.IMPORTANCE_HIGH
        );
        channel.setDescription("Exact task alarms and bottom-sheet reminders");
        channel.enableVibration(true);
        channel.enableLights(true);
        Uri soundUri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);
        AudioAttributes attrs = new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_ALARM)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build();
        channel.setSound(soundUri, attrs);
        nm.createNotificationChannel(channel);
    }

    public static void configureApi(Context context, String apiBaseUrl, String accessToken) {
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        SharedPreferences.Editor editor = prefs.edit();
        if (apiBaseUrl != null && !apiBaseUrl.isEmpty()) {
            editor.putString(KEY_API_URL, apiBaseUrl.replaceAll("/+$", ""));
        }
        if (accessToken != null && !accessToken.isEmpty()) {
            editor.putString(KEY_TOKEN, accessToken);
        }
        editor.apply();
    }

    public static void clearAuth(Context context) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit()
                .remove(KEY_TOKEN)
                .apply();
    }

    public static String getApiUrl(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY_API_URL, "");
    }

    public static String getToken(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY_TOKEN, null);
    }

    public static int requestCodeForTask(String taskId) {
        return (taskId != null ? taskId : "preview").hashCode() & 0x7FFFFFFF;
    }

    public static void replaceAlarms(Context context, JSONArray alarms) {
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String oldRaw = prefs.getString(KEY_ALARMS, "[]");
        AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);

        // Cancel previously scheduled alarms
        try {
            JSONArray oldAlarms = new JSONArray(oldRaw);
            for (int i = 0; i < oldAlarms.length(); i++) {
                JSONObject item = oldAlarms.optJSONObject(i);
                if (item != null && am != null) {
                    cancelAlarm(context, am, item.optString("taskId", ""));
                }
            }
        } catch (Exception e) {
            Log.w(TAG, "Failed clearing old alarms", e);
        }

        prefs.edit().putString(KEY_ALARMS, alarms.toString()).apply();

        if (am == null) return;
        long now = System.currentTimeMillis();
        for (int i = 0; i < alarms.length(); i++) {
            JSONObject item = alarms.optJSONObject(i);
            if (item == null) continue;
            long dueAtMs = item.optLong("dueAtMs", 0L);
            if (dueAtMs <= now + 5000L) continue;
            scheduleAlarm(
                    context,
                    am,
                    item.optString("taskId", ""),
                    item.optString("title", "Task reminder"),
                    item.optString("notes", ""),
                    item.optString("quadrant", "Q2"),
                    dueAtMs
            );
        }
    }

    public static void reschedulePersistedAlarms(Context context) {
        String raw = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY_ALARMS, "[]");
        try {
            replaceAlarms(context, new JSONArray(raw));
        } catch (Exception e) {
            Log.w(TAG, "Failed restoring persisted alarms", e);
        }
    }

    public static void scheduleAlarm(
            Context context,
            AlarmManager am,
            String taskId,
            String title,
            String notes,
            String quadrant,
            long triggerAtMs
    ) {
        if (taskId == null || taskId.isEmpty()) return;
        Intent intent = new Intent(context, ReminderReceiver.class);
        intent.putExtra(EXTRA_TASK_ID, taskId);
        intent.putExtra(EXTRA_TITLE, title);
        intent.putExtra(EXTRA_NOTES, notes);
        intent.putExtra(EXTRA_QUADRANT, quadrant);
        intent.putExtra(EXTRA_DUE_AT_MS, triggerAtMs);

        PendingIntent pi = PendingIntent.getBroadcast(
                context,
                requestCodeForTask(taskId),
                intent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && !am.canScheduleExactAlarms()) {
                am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAtMs, pi);
            } else {
                am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAtMs, pi);
            }
        } catch (SecurityException se) {
            Log.w(TAG, "Exact alarm permission missing; falling back", se);
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAtMs, pi);
        }
    }

    public static void cancelAlarm(Context context, AlarmManager am, String taskId) {
        if (taskId == null || taskId.isEmpty()) return;
        Intent intent = new Intent(context, ReminderReceiver.class);
        PendingIntent pi = PendingIntent.getBroadcast(
                context,
                requestCodeForTask(taskId),
                intent,
                PendingIntent.FLAG_NO_CREATE | PendingIntent.FLAG_IMMUTABLE
        );
        if (pi != null) {
            am.cancel(pi);
            pi.cancel();
        }
    }

    public static void cancelNotification(Context context, String taskId) {
        NotificationManager nm = (NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) {
            nm.cancel(requestCodeForTask(taskId));
        }
    }

    private static String extractHabitId(String taskId) {
        if (taskId == null || !taskId.startsWith("habit:")) return null;
        String rest = taskId.substring("habit:".length());
        int sep = rest.indexOf(':');
        String id = sep >= 0 ? rest.substring(0, sep) : rest;
        return id.isEmpty() ? null : id;
    }

    public static void completeTaskAsync(Context context, String taskId, boolean isPreview) {
        cancelNotification(context, taskId);
        if (isPreview || taskId == null || taskId.isEmpty()) return;
        AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
        if (am != null) {
            cancelAlarm(context, am, taskId);
        }
        String apiUrl = getApiUrl(context);
        String token = getToken(context);
        if (apiUrl.isEmpty() || token == null || token.isEmpty()) return;

        String habitId = extractHabitId(taskId);
        IO_EXECUTOR.execute(() -> {
            try {
                if (habitId != null) {
                    String today = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
                    JSONObject body = new JSONObject();
                    body.put("log_date", today);
                    body.put("status", "done");
                    body.put("value", 1);
                    sendJsonRequest("POST", apiUrl + "/habits/" + habitId + "/logs", token, body.toString());
                } else {
                    JSONObject body = new JSONObject();
                    body.put("status", "done");
                    sendJsonRequest("PATCH", apiUrl + "/tasks/" + taskId, token, body.toString());
                }
            } catch (Exception e) {
                Log.w(TAG, "Failed completing " + taskId, e);
            }
        });
    }

    public static void snoozeTaskAsync(
            Context context,
            String taskId,
            String title,
            String notes,
            String quadrant,
            boolean isPreview
    ) {
        cancelNotification(context, taskId);
        if (isPreview || taskId == null || taskId.isEmpty()) return;
        long nextAtMs = System.currentTimeMillis() + SNOOZE_MS;
        AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
        if (am != null) {
            scheduleAlarm(context, am, taskId, title, notes, quadrant, nextAtMs);
        }
        // Habit reminders snooze locally only (no task due_date/due_time to patch).
        if (extractHabitId(taskId) != null) return;

        String apiUrl = getApiUrl(context);
        String token = getToken(context);
        if (apiUrl.isEmpty() || token == null || token.isEmpty()) return;

        IO_EXECUTOR.execute(() -> {
            try {
                Date next = new Date(nextAtMs);
                String dueDate = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(next);
                String dueTime = new SimpleDateFormat("HH:mm:00", Locale.US).format(next);
                JSONObject body = new JSONObject();
                body.put("due_date", dueDate);
                body.put("due_time", dueTime);
                sendJsonRequest("PATCH", apiUrl + "/tasks/" + taskId, token, body.toString());
            } catch (Exception e) {
                Log.w(TAG, "Failed snoozing task " + taskId, e);
            }
        });
    }

    private static void sendJsonRequest(String method, String fullUrl, String token, String jsonBody) throws Exception {
        URL url = new URL(fullUrl);
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        conn.setRequestMethod(method);
        conn.setConnectTimeout(10000);
        conn.setReadTimeout(10000);
        conn.setDoOutput(true);
        conn.setRequestProperty("Authorization", "Bearer " + token);
        conn.setRequestProperty("Content-Type", "application/json");
        byte[] bytes = jsonBody.getBytes(StandardCharsets.UTF_8);
        conn.setFixedLengthStreamingMode(bytes.length);
        try (OutputStream os = conn.getOutputStream()) {
            os.write(bytes);
        }
        int code = conn.getResponseCode();
        Log.i(TAG, method + " " + fullUrl + " -> HTTP " + code);
        conn.disconnect();
    }

    public static String formatTimeLabel(long dueAtMs) {
        if (dueAtMs <= 0L) return "Due now";
        String time = new SimpleDateFormat("HH:mm", Locale.getDefault()).format(new Date(dueAtMs));
        return "Due at " + time;
    }

    public static int quadrantColor(String quadrant) {
        if (quadrant == null) return 0xFFF5A68C;
        switch (quadrant) {
            case "Q1":
                return 0xFFFF7A6B;
            case "Q2":
                return 0xFFF5A68C;
            case "Q3":
                return 0xFF60A5FA;
            case "Q4":
                return 0xFFA8A29E;
            case "HABIT":
                return 0xFF5FA891;
            default:
                return 0xFFF5A68C;
        }
    }
}
