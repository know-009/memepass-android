package com.know.memepass

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/**
 * 밈패스 (MemePass)
 *
 * 전체 화면 WebView 하나로 assets/index.html 을 그대로 띄운다.
 *  - 화면·스크롤·스와이프·3탭 동작은 미니앱 화면 그대로.
 *  - 유튜브·인스타·틱톡 링크는 확인창 없이 곧바로 외부 앱/브라우저로 넘긴다.
 *  - 라이브 데이터는 페이지의 live.js 가 Firebase RTDB 에서 받아오고,
 *    file:// 페이지에서 fetch() 가 막히는 기기에서는 아래 LiveBridge 가 대신 받아 준다.
 *  - 매일 08:30 / 19:00 알림은 AlarmReceiver 가 보낸다.
 */
class MainActivity : Activity() {

    private lateinit var webView: WebView
    private val io = Executors.newFixedThreadPool(2)
    private val ui = Handler(Looper.getMainLooper())

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        webView = WebView(this)
        webView.setBackgroundColor(Color.parseColor("#120D1F"))
        WebView.setWebContentsDebuggingEnabled(false)

        val s = webView.settings
        s.javaScriptEnabled = true
        s.domStorageEnabled = true
        s.databaseEnabled = true
        s.loadsImagesAutomatically = true
        // 라이브 데이터의 원격 사진(https 이미지)을 file:// 페이지 안에서도 그대로 불러온다
        s.blockNetworkImage = false
        @Suppress("DEPRECATION")
        run { s.mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE }
        s.useWideViewPort = true
        s.loadWithOverviewMode = true
        s.setSupportZoom(false)
        s.builtInZoomControls = false
        s.mediaPlaybackRequiresUserGesture = true
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            // 페이지가 직접 테마를 그리므로(다크/화이트) 시스템의 자동 어둡게 하기는 끈다
            s.isAlgorithmicDarkeningAllowed = false
        }
        @Suppress("DEPRECATION")
        run {
            // file:// 페이지가 Firebase 에 직접 fetch 할 수 있게 열어 두고,
            // 막히는 기기에서는 LiveBridge 가 네이티브로 대신 받는다.
            s.allowFileAccess = true
            s.allowContentAccess = false
            s.allowFileAccessFromFileURLs = true
            s.allowUniversalAccessFromFileURLs = true
        }

        webView.addJavascriptInterface(LiveBridge(), "AndroidLive")
        // 설정 창에서 고른 테마에 맞춰 상태바 색을 바꾼다
        webView.addJavascriptInterface(ThemeBridge(), "AndroidTheme")
        applySystemBars(isLightThemeSaved())

        webView.webViewClient = object : WebViewClient() {
            // 외부 링크(유튜브·인스타·틱톡)는 확인창 없이 즉시 외부 앱/브라우저로
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                return handleUrl(request.url)
            }

            @Deprecated("Deprecated in Java")
            override fun shouldOverrideUrlLoading(view: WebView, url: String): Boolean {
                return handleUrl(Uri.parse(url))
            }
        }

        setContentView(webView)
        if (savedInstanceState == null) {
            webView.loadUrl("file:///android_asset/index.html")
        } else {
            webView.restoreState(savedInstanceState)
        }

        NotifyScheduler.ensureChannel(this)
        NotifyScheduler.scheduleAll(this)
        // 2시간마다 새 밈을 확인하는 백그라운드 작업 (이미 있으면 그대로)
        MemeCheckScheduler.ensure(this)
        askNotificationPermission()
    }

    private fun handleUrl(uri: Uri): Boolean {
        val scheme = uri.scheme ?: return false
        if (scheme == "file" || scheme == "about" || scheme == "data" || scheme == "javascript") {
            return false
        }
        if (scheme == "http" || scheme == "https") {
            try {
                val ext = Intent(Intent.ACTION_VIEW, uri)
                ext.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                startActivity(ext)
            } catch (_: Exception) {
                // 열 수 있는 앱이 없으면 앱 안에 그대로 둔다
            }
            return true
        }
        // market:, intent: 같은 나머지 스킴도 앱 밖으로
        try {
            startActivity(Intent(Intent.ACTION_VIEW, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (_: Exception) {
        }
        return true
    }

    private fun askNotificationPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            try {
                requestPermissions(
                    arrayOf(android.Manifest.permission.POST_NOTIFICATIONS),
                    REQ_NOTIFICATIONS
                )
            } catch (_: Exception) {
            }
        }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQ_NOTIFICATIONS) {
            // 허용 여부와 상관없이 알람은 다시 맞춰 둔다
            NotifyScheduler.scheduleAll(this)
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        webView.saveState(outState)
    }

    override fun onResume() {
        super.onResume()
        webView.onResume()
        // 앱을 다시 열면 최신 데이터를 한 번 더 확인한다
        webView.evaluateJavascript(
            "(function(){try{document.dispatchEvent(new Event('visibilitychange'))}catch(e){}})();",
            null
        )
    }

    override fun onPause() {
        webView.onPause()
        super.onPause()
    }

    override fun onDestroy() {
        io.shutdownNow()
        super.onDestroy()
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        // 전체보기 시트가 열려 있으면 페이지가 먼저 닫는다 ("1" = 처리함)
        webView.evaluateJavascript("(window.appBack?window.appBack():false)?'1':'0'") { result ->
            val handled = result != null && result.trim().trim('"') == "1"
            if (!handled) {
                finish()
            }
        }
    }

    /**
     * 화면 테마(다크 / 화이트) 브리지.
     * 페이지가 설정 창에서 테마를 고를 때
     * window.AndroidTheme.setTheme('light' | 'dark') 로 부른다.
     */
    inner class ThemeBridge {
        @JavascriptInterface
        fun setTheme(name: String) {
            val light = name == "light"
            try {
                getSharedPreferences(PREF, MODE_PRIVATE).edit()
                    .putString(KEY_THEME, if (light) "light" else "dark").apply()
            } catch (_: Exception) {
            }
            ui.post { applySystemBars(light) }
        }
    }

    private fun isLightThemeSaved(): Boolean {
        return try {
            getSharedPreferences(PREF, MODE_PRIVATE).getString(KEY_THEME, "dark") == "light"
        } catch (_: Exception) {
            false
        }
    }

    /** 상태바·내비게이션바·웹뷰 배경을 현재 테마 색으로 맞춘다. */
    @Suppress("DEPRECATION")
    private fun applySystemBars(light: Boolean) {
        val color = Color.parseColor(if (light) "#F4F5F7" else "#12101A")
        try {
            window.statusBarColor = color
            window.navigationBarColor = color
        } catch (_: Exception) {
        }
        try {
            webView.setBackgroundColor(color)
        } catch (_: Exception) {
        }
        var flags = window.decorView.systemUiVisibility
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags = if (light) flags or View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
            else flags and View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR.inv()
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            flags = if (light) flags or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
            else flags and View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR.inv()
        }
        window.decorView.systemUiVisibility = flags
    }

    /** Firebase RTDB GET 을 대신 수행해 페이지로 돌려준다. */
    inner class LiveBridge {
        @JavascriptInterface
        fun get(id: String, url: String) {
            io.execute {
                var ok = false
                var text = ""
                var conn: HttpURLConnection? = null
                try {
                    val u = URL(url)
                    val protocol = u.protocol ?: ""
                    if (protocol != "https" && protocol != "http") {
                        throw IllegalArgumentException("unsupported scheme: $protocol")
                    }
                    conn = u.openConnection() as HttpURLConnection
                    conn.requestMethod = "GET"
                    conn.connectTimeout = 8000
                    conn.readTimeout = 8000
                    conn.setRequestProperty("Accept", "application/json")
                    conn.setRequestProperty("Cache-Control", "no-cache")
                    val code = conn.responseCode
                    val stream = if (code in 200..299) conn.inputStream else conn.errorStream
                    text = stream?.bufferedReader()?.use { it.readText() } ?: ""
                    ok = code in 200..299
                    if (!ok && text.isEmpty()) text = "HTTP $code"
                } catch (e: Exception) {
                    text = e.message ?: e.javaClass.simpleName
                } finally {
                    try {
                        conn?.disconnect()
                    } catch (_: Exception) {
                    }
                }
                deliver(id, ok, text)
            }
        }
    }

    private fun deliver(id: String, ok: Boolean, text: String) {
        val js = "window.__memepassLive&&window.__memepassLive(" +
            JSONObject.quote(id) + "," + ok + "," + JSONObject.quote(text) + ");"
        ui.post {
            try {
                webView.evaluateJavascript(js, null)
            } catch (_: Exception) {
            }
        }
    }

    companion object {
        private const val REQ_NOTIFICATIONS = 101
        private const val PREF = "memepass"
        private const val KEY_THEME = "theme"
    }
}
