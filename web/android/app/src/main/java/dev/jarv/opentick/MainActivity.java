package dev.jarv.opentick;

import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import androidx.activity.EdgeToEdge;
import androidx.annotation.NonNull;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    private static final String PERMISSION_LOCAL_NETWORK = "android.permission.ACCESS_LOCAL_NETWORK";
    private static final int REQ_LOCAL_NETWORK = 4001;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        registerPlugin(ReminderOverlayPlugin.class);
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        ensureLocalNetworkPermission();
    }

    private void ensureLocalNetworkPermission() {
        if (Build.VERSION.SDK_INT >= 37
                && ContextCompat.checkSelfPermission(this, PERMISSION_LOCAL_NETWORK)
                        != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(
                    this,
                    new String[]{PERMISSION_LOCAL_NETWORK},
                    REQ_LOCAL_NETWORK
            );
        }
    }

    @Override
    public void onRequestPermissionsResult(
            int requestCode,
            @NonNull String[] permissions,
            @NonNull int[] grantResults
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_LOCAL_NETWORK
                && grantResults.length > 0
                && grantResults[0] == PackageManager.PERMISSION_GRANTED
                && getBridge() != null
                && getBridge().getWebView() != null) {
            getBridge().getWebView().post(() ->
                    getBridge().getWebView().loadUrl("https://opentick.jarv.dev/")
            );
        }
    }
}
