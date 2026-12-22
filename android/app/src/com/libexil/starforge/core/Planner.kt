package com.libexil.starforge.core

import com.libexil.starforge.core.Astro.Observer
import com.libexil.starforge.core.Astro.compass
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min

/** The user's choices. Saved as JSON; the page edits the same keys. */
class Settings(m: Map<String, Any?> = emptyMap()) {
    val place = m["place"].str()
    val lat = (m["lat"] as? Number)?.toDouble()
    val lon = (m["lon"] as? Number)?.toDouble()
    val tz = m["tz"].str()
    private val src = m
    private fun int(k: String, d: Int) = (src[k] as? Number)?.toInt() ?: d
    private fun bool(k: String, d: Boolean) = src[k] as? Boolean ?: d
    val maxCloud = int("max_cloud", 35)
    val alertSatellites = bool("alert_satellites", true)
    val alertAurora = bool("alert_aurora", true)
    val alertMeteors = bool("alert_meteors", true)
    val alertLaunches = bool("alert_launches", true)
    val alertWebcasts = bool("alert_webcasts", false)
    val satelliteLead = int("satellite_lead_min", 10)
    val launchLead = int("launch_lead_min", 15)
    val minPassAlt = int("min_pass_alt", 25)
    val minMeteorRate = int("min_meteor_rate", 10)
    val minAuroraChance = int("min_aurora_chance", 30)
    val quiet = bool("quiet_enabled", false)
    val quietFrom = int("quiet_from", 0)
    val quietTo = int("quiet_to", 7)
    val clock24 = bool("clock_24h", false)
    val updateMode = m["update_mode"].str("auto")
    val scene = m["scene"].str("match")
    val motion = bool("motion", true)
    val hasPlace get() = lat != null && lon != null

    fun map(): Map<String, Any?> = linkedMapOf("place" to place, "lat" to lat, "lon" to lon, "tz" to tz, "max_cloud" to maxCloud,
        "alert_satellites" to alertSatellites, "alert_aurora" to alertAurora, "alert_meteors" to alertMeteors, "alert_launches" to alertLaunches,
        "alert_webcasts" to alertWebcasts, "satellite_lead_min" to satelliteLead, "launch_lead_min" to launchLead, "min_pass_alt" to minPassAlt,
        "min_meteor_rate" to minMeteorRate, "min_aurora_chance" to minAuroraChance, "quiet_enabled" to quiet, "quiet_from" to quietFrom,
        "quiet_to" to quietTo, "clock_24h" to clock24, "update_mode" to updateMode, "scene" to scene, "motion" to motion)

    fun with(vararg p: Pair<String, Any?>) = Settings(map() + p)
}

/** Clock, day and countdown text in the chosen place's time zone. */
class Clock(tz: String, private val h24: Boolean, private val now: Double) {
    private val zone: ZoneId = try { if (tz.isEmpty()) ZoneId.systemDefault() else ZoneId.of(tz) } catch (_: Exception) { ZoneId.systemDefault() }
    fun at(t: Double): ZonedDateTime = Instant.ofEpochSecond(floor(t).toLong()).atZone(zone)
    fun time(t: Double): String = at(t).format(DateTimeFormatter.ofPattern(if (h24) "HH:mm" else "h:mm a", Locale.US))
    fun day(t: Double): String {
        val d: LocalDate = at(t).toLocalDate(); val n = at(now).toLocalDate()
        return when (val gap = d.toEpochDay() - n.toEpochDay()) {
            0L -> "Today"; 1L -> "Tomorrow"
            else -> if (gap in 2..6) d.format(DateTimeFormatter.ofPattern("EEEE", Locale.US))
                else d.format(DateTimeFormatter.ofPattern(if (d.year == n.year) "MMM d" else "MMM d, yyyy", Locale.US))
        }
    }

    companion object {
        fun countdown(sec: Double): String {
            val s = max(0.0, sec).toLong()
            return when {
                s >= 2 * 86400 -> "${Math.rint(s / 86400.0).toLong()} days"
                s >= 3600 -> "${s / 3600}h %02dm".format(s % 3600 / 60)
                s >= 60 -> "${s / 60}m"
                else -> "under a minute"
            }
        }
    }
}

class Event(val kind: String, val id: String, val title: String, val detail: String, val start: Double, val end: Double, val peak: Double) {
    var cloud: Double? = null
    var sky = "unknown"
}

class Alert(val key: String, val title: String, val body: String, val kind: String)

/** The Kotlin twin of starforge/planner.py. */
class Sky(val s: Settings, val now: Double, val clouds: Clouds?, val kp: List<KpSlot>, val aurora: AuroraNow?, launches: List<Launch>, passes: List<Pass>) {
    val obs = Observer(s.lat!!, s.lon!!)
    val night = Astro.nightFor(obs, now)
    val kpNeeded = Aurora.kpNeeded(s.lat!!, s.lon!!)
    val moon = Astro.moonPhase(now)
    val passes = passes.filter { it.end > now && it.maxAlt >= s.minPassAlt }.sortedBy { it.start }
    val showers = Meteors.calendar(obs, now)
    val launches = launches.filter { it.net > now - 3600 }
    val events: List<Event>

    init {
        val ev = ArrayList<Event>()
        for (p in this.passes) {
            val mins = max(1, Math.rint((p.end - p.start) / 60).toInt())
            ev.add(Event("satellite", "sat-${p.sat.norad}-${floor(p.peak / 1200).toLong()}", "${p.sat.name} pass",
                "Appears ${compass(p.startAz)}, ${n0(p.maxAlt)}° high in the ${compass(p.peakAz)}, ${if (p.fades) "fades out" else "sets"} ${compass(p.endAz)} · $mins min",
                p.start, p.end, p.peak))
        }
        ev.addAll(auroraEvents())
        for (m in showers) if (m.night != null && m.rate >= 1)
            ev.add(Event("meteor", m.id, "${m.shower.name} peak",
                "Up to ${n0(m.rate)} an hour from a dark spot · ${if (!m.moonUp) "Moon down" else "${n0(m.moonLit * 100)}% Moon up"}", m.start, m.end, m.best))
        for (x in this.launches) if (x.inSight && x.exact)
            ev.add(Event("launch", "launch-${x.id}", x.name, "${x.location} · look ${compass(x.bearing)}, ${n0(x.distance!!)} km away", x.net, x.net + 600, x.net + 60))
        ev.forEach { rateSky(it) }
        events = ev.sortedBy { it.start }
    }

    val tonight get() = if (night == null) emptyList() else events.filter { it.end > now && it.start < night.sunrise + 1800 }
    val moonText get() = "${Astro.moonName(moon.first)}, ${n0(moon.second * 100)}% lit"

    private fun auroraEvents(): List<Event> {
        val out = ArrayList<Event>()
        val seen = HashSet<Long>()
        for (d in 0..3) {
            val n = Astro.nightFor(obs, now + d * 86400) ?: continue
            val a = n.darkStart ?: continue
            val b = n.darkEnd ?: continue
            if (!seen.add(n.middle.toLong())) continue
            val hits = kp.filter { it.start < b && it.start + 10800 > a && it.kp >= kpNeeded }
            if (hits.isEmpty()) continue
            val start = max(hits.first().start, a); val end = min(hits.last().start + 10800, b)
            val top = hits.maxByOrNull { it.kp }!!
            val g = Aurora.scale(top.kp)
            out.add(Event("aurora", "aurora-${n.dayId}", "Aurora possible",
                "Kp ${n1(top.kp)}${if (g.isEmpty()) "" else " ($g storm)"} forecast · you need about ${n0(kpNeeded)}", start, end, min(max(top.start + 5400, start), end)))
        }
        return out
    }

    private fun rateSky(e: Event) {
        val c = clouds ?: return
        e.cloud = if (e.kind == "satellite" || e.kind == "launch") c.at(e.peak) else {
            val best = c.clearSpells(e.start, e.end, s.maxCloud.toDouble()).maxByOrNull { it.second - it.first }
            if (best != null) c.average(best.first, best.second) else c.average(e.start, e.end)
        }
        e.sky = skyState(e.cloud)
    }

    fun skyState(c: Double?) = when { c == null -> "unknown"; c <= s.maxCloud -> "clear"; c <= min(100, s.maxCloud + 30) -> "partly"; else -> "cloudy" }

    private fun quiet(hour: Int): Boolean {
        if (!s.quiet || s.quietFrom == s.quietTo) return false
        return if (s.quietFrom < s.quietTo) hour in s.quietFrom until s.quietTo else hour >= s.quietFrom || hour < s.quietTo
    }

    /** What to alert about right now. Sky alerts only go out when the forecast says it's clear. */
    fun due(t: Double, sent: Set<String>, hour: Int): List<Alert> {
        if (quiet(hour)) return emptyList()
        val out = ArrayList<Alert>()
        fun clear(at: Double): Double? = clouds?.at(at)?.takeIf { it <= s.maxCloud }
        fun add(key: String, title: String, body: String, kind: String) { if (key !in sent) out.add(Alert(key, title, body, kind)) }
        fun left(at: Double): String { val m = Math.rint((at - t) / 60).toInt(); return if (m <= 0) "now" else "in $m min" }
        for (e in events) when (e.kind) {
            "satellite" -> if (s.alertSatellites && t >= e.start - s.satelliteLead * 60 && t < e.end - 30)
                clear(e.peak)?.let { add(e.id, "${e.title} ${left(e.start)}", "${e.detail}. ${n0(it)}% cloud.", e.kind) }
            "launch" -> if (s.alertLaunches && t >= e.start - s.launchLead * 60 && t < e.start + 120 && launches.any { it.go && "launch-${it.id}" == e.id })
                clear(e.peak)?.let { add(e.id, "Launch ${left(e.start)}: ${e.title}", "${e.detail}. ${n0(it)}% cloud.", e.kind) }
            "meteor" -> if (s.alertMeteors && t >= e.start && t < e.end - 1800 && (showers.firstOrNull { it.id == e.id }?.rate ?: 0.0) >= s.minMeteorRate)
                clear(t)?.let { add(e.id, "${e.title} and it's clear", "${e.detail}. ${n0(it)}% cloud right now.", e.kind) }
        }
        if (s.alertAurora && isDark(t)) {
            val slot = Aurora.at(kp, t)
            val chance = if (aurora != null && Math.abs(aurora.valid - t) < 5400) aurora.nearby else 0
            val strong = slot != null && slot.kp >= max(kpNeeded, 3.0)
            val c = clear(t)
            if ((chance >= s.minAuroraChance || strong) && c != null) {
                val bits = listOfNotNull(if (chance > 0) "$chance% chance within sight" else null, slot?.let { "Kp ${n1(it.kp)}" })
                add("aurora-now-${night!!.dayId}", "Aurora may be visible now",
                    "${bits.joinToString(", ")}, ${n0(c)}% cloud. Look ${if (obs.lat >= 0) "north" else "south"} from somewhere dark.", "aurora")
            }
        }
        if (s.alertWebcasts) for (x in launches) if (x.go && x.exact && t >= x.net - s.launchLead * 60 && t < x.net) {
            if (s.alertLaunches && x.inSight && out.any { it.key == "launch-${x.id}" }) continue
            add("webcast-${x.id}", "Launch in ${max(1, Math.rint((x.net - t) / 60).toInt())} min: ${x.name}",
                "${x.provider}, from ${x.location}." + if (x.inSight) "" else " Too far to see from here.", "launch")
        }
        return out
    }

    private fun isDark(t: Double) = night?.darkStart != null && t >= night.darkStart && t < night.darkEnd!!

    /** When the phone should next wake up to look. Exact for passes and launches, every half hour while something long is on. */
    fun nextLook(t: Double): Double {
        var best = t + 3 * 3600
        fun want(at: Double) { if (at > t + 5 && at < best) best = at }
        for (e in events) when (e.kind) {
            "satellite" -> if (s.alertSatellites) { want(e.start - s.satelliteLead * 60); if (t < e.start) want(e.start - 60) }
            "launch" -> if (s.alertLaunches) { want(e.start - s.launchLead * 60); if (t < e.start) want(e.start - 60) }
            "meteor" -> if (s.alertMeteors) { want(e.start); if (t >= e.start && t < e.end) want(t + 1800) }
        }
        if (s.alertWebcasts) launches.forEach { if (it.exact) want(it.net - s.launchLead * 60) }
        if (s.alertAurora && kpNeeded <= 9) { night?.darkStart?.let { want(it) }; if (isDark(t)) want(t + 1800) }
        return best
    }

    fun headline(c: Clock): Pair<String, String> {
        val n = night ?: return "No night right now" to "The Sun doesn't set here at this time of year."
        val a = max(n.sunset, now); val b = n.sunrise
        val verdict = if (clouds?.average(a, b) == null) "Waiting for the cloud forecast" else {
            val spells = clouds.clearSpells(a, b, s.maxCloud.toDouble())
            val best = spells.maxByOrNull { it.second - it.first }
            when {
                best == null -> "Clouded out tonight"
                spells.sumOf { it.second - it.first } >= 0.85 * (b - a) -> "Clear all night"
                best.first <= a + 600 -> "Clear until ${c.time(best.second)}"
                best.second >= b - 600 -> "Clear from ${c.time(best.first)}"
                else -> "Clear ${c.time(best.first)} to ${c.time(best.second)}"
            }
        }
        val on = tonight
        val good = on.filter { it.sky == "clear" }
        val count = "${on.size} event${if (on.size != 1) "s" else ""} tonight"
        return verdict to when {
            good.isNotEmpty() -> "Next up: ${good[0].title} at ${c.time(max(good[0].start, now))}" + if (good.size > 1) ", and ${good.size - 1} more" else ""
            on.isEmpty() -> "Nothing special overhead tonight"
            clouds == null -> count
            else -> "$count, but clouds may be in the way"
        }
    }

    /** Everything the page shows, with the text already written out. */
    fun state(): Map<String, Any?> {
        val c = Clock(s.tz, s.clock24, now)
        val (verdict, line) = headline(c)
        val on = tonight
        fun ev(e: Event, dated: Boolean) = mapOf("kind" to e.kind, "id" to e.id, "title" to e.title, "detail" to e.detail, "time" to c.time(e.start),
            "sub" to if (dated) c.day(e.start) else if (e.start <= now) "happening now" else "in ${Clock.countdown(e.start - now)}", "sky" to if (dated && e.cloud == null) "" else e.sky)
        val later = events.filter { e -> e.start > now && on.none { it.id == e.id } }
        val soon = (later.filter { it.kind == "satellite" && it.sky == "clear" }.take(2) + later.filter { it.kind != "satellite" }.take(4)).sortedBy { it.start }
        val ahead = events.firstOrNull { it.kind == "aurora" }
        val slot = Aurora.at(kp, now)
        val top = kp.filter { it.start + 10800 > now }.maxOfOrNull { it.kp }
        return linkedMapOf(
            "now" to now, "verdict" to verdict, "line" to line, "moon" to moonText,
            "facts" to night?.let { "Sunset ${c.time(it.sunset)}, ${if (it.darkStart != null) "dark ${c.time(it.darkStart)} to ${c.time(it.darkEnd!!)}" else "never fully dark"}, sunrise ${c.time(it.sunrise)}. $moonText." },
            "strip" to night?.let { strip(it, c) },
            "tonight" to on.map { ev(it, false) }, "soon" to soon.map { ev(it, true) },
            "passes" to passes.map { p ->
                val cl = clouds?.at(p.peak)
                mapOf("name" to p.sat.name, "time" to c.time(p.start), "day" to c.day(p.start), "sky" to skyState(cl), "cloud" to cl?.let { n0(it) },
                    "detail" to "${n0(p.maxAlt)}° high in the ${compass(p.peakAz)} · about magnitude ${n0(p.magnitude).replace("-", "−")}",
                    "where" to "Appears in the ${compass(p.startAz)} at ${c.time(p.start)}, highest at ${c.time(p.peak)}, ${if (p.fades) "fades into shadow" else "gone"} in the ${compass(p.endAz)} at ${c.time(p.end)}.",
                    "track" to p.track.map { listOf(it[1], it[2]) }, "peak" to listOf(p.maxAlt, p.peakAz), "startTime" to c.time(p.start), "peakTime" to c.time(p.peak))
            },
            "minAlt" to s.minPassAlt,
            "aurora" to mapOf(
                "head" to when {
                    ahead != null && ahead.start <= now -> "Aurora is possible right now"
                    ahead != null -> "Aurora is possible ${c.day(ahead.start).let { if (it == "Today" || it == "Tomorrow") it.lowercase() else it }} from ${c.time(ahead.start)}"
                    kp.isEmpty() -> "Waiting for NOAA's forecast"
                    else -> "No aurora expected here in the next few nights"
                },
                "sub" to (ahead?.detail ?: top?.let { "The forecast tops out at Kp ${n1(it)}." + if (kpNeeded > 9) " Your place is so far from the pole that even the biggest storms rarely reach it." else "" } ?: ""),
                "kp" to slot?.let { n1(it.kp) }, "need" to if (kpNeeded > 9) "Over 9" else n0(max(1.0, kpNeeded)), "needValue" to kpNeeded,
                "near" to aurora?.nearby, "over" to aurora?.overhead,
                "slots" to kp.filter { it.start >= now - 86400 }.let { l -> l.map { mapOf("i" to Math.rint((it.start - l[0].start) / 10800).toInt(), "kp" to it.kp, "past" to (it.start + 10800 <= now), "day" to c.day(it.start), "hour" to c.at(it.start).hour) } }),
            "meteors" to showers.map { m ->
                val seen = m.night != null && m.rate >= 1
                val at = m.night?.sunset ?: m.peak
                val tonightIsIt = m.night != null && at - now < 43200 && m.night.sunrise > now
                mapOf("name" to m.shower.name, "when" to if (tonightIsIt) "Tonight" else c.day(at), "sub" to if (tonightIsIt) "peak night" else "in ${Clock.countdown(at - now)}",
                    "rate" to if (seen) n0(m.rate) else null, "level" to if (m.rate >= 40) 2 else if (m.rate >= 10) 1 else 0,
                    "detail" to if (!seen) "Doesn't get high enough to see from here" else
                        "Best around ${c.time(m.best)}, ${if (m.moonUp) "${n0(m.moonLit * 100)}% Moon in the sky" else "no Moon in the way"} · ${m.shower.speed} km/s · from ${m.shower.parent}")
            },
            "launches" to launches.map { x ->
                val cl = if (x.inSight) clouds?.at(x.net) else null
                mapOf("name" to x.name, "day" to c.day(x.net), "time" to if (x.exact) c.time(x.net) else "", "go" to x.go, "status" to x.status,
                    "sub" to if (!x.exact) "time not set" else if (x.net > now) "${Clock.countdown(x.net - now)} to go" else "lifting off",
                    "inSight" to x.inSight, "sky" to skyState(cl), "cloud" to cl?.let { n0(it) },
                    "detail" to "${x.provider} · ${x.location}" + (x.distance?.let { " · ${"%,d".format(Locale.US, Math.rint(it).toLong())} km ${compass(x.bearing)}" } ?: ""))
            })
    }

    private fun strip(n: Astro.Night, c: Clock): Map<String, Any?> {
        val a = n.sunset - 2400; val b = n.sunrise + 2400
        fun x(t: Double) = (t - a) / (b - a)
        val steps = 96
        val hours = ArrayList<List<Any>>()
        var t = Math.ceil(a / 3600) * 3600
        while (t < b) { val z = c.at(t); if (z.minute == 0) hours.add(listOf(x(t), z.hour, if (s.clock24) "%02d".format(z.hour) else c.time(t).replace(":00", ""))); t += 3600 }
        return mapOf("sun" to (0..40).map { obs.sunAlt(a + (b - a) * it / 40) }, "moon" to (0..steps).map { obs.moonAlt(a + (b - a) * it / steps) },
            "clouds" to clouds?.let { cl -> (0..steps).map { cl.at(a + (b - a) * it / steps) } }, "now" to x(now), "lit" to moon.second,
            "waxing" to ((moon.first < 180) == (obs.lat >= 0)), "hours" to hours,
            "events" to events.filter { it.end > a && it.start < b }.map { mapOf("kind" to it.kind, "a" to x(it.start), "b" to x(it.end), "sky" to it.sky) })
    }

    companion object {
        /** Rounds the way Python's format does (half to even), so both apps say the same. */
        fun n0(v: Double): String = java.math.BigDecimal(v).setScale(0, java.math.RoundingMode.HALF_EVEN).toPlainString().let { if (it == "-0") "0" else it }
        fun n1(v: Double): String = java.math.BigDecimal(v).setScale(1, java.math.RoundingMode.HALF_EVEN).toPlainString()
    }
}
