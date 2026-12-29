package dev.jarv.opentick;

import android.app.KeyguardManager;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.PowerManager;
import android.provider.Settings;
import androidx.core.app.NotificationCompat;

public class ReminderReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        ReminderStore.ensureChannel(context);

        String taskId = intent.getStringExtra(ReminderStore.EXTRA_TASK_ID);
        String title = intent.getStringExtra(ReminderStore.EXTRA_TITLE);
        String notes = intent.getStringExtra(ReminderStore.EXTRA_NOTES);
        String quadrant = intent.getStringExtra(ReminderStore.EXTRA_QUADRANT);
        long dueAtMs = intent.getLongExtra(ReminderStore.EXTRA_DUE_AT_MS, 0L);

        PowerManager pm = (PowerManager) context.getSystemService(Context.POWER_SERVICE);
        KeyguardManager km = (KeyguardManager) context.getSystemService(Context.KEYGUARD_SERVICE);
        boolean isInteractive = pm != null && pm.isInteractive();
        boolean isLocked = km != null && km.isKeyguardLocked();
        boolean canOverlay = Settings.canDrawOverlays(context);

        // If unlocked and overlay permission is granted, pop up the floating bottom sheet directly!
        if (isInteractive && !isLocked && canOverlay) {
            Intent overlay = new Intent(context, ReminderOverlayService.class);
            overlay.putExtra(ReminderStore.EXTRA_TASK_ID, taskId);
            overlay.putExtra(ReminderStore.EXTRA_TITLE, title);
            overlay.putExtra(ReminderStore.EXTRA_NOTES, notes);
            overlay.putExtra(ReminderStore.EXTRA_QUADRANT, quadrant);
            overlay.putExtra(ReminderStore.EXTRA_DUE_AT_MS, dueAtMs);
            context.startService(overlay);
        }

        // Also post a high-priority notification with full-screen intent (wakes lock screen) + actions
        Intent fullScreen = new Intent(context, ReminderActivity.class);
        fullScreen.putExtra(ReminderStore.EXTRA_TASK_ID, taskId);
        fullScreen.putExtra(ReminderStore.EXTRA_TITLE, title);
        fullScreen.putExtra(ReminderStore.EXTRA_NOTES, notes);
        fullScreen.putExtra(ReminderStore.EXTRA_QUADRANT, quadrant);
        fullScreen.putExtra(ReminderStore.EXTRA_DUE_AT_MS, dueAtMs);
        fullScreen.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);

        int reqCode = ReminderStore.requestCodeForTask(taskId);
        PendingIntent fullScreenPi = PendingIntent.getActivity(
                context,
                reqCode,
                fullScreen,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        Intent doneIntent = new Intent(context, ReminderActionReceiver.class);
        doneIntent.setAction(ReminderStore.ACTION_DONE);
        doneIntent.putExtra(ReminderStore.EXTRA_TASK_ID, taskId);
        PendingIntent donePi = PendingIntent.getBroadcast(
                context,
                reqCode + 1,
                doneIntent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        Intent snoozeIntent = new Intent(context, ReminderActionReceiver.class);
        snoozeIntent.setAction(ReminderStore.ACTION_SNOOZE);
        snoozeIntent.putExtra(ReminderStore.EXTRA_TASK_ID, taskId);
        snoozeIntent.putExtra(ReminderStore.EXTRA_TITLE, title);
        snoozeIntent.putExtra(ReminderStore.EXTRA_NOTES, notes);
        snoozeIntent.putExtra(ReminderStore.EXTRA_QUADRANT, quadrant);
        PendingIntent snoozePi = PendingIntent.getBroadcast(
                context,
                reqCode + 2,
                snoozeIntent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        NotificationCompat.Builder builder = new NotificationCompat.Builder(context, ReminderStore.CHANNEL_ID)
                .setSmallIcon(R.mipmap.ic_launcher)
                .setContentTitle((title == null || title.isEmpty()) ? "Task reminder" : title)
                .setContentText(
                        (notes != null && !notes.trim().isEmpty())
                                ? notes.trim()
                                : ReminderStore.formatTimeLabel(dueAtMs)
                )
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setCategory(NotificationCompat.CATEGORY_ALARM)
                .setAutoCancel(true)
                .setContentIntent(fullScreenPi)
                .addAction(0, "Done", donePi)
                .addAction(0, "Snooze 15m", snoozePi);

        if (!isInteractive || isLocked || !canOverlay) {
            builder.setFullScreenIntent(fullScreenPi, true);
        }

        NotificationManager nm = (NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) {
            nm.notify(reqCode, builder.build());
        }
    }
}
