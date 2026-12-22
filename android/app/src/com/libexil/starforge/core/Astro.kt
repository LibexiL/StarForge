package com.libexil.starforge.core

import kotlin.math.abs
import kotlin.math.asin
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.math.tan

/** Sun, Moon and coordinates. The same formulas as starforge/astro.py; tests/ checks that both agree. Times are unix seconds. */
object Astro {
    const val EARTH_R = 6378.137
    private const val F = 1 / 298.257223563
    private const val E2 = F * (2 - F)
    private val COMPASS = listOf("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")

    fun rad(d: Double) = d * Math.PI / 180
    fun deg(r: Double) = r * 180 / Math.PI
    fun sind(d: Double) = sin(rad(d))
    fun cosd(d: Double) = cos(rad(d))
    fun mod(a: Double, b: Double = 360.0): Double { val r = a % b; return if (r < 0) r + b else r }

    fun jd(t: Double) = t / 86400 + 2440587.5
    fun days(t: Double) = jd(t) - 2451545.0
    fun gmst(t: Double) = mod(280.46061837 + 360.98564736629 * days(t))
    fun compass(az: Double) = COMPASS[(mod(az) / 22.5 + 0.5).toInt() % 16]

    internal fun eclToEqu(lon: Double, lat: Double, t: Double): Pair<Double, Double> {
        val e = 23.4393 - 3.563e-7 * days(t)
        val ra = mod(deg(atan2(sind(lon) * cosd(e) - tan(rad(lat)) * sind(e), cosd(lon))))
        return ra to deg(asin(sind(lat) * cosd(e) + cosd(lat) * sind(e) * sind(lon)))
    }

    fun sunLongitude(t: Double): Double {
        val c = (days(t) + 69.0 / 86400) / 36525
        val l = 280.46646 + 36000.76983 * c
        val m = 357.52911 + 35999.05029 * c
        val eq = (1.914602 - 0.004817 * c) * sind(m) + 0.019993 * sind(2 * m) + 0.000289 * sind(3 * m)
        return mod(l + eq - 0.00569 - 0.00478 * sind(125.04 - 1934.136 * c))
    }

    fun solarLongitudeJ2000(t: Double) = mod(sunLongitude(t) - 0.0139697 * days(t) / 365.25)
    fun sun(t: Double) = eclToEqu(sunLongitude(t), 0.0, t)

    private fun moonEcl(t: Double): Pair<Double, Double> {
        val d = days(t) + 69.0 / 86400
        val l = 218.3164477 + 13.17639648 * d
        val dd = 297.8501921 + 12.19074912 * d
        val m = 357.5291092 + 0.98560028 * d
        val mp = 134.9633964 + 13.06499295 * d
        val f = 93.2720950 + 13.22935024 * d
        val lon = l + 6.2888 * sind(mp) + 1.2740 * sind(2 * dd - mp) + 0.6583 * sind(2 * dd) + 0.2136 * sind(2 * mp) -
            0.1851 * sind(m) - 0.1143 * sind(2 * f) + 0.0588 * sind(2 * dd - 2 * mp) + 0.0571 * sind(2 * dd - m - mp) +
            0.0533 * sind(2 * dd + mp) + 0.0458 * sind(2 * dd - m) - 0.0409 * sind(m - mp) - 0.0347 * sind(dd) - 0.0304 * sind(m + mp)
        val lat = 5.1281 * sind(f) + 0.2806 * sind(mp + f) + 0.2777 * sind(mp - f) + 0.1732 * sind(2 * dd - f) +
            0.0554 * sind(2 * dd - mp + f) + 0.0463 * sind(2 * dd - mp - f) + 0.0326 * sind(2 * dd + f)
        return mod(lon) to lat
    }

    fun moon(t: Double): Pair<Double, Double> { val (lon, lat) = moonEcl(t); return eclToEqu(lon, lat, t) }

    /** Phase angle (0 new, 180 full) and the lit fraction. */
    fun moonPhase(t: Double): Pair<Double, Double> {
        val (lon, lat) = moonEcl(t)
        val d = mod(lon - sunLongitude(t))
        return d to (1 - cosd(lat) * cosd(d)) / 2
    }

    fun moonName(phase: Double): String {
        val names = listOf("New moon", "Waxing crescent", "First quarter", "Waxing gibbous", "Full moon", "Waning gibbous", "Last quarter", "Waning crescent")
        for (i in 0..3) if (abs(mod(phase - i * 90 + 180) - 180) < 7) return names[i * 2]
        return names[(phase / 90).toInt() * 2 + 1]
    }

    fun distanceKm(la1: Double, lo1: Double, la2: Double, lo2: Double): Double {
        val a = sind((la2 - la1) / 2).pow(2) + cosd(la1) * cosd(la2) * sind((lo2 - lo1) / 2).pow(2)
        return 2 * 6371 * asin(min(1.0, sqrt(a)))
    }

    fun bearing(la1: Double, lo1: Double, la2: Double, lo2: Double): Double {
        val d = lo2 - lo1
        return mod(deg(atan2(sind(d) * cosd(la2), cosd(la1) * sind(la2) - sind(la1) * cosd(la2) * cosd(d))))
    }

    class Observer(val lat: Double, val lon: Double) {
        private val n = EARTH_R / sqrt(1 - E2 * sind(lat).pow(2))
        private val sinLat = sind(lat)
        private val cosLat = cosd(lat)

        fun altAz(ra: Double, dec: Double, t: Double): Pair<Double, Double> {
            val h = gmst(t) + lon - ra
            val alt = deg(asin(max(-1.0, min(1.0, sinLat * sind(dec) + cosLat * cosd(dec) * cosd(h)))))
            return alt to mod(deg(atan2(-cosd(dec) * sind(h), sind(dec) * cosLat - cosd(dec) * cosd(h) * sinLat)))
        }

        fun sunAlt(t: Double): Double { val (ra, dec) = sun(t); return altAz(ra, dec, t).first }
        fun moonAlt(t: Double): Double { val (ra, dec) = moon(t); val a = altAz(ra, dec, t).first; return a - 0.95 * cosd(a) }

        fun inertial(t: Double): DoubleArray {
            val th = gmst(t) + lon
            return doubleArrayOf(n * cosLat * cosd(th), n * cosLat * sind(th), n * (1 - E2) * sinLat)
        }

        /** Altitude, azimuth and range (km) of an inertial position. */
        fun look(pos: DoubleArray, t: Double): Triple<Double, Double, Double> {
            val o = inertial(t)
            val dx = pos[0] - o[0]; val dy = pos[1] - o[1]; val dz = pos[2] - o[2]
            val th = gmst(t) + lon
            val s = sind(th); val c = cosd(th)
            val east = -s * dx + c * dy
            val north = -sinLat * c * dx - sinLat * s * dy + cosLat * dz
            val up = cosLat * c * dx + cosLat * s * dy + sinLat * dz
            val r = sqrt(dx * dx + dy * dy + dz * dz)
            return Triple(deg(asin(up / r)), mod(deg(atan2(east, north))), r)
        }
    }

    class Night(val sunset: Double, val sunrise: Double, val darkStart: Double?, val darkEnd: Double?) {
        val middle get() = (sunset + sunrise) / 2
        val dayId get() = floor(middle / 86400).toLong()
    }

    private fun crossings(obs: Observer, start: Double, end: Double, limit: Double): List<Pair<Double, Boolean>> {
        val out = ArrayList<Pair<Double, Boolean>>()
        var pt = start
        var prev = obs.sunAlt(start) - limit
        var t = start + 600
        while (t <= end) {
            val cur = obs.sunAlt(t) - limit
            if ((prev > 0) != (cur > 0)) {
                var lo = pt; var hi = t
                while (hi - lo > 1) {
                    val mid = (lo + hi) / 2
                    if ((obs.sunAlt(mid) - limit > 0) == (prev > 0)) lo = mid else hi = mid
                }
                out.add(hi to (prev > 0))
            }
            pt = t; prev = cur; t += 600
        }
        return out
    }

    /** The night in progress at t, or the next one; null in polar summer. */
    fun nightFor(obs: Observer, t: Double): Night? {
        var set: Double? = null
        var rise: Double? = null
        for ((at, down) in crossings(obs, t - 86400, t + 2 * 86400, -0.833)) {
            if (down) set = at else if (set != null && at > t) { rise = at; break }
        }
        val sunset: Double
        val sunrise: Double
        if (set == null || rise == null || set > t + 86400) {
            if (obs.sunAlt(t) >= -0.833) return null
            sunset = if (set != null && set <= t) set else t - 43200
            sunrise = if (sunset > t - 43200) sunset + 86400 else t + 43200
        } else { sunset = set; sunrise = rise }
        val dark = crossings(obs, sunset, sunrise, -12.0)
        var ds = dark.firstOrNull { it.second }?.first
        var de = dark.lastOrNull { !it.second }?.first
        if (obs.sunAlt(sunset) < -12) ds = sunset
        if (obs.sunAlt(sunrise) < -12) de = sunrise
        if (ds == null || de == null) { ds = null; de = null }
        return Night(sunset, sunrise, ds, de)
    }
}
