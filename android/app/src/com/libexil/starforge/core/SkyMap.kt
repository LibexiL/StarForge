package com.libexil.starforge.core

import com.libexil.starforge.core.Astro.compass
import com.libexil.starforge.core.Astro.cosd
import com.libexil.starforge.core.Astro.sind
import kotlin.math.abs
import kotlin.math.asin
import kotlin.math.atan2
import kotlin.math.sqrt

/** What Point mode draws: everything worth pointing a phone at, and where it is right now. */
object SkyMap {
    class Star(val name: String, val ra: Double, val dec: Double, val mag: Double, val named: Boolean)

    /** Bright stars, J2000, in degrees. The unnamed ones are only there for the shapes. */
    val STARS = listOf(
        Star("Sirius", 101.287, -16.716, -1.4, true),
        Star("Canopus", 95.988, -52.696, -0.6, true),
        Star("Arcturus", 213.915, 19.182, -0.1, true),
        Star("Rigil Kentaurus", 219.902, -60.834, -0.0, true),
        Star("Vega", 279.235, 38.784, 0.0, true),
        Star("Capella", 79.172, 45.998, 0.1, true),
        Star("Rigel", 78.634, -8.202, 0.2, true),
        Star("Procyon", 114.825, 5.225, 0.4, true),
        Star("Achernar", 24.429, -57.237, 0.5, true),
        Star("Betelgeuse", 88.793, 7.407, 0.5, true),
        Star("Hadar", 210.956, -60.373, 0.6, true),
        Star("Altair", 297.696, 8.868, 0.8, true),
        Star("Acrux", 186.650, -63.099, 0.8, true),
        Star("Aldebaran", 68.980, 16.509, 0.9, true),
        Star("Spica", 201.298, -11.161, 1.0, true),
        Star("Antares", 247.352, -26.432, 1.1, true),
        Star("Pollux", 116.329, 28.026, 1.2, true),
        Star("Fomalhaut", 344.413, -29.622, 1.2, true),
        Star("Deneb", 310.358, 45.280, 1.2, true),
        Star("Mimosa", 191.930, -59.689, 1.2, false),
        Star("Regulus", 152.093, 11.967, 1.4, true),
        Star("Adhara", 104.656, -28.972, 1.5, false),
        Star("Castor", 113.649, 31.888, 1.6, true),
        Star("Gacrux", 187.791, -57.113, 1.6, false),
        Star("Shaula", 263.402, -37.104, 1.6, false),
        Star("Bellatrix", 81.283, 6.350, 1.6, true),
        Star("Elnath", 81.573, 28.607, 1.6, true),
        Star("Miaplacidus", 138.300, -69.717, 1.7, false),
        Star("Alnilam", 84.053, -1.202, 1.7, false),
        Star("Alnair", 332.058, -46.961, 1.7, false),
        Star("Alnitak", 85.190, -1.943, 1.7, false),
        Star("Alioth", 193.507, 55.960, 1.8, false),
        Star("Kaus Australis", 276.043, -34.385, 1.8, false),
        Star("Mirfak", 51.081, 49.861, 1.8, false),
        Star("Dubhe", 165.932, 61.751, 1.8, false),
        Star("Wezen", 107.098, -26.393, 1.8, false),
        Star("Alkaid", 206.885, 49.313, 1.9, false),
        Star("Avior", 125.628, -59.509, 1.9, false),
        Star("Menkalinan", 89.882, 44.947, 1.9, false),
        Star("Atria", 252.166, -69.028, 1.9, false),
        Star("Alhena", 99.428, 16.399, 1.9, false),
        Star("Peacock", 306.412, -56.735, 1.9, false),
        Star("Polaris", 37.955, 89.264, 2.0, true),
        Star("Mirzam", 95.675, -17.956, 2.0, false),
        Star("Alphard", 141.897, -8.659, 2.0, true),
        Star("Algieba", 154.993, 19.841, 2.0, false),
        Star("Hamal", 31.793, 23.462, 2.0, true),
        Star("Diphda", 10.897, -17.987, 2.0, false),
        Star("Nunki", 283.816, -26.297, 2.0, false),
        Star("Menkent", 211.671, -36.370, 2.1, false),
        Star("Alpheratz", 2.097, 29.090, 2.1, false),
        Star("Kochab", 222.676, 74.156, 2.1, false),
        Star("Mirach", 17.433, 35.621, 2.1, true),
        Star("Saiph", 86.939, -9.670, 2.1, false),
        Star("Rasalhague", 263.734, 12.560, 2.1, false),
        Star("Algol", 47.042, 40.956, 2.1, true),
        Star("Almach", 30.975, 42.330, 2.1, false),
        Star("Denebola", 177.265, 14.572, 2.1, true),
        Star("Sadr", 305.557, 40.257, 2.2, false),
        Star("Naos", 120.896, -40.003, 2.2, false),
        Star("Alphecca", 233.672, 26.715, 2.2, false),
        Star("Mizar", 200.981, 54.925, 2.2, false),
        Star("Suhail", 136.999, -43.433, 2.2, false),
        Star("Eltanin", 269.152, 51.489, 2.2, false),
        Star("Schedar", 10.127, 56.537, 2.2, false),
        Star("Mintaka", 83.002, -0.299, 2.2, false),
        Star("Caph", 2.295, 59.150, 2.3, false),
        Star("Merak", 165.460, 56.382, 2.3, false),
        Star("Izar", 221.247, 27.074, 2.4, false),
        Star("Enif", 326.046, 9.875, 2.4, false),
        Star("Ankaa", 6.571, -42.306, 2.4, false),
        Star("Navi", 14.177, 60.717, 2.4, false),
        Star("Phecda", 178.458, 53.695, 2.4, false),
        Star("Aljanah", 311.553, 33.970, 2.5, false),
        Star("Ruchbah", 21.454, 60.235, 2.7, false),
        Star("Fawaris", 296.244, 45.131, 2.9, false),
        Star("Albireo", 292.680, 27.960, 3.1, false),
        Star("Megrez", 183.857, 57.032, 3.3, false),
        Star("Segin", 28.599, 63.670, 3.4, false),
    )

    private val SHAPES = listOf(
        "Orion" to "Betelgeuse Bellatrix Mintaka Alnilam Alnitak Betelgeuse|Alnitak Saiph Rigel Mintaka",
        "Big Dipper" to "Alkaid Mizar Alioth Megrez Phecda Merak Dubhe Megrez",
        "Cassiopeia" to "Caph Schedar Navi Ruchbah Segin",
        "Cygnus" to "Deneb Sadr Albireo|Aljanah Sadr Fawaris",
        "Andromeda" to "Alpheratz Mirach Almach",
        "Southern Cross" to "Acrux Gacrux")

    // Approximate orbits for 1800-2050 (E. M. Standish, JPL): value, then change per century.
    private class Orbit(val name: String, val a: Double, val a1: Double, val e: Double, val e1: Double, val i: Double, val i1: Double,
                        val l: Double, val l1: Double, val w: Double, val w1: Double, val n: Double, val n1: Double)
    private val EARTH = Orbit("Earth", 1.00000261, 0.00000562, 0.01671123, -0.00004392, -0.00001531, -0.01294668, 100.46457166, 35999.37244981, 102.93768193, 0.32327364, 0.0, 0.0)
    private val PLANETS = listOf(
        Orbit("Mercury", 0.38709927, 0.00000037, 0.20563593, 0.00001906, 7.00497902, -0.00594749, 252.25032350, 149472.67411175, 77.45779628, 0.16047689, 48.33076593, -0.12534081),
        Orbit("Venus", 0.72333566, 0.00000390, 0.00677672, -0.00004107, 3.39467605, -0.00078890, 181.97909950, 58517.81538729, 131.60246718, 0.00268329, 76.67984255, -0.27769418),
        Orbit("Mars", 1.52371034, 0.00001847, 0.09339410, 0.00007882, 1.84969142, -0.00813131, -4.55343205, 19140.30268499, -23.94362959, 0.44441088, 49.55953891, -0.29257343),
        Orbit("Jupiter", 5.20288700, -0.00011607, 0.04838624, -0.00013253, 1.30439695, -0.00183714, 34.39644051, 3034.74612775, 14.72847983, 0.21252668, 100.47390909, 0.20469106),
        Orbit("Saturn", 9.53667594, -0.00125060, 0.05386179, -0.00050991, 2.48599187, 0.00193609, 49.95424423, 1222.49362201, 92.59887831, -0.41897216, 113.66242448, -0.28867794))

    private fun place(o: Orbit, t: Double): DoubleArray {
        val c = Astro.days(t) / 36525
        val a = o.a + o.a1 * c; val e = o.e + o.e1 * c; val i = o.i + o.i1 * c; val w = o.w + o.w1 * c; val n = o.n + o.n1 * c
        val m = Astro.mod(o.l + o.l1 * c - w + 180) - 180
        var ea = m + Astro.deg(e) * sind(m)
        repeat(8) { ea += (m - (ea - Astro.deg(e) * sind(ea))) / (1 - e * cosd(ea)) }
        val x = a * (cosd(ea) - e); val y = a * sqrt(1 - e * e) * sind(ea)
        val cp = cosd(w - n); val sp = sind(w - n); val cn = cosd(n); val sn = sind(n); val ci = cosd(i); val si = sind(i)
        return doubleArrayOf((cp * cn - sp * sn * ci) * x + (-sp * cn - cp * sn * ci) * y, (cp * sn + sp * cn * ci) * x + (-sp * sn + cp * cn * ci) * y, sp * si * x + cp * si * y)
    }

    /** Ecliptic J2000 to right ascension and declination of date. */
    private fun ofDate(lon: Double, lat: Double, t: Double) = Astro.eclToEqu(lon + 0.0139697 * Astro.days(t) / 365.25, lat, t)

    fun planets(t: Double): List<Triple<String, Double, Double>> {
        val e = place(EARTH, t)
        return PLANETS.map { o ->
            var p = place(o, t)
            repeat(2) { val q = p; p = place(o, t - 499.005 * sqrt((0..2).sumOf { (q[it] - e[it]) * (q[it] - e[it]) })) } // light takes a while
            val x = p[0] - e[0]; val y = p[1] - e[1]; val z = p[2] - e[2]
            val (ra, dec) = ofDate(Astro.deg(atan2(y, x)), Astro.deg(atan2(z, sqrt(x * x + y * y))), t)
            Triple(o.name, ra, dec)
        }
    }

    fun starOfDate(s: Star, t: Double): Pair<Double, Double> {
        val e = 23.4393
        val lon = Astro.deg(atan2(sind(s.ra) * cosd(e) + Math.tan(Astro.rad(s.dec)) * sind(e), cosd(s.ra)))
        return ofDate(lon, Astro.deg(asin(sind(s.dec) * cosd(e) - cosd(s.dec) * sind(e) * sind(s.ra))), t)
    }

    private fun up(alt: Double) = when { alt > 60 -> "nearly overhead"; alt > 25 -> "high up"; alt > 8 -> "partway up"; alt > 0 -> "low on the horizon"; else -> "below the horizon" }
    private fun day(c: Clock, t: Double) = c.day(t).let { if (it == "Today" || it == "Tomorrow") it.lowercase() else it }
    private fun thing(id: String, kind: String, name: String, alt: Double, az: Double, detail: String, extra: Map<String, Any?> = emptyMap()): Map<String, Any?> =
        linkedMapOf<String, Any?>("id" to id, "kind" to kind, "name" to name, "alt" to alt, "az" to az, "detail" to detail) + extra

    fun build(sky: Sky, tles: List<Pair<SatInfo, Pair<String, String>>>, now: Double): Map<String, Any?> {
        val obs = sky.obs
        val c = Clock(sky.s.tz, sky.s.clock24, now)
        val out = ArrayList<Map<String, Any?>>()
        val dark = obs.sunAlt(now) < -5
        for ((info, tle) in tles) {
            val live = Satellites.live(tle, obs, now, 180.0, 5.0)
            if (live.size < 2) continue
            val here = live[0]
            val state = when {
                here.alt < 0 -> "Below the horizon, on the other side of the ground"
                !here.lit -> "Up there, but in the Earth's shadow"
                !dark -> "Up there, but the sky is too bright"
                else -> "Visible right now"
            }
            val next = sky.passes.firstOrNull { it.sat.norad == info.norad && it.start > now }
            out.add(thing("sat-${info.norad}", "satellite", info.name, here.alt, here.az, state + (next?.let { ". Next pass ${day(c, it.start)} at ${c.time(it.start)}" } ?: ""),
                mapOf("path" to live.map { listOf(it.alt, it.az) }, "step" to 5)))
        }
        sky.passes.firstOrNull { it.end > now }?.let { p ->
            out.add(thing("pass", "satellite", "${p.sat.name} pass", p.track[0][1], p.startAz,
                if (p.start > now) "It appears here ${day(c, p.start)} at ${c.time(p.start)} and follows the dotted line" else "Happening now, along the dotted line",
                mapOf("track" to p.track.filterIndexed { i, _ -> i % 2 == 0 || i == p.track.size - 1 }.map { listOf(it[1], it[2]) }, "from" to c.time(p.start), "to" to c.time(p.end))))
        }
        val (mra, mdec) = Astro.moon(now)
        val moonAlt = obs.moonAlt(now)
        out.add(thing("moon", "moon", "Moon", moonAlt, obs.altAz(mra, mdec, now).second, "${sky.moonText}, ${up(moonAlt)}"))
        val (sra, sdec) = Astro.sun(now)
        val sun = obs.altAz(sra, sdec, now)
        out.add(thing("sun", "sun", "Sun", sun.first, sun.second, if (sun.first > 0) "Never look straight at it" else "Below the horizon"))
        for ((name, ra, dec) in planets(now)) { val (alt, az) = obs.altAz(ra, dec, now); out.add(thing(name.lowercase(), "planet", name, alt, az, "Planet, ${up(alt)}")) }
        for (m in sky.showers) if (m.night != null && m.rate >= 1 && abs(m.peak - now) < 3 * 86400) {
            val (alt, az) = obs.altAz(m.shower.ra, m.shower.dec, now)
            out.add(thing("meteor", "meteor", m.shower.name, alt, az, "Meteors fan out from here, up to ${Sky.n0(m.rate)} an hour. It's ${up(alt)}"))
        }
        if (sky.kpNeeded <= 9) {
            val north = obs.lat >= 0
            val ahead = sky.events.any { it.kind == "aurora" && it.start < now + 86400 }
            out.add(thing("aurora", "aurora", "Aurora side", 8.0, Astro.bearing(obs.lat, obs.lon, if (north) 80.8 else -80.8, if (north) -72.8 else 107.2),
                if (ahead) "Aurora is possible in the next day. Watch this side first" else "None expected soon. When there is some, it shows on this side first"))
        }
        for (x in sky.launches) if (x.inSight && x.exact && x.net < now + 86400)
            out.add(thing("launch-${x.id}", "launch", x.name, 3.0, x.bearing, "Lifts off ${day(c, x.net)} at ${c.time(x.net)}, ${Sky.n0(x.distance!!)} km that way"))
        val at = HashMap<String, Pair<Double, Double>>()
        val stars = STARS.map { s -> val (ra, dec) = starOfDate(s, now); val p = obs.altAz(ra, dec, now); at[s.name] = p; listOf(if (s.named) s.name else "", p.first, p.second, s.mag) }
        val shapes = SHAPES.map { (name, text) -> mapOf("name" to name, "lines" to text.split('|').map { l -> l.split(' ').map { n -> at.getValue(n).let { listOf(it.first, it.second) } } }) }
        return mapOf("at" to now, "things" to out, "stars" to stars, "shapes" to shapes, "clouds" to sky.clouds?.at(now)?.let { Sky.n0(it) }, "sunAlt" to sun.first)
    }
}
