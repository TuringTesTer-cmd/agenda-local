package es.agenda.lerma;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

public final class MainActivity extends Activity {
    private static final String HOME = "https://turingtester-cmd.github.io/agenda-local/";
    private static final int GREEN = Color.rgb(38,61,54);
    private WebView web;
    private LinearLayout fallback;
    private FrameLayout root;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().setStatusBarColor(GREEN);
        getWindow().setNavigationBarColor(GREEN);
        root = new FrameLayout(this);
        root.setBackgroundColor(Color.rgb(247,245,240));
        setContentView(root);
        setupFallback();
        try {
            web = new WebView(this);
            web.setBackgroundColor(Color.rgb(247,245,240));
            root.addView(web, 0, new FrameLayout.LayoutParams(-1,-1));
            WebSettings settings = web.getSettings();
            settings.setJavaScriptEnabled(true);
            settings.setDomStorageEnabled(true);
            settings.setAllowFileAccess(false);
            settings.setAllowContentAccess(false);
            settings.setJavaScriptCanOpenWindowsAutomatically(false);
            settings.setSupportMultipleWindows(false);
            settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
            settings.setCacheMode(WebSettings.LOAD_DEFAULT);
            settings.setUserAgentString(settings.getUserAgentString()+" LermaNative/1.1");
            web.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                    if (!request.isForMainFrame()) return false;
                    return route(request.getUrl());
                }
                @Override public boolean shouldOverrideUrlLoading(WebView view, String url) {
                    return route(Uri.parse(url));
                }
                @Override public void onPageFinished(WebView view, String url) {
                    if (isAgenda(Uri.parse(url))) {
                        view.evaluateJavascript("(function(){var b=document.getElementById('install-app');if(b)b.style.setProperty('display','none','important');})()",null);
                    }
                }
                @Override public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError error) {
                    if (req.isForMainFrame()) showError();
                }
                @Override public void onReceivedHttpError(WebView view, WebResourceRequest req, WebResourceResponse error) {
                    if (req.isForMainFrame()) showError();
                }
            });
            openAgenda();
        } catch (RuntimeException error) {
            showError();
        }
    }

    private boolean isAgenda(Uri url) {
        String path = url.getPath();
        return "https".equalsIgnoreCase(url.getScheme())
                && "turingtester-cmd.github.io".equalsIgnoreCase(url.getHost())
                && (url.getPort()==-1 || url.getPort()==443)
                && path != null && (path.equals("/agenda-local") || path.startsWith("/agenda-local/"));
    }

    private boolean route(Uri url) {
        if (isAgenda(url)) return false;
        if (!"https".equalsIgnoreCase(url.getScheme())) return true;
        String host = url.getHost();
        if (host != null && (host.equalsIgnoreCase("facebook.com")
                || host.equalsIgnoreCase("www.facebook.com")
                || host.equalsIgnoreCase("m.facebook.com"))) {
            // Prefer a native Facebook deep link, with HTTPS as a compatibility fallback.
            // Facebook does not guarantee this custom scheme across all releases.
            Uri deep = Uri.parse("fb://facewebmodal/f").buildUpon()
                    .appendQueryParameter("href", url.toString()).build();
            if (openPackage(deep,"com.facebook.katana") || openPackage(deep,"com.facebook.lite")
                    || openPackage(url,"com.facebook.katana") || openPackage(url,"com.facebook.lite")) return true;
        }
        try {
            startActivity(new Intent(Intent.ACTION_VIEW,url).addCategory(Intent.CATEGORY_BROWSABLE));
        } catch (ActivityNotFoundException | SecurityException error) {
            Toast.makeText(this,"No se ha podido abrir este enlace.",Toast.LENGTH_LONG).show();
        }
        return true;
    }

    private boolean openPackage(Uri url, String app) {
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW,url);
            intent.setPackage(app);
            // Explicit package launch: no browser category is needed.
            startActivity(intent);
            return true;
        } catch (ActivityNotFoundException | SecurityException error) {
            return false;
        }
    }

    private int dp(int value) {
        return Math.round(value*getResources().getDisplayMetrics().density);
    }

    private void setupFallback() {
        fallback = new LinearLayout(this);
        fallback.setOrientation(LinearLayout.VERTICAL);
        fallback.setGravity(Gravity.CENTER);
        fallback.setPadding(dp(24),dp(24),dp(24),dp(24));
        fallback.setBackgroundColor(Color.rgb(247,245,240));
        TextView message = new TextView(this);
        message.setText("No se ha podido abrir la agenda. Comprueba la conexión e inténtalo de nuevo.");
        message.setTextSize(19);
        message.setTextColor(GREEN);
        message.setGravity(Gravity.CENTER);
        fallback.addView(message,new LinearLayout.LayoutParams(-1,-2));
        Button retry = new Button(this);
        retry.setText("Volver a intentar");
        retry.setOnClickListener(v -> {
            if (web != null) openAgenda();
            else recreate();
        });
        LinearLayout.LayoutParams button = new LinearLayout.LayoutParams(-2,-2);
        button.topMargin=dp(16);
        fallback.addView(retry,button);
        root.addView(fallback,new FrameLayout.LayoutParams(-1,-1));
        fallback.setVisibility(View.GONE);
    }

    private void openAgenda() {
        fallback.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        web.loadUrl(HOME);
    }

    private void showError() {
        if (web != null) web.setVisibility(View.INVISIBLE);
        fallback.setVisibility(View.VISIBLE);
    }

    @Override protected void onResume() {
        super.onResume();
        if (web != null) web.onResume();
    }

    @Override protected void onPause() {
        if (web != null) web.onPause();
        super.onPause();
    }

    @Override public void onBackPressed() {
        if (web != null && fallback.getVisibility() != View.VISIBLE) {
            if (web.canGoBack()) {web.goBack(); return;}
            web.evaluateJavascript("(function(){var m=document.getElementById('map-tab');var e=document.getElementById('events-tab');if(m&&e&&m.getAttribute('aria-selected')==='true'){e.click();return true;}return false;})()",
                result -> { if (!"true".equals(result)) super.onBackPressed(); });
        } else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        if (web != null) {
            root.removeView(web);
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
