package dev.jarv.opentick;

import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.widget.TextView;
import androidx.appcompat.app.AppCompatActivity;

public class ReminderActivity extends AppCompatActivity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) {
            setShowWhenLocked(true);
            setTurnScreenOn(true);
        } else {
            getWindow().addFlags(
                    WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
                            | WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON
                            | WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
            );
        }

        setContentView(R.layout.reminder_bottom_sheet);

        Intent intent = getIntent();
        String taskId = intent.getStringExtra(ReminderStore.EXTRA_TASK_ID);
        String title = intent.getStringExtra(ReminderStore.EXTRA_TITLE);
        String notes = intent.getStringExtra(ReminderStore.EXTRA_NOTES);
        String quadrant = intent.getStringExtra(ReminderStore.EXTRA_QUADRANT);
        long dueAtMs = intent.getLongExtra(ReminderStore.EXTRA_DUE_AT_MS, 0L);
        boolean isPreview = intent.getBooleanExtra(ReminderStore.EXTRA_IS_PREVIEW, false);

        View backdrop = findViewById(R.id.reminder_backdrop);
        View sheet = findViewById(R.id.reminder_sheet);
        TextView badgeEl = findViewById(R.id.reminder_badge);
        TextView timeEl = findViewById(R.id.reminder_time);
        TextView titleEl = findViewById(R.id.reminder_title);
        TextView notesEl = findViewById(R.id.reminder_notes);
        TextView openBtn = findViewById(R.id.reminder_open);
        TextView snoozeBtn = findViewById(R.id.reminder_snooze);
        TextView doneBtn = findViewById(R.id.reminder_done);

        String safeQuadrant = (quadrant == null || quadrant.isEmpty()) ? "Q2" : quadrant;
        badgeEl.setText(safeQuadrant);
        badgeEl.setTextColor(ReminderStore.quadrantColor(safeQuadrant));
        timeEl.setText(isPreview ? "Preview reminder" : ReminderStore.formatTimeLabel(dueAtMs));
        titleEl.setText((title == null || title.isEmpty()) ? "Task reminder" : title);
        if (notes != null && !notes.trim().isEmpty()) {
            notesEl.setText(notes.trim());
            notesEl.setVisibility(View.VISIBLE);
        }

        backdrop.setOnClickListener(v -> finish());
        sheet.setOnClickListener(v -> {
            // Keep sheet clicks from dismissing via backdrop
        });
        openBtn.setOnClickListener(v -> {
            Intent openIntent = new Intent(this, MainActivity.class);
            openIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            startActivity(openIntent);
            finish();
        });
        snoozeBtn.setOnClickListener(v -> {
            ReminderStore.snoozeTaskAsync(this, taskId, title, notes, safeQuadrant, isPreview);
            finish();
        });
        doneBtn.setOnClickListener(v -> {
            ReminderStore.completeTaskAsync(this, taskId, isPreview);
            finish();
        });

        sheet.setTranslationY(240f);
        sheet.setAlpha(0f);
        sheet.animate().translationY(0f).alpha(1f).setDuration(240L).start();
    }
}
