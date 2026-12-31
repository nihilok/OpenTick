package dev.jarv.opentick;

import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.webkit.WebView;
import androidx.activity.EdgeToEdge;
import androidx.annotation.NonNull;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    private static final String APP_URL = "https://opentick.jarv.dev/";
    private static final String PERMISSION_LOCAL_NETWORK = "android.permission.ACCESS_LOCAL_NETWORK";
    private static final int REQ_LOCAL_NETWORK = 4001;

    private static final String WAITING_HTML =
            "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
            + "<style>"
            + "body{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;"
            + "font-family:sans-serif;background:#f7f6f2;color:#1c1b18;text-align:center}"
            + "@media(prefers-color-scheme:dark){body{background:#141413;color:#f1efe8}p{color:#a8a498}}"
            + "h1{font-size:20px;margin:0 0 8px}p{font-size:14px;color:#5c5950;margin:0;max-width:300px;line-height:1.5}"
            + "</style></head><body><div><h1>OpenTick</h1>"
            + "<p>Allow local network access to connect to your server.</p></div></body></html>";

    private static final String DENIED_HTML =
            "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
            + "<style>"
            + "body{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;"
            + "font-family:sans-serif;background:#f7f6f2;color:#1c1b18;text-align:center}"
            + "@media(prefers-color-scheme:dark){body{background:#141413;color:#f1efe8}p{color:#a8a498}}"
            + "h1{font-size:20px;margin:0 0 8px}p{font-size:14px;color:#5c5950;margin:0 0 18px;max-width:300px;line-height:1.5}"
            + "a{display:inline-block;padding:10px 18px;border-radius:10px;background:#2d5a4c;color:#fff;text-decoration:none;font-weight:600;font-size:14px}"
            + "</style></head><body><div><h1>Local network needed</h1>"
            + "<p>Enable Local Network access for OpenTick in Android Settings, then tap Retry.</p>"
            + "<a href='" + APP_URL + "'>Retry</a></div></body></html>";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        registerPlugin(ReminderOverlayPlugin.class);
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        ensureLocalNetworkPermission();
    }

    private void showPlaceholder(String html) {
        if (getBridge() == null || getBridge().getWebView() == null) return;
        WebView webView = getBridge().getWebView();
        webView.stopLoading();
        webView.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null);
    }

    private void ensureLocalNetworkPermission() {
        if (Build.VERSION.SDK_INT >= 37
                && ContextCompat.checkSelfPermission(this, PERMISSION_LOCAL_NETWORK)
                        != PackageManager.PERMISSION_GRANTED) {
            showPlaceholder(WAITING_HTML);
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
        if (requestCode == REQ_LOCAL_NETWORK && getBridge() != null && getBridge().getWebView() != null) {
            WebView webView = getBridge().getWebView();
            if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                webView.post(() -> webView.loadUrl(APP_URL));
            } else {
                webView.post(() -> showPlaceholder(DENIED_HTML));
            }
        }
    }
}
