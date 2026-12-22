package com.libexil.starforge

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.graphics.Color
import android.hardware.GeomagneticField
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.location.LocationManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import android.view.HapticFeedbackConstants
import android.view.View
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import com.libexil.starforge.core.*
import java.net.URLEncoder
import java.util.concurrent.Executors

/** Shows the page in assets/www. All the thinking happens in core/; the page only draws what it's given. */
class MainActivity : Activity() {
    private lateinit var web: WebView
    @Volatile private var edges = "0"   // room for the status bar; sent again once the page has loaded
    private val main = Handler(Looper.getMainLooper())
    private val work = Executors.newSingleThreadExecutor()
    private val store by lazy { Store.of(this) }
    private val minute = object : Runnable { override fun run() { refresh(); main.postDelayed(this, 60_000) } }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        web.setBackgroundColor(Color.parseColor("#14122b"))
        web.overScrollMode = View.OVER_SCROLL_NEVER
        web.settings.apply { javaScriptEnabled = true; allowContentAccess = false; setSupportZoom(false); textZoom = (100 * resources.configuration.fontScale).toInt().coerceIn(85, 140) }
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                if (request.url.scheme == "https") try { startActivity(Intent(Intent.ACTION_VIEW, request.url)) } catch (_: Exception) {}
                return true
            }
        }
        web.addJavascriptInterface(Bridge(), "Android")
        setContentView(web)
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LAYOUT_STABLE or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
        web.setOnApplyWindowInsetsListener { v, insets ->
            @Suppress("DEPRECATION") val top = insets.systemWindowInsetTop
            @Suppress("DEPRECATION") val bottom = insets.systemWindowInsetBottom
            v.setPadding(0, 0, 0, 0)
            val d = resources.displayMetrics.density
            edges = "window.SF && SF.insets(${top / d}, ${if (Build.VERSION.SDK_INT >= 35) bottom / d else 0f})"
            js(edges)
            insets
        }
        web.loadUrl("file:///android_asset/www/index.html#${intent.getIntExtra("tab", 0)}")
        Updater.onChange = { push() }
        Background.start(this)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (intent.hasExtra("tab")) js("SF.go(${intent.getIntExtra("tab", 0)})")
    }

    override fun onResume() {
        super.onResume()
        Updater.visible = true
        web.onResume()
        js("window.SF && SF.awake(true)")
        if (pointing) sense(true)
        main.removeCallbacks(minute)
        main.post(minute)
        Updater.check(this, false) {}
    }

    override fun onPause() {
        Updater.visible = false
        main.removeCallbacks(minute)
        js("window.SF && SF.awake(false)")
        sense(false)
        web.onPause()
        super.onPause()
    }

    override fun onDestroy() {
        Updater.onChange = null
        main.removeCallbacks(minute)
        work.shutdown()
        web.destroy()
        super.onDestroy()
    }

    @Deprecated("Works on every version we support")
    override fun onBackPressed() {
        web.evaluateJavascript("window.SF ? SF.back() : false") { if (it != "true") { @Suppress("DEPRECATION") super.onBackPressed() } }
    }

    private fun js(code: String) = runOnUiThread { if (!isDestroyed) web.evaluateJavascript(code, null) }
    private fun say(text: String) = js("SF.say(${toJson(text)})")
    private fun bg(fn: () -> Unit) { try { work.execute { try { fn() } catch (e: Exception) { android.util.Log.w("StarForge", e); say("Something went wrong: ${e.message}") } } } catch (_: java.util.concurrent.RejectedExecutionException) {} }

    /** Show what's saved, then download what's due and show that. */
    private fun refresh() = bg { send(); store.refresh(20); send(); Background.look(this) }
    private fun push() = bg { send() }

    private fun send() {
        val sky = store.sky()
        val m = mapOf("settings" to store.settings.map(), "sky" to sky?.state(), "status" to store.status(sky), "version" to Updater.version(this),
            "update" to Updater.state, "notify" to Background.allowed(this), "installs" to packageManager.canRequestPackageInstalls())
        js("window.SF && SF.show(${toJson(m)})")
    }

    // ---- Point mode: which way the phone is facing ----
    private val turn = FloatArray(9)
    private var decline = 0f
    private var sure = 3
    private var pointing = false
    private val sensing = object : SensorEventListener {
        override fun onSensorChanged(e: SensorEvent) {
            SensorManager.getRotationMatrixFromVector(turn, if (e.values.size > 4) e.values.copyOf(4) else e.values)
            // Its columns are the phone's right, up and out-of-the-screen directions, measured east, north and up.
            js("SF.turn([${turn.joinToString(",") { "%.4f".format(java.util.Locale.US, it) }}],$decline,$sure)")
        }
        override fun onAccuracyChanged(s: Sensor, accuracy: Int) { sure = accuracy }
    }

    private fun sense(on: Boolean) {
        val sm = getSystemService(SensorManager::class.java)
        sm.unregisterListener(sensing)
        if (!on) return
        val s = sm.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR)
        if (s == null) js("SF.noCompass()") else sm.registerListener(sensing, s, 33_000)
    }

    private fun point(on: Boolean) {
        pointing = on
        requestedOrientation = if (on) ActivityInfo.SCREEN_ORIENTATION_LOCKED else ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
        if (on) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val s = store.settings
        // A compass finds magnetic north. This is how far off true north that is here.
        if (on && s.hasPlace) decline = GeomagneticField(s.lat!!.toFloat(), s.lon!!.toFloat(), 0f, System.currentTimeMillis()).declination
        sense(on)
    }

    inner class Bridge {
        @JavascriptInterface fun point(on: Boolean) = runOnUiThread { this@MainActivity.point(on) }
        @JavascriptInterface fun map() = bg { store.skyMap()?.let { js("SF.map(${toJson(it)})") } }
        @Suppress("DEPRECATION") @JavascriptInterface fun screenTurn(): Int = windowManager.defaultDisplay.rotation
        @JavascriptInterface fun buzz() = runOnUiThread { web.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS) }
        @JavascriptInterface fun ready() { js(edges); refresh() }

        @JavascriptInterface fun save(json: String) = bg {
            val before = store.settings
            val s = Settings(before.map() + Json.parse(json).obj())
            store.settings = s
            if (before.lat != s.lat || before.lon != s.lon) { store.errors.clear(); send(); refresh(); askNotify() } else { send(); Background.look(this@MainActivity) }
        }

        @JavascriptInterface fun search(text: String) {
            Thread {
                val out = try {
                    Json.parse(Store.get("https://geocoding-api.open-meteo.com/v1/search?count=8&language=en&format=json&name=" + URLEncoder.encode(text, "UTF-8"))).obj()["results"].arr().map { it.obj() }.map { p ->
                        mapOf("name" to listOf(p["name"].str(), p["admin1"].str(), p["country_code"].str()).filter { it.isNotEmpty() }.distinct().joinToString(", "), "lat" to p["latitude"], "lon" to p["longitude"], "tz" to p["timezone"].str())
                    }
                } catch (_: Exception) { null }
                js("SF.found(${toJson(text)}, ${toJson(out)})")
            }.start()
        }

        @JavascriptInterface fun locate() = runOnUiThread {
            if (checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED) locateNow()
            else requestPermissions(arrayOf(Manifest.permission.ACCESS_COARSE_LOCATION), 1)
        }

        @JavascriptInterface fun askNotify() = runOnUiThread {
            if (Build.VERSION.SDK_INT >= 33 && !Background.allowed(this@MainActivity) && store.long("askedNotify") == 0L) {
                store.put("askedNotify", 1); requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 2)
            }
        }

        @JavascriptInterface fun openNotify() = runOnUiThread { open(Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, packageName)) }
        @JavascriptInterface fun openInstalls() = runOnUiThread { open(Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName"))) }
        @JavascriptInterface fun checkUpdate() = Updater.check(this@MainActivity, true) { say(it) }
        @JavascriptInterface fun update() {
            if (packageManager.canRequestPackageInstalls()) Updater.updateNow(applicationContext) { say(it) }
            else { say("Allow StarForge to install its own updates, then come back and tap Update again"); openInstalls() }
        }
    }

    private fun open(i: Intent) { try { startActivity(i) } catch (_: Exception) { say("Your phone doesn't have that settings page") } }

    @SuppressLint("MissingPermission")
    private fun locateNow() {
        val lm = getSystemService(LocationManager::class.java)
        val from = listOf(LocationManager.NETWORK_PROVIDER, "fused").firstOrNull { it in lm.allProviders && lm.isProviderEnabled(it) }
        fun use(l: android.location.Location?) = if (l == null) say("Couldn't find you. Search for your town instead.") else js("SF.located(${l.latitude}, ${l.longitude})")
        val last = lm.allProviders.mapNotNull { try { lm.getLastKnownLocation(it) } catch (_: Exception) { null } }.maxByOrNull { it.time }
        if (last != null && System.currentTimeMillis() - last.time < 6 * 3600_000L || from == null || Build.VERSION.SDK_INT < 30) return use(last)
        val stop = CancellationSignal()
        main.postDelayed({ stop.cancel() }, 15_000)
        try { lm.getCurrentLocation(from, stop, mainExecutor) { use(it ?: last) } } catch (_: Exception) { use(last) }
    }

    override fun onRequestPermissionsResult(code: Int, permissions: Array<out String>, results: IntArray) {
        if (code == 1) if (results.firstOrNull() == PackageManager.PERMISSION_GRANTED) locateNow() else say("No problem. Search for your town instead.")
        if (code == 2) push()
    }
}
