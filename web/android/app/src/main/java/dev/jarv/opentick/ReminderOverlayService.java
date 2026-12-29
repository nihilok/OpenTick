package dev.jarv.opentick;

import android.app.Service;
import android.content.Intent;
import android.graphics.PixelFormat;
import android.os.IBinder;
import android.provider.Settings;
import android.util.Log;
import android.view.Gravity;
import android.view.LayoutInflater;
import android.view.View;
import android.view.WindowManager;
import android.widget.TextView;

public class ReminderOverlayService extends Service {
    private static final String TAG = "OpenTickOverlay";
    private WindowManager windowManager;
    private View overlayView;

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent == null) {
            stopSelf();
            return START_NOT_STICKY;
        }

        if (!Settings.canDrawOverlays(this)) {
            Log.w(TAG, "Overlay permission not granted; falling back to ReminderActivity");
            launchActivityFallback(intent);
            stopSelf();
            return START_NOT_STICKY;
        }

        removeOverlay();

        String taskId = intent.getStringExtra(ReminderStore.EXTRA_TASK_ID);
        String title = intent.getStringExtra(ReminderStore.EXTRA_TITLE);
        String notes = intent.getStringExtra(ReminderStore.EXTRA_NOTES);
        String quadrant = intent.getStringExtra(ReminderStore.EXTRA_QUADRANT);
        long dueAtMs = intent.getLongExtra(ReminderStore.EXTRA_DUE_AT_MS, 0L);
        boolean isPreview = intent.getBooleanExtra(ReminderStore.EXTRA_IS_PREVIEW, false);

        windowManager = (WindowManager) getSystemService(WINDOW_SERVICE);
        if (windowManager == null) {
            stopSelf();
            return START_NOT_STICKY;
        }

        View root = LayoutInflater.from(this).inflate(R.layout.reminder_bottom_sheet, null);
        View backdrop = root.findViewById(R.id.reminder_backdrop);
        View sheet = root.findViewById(R.id.reminder_sheet);
        TextView badgeEl = root.findViewById(R.id.reminder_badge);
        TextView timeEl = root.findViewById(R.id.reminder_time);
        TextView titleEl = root.findViewById(R.id.reminder_title);
        TextView notesEl = root.findViewById(R.id.reminder_notes);
        TextView openBtn = root.findViewById(R.id.reminder_open);
        TextView snoozeBtn = root.findViewById(R.id.reminder_snooze);
        TextView doneBtn = root.findViewById(R.id.reminder_done);

        String safeQuadrant = (quadrant == null || quadrant.isEmpty()) ? "Q2" : quadrant;
        badgeEl.setText(safeQuadrant);
        badgeEl.setTextColor(ReminderStore.quadrantColor(safeQuadrant));
        timeEl.setText(isPreview ? "Preview reminder" : ReminderStore.formatTimeLabel(dueAtMs));
        titleEl.setText((title == null || title.isEmpty()) ? "Task reminder" : title);
        if (notes != null && !notes.trim().isEmpty()) {
            notesEl.setText(notes.trim());
            notesEl.setVisibility(View.VISIBLE);
        }

        backdrop.setOnClickListener(v -> dismissAndStop());
        sheet.setOnClickListener(v -> {
            // Keep sheet clicks from dismissing via backdrop
        });
        openBtn.setOnClickListener(v -> {
            Intent openIntent = new Intent(this, MainActivity.class);
            openIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            startActivity(openIntent);
            dismissAndStop();
        });
        snoozeBtn.setOnClickListener(v -> {
            ReminderStore.snoozeTaskAsync(this, taskId, title, notes, safeQuadrant, isPreview);
            dismissAndStop();
        });
        doneBtn.setOnClickListener(v -> {
            ReminderStore.completeTaskAsync(this, taskId, isPreview);
            dismissAndStop();
        });

        int layoutFlags = WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
                | WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                | WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH;

        WindowManager.LayoutParams params = new WindowManager.LayoutParams(
                WindowManager.LayoutParams.MATCH_PARENT,
                WindowManager.LayoutParams.MATCH_PARENT,
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                layoutFlags,
                PixelFormat.TRANSLUCENT
        );
        params.gravity = Gravity.BOTTOM;

        try {
            overlayView = root;
            windowManager.addView(overlayView, params);
            sheet.setTranslationY(240f);
            sheet.setAlpha(0f);
            sheet.animate().translationY(0f).alpha(1f).setDuration(240L).start();
        } catch (Exception e) {
            Log.w(TAG, "Failed adding overlay view", e);
            overlayView = null;
            launchActivityFallback(intent);
            stopSelf();
        }

        return START_NOT_STICKY;
    }

    private void launchActivityFallback(Intent source) {
        Intent activity = new Intent(this, ReminderActivity.class);
        activity.putExtras(source);
        activity.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        startActivity(activity);
    }

    private void dismissAndStop() {
        removeOverlay();
        stopSelf();
    }

    private void removeOverlay() {
        if (windowManager != null && overlayView != null) {
            try {
                windowManager.removeView(overlayView);
            } catch (Exception ignored) {
                // already detached
            }
            overlayView = null;
        }
    }

    @Override
    public void onDestroy() {
        removeOverlay();
        super.onDestroy();
    }
}
