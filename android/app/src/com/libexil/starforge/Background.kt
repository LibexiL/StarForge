package com.libexil.starforge

import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.BroadcastReceiver
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Build
import com.libexil.starforge.core.Alert
import com.libexil.starforge.core.Clock

/**
 * Alerts while the app is closed. Two parts work together: a job downloads fresh data about every half hour,
 * and an exact alarm wakes the phone at the moments that matter, such as ten minutes before a pass.
 */
object Background {
    private const val JOB = 1
    private const val LOOK = 2
    private const val CH_SKY = "sky"
    const val CH_UPDATE = "update"

    fun start(ctx: Context) {
        channels(ctx)
        val js = ctx.getSystemService(JobScheduler::class.java)
        if (js.getPendingJob(JOB) == null)
            js.schedule(JobInfo.Builder(JOB, ComponentName(ctx, RefreshJob::class.java)).setPeriodic(30 * 60_000L).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).build())
    }

    private fun channels(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CH_SKY, "Sky alerts", NotificationManager.IMPORTANCE_HIGH).apply { description = "Passes, aurora, meteors and launches you can see" })
        nm.createNotificationChannel(NotificationChannel(CH_UPDATE, "App updates", NotificationManager.IMPORTANCE_LOW))
    }

    /** Sends what's due and books the next wake-up. Returns quickly; does no downloading. */
    @Synchronized fun look(ctx: Context) {
        val st = Store.of(ctx)
        val sky = st.sky() ?: return
        val now = System.currentTimeMillis() / 1000.0
        val due = sky.due(now, st.sent().keys, Clock(sky.s.tz, true, now).at(now).hour)
        if (due.isNotEmpty() && allowed(ctx)) {
            due.forEach { notify(ctx, it) }
            st.markSent(due.map { it.key })
        }
        val at = (sky.nextLook(now) * 1000).toLong()
        val am = ctx.getSystemService(AlarmManager::class.java)
        val pi = PendingIntent.getBroadcast(ctx, LOOK, Intent(ctx, LookReceiver::class.java), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        try {
            if (Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms()) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi)
            else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi)
        } catch (_: SecurityException) { am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi) }
    }

    fun allowed(ctx: Context) = ctx.getSystemService(NotificationManager::class.java).areNotificationsEnabled()

    private fun notify(ctx: Context, a: Alert) {
        channels(ctx)
        val tab = mapOf("satellite" to 1, "aurora" to 2, "meteor" to 3, "launch" to 4)[a.kind] ?: 0
        val open = Intent(ctx, MainActivity::class.java).putExtra("tab", tab).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        val n = Notification.Builder(ctx, CH_SKY).setSmallIcon(R.drawable.ic_stat_star).setColor(0xFFFFC978.toInt()).setContentTitle(a.title).setContentText(a.body)
            .setStyle(Notification.BigTextStyle().bigText(a.body)).setAutoCancel(true).setCategory(Notification.CATEGORY_EVENT)
            .setTimeoutAfter(if (a.kind == "satellite" || a.kind == "launch") 40 * 60_000L else 8 * 3600_000L)
            .setContentIntent(PendingIntent.getActivity(ctx, 10 + tab, open, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)).build()
        ctx.getSystemService(NotificationManager::class.java).notify(a.key, 1, n)
    }
}

/** An alarm went off. It only gets a few seconds of network, so it refreshes the quick things and then looks. */
class LookReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        val done = goAsync()
        Thread {
            try { Store.of(ctx).refresh(6, listOf(Store.CLOUDS, Store.KP, Store.OVATION, Store.LAUNCHES)); Background.look(ctx) }
            catch (e: Exception) { android.util.Log.w("StarForge", "look failed", e) }
            finally { done.finish() }
        }.start()
    }
}

/** After a restart or an update, Android has forgotten our alarm. */
class StartReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        if (intent.action != Intent.ACTION_BOOT_COMPLETED && intent.action != Intent.ACTION_MY_PACKAGE_REPLACED) return
        val done = goAsync()
        Thread { try { Background.start(ctx); Background.look(ctx) } catch (e: Exception) { android.util.Log.w("StarForge", "start failed", e) } finally { done.finish() } }.start()
    }
}

class RefreshJob : JobService() {
    override fun onStartJob(params: JobParameters): Boolean {
        Thread {
            try { Store.of(this).refresh(25); Background.look(this); Updater.background(this) }
            catch (e: Exception) { android.util.Log.w("StarForge", "refresh failed", e) }
            finally { jobFinished(params, false) }
        }.start()
        return true
    }
    override fun onStopJob(params: JobParameters) = true
}
