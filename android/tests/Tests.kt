package com.libexil.starforge.tests

import com.libexil.starforge.core.*
import java.io.File
import kotlin.math.abs
import kotlin.system.exitProcess

/** Checks the Android core against answers from the Windows app (tests/make_vectors.py), then writes a sample page state. */
private var checks = 0
private val fails = ArrayList<String>()
private fun near(what: String, a: Double, b: Double, tol: Double) { checks++; if (!(abs(a - b) <= tol)) fails.add("$what: $a, expected $b") }
private fun same(what: String, a: Any?, b: Any?) { checks++; if (a != b) fails.add("$what: <$a>, expected <$b>") }

private fun ovation(now: Double, chance: Int): String {
    val stamp = java.time.Instant.ofEpochSecond(now.toLong()).toString()
    val sb = StringBuilder("{\"Observation Time\": \"$stamp\", \"Forecast Time\": \"$stamp\", \"Data Format\": \"[Longitude, Latitude, Aurora]\", \"coordinates\": [")
    for (lo in 0..359) for (la in -90..90) { if (lo + la > -90) sb.append(", "); sb.append("[$lo, $la, ${if (la >= 46) chance else 0}]") }
    return sb.append("], \"type\": \"MultiPoint\"}").toString()
}

fun main(args: Array<String>) {
    val fixtureNow = 1797895800.0
    for (c in Json.parse(File(args[0]).readText()).arr().map { it.obj() }) {
        val name = c["name"].str(); val now = c["now"].num()
        val s = Settings(c["settings"].obj())
        val obs = Astro.Observer(s.lat!!, s.lon!!)
        val tles = c["tles"].obj()
        val passes = Satellites.ALL.flatMap { Satellites.passes(it, Sgp4.parseTle(tles[it.norad.toString()].str()), obs, now) }
        val sky = Sky(s, now, Clouds.parse(c["clouds"]), Aurora.parseKp(c["kp"]), Aurora.parseOvation(ovation(fixtureNow + 1800, c["chance"].num().toInt()), s.lat!!, s.lon!!),
            Launches.parse(c["launches"], obs), passes)
        val n = c["night"].arr(); val k = sky.night
        same("$name has night", k != null, n.isNotEmpty())
        if (k != null) listOf(k.sunset, k.sunrise, k.darkStart, k.darkEnd).forEachIndexed { i, v -> if (v == null || n[i] == null) same("$name night $i", v, n[i]) else near("$name night $i", v, n[i].num(), 1.0) }
        near("$name moon", sky.moon.second, c["moon"].arr()[1].num(), 1e-6)
        near("$name kp needed", sky.kpNeeded, c["kp_needed"].num(), 1e-9)
        same("$name kp now", Aurora.at(sky.kp, now)?.kp, (c["kp_now"] as? Number)?.toDouble())
        same("$name nearby", sky.aurora!!.nearby, c["nearby"].num().toInt())
        same("$name overhead", sky.aurora!!.overhead, c["overhead"].num().toInt())
        val h = sky.headline(Clock(s.tz, false, now))
        same("$name verdict", h.first, c["headline"].arr()[0]); same("$name line", h.second, c["headline"].arr()[1])
        val p = c["passes"].arr().map { it.arr() }
        same("$name pass count", sky.passes.size, p.size)
        sky.passes.zip(p).forEach { (a, b) ->
            same("$name sat", a.sat.norad, b[0].num().toInt())
            near("$name pass start", a.start, b[1].num(), 1.0); near("$name pass end", a.end, b[2].num(), 1.0)
            near("$name pass alt", a.maxAlt, b[3].num(), 0.02); near("$name pass az", a.peakAz, b[4].num(), 0.1); near("$name pass mag", a.magnitude, b[5].num(), 0.01)
        }
        val e = c["events"].arr().map { it.arr() }
        same("$name event ids", sky.events.map { it.id }, e.map { it[0] })
        sky.events.zip(e).forEach { (a, b) -> same("$name title", a.title, b[1]); same("$name detail", a.detail, b[2]); near("$name start", a.start, b[3].num(), 1.0); near("$name end", a.end, b[4].num(), 1.0); same("$name ${a.id} sky", a.sky, b[5]) }
        val sent = HashSet<String>(); val got = ArrayList<List<Any>>()
        var i = 0
        while (i < 86400) { for (a in sky.due(now + i, sent, 12)) { sent.add(a.key); got.add(listOf(now + i, a.key, a.title, a.body)) }; i += 420 }
        same("$name alerts", got, c["alerts"].arr().map { a -> val o = a.obj(); listOf(o["t"].num(), o["key"].str(), o["title"].str(), o["body"].str()) })
        // Waking only when nextLook says must catch the same passes and launches.
        val woke = HashSet<String>(); var t = now
        while (t < now + 86400) { sky.due(t, woke, 12).forEach { woke.add(it.key) }; val next = sky.nextLook(t); checks++; if (next <= t) { fails.add("$name nextLook went backwards"); break }; t = next }
        same("$name alerts found by waking", woke.filter { !it.startsWith("aurora") && !it.startsWith("meteor") }.sorted(), sent.filter { !it.startsWith("aurora") && !it.startsWith("meteor") }.sorted())
        same("$name aurora alert by waking", woke.any { it.startsWith("aurora") }, sent.any { it.startsWith("aurora") })
        val text = toJson(sky.state()); same("$name state survives a round trip", toJson(Json.parse(text)), toJson(Json.parse(toJson(Json.parse(text)))))
        val map = SkyMap.build(sky, Satellites.ALL.map { it to Sgp4.parseTle(tles[it.norad.toString()].str()) }, now)
        same("$name map reads back", Json.parse(toJson(map)).obj()["stars"].arr().size, SkyMap.STARS.size)
        if (name == "New Jersey") {
            File(args[1] + ".map").writeText(toJson(map))
            val p0 = sky.passes.first()
            near("live position matches the pass", Satellites.live(Sgp4.parseTle(tles[p0.sat.norad.toString()].str()), obs, p0.peak, 5.0, 5.0)[0].alt, p0.maxAlt, 0.01)
        }
        if (name == "New Jersey") File(args[1]).writeText(toJson(mapOf("settings" to s.map(), "sky" to sky.state(), "status" to "Updated 6:30 PM", "version" to "0.1.0", "update" to null)))
    }
    // Planets and stars against PyEphem
    val here = Astro.Observer(40.36, -74.59)
    for (r in Json.parse(File(args[2]).readText()).arr().map { it.obj() }) {
        val t = r["now"].num()
        val found = SkyMap.planets(t).associate { it.first to here.altAz(it.second, it.third, t) } + SkyMap.STARS.associate { s -> s.name to SkyMap.starOfDate(s, t).let { here.altAz(it.first, it.second, t) } }
        for ((n, v) in r["at"].obj()) {
            near("$n altitude", found.getValue(n).first, v.arr()[0].num(), 0.1)
            near("$n azimuth", (Astro.mod(found.getValue(n).second - v.arr()[1].num() + 180) - 180) * Astro.cosd(v.arr()[0].num()), 0.0, 0.1)
        }
    }
    val url = "https://github.com/LibexiL/StarForge/releases/download/v1.2.0/StarForge-1.2.0.apk"
    fun rel(tag: String = "v1.2.0", u: String = url, extra: String = "") = Releases.parse("""{"tag_name":"$tag"$extra,"assets":[{"name":"StarForge-Setup-v1.2.0.exe"},{"name":"StarForge-1.2.0.apk","size":5,"digest":"sha256:AB","browser_download_url":"$u"}]}""")
    same("release", rel()?.version, "1.2.0"); same("digest", rel()?.sha256, "ab")
    same("prerelease", rel(extra = ",\"prerelease\":true"), null); same("other host", rel(u = "https://example.com/StarForge-1.2.0.apk"), null); same("odd tag", rel("latest"), null)
    same("newer", Releases.isNewer("0.10.0", "0.9.9"), true); same("equal", Releases.isNewer("1.0", "1.0.0"), false)
    same("bad orbit", try { Sgp4.parseTle("No GP data found"); "ok" } catch (_: IllegalArgumentException) { "refused" }, "refused")
    fails.take(25).forEach { println("FAIL  $it") }
    println("$checks checks, ${fails.size} failed")
    if (fails.isNotEmpty()) exitProcess(1)
}
