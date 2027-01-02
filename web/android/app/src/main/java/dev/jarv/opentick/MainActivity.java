package dev.jarv.opentick;

import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import androidx.activity.EdgeToEdge;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    private static final String PERM_ACCESS_LOCAL_NETWORK = "android.permission.ACCESS_LOCAL_NETWORK";
    private static final int REQ_LOCAL_NETWORK = 1001;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        registerPlugin(ReminderOverlayPlugin.class);
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        if (Build.VERSION.SDK_INT >= 36
                && ContextCompat.checkSelfPermission(this, PERM_ACCESS_LOCAL_NETWORK)
                        != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(
                    this, new String[] {PERM_ACCESS_LOCAL_NETWORK}, REQ_LOCAL_NETWORK);
        }
    }
}
