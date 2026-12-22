package com.libexil.starforge.core

import com.libexil.starforge.core.Astro.Observer
import com.libexil.starforge.core.Astro.cosd
import com.libexil.starforge.core.Astro.sind
import kotlin.math.abs
import kotlin.math.asin
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.log10
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sqrt

// ---- satellites ------------------------------------------------------------------------------

class SatInfo(val norad: Int, val name: String, val magnitude: Double)

class Pass(val sat: SatInfo, val start: Double, val end: Double, val peak: Double, val maxAlt: Double, val startAz: Double,
           val peakAz: Double, val endAz: Double, val magnitude: Double, val track: List<DoubleArray>, val fades: Boolean)

object Satellites {
    val ALL = listOf(SatInfo(25544, "ISS", -1.8), SatInfo(48274, "Tiangong", 0.0), SatInfo(20580, "Hubble", 2.2))
    private const val MIN_ALT = 10.0
    private const val SKY_DARK = -5.0

    private fun sunVec(t: Double): DoubleArray {
        val (ra, dec) = Astro.sun(t)
        return doubleArrayOf(cosd(dec) * cosd(ra), cosd(dec) * sind(ra), sind(dec))
    }

    private fun dot(a: DoubleArray, b: DoubleArray) = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    private class Seen(val ok: Boolean, val alt: Double, val az: Double)

    private class Tracker(tle: Pair<String, String>, val obs: Observer) {
        val sat = Sgp4(tle.first, tle.second)

        fun at(t: Double): Seen {
            val pos = sat.position(t) ?: return Seen(false, -90.0, 0.0)
            val (alt, az, _) = obs.look(pos, t)
            if (alt < MIN_ALT) return Seen(false, alt, az)
            val along = dot(pos, sunVec(t))
            val lit = along >= 0 || sqrt(max(0.0, dot(pos, pos) - along * along)) > Astro.EARTH_R
            return Seen(lit && obs.sunAlt(t) < SKY_DARK, alt, az)
        }

        fun magnitude(t: Double, std: Double): Double {
            val pos = sat.position(t) ?: return 9.0
            val o = obs.inertial(t)
            val to = DoubleArray(3) { o[it] - pos[it] }
            val r = sqrt(dot(to, to))
            val lit = max(0.02, (1 + dot(to, sunVec(t)) / r) / 2)
            return std - 15.75 + 2.5 * log10(r * r / lit)
        }

        fun edge(inside: Double, outside: Double): Double {
            var i = inside; var o = outside
            while (abs(o - i) > 0.5) { val m = (i + o) / 2; if (at(m).ok) i = m else o = m }
            return i
        }
    }

    fun passes(info: SatInfo, tle: Pair<String, String>, obs: Observer, start: Double, days: Double = 7.0): List<Pass> {
        val tr = Tracker(tle, obs)
        val out = ArrayList<Pass>()
        val step = 20.0
        val end = start + days * 86400
        var t = start - 900
        var first = 0.0; var last = 0.0; var running = false
        while (t < end) {
            if (!running && obs.sunAlt(t) >= SKY_DARK + 3) { t += 600; continue }
            if (tr.at(t).ok) {
                if (!running) { first = t; running = true }
                last = t
            } else if (running) {
                running = false
                val p = finish(tr, info, tr.edge(first, first - step), tr.edge(last, last + step))
                if (p.end > start) out.add(p)
            }
            t += step
        }
        return out
    }

    class Live(val alt: Double, val az: Double, val lit: Boolean)

    /** Where it is from now on, whether or not it can be seen: below the horizon and in shadow too. */
    fun live(tle: Pair<String, String>, obs: Observer, from: Double, seconds: Double, step: Double): List<Live> {
        val sat = Sgp4(tle.first, tle.second)
        return (0..(seconds / step).toInt()).mapNotNull { i ->
            val t = from + i * step
            val pos = sat.position(t) ?: return@mapNotNull null
            val (alt, az, _) = obs.look(pos, t)
            val along = dot(pos, sunVec(t))
            Live(alt, az, along >= 0 || sqrt(max(0.0, dot(pos, pos) - along * along)) > Astro.EARTH_R)
        }
    }

    private fun finish(tr: Tracker, info: SatInfo, a: Double, b: Double): Pass {
        val n = max(8, ((b - a) / 10).toInt())
        val track = (0..n).map { val t = a + (b - a) * it / n; val s = tr.at(t); doubleArrayOf(t, s.alt, s.az) }
        val peak = track.maxByOrNull { it[1] }!!
        return Pass(info, a, b, peak[0], peak[1], track.first()[2], peak[2], track.last()[2], tr.magnitude(peak[0], info.magnitude),
            track, track.last()[1] > MIN_ALT + 1)
    }
}

// ---- meteor showers ---------------------------------------------------------------------------

class Shower(val name: String, val peakLon: Double, val zhr: Int, val ra: Double, val dec: Double, val speed: Int, val falloff: Double, val parent: String)

class ShowerNight(val shower: Shower, val peak: Double, val night: Astro.Night?, val start: Double, val end: Double, val best: Double,
                  val rate: Double, val moonLit: Double, val moonUp: Boolean) {
    val id get() = night?.let { "meteor-${shower.name}-${it.dayId}" } ?: ""
}

object Meteors {
    /** From the International Meteor Organization's working list; typical years, not outbursts. */
    val ALL = listOf(
        Shower("Quadrantids", 283.15, 80, 230.0, 49.0, 41, 1.8, "asteroid 2003 EH1"),
        Shower("Lyrids", 32.32, 18, 271.0, 34.0, 49, 0.22, "comet Thatcher"),
        Shower("Eta Aquariids", 45.5, 50, 338.0, -1.0, 66, 0.08, "comet Halley"),
        Shower("Southern Delta Aquariids", 127.6, 25, 340.0, -16.0, 41, 0.09, "comet 96P/Machholz"),
        Shower("Perseids", 140.0, 100, 48.0, 58.0, 59, 0.20, "comet Swift-Tuttle"),
        Shower("Orionids", 208.0, 20, 95.0, 16.0, 66, 0.12, "comet Halley"),
        Shower("Leonids", 235.27, 10, 152.0, 22.0, 71, 0.39, "comet Tempel-Tuttle"),
        Shower("Geminids", 262.2, 150, 112.0, 33.0, 35, 0.39, "asteroid Phaethon"),
        Shower("Ursids", 270.7, 10, 217.0, 76.0, 33, 0.61, "comet Tuttle"))

    private fun peakTime(s: Shower, after: Double): Double {
        var t = after + Astro.mod(s.peakLon - Astro.solarLongitudeJ2000(after)) / 360 * 365.2564 * 86400
        repeat(6) { t += (Astro.mod(s.peakLon - Astro.solarLongitudeJ2000(t) + 180) - 180) / 0.98565 * 86400 }
        return t
    }

    private fun rate(s: Shower, obs: Observer, t: Double, peak: Double): Double {
        val alt = obs.altAz(s.ra, s.dec, t).first
        if (alt <= 0 || obs.sunAlt(t) > -12) return 0.0
        val activity = 10.0.pow(-s.falloff * abs(t - peak) / 86400 * 0.98565)
        val moon = obs.moonAlt(t)
        val lost = if (moon > 0) 2.0 * Astro.moonPhase(t).second.pow(1.5) * min(1.0, max(0.0, sind(moon)) * 1.6) else 0.0
        return s.zhr * activity * sind(alt) * 2.3.pow(-lost)
    }

    fun plan(s: Shower, obs: Observer, after: Double): ShowerNight {
        val peak = peakTime(s, after - 2 * 86400)
        var top = -1.0; var at = 0.0
        var night: Astro.Night? = null
        var samples: List<Pair<Double, Double>> = emptyList()
        for (off in -1..1) {
            val n = Astro.nightFor(obs, peak + off * 86400) ?: continue
            if (n.sunrise < after) continue
            val got = ArrayList<Pair<Double, Double>>()
            var t = n.sunset
            while (t < n.sunrise) { got.add(rate(s, obs, t, peak) to t); t += 900 }
            val best = got.maxWithOrNull(compareBy({ it.first }, { it.second }))!!
            if (night == null || best.first > top) { top = best.first; at = best.second; night = n; samples = got }
        }
        if (night == null) {
            if (peak < after) return plan(s, obs, after + 30 * 86400)
            return ShowerNight(s, peak, null, peak, peak, peak, 0.0, Astro.moonPhase(peak).second, false)
        }
        val good = samples.filter { it.first >= max(0.5, top * 0.5) }.map { it.second }.ifEmpty { listOf(at) }
        return ShowerNight(s, peak, night, good.first(), good.last() + 900, at, top, Astro.moonPhase(at).second, obs.moonAlt(at) > 0)
    }

    fun calendar(obs: Observer, after: Double) = ALL.map { plan(it, obs, after) }.sortedBy { it.start }
}

// ---- aurora -------------------------------------------------------------------------------------

class KpSlot(val start: Double, val kp: Double, val kind: String)
class AuroraNow(val valid: Double, val overhead: Int, val nearby: Int)

object Aurora {
    private const val VIEW_KM = 700.0

    /** Times like 2026-12-21T18:37:00Z, 2026-12-21T18:37:00 and 2026-12-21 18:37:00, all UTC. */
    fun utc(text: String): Double {
        val s = text.trim().replace(' ', 'T')
        return try { java.time.OffsetDateTime.parse(s).toEpochSecond().toDouble() }
        catch (_: java.time.format.DateTimeParseException) { java.time.LocalDateTime.parse(s).toEpochSecond(java.time.ZoneOffset.UTC).toDouble() }
    }

    fun kpNeeded(lat: Double, lon: Double): Double {
        val m = Astro.deg(asin(sind(lat) * sind(80.8) + cosd(lat) * cosd(80.8) * cosd(lon + 72.8)))
        return max(0.0, (61.5 - abs(m)) / 2.05)
    }

    fun scale(kp: Double): String { val l = (kp + 0.34).toInt() - 4; return if (l >= 1) "G${min(5, l)}" else "" }

    fun parseKp(data: Any?): List<KpSlot> {
        var rows = data.arr()
        if (rows.firstOrNull() is List<*>) {
            val head = rows[0].arr().map { it.str() }
            rows = rows.drop(1).map { head.zip(it.arr()).toMap() }
        }
        fun value(v: Any?) = (v as? Number)?.toDouble() ?: (v as? String)?.toDoubleOrNull()
        val out = rows.mapNotNull { r -> val o = r.obj(); value(o["kp"])?.let { KpSlot(utc(o["time_tag"].str()), it, o["observed"].str()) } }
        require(out.isNotEmpty()) { "no Kp values in the answer" }
        return out.sortedBy { it.start }
    }

    /** The slot covering t. NOAA's file sometimes has a gap around now, so the last one from 6 hours back will do. */
    fun at(slots: List<KpSlot>, t: Double) = slots.lastOrNull { t >= it.start && t < it.start + 21600 }

    /** Reads the big model file in one pass without building a tree: it has 65,000 grid cells. */
    fun parseOvation(text: String, lat: Double, lon: Double): AuroraNow {
        val valid = Regex("\"Forecast Time\"\\s*:\\s*\"([^\"]+)\"").find(text)?.groupValues?.get(1)
        require(valid != null) { "no aurora model in the answer" }
        val low = max(-90, floor(lat).toInt() - 8)
        val high = min(90, ceil(lat).toInt() + 8)
        val near = Array(high - low + 1) { la -> BooleanArray(360) { lo -> Astro.distanceKm(lat, lon, (la + low).toDouble(), lo.toDouble()) <= VIEW_KM } }
        val hereLon = Math.rint(Astro.mod(lon)).toInt() % 360
        val hereLat = Math.rint(lat).toInt()
        var over = 0; var best = 0; var cells = 0
        var i = text.indexOf("\"coordinates\"")
        require(i >= 0) { "no aurora model in the answer" }
        val v = IntArray(3)
        while (true) {
            i = text.indexOf('[', i + 1)
            if (i < 0) break
            var k = 0
            var p = i + 1
            while (k < 3 && p < text.length) {
                while (p < text.length && (text[p] == ' ' || text[p] == ',' || text[p] == '\n' || text[p] == '\r')) p++
                val s = p
                while (p < text.length && (text[p].isDigit() || text[p] == '-' || text[p] == '.')) p++
                if (p == s) break
                v[k++] = text.substring(s, p).toDouble().toInt()
            }
            if (k < 3) continue // the outer bracket
            cells++
            if (v[1] in low..high && v[0] in 0..359 && near[v[1] - low][v[0]]) best = max(best, v[2])
            if (v[0] == hereLon && v[1] == hereLat) over = v[2]
            i = p
        }
        require(cells > 1000) { "no aurora model in the answer" }
        return AuroraNow(utc(valid), over, best)
    }
}

// ---- launches --------------------------------------------------------------------------------------

class Launch(val id: String, val name: String, val net: Double, val exact: Boolean, val status: String, val go: Boolean, val provider: String,
             val location: String, val distance: Double?, val bearing: Double, val inSight: Boolean)

object Launches {
    private fun num(v: Any?): Double? = (v as? Number)?.toDouble() ?: (v as? String)?.toDoubleOrNull()

    fun parse(data: Any?, obs: Observer): List<Launch> {
        require(data.obj()["results"] is List<*>) { "no launch list in the answer" }
        return data.obj()["results"].arr().mapNotNull { x ->
            val r = x.obj()
            val status = r["status"].obj()
            val sid = num(status["id"])?.toInt()
            val net = r["net"].str()
            if (net.isEmpty() || sid in listOf(3, 4, 7)) return@mapNotNull null
            val t = Aurora.utc(net)
            val pad = r["pad"].obj()
            val la = num(pad["latitude"]); val lo = num(pad["longitude"])
            val d = if (la != null && lo != null) Astro.distanceKm(obs.lat, obs.lon, la, lo) else null
            Launch(r["id"].str(), r["name"].str("Launch"), t, r["net_precision"].obj()["name"].str() in listOf("Second", "Minute"),
                status["abbrev"].str(), sid == 1 || sid == 6, r["launch_service_provider"].obj()["name"].str(), pad["location"].obj()["name"].str(),
                d, if (d != null) Astro.bearing(obs.lat, obs.lon, la!!, lo!!) else 0.0,
                d != null && d < (if (obs.sunAlt(t) < -4) 1000 else 150))
        }.sortedBy { it.net }
    }
}

// ---- clouds ----------------------------------------------------------------------------------------

class Clouds(val times: DoubleArray, val cover: DoubleArray, val tz: String) {
    fun at(t: Double): Double? {
        if (times.size < 2 || t < times.first() || t > times.last()) return null
        var i = times.binarySearch(t)
        if (i < 0) i = -i - 2
        i = min(i, times.size - 2)
        val f = (t - times[i]) / (times[i + 1] - times[i])
        return cover[i] * (1 - f) + cover[i + 1] * f
    }

    fun average(a: Double, b: Double): Double? {
        val n = max(1, ((b - a) / 1800).toInt())
        val got = (0..n).mapNotNull { at(a + (b - a) * it / n) }
        return if (got.isEmpty()) null else got.average()
    }

    fun clearSpells(a: Double, b: Double, limit: Double): List<Pair<Double, Double>> {
        val out = ArrayList<Pair<Double, Double>>()
        var begun: Double? = null
        var t = a
        while (t <= b) {
            val c = at(t)
            if (c != null && c <= limit) { if (begun == null) begun = t }
            else if (begun != null) { out.add(begun to t); begun = null }
            t += 600
        }
        if (begun != null) out.add(begun to b)
        return out.filter { it.second - it.first >= 1800 }
    }

    companion object {
        fun parse(data: Any?): Clouds {
            val h = data.obj()["hourly"].obj()
            val pairs = h["time"].arr().zip(h["cloud_cover"].arr()).filter { it.first is Number && it.second is Number }
            require(pairs.size >= 2) { "no cloud forecast in the answer" }
            return Clouds(DoubleArray(pairs.size) { pairs[it].first.num() }, DoubleArray(pairs.size) { pairs[it].second.num() }, data.obj()["timezone"].str())
        }
    }
}
