package com.bpss.tiktoks;

import android.app.Activity;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.SslErrorHandler;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.ProgressBar;
import android.widget.Toast;

import java.util.Locale;

public class MainActivity extends Activity {

    // Unico sitio que la app puede abrir por dentro. Todo lo demas sale al navegador.
    private static final String SITE = "https://bpss-tiktoks.onrender.com";
    private static final String SITE_HOST = "bpss-tiktoks.onrender.com";
    private static final int REQ_FILE = 4711;

    private WebView web;
    private ProgressBar bar;
    private ValueCallback<Uri[]> filePathCallback;
    // Pagina actual (la escribe solo el hilo principal; el puente la lee desde otro hilo)
    private volatile boolean onTrustedPage = false;

    /** true si la direccion es https y del sitio de la app (nada de http, file:, content:, intent:, javascript:). */
    private static boolean isTrusted(Uri u) {
        if (u == null) return false;
        String scheme = u.getScheme();
        String host = u.getHost();
        return "https".equalsIgnoreCase(scheme) && host != null && host.equalsIgnoreCase(SITE_HOST);
    }

    private static boolean isWebLink(Uri u) {
        if (u == null) return false;
        String scheme = u.getScheme();
        return "https".equalsIgnoreCase(scheme) || "http".equalsIgnoreCase(scheme);
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        FrameLayout root = new FrameLayout(this);
        web = new WebView(this);
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));

        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(100);
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(-1, 8);
        root.addView(bar, lp);
        setContentView(root);

        WebView.setWebContentsDebuggingEnabled(false);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);          // la web lo necesita
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);           // la app no necesita leer archivos del telefono desde la web
        s.setAllowContentAccess(false);
        s.setAllowFileAccessFromFileURLs(false);
        s.setAllowUniversalAccessFromFileURLs(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setSupportMultipleWindows(false);
        s.setGeolocationEnabled(false);
        s.setSaveFormData(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setBuiltInZoomControls(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        if (Build.VERSION.SDK_INT >= 26) {
            s.setSafeBrowsingEnabled(true);    // avisa si algo apunta a un sitio peligroso
        }
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);

        // Puente con la web: SOLO leer el portapapeles, y solo si la pagina es la nuestra.
        web.addJavascriptInterface(new Object() {
            @JavascriptInterface
            public void dbg(String m) {
                // sin uso (se mantiene vacio por compatibilidad con la web)
            }

            @JavascriptInterface
            public String getClipboardText() {
                if (!onTrustedPage) return "";
                try {
                    ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                    ClipData d = cm.getPrimaryClip();
                    if (d != null && d.getItemCount() > 0 && d.getItemAt(0).getText() != null) {
                        String t = d.getItemAt(0).getText().toString();
                        return t.length() > 4096 ? t.substring(0, 4096) : t;
                    }
                } catch (Exception ignored) { }
                return "";
            }
        }, "AndroidBridge");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req) {
                Uri u = req.getUrl();
                if (isTrusted(u)) {
                    return false; // dentro de la app
                }
                // Fuera del sitio: solo enlaces web normales, y en el navegador (nunca dentro de la app)
                if (isWebLink(u)) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, u));
                    } catch (ActivityNotFoundException ignored) { }
                }
                return true; // bloquea file:, content:, intent:, javascript: y cualquier otro esquema
            }

            @Override
            public void onPageStarted(WebView v, String url, Bitmap f) {
                onTrustedPage = isTrusted(Uri.parse(url == null ? "" : url));
                bar.setVisibility(View.VISIBLE);
            }

            @Override
            public void onPageFinished(WebView v, String url) {
                onTrustedPage = isTrusted(Uri.parse(url == null ? "" : url));
                bar.setVisibility(View.GONE);
            }

            @Override
            public void onReceivedSslError(WebView v, SslErrorHandler handler, SslError error) {
                handler.cancel(); // nunca continuar con un certificado dudoso
                Toast.makeText(MainActivity.this,
                        "Conexion no segura. Se bloqueo la pagina.", Toast.LENGTH_LONG).show();
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest req, WebResourceError err) {
                if (req != null && req.isForMainFrame()) {
                    Toast.makeText(MainActivity.this,
                            "Sin conexion con el servidor. Intenta de nuevo en unos segundos.",
                            Toast.LENGTH_LONG).show();
                }
            }

            @Override
            public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail detail) {
                // Si el motor web se cierra (poca memoria), reinicia la pantalla en vez de cerrar la app
                recreate();
                return true;
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView v, int p) {
                bar.setProgress(p);
            }

            // Selector de archivos para <input type="file">
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb,
                                             FileChooserParams params) {
                if (!onTrustedPage) {
                    cb.onReceiveValue(null);
                    return true;
                }
                if (filePathCallback != null) {
                    filePathCallback.onReceiveValue(null);
                }
                filePathCallback = cb;
                try {
                    Intent i = params.createIntent();
                    startActivityForResult(i, REQ_FILE);
                } catch (Exception e) {
                    filePathCallback = null;
                    Toast.makeText(MainActivity.this,
                            "No se pudo abrir el selector de archivos", Toast.LENGTH_LONG).show();
                    return false;
                }
                return true;
            }
        });

        // Descargas: se guardan sin tocar el archivo, pero SOLO desde nuestro sitio
        web.setDownloadListener((url, userAgent, contentDisposition, mimeType, length) -> {
            try {
                Uri du = Uri.parse(url);
                if (!isTrusted(du)) {
                    // blob:, data: u otros sitios: no se descargan desde la app
                    if (isWebLink(du)) {
                        startActivity(new Intent(Intent.ACTION_VIEW, du));
                    }
                    return;
                }
                String name = URLUtil.guessFileName(url, contentDisposition, mimeType);
                name = name.replaceAll("[\\\\/:*?\"<>|]", "_");
                String lower = name.toLowerCase(Locale.ROOT);
                String dir = Environment.DIRECTORY_DOWNLOADS;
                if (lower.endsWith(".jpg") || lower.endsWith(".jpeg") || lower.endsWith(".png")) {
                    dir = Environment.DIRECTORY_PICTURES;
                } else if (lower.endsWith(".mp4") || lower.endsWith(".mov")) {
                    dir = Environment.DIRECTORY_MOVIES;
                }
                DownloadManager.Request r = new DownloadManager.Request(du);
                r.setMimeType(mimeType);
                r.addRequestHeader("User-Agent", userAgent);
                String cookie = CookieManager.getInstance().getCookie(url);
                if (cookie != null) r.addRequestHeader("Cookie", cookie);
                r.setTitle(name);
                r.setNotificationVisibility(
                        DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
                r.allowScanningByMediaScanner();
                r.setDestinationInExternalPublicDir(dir, "BPSS/" + name);
                DownloadManager dm = (DownloadManager) getSystemService(DOWNLOAD_SERVICE);
                dm.enqueue(r);
                Toast.makeText(this, "Descargando: " + name, Toast.LENGTH_LONG).show();
            } catch (Exception e) {
                Toast.makeText(this, "No se pudo iniciar la descarga", Toast.LENGTH_LONG).show();
            }
        });

        if (savedInstanceState != null) {
            web.restoreState(savedInstanceState);
        } else {
            web.loadUrl(SITE);
        }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        if (req == REQ_FILE) {
            if (filePathCallback != null) {
                Uri[] results = WebChromeClient.FileChooserParams.parseResult(res, data);
                filePathCallback.onReceiveValue(results);
                filePathCallback = null;
            }
            return;
        }
        super.onActivityResult(req, res, data);
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.stopLoading();
            web.removeJavascriptInterface("AndroidBridge");
            web.destroy();
        }
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
}
