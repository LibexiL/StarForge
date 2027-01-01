package com.libexil.starforge.core

/** The newest StarGazer APK on GitHub. Downloading and installing are in Updater.kt. */
object Releases {
    const val REPO = "LibexiL/StarForge"
    const val LATEST_URL = "https://api.github.com/repos/$REPO/releases/latest"

    class Release(val version: String, val notes: String, val apkUrl: String, val apkSize: Long, val sha256: String, val pageUrl: String)

    /** Null for drafts, pre-releases, releases with no APK yet, or anything unreadable. */
    fun parse(json: String): Release? {
        val o = try { Json.parse(json).obj() } catch (_: RuntimeException) { return null }
        if (o["draft"] == true || o["prerelease"] == true) return null
        val version = o["tag_name"].str().removePrefix("v")
        if (!Regex("""\d+(\.\d+)+""").matches(version)) return null
        val apk = o["assets"].arr().map { it.obj() }.firstOrNull { Regex("""Star(Forge|Gazer)-[\d.]+\.apk""").matches(it["name"].str()) } ?: return null
        val url = apk["browser_download_url"].str()
        if (listOf(REPO, "LibexiL/StarGazer").none { url.startsWith("https://github.com/$it/") }) return null
        return Release(version, o["body"].str(), url, apk["size"].num(0.0).toLong(), apk["digest"].str().let { if (it.startsWith("sha256:")) it.drop(7).lowercase() else "" }, o["html_url"].str())
    }

    fun isNewer(candidate: String, installed: String): Boolean {
        fun parts(v: String) = v.split('.').map { it.toIntOrNull() ?: 0 }
        val a = parts(candidate); val b = parts(installed)
        for (i in 0 until maxOf(a.size, b.size)) { val d = a.getOrElse(i) { 0 } - b.getOrElse(i) { 0 }; if (d != 0) return d > 0 }
        return false
    }
}
