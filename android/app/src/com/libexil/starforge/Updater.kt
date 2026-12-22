package com.libexil.starforge

import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Build
import com.libexil.starforge.core.Releases
import java.io.File
import java.io.IOException
import java.security.MessageDigest

/**
 * Updates from StarForge's GitHub releases. The APK is checked against the SHA-256 GitHub publishes, and Android itself
 * refuses one signed by anyone else. The first update needs a tap; after that, Android 12 and newer can install them silently.
 */
object Updater {
    private const val DAY = 86400_000L
    @Volatile var visible = false         // the app is on screen, so don't restart it under the user
    @Volatile var state: Map<String, Any?>? = null
        private set
    @Volatile private var busy = false
    @Volatile var onChange: (() -> Unit)? = null
    private fun set(m: Map<String, Any?>?) { state = m; onChange?.invoke() }

    fun version(ctx: Context): String = ctx.packageManager.getPackageInfo(ctx.packageName, 0).versionName ?: "0"
    private fun file(ctx: Context, v: String) = File(File(ctx.cacheDir, "update").apply { mkdirs() }, "StarForge-$v.apk")

    /** From the half-hourly job: at most a few checks a day. */
    fun background(ctx: Context) {
        val st = Store.of(ctx)
        val mode = st.settings.updateMode
        if (mode == "off" || busy || System.currentTimeMillis() - st.long("updateCheck") < DAY / 4) return
        val rel = try { find(ctx) } catch (_: Exception) { return } ?: return
        if (mode == "auto" && !visible && st.long("tried-${rel.version}") < 2) {
            try { val f = download(ctx, rel); if (!visible && ctx.packageManager.canRequestPackageInstalls()) { st.put("tried-${rel.version}", st.long("tried-${rel.version}") + 1); install(ctx, f); return } }
            catch (_: Exception) {}
        }
        if (st.text("toldAbout") != rel.version) { st.put("toldAbout", rel.version); tell(ctx, "StarForge ${rel.version} is ready", "Tap to update.", null) }
    }

    private fun find(ctx: Context): Releases.Release? {
        val rel = Releases.parse(Store.get(Releases.LATEST_URL, 15_000, "application/vnd.github+json"))
        Store.of(ctx).put("updateCheck", System.currentTimeMillis())
        if (rel == null || !Releases.isNewer(rel.version, version(ctx))) { set(null); return null }
        set(mapOf("version" to rel.version, "notes" to rel.notes, "stage" to "found"))
        return rel
    }

    /** From the app: check now. `manual` also reports "nothing new" and problems. */
    fun check(ctx: Context, manual: Boolean, say: (String) -> Unit) {
        if (busy) return
        if (!manual && (Store.of(ctx).settings.updateMode == "off" || (state == null && System.currentTimeMillis() - Store.of(ctx).long("updateCheck") < DAY / 4))) return
        Thread {
            try { if (find(ctx) == null && manual) say("StarForge ${version(ctx)} is the newest version") }
            catch (e: Exception) { if (manual) say(if (e.message?.contains("404") == true) "No updates have been published yet" else "Couldn't check for updates: ${e.message}") }
        }.start()
    }

    fun updateNow(ctx: Context, say: (String) -> Unit) {
        if (busy) return
        Thread {
            try { val rel = find(ctx) ?: return@Thread say("You already have the newest version"); val f = download(ctx, rel); install(ctx, f) }
            catch (e: Exception) { state?.let { set(it + ("stage" to "found")) }; say("The update didn't work: ${e.message}") }
        }.start()
    }

    private fun sha(f: File): String {
        val md = MessageDigest.getInstance("SHA-256")
        f.inputStream().use { i -> val b = ByteArray(65536); while (true) { val n = i.read(b); if (n < 0) break; md.update(b, 0, n) } }
        return md.digest().joinToString("") { "%02x".format(it) }
    }

    private fun download(ctx: Context, rel: Releases.Release): File {
        if (rel.sha256.isEmpty()) throw IOException("GitHub has no checksum for it")
        busy = true
        try {
            val out = file(ctx, rel.version)
            if (out.exists() && sha(out) == rel.sha256) return out
            out.parentFile?.listFiles()?.forEach { it.delete() }
            val part = File(out.path + ".part")
            val c = Store.open(rel.apkUrl, 30_000, "application/octet-stream")
            var got = 0L; var shown = 0L
            c.inputStream.use { i -> part.outputStream().use { o ->
                val b = ByteArray(65536)
                while (true) {
                    val n = i.read(b); if (n < 0) break
                    o.write(b, 0, n); got += n
                    if (got - shown > 200_000) { shown = got; state?.let { set(it + mapOf("stage" to "downloading", "progress" to if (rel.apkSize > 0) got * 100 / rel.apkSize else 0)) } }
                }
            } }
            c.disconnect()
            if (sha(part) != rel.sha256) { part.delete(); throw IOException("the download didn't match its checksum") }
            if (!part.renameTo(out)) throw IOException("couldn't save the download")
            return out
        } finally { busy = false }
    }

    private fun install(ctx: Context, f: File) {
        state?.let { set(it + ("stage" to "installing")) }
        val pi = ctx.packageManager.packageInstaller
        pi.mySessions.forEach { try { pi.abandonSession(it.sessionId) } catch (_: Exception) {} }
        val p = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
        p.setAppPackageName(ctx.packageName)
        p.setSize(f.length())
        if (Build.VERSION.SDK_INT >= 31) p.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED)
        val id = pi.createSession(p)
        pi.openSession(id).use { s ->
            f.inputStream().use { i -> s.openWrite("base.apk", 0, f.length()).use { o -> i.copyTo(o); s.fsync(o) } }
            // Android fills in the result, so this one has to be mutable. It names our own receiver.
            val flags = PendingIntent.FLAG_UPDATE_CURRENT or if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0
            s.commit(PendingIntent.getBroadcast(ctx, id, Intent(ctx, InstallReceiver::class.java), flags).intentSender)
        }
    }

    fun result(ctx: Context, intent: Intent) {
        when (intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
            PackageInstaller.STATUS_SUCCESS -> set(null)
            PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                @Suppress("DEPRECATION") val ask = intent.getParcelableExtra<Intent>(Intent.EXTRA_INTENT) ?: return
                ask.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                state?.let { set(it + ("stage" to "found")) }
                if (visible) try { ctx.startActivity(ask); return } catch (_: Exception) {}
                tell(ctx, "StarForge ${state?.get("version") ?: "update"} is ready", "Tap to install it.", ask)
            }
            PackageInstaller.STATUS_FAILURE_ABORTED -> state?.let { set(it + ("stage" to "found")) }
            else -> { state?.let { set(it + mapOf("stage" to "found", "problem" to (intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE) ?: "Android refused the update"))) } }
        }
    }

    private fun tell(ctx: Context, title: String, body: String, go: Intent?) {
        Background.start(ctx)
        val open = go ?: Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        val n = Notification.Builder(ctx, Background.CH_UPDATE).setSmallIcon(R.drawable.ic_stat_star).setColor(0xFFFFC978.toInt()).setContentTitle(title).setContentText(body).setAutoCancel(true)
            .setContentIntent(PendingIntent.getActivity(ctx, 30, open, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)).build()
        ctx.getSystemService(NotificationManager::class.java).notify("update", 2, n)
    }
}

class InstallReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) = Updater.result(ctx, intent)
}
