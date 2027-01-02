package dev.jarv.opentick;

import android.app.Activity;
import android.app.AlarmManager;
import android.app.NotificationManager;
import android.content.ActivityNotFoundException;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;
import android.provider.Settings;
import android.speech.RecognizerIntent;
import android.util.Base64;
import android.widget.Toast;
import androidx.activity.result.ActivityResult;
import androidx.core.app.NotificationManagerCompat;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.ActivityCallback;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.OutputStream;
import java.util.ArrayList;

@CapacitorPlugin(name = "ReminderOverlay")
public class ReminderOverlayPlugin extends Plugin {
    @Override
    public void load() {
        ReminderStore.ensureChannel(getContext());
    }

    @PluginMethod
    public void configureApi(PluginCall call) {
        String apiBaseUrl = call.getString("apiBaseUrl", "");
        String accessToken = call.getString("accessToken", "");
        ReminderStore.configureApi(getContext(), apiBaseUrl, accessToken);
        call.resolve();
    }

    @PluginMethod
    public void clearAuth(PluginCall call) {
        ReminderStore.clearAuth(getContext());
        call.resolve();
    }

    @PluginMethod
    public void getPermissionStatus(PluginCall call) {
        Context ctx = getContext();
        AlarmManager am = (AlarmManager) ctx.getSystemService(Context.ALARM_SERVICE);
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);

        boolean exactAlarm = true;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            exactAlarm = am != null && am.canScheduleExactAlarms();
        }
        boolean overlay = Settings.canDrawOverlays(ctx);
        boolean notifications = NotificationManagerCompat.from(ctx).areNotificationsEnabled();
        boolean fullScreenIntent = true;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            fullScreenIntent = nm != null && nm.canUseFullScreenIntent();
        }

        JSObject ret = new JSObject();
        ret.put("exactAlarm", exactAlarm);
        ret.put("overlay", overlay);
        ret.put("notifications", notifications);
        ret.put("fullScreenIntent", fullScreenIntent);
        call.resolve(ret);
    }

    @PluginMethod
    public void requestOverlayPermission(PluginCall call) {
        Context ctx = getContext();
        if (!Settings.canDrawOverlays(ctx)) {
            Intent intent = new Intent(
                    Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                    Uri.parse("package:" + ctx.getPackageName())
            );
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            ctx.startActivity(intent);
        }
        call.resolve();
    }

    @PluginMethod
    public void requestExactAlarmPermission(PluginCall call) {
        Context ctx = getContext();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            AlarmManager am = (AlarmManager) ctx.getSystemService(Context.ALARM_SERVICE);
            if (am != null && !am.canScheduleExactAlarms()) {
                Intent intent = new Intent(
                        Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM,
                        Uri.parse("package:" + ctx.getPackageName())
                );
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                ctx.startActivity(intent);
            }
        }
        call.resolve();
    }

    @PluginMethod
    public void requestFullScreenIntentPermission(PluginCall call) {
        Context ctx = getContext();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm != null && !nm.canUseFullScreenIntent()) {
                Intent intent = new Intent(
                        Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT,
                        Uri.parse("package:" + ctx.getPackageName())
                );
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                ctx.startActivity(intent);
            }
        }
        call.resolve();
    }

    @PluginMethod
    public void syncAlarms(PluginCall call) {
        JSArray alarms = call.getArray("alarms", new JSArray());
        ReminderStore.replaceAlarms(getContext(), alarms);
        call.resolve();
    }

    @PluginMethod
    public void showPreview(PluginCall call) {
        Context ctx = getContext();
        String taskId = call.getString("taskId", "preview");
        String title = call.getString("title", "Empty the dishwasher");
        String notes = call.getString("notes", "This is how OpenTick task reminders pop up over other apps.");
        String quadrant = call.getString("quadrant", "Q1");

        if (Settings.canDrawOverlays(ctx)) {
            Intent overlay = new Intent(ctx, ReminderOverlayService.class);
            overlay.putExtra(ReminderStore.EXTRA_TASK_ID, taskId);
            overlay.putExtra(ReminderStore.EXTRA_TITLE, title);
            overlay.putExtra(ReminderStore.EXTRA_NOTES, notes);
            overlay.putExtra(ReminderStore.EXTRA_QUADRANT, quadrant);
            overlay.putExtra(ReminderStore.EXTRA_IS_PREVIEW, true);
            ctx.startService(overlay);
        } else {
            Intent activity = new Intent(ctx, ReminderActivity.class);
            activity.putExtra(ReminderStore.EXTRA_TASK_ID, taskId);
            activity.putExtra(ReminderStore.EXTRA_TITLE, title);
            activity.putExtra(ReminderStore.EXTRA_NOTES, notes);
            activity.putExtra(ReminderStore.EXTRA_QUADRANT, quadrant);
            activity.putExtra(ReminderStore.EXTRA_IS_PREVIEW, true);
            activity.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            ctx.startActivity(activity);
        }
        call.resolve();
    }

    @PluginMethod
    public void saveFile(PluginCall call) {
        String filename = call.getString("filename", "export");
        String mimeType = call.getString("mimeType", "application/octet-stream");
        String base64 = call.getString("base64", "");
        if (base64 == null || base64.isEmpty()) {
            call.reject("Missing file data");
            return;
        }
        try {
            byte[] bytes = Base64.decode(base64, Base64.DEFAULT);
            Context ctx = getContext();
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                ContentResolver resolver = ctx.getContentResolver();
                ContentValues values = new ContentValues();
                values.put(MediaStore.Downloads.DISPLAY_NAME, filename);
                values.put(MediaStore.Downloads.MIME_TYPE, mimeType);
                values.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
                values.put(MediaStore.Downloads.IS_PENDING, 1);

                Uri uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                if (uri == null) {
                    call.reject("Could not create Downloads entry");
                    return;
                }
                try (OutputStream os = resolver.openOutputStream(uri)) {
                    if (os == null) {
                        resolver.delete(uri, null, null);
                        call.reject("Could not open Downloads stream");
                        return;
                    }
                    os.write(bytes);
                }
                ContentValues done = new ContentValues();
                done.put(MediaStore.Downloads.IS_PENDING, 0);
                resolver.update(uri, done, null, null);

                if (getActivity() != null) {
                    getActivity().runOnUiThread(() ->
                        Toast.makeText(ctx, "Saved " + filename + " to Downloads", Toast.LENGTH_LONG).show()
                    );
                }

                JSObject ret = new JSObject();
                ret.put("uri", uri.toString());
                ret.put("filename", filename);
                call.resolve(ret);
            } else {
                call.reject("Android 10+ required to save to Downloads");
            }
        } catch (Exception e) {
            call.reject("Failed to save file: " + e.getMessage(), e);
        }
    }

    @PluginMethod
    public void recognizeSpeech(PluginCall call) {
        String lang = call.getString("lang", "en-GB");
        Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang);
        intent.putExtra(RecognizerIntent.EXTRA_PROMPT, "Speak your task, habit, or time log");
        try {
            startActivityForResult(call, intent, "onSpeechResult");
        } catch (ActivityNotFoundException e) {
            call.reject("Speech recognition is not available on this device.");
        }
    }

    @ActivityCallback
    private void onSpeechResult(PluginCall call, ActivityResult result) {
        if (call == null) {
            return;
        }
        JSObject ret = new JSObject();
        if (result.getResultCode() == Activity.RESULT_OK && result.getData() != null) {
            ArrayList<String> matches = result.getData().getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
            ret.put("text", (matches != null && !matches.isEmpty()) ? matches.get(0) : "");
            call.resolve(ret);
            return;
        }
        ret.put("text", "");
        call.resolve(ret);
    }
}
