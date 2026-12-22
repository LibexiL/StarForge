package com.libexil.starforge

import android.content.Context
import com.libexil.starforge.core.*
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/** Downloads, saved copies of them, and the user's settings. Safe to call from any thread. */
class Store private constructor(private val app: Context) {
    class Source(val key: String, val label: String, val url: String, val every: Long, val stale: Long)

    private val prefs = app.getSharedPreferences("starforge", Context.MODE_PRIVATE)
    private val dir = File(app.filesDir, "data").apply { mkdirs() }
    private val retry = ConcurrentHashMap<String, Long>()
    val errors = ConcurrentHashMap<String, String>()
    @Volatile private var passCache: Triple<String, Double, List<Pass>>? = null

    var settings: Settings
        get() = Settings(try { Json.parse(prefs.getString("settings", "{}")!!).obj() } catch (_: RuntimeException) { emptyMap() })
        set(v) { prefs.edit().putString("settings", toJson(v.map())).commit() }

    fun text(key: String): String = prefs.getString(key, "") ?: ""
    fun long(key: String): Long = prefs.getLong(key, 0)
    fun put(key: String, v: String) { prefs.edit().putString(key, v).apply() }
    fun put(key: String, v: Long) { prefs.edit().putLong(key, v).apply() }

    private fun url(s: Source, set: Settings) = s.url.replace("{lat}", "%.3f".format(java.util.Locale.US, set.lat)).replace("{lon}", "%.3f".format(java.util.Locale.US, set.lon))

    /** The saved copy, if it's for this place and young enough to trust. The first line of each file is the URL it came from. */
    private fun read(s: Source, set: Settings, maxAge: Long = s.stale): String? {
        val f = File(dir, s.key)
        val age = (System.currentTimeMillis() - f.lastModified()) / 1000
        if (!f.exists() || age > maxAge || age < -300) return null
        return try { f.readText().let { t -> val i = t.indexOf('\n'); if (i > 0 && t.substring(0, i) == url(s, set)) t.substring(i + 1) else null } } catch (_: IOException) { null }
    }

    private fun fetch(s: Source, set: Settings, timeout: Int) {
        try {
            val body = get(url(s, set), timeout)
            if (s.key.startsWith("tle")) Sgp4.parseTle(body) else require(body.trimStart().firstOrNull() in listOf('{', '[')) { "the answer wasn't readable" }
            val tmp = File(dir, "${s.key}.${Thread.currentThread().id}.tmp")
            tmp.writeText(url(s, set) + "\n" + body)
            if (!tmp.renameTo(File(dir, s.key))) throw IOException("couldn't save it")
            errors.remove(s.key); retry.remove(s.key)
        } catch (e: Exception) {
            errors[s.key] = if (e is java.net.UnknownHostException || e is java.net.ConnectException || e is java.net.SocketTimeoutException) "couldn't connect" else e.message ?: "didn't work"
            retry[s.key] = System.currentTimeMillis() + if (e.message?.contains("slow down") == true) 1_800_000 else 240_000
        }
    }

    /** Downloads whatever is due, side by side, and gives up waiting after `seconds`. */
    fun refresh(seconds: Long, only: List<Source> = ALL) {
        val set = settings
        if (!set.hasPlace) return
        val now = System.currentTimeMillis()
        val due = only.filter { now >= (retry[it.key] ?: 0) && read(it, set, it.every) == null }
        if (due.isEmpty()) return
        val pool = Executors.newFixedThreadPool(4)
        due.forEach { s -> pool.execute { fetch(s, set, (seconds * 1000).toInt()) } }
        pool.shutdown()
        try { pool.awaitTermination(seconds + 1, TimeUnit.SECONDS) } catch (_: InterruptedException) {}
        pool.shutdownNow()
    }

    fun sky(): Sky? {
        var set = settings
        if (!set.hasPlace) return null
        val now = System.currentTimeMillis() / 1000.0
        val obs = Astro.Observer(set.lat!!, set.lon!!)
        fun <T> part(s: Source, fn: (String) -> T): T? {
            val t = read(s, set) ?: return null
            return try { fn(t) } catch (e: RuntimeException) { errors[s.key] = "the answer wasn't in the expected format"; null }
        }
        val clouds = part(CLOUDS) { Clouds.parse(Json.parse(it)) }
        if (clouds != null && clouds.tz.isNotEmpty() && clouds.tz != set.tz) { set = set.with("tz" to clouds.tz); settings = set }
        val tles = Satellites.ALL.mapNotNull { i -> part(orbit(i)) { Sgp4.parseTle(it) }?.let { i to it } }
        val basis = "${set.lat},${set.lon}," + tles.joinToString { it.second.toString() }
        var c = passCache
        if (c == null || c.first != basis || now - c.second > 6 * 3600) {
            c = Triple(basis, now, tles.flatMap { (i, t) -> Satellites.passes(i, t, obs, now) })
            passCache = c
        }
        return Sky(set, now, clouds, part(KP) { Aurora.parseKp(Json.parse(it)) } ?: emptyList(),
            part(OVATION) { Aurora.parseOvation(it, set.lat!!, set.lon!!) }, part(LAUNCHES) { Launches.parse(Json.parse(it), obs) } ?: emptyList(), c.third)
    }

    /** Everything for Point mode, right now. */
    fun skyMap(): Map<String, Any?>? {
        val sky = sky() ?: return null
        val tles = Satellites.ALL.mapNotNull { i -> read(orbit(i), sky.s)?.let { try { i to Sgp4.parseTle(it) } catch (_: RuntimeException) { null } } }
        return SkyMap.build(sky, tles, System.currentTimeMillis() / 1000.0)
    }

    fun status(sky: Sky?): String {
        val bad = ALL.filter { errors.containsKey(it.key) }
        return when {
            bad.size > 2 && bad.all { errors[it.key] == "couldn't connect" } -> "Offline, showing saved data."
            bad.isNotEmpty() -> "Having trouble with " + bad.joinToString("; ") { "${it.label}: ${errors[it.key]}" } + ". Trying again soon."
            sky != null -> "Updated ${Clock(sky.s.tz, sky.s.clock24, sky.now).time(sky.now)}. Clouds: Open-Meteo. Aurora: NOAA SWPC. Launches: The Space Devs. Orbits: CelesTrak."
            else -> ""
        }
    }

    // ---- which alerts already went out ----
    fun sent(): Map<String, Long> = try { Json.parse(text("sent").ifEmpty { "{}" }).obj().mapValues { it.value.num(0.0).toLong() } } catch (_: RuntimeException) { emptyMap() }
    fun markSent(keys: List<String>) {
        val now = System.currentTimeMillis()
        prefs.edit().putString("sent", toJson(sent().filterValues { now - it < 5 * 86400_000L } + keys.associateWith { now })).commit()
    }

    companion object {
        val CLOUDS = Source("clouds", "Cloud forecast", "https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=cloud_cover&forecast_days=8&past_days=1&timeformat=unixtime&timezone=auto", 1800, 6 * 3600)
        val KP = Source("kp", "Kp forecast", "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json", 900, 12 * 3600)
        val OVATION = Source("ovation", "Aurora model", "https://services.swpc.noaa.gov/json/ovation_aurora_latest.json", 900, 2 * 3600)
        val LAUNCHES = Source("launches", "Launches", "https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=25", 1800, 6 * 3600)
        private val ORBITS = Satellites.ALL.associate { it.norad to Source("tle-${it.norad}", "${it.name} orbit", "https://celestrak.org/NORAD/elements/gp.php?CATNR=${it.norad}&FORMAT=TLE", 12 * 3600, 10 * 86400) }
        fun orbit(i: SatInfo) = ORBITS.getValue(i.norad)
        val ALL = listOf(CLOUDS, KP, OVATION, LAUNCHES) + ORBITS.values

        @Volatile private var one: Store? = null
        fun of(c: Context): Store = one ?: synchronized(this) { one ?: Store(c.applicationContext).also { one = it } }

        fun open(url: String, timeout: Int, accept: String? = null): HttpURLConnection {
            val c = URL(url).openConnection() as HttpURLConnection
            c.connectTimeout = timeout; c.readTimeout = timeout
            c.setRequestProperty("User-Agent", "StarForge-Android (github.com/${Releases.REPO})")
            if (accept != null) c.setRequestProperty("Accept", accept)
            val code = c.responseCode
            if (code !in 200..299) { c.disconnect(); throw IOException(if (code == 429) "the server asked us to slow down" else "the server answered $code") }
            return c
        }

        fun get(url: String, timeout: Int = 20_000, accept: String? = null): String {
            val c = open(url, timeout, accept)
            try { return c.inputStream.use { it.readBytes() }.toString(Charsets.UTF_8) } finally { c.disconnect() }
        }
    }
}
