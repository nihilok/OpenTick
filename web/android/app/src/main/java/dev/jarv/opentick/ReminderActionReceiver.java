package dev.jarv.opentick;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

public class ReminderActionReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        String action = intent.getAction();
        String taskId = intent.getStringExtra(ReminderStore.EXTRA_TASK_ID);
        if (ReminderStore.ACTION_DONE.equals(action)) {
            ReminderStore.completeTaskAsync(context, taskId, false);
        } else if (ReminderStore.ACTION_SNOOZE.equals(action)) {
            String title = intent.getStringExtra(ReminderStore.EXTRA_TITLE);
            String notes = intent.getStringExtra(ReminderStore.EXTRA_NOTES);
            String quadrant = intent.getStringExtra(ReminderStore.EXTRA_QUADRANT);
            ReminderStore.snoozeTaskAsync(context, taskId, title, notes, quadrant, false);
        }
    }
}
