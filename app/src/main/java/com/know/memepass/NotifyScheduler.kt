package com.know.memepass

import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import java.util.Calendar

/** 매일 08:30 · 19:00 (기기 시간 기준) 알림 예약 */
object NotifyScheduler {

    const val CHANNEL_ID = "memepass_daily"
    const val NEW_MEME_CHANNEL_ID = "memepass_new_meme"
    const val ACTION_FIRE = "com.know.memepass.action.DAILY_NOTIFY"
    const val EXTRA_SLOT = "slot"

    /** 08:30 = 510분, 19:00 = 1140분 */
    val SLOTS = intArrayOf(8 * 60 + 30, 19 * 60)

    fun ensureChannel(ctx: Context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            if (nm.getNotificationChannel(CHANNEL_ID) == null) {
                val ch = NotificationChannel(
                    CHANNEL_ID,
                    ctx.getString(R.string.notify_channel_name),
                    NotificationManager.IMPORTANCE_DEFAULT
                )
                ch.description = ctx.getString(R.string.notify_channel_desc)
                ch.lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
                nm.createNotificationChannel(ch)
            }
        }
    }

    fun scheduleAll(ctx: Context) {
        ensureChannel(ctx)
        for (slot in SLOTS) schedule(ctx, slot)
    }

    /** 새 밈 알림 전용 채널 (2시간마다 백그라운드 확인) */
    fun ensureNewMemeChannel(ctx: Context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            if (nm.getNotificationChannel(NEW_MEME_CHANNEL_ID) == null) {
                val ch = NotificationChannel(
                    NEW_MEME_CHANNEL_ID,
                    ctx.getString(R.string.new_meme_channel_name),
                    NotificationManager.IMPORTANCE_HIGH
                )
                ch.description = ctx.getString(R.string.new_meme_channel_desc)
                ch.lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
                nm.createNotificationChannel(ch)
            }
        }
    }

    fun schedule(ctx: Context, slotMinutes: Int) {
        val am = ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        val at = nextTrigger(slotMinutes)
        val pi = pending(ctx, slotMinutes)
        try {
            val exact = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                am.canScheduleExactAlarms()
            } else {
                true
            }
            if (exact) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                    am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi)
                } else {
                    am.setExact(AlarmManager.RTC_WAKEUP, at, pi)
                }
            } else {
                // 정확 알람을 못 쓰는 기기에서는 조금 늦게라도 반드시 울리게
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                    am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi)
                } else {
                    am.set(AlarmManager.RTC_WAKEUP, at, pi)
                }
            }
        } catch (_: SecurityException) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi)
            } else {
                am.set(AlarmManager.RTC_WAKEUP, at, pi)
            }
        }
    }

    /** 지금 이후 가장 가까운 그 시각 (오늘이 지났으면 내일) */
    private fun nextTrigger(slotMinutes: Int): Long {
        val now = System.currentTimeMillis()
        val cal = Calendar.getInstance()
        cal.set(Calendar.HOUR_OF_DAY, slotMinutes / 60)
        cal.set(Calendar.MINUTE, slotMinutes % 60)
        cal.set(Calendar.SECOND, 0)
        cal.set(Calendar.MILLISECOND, 0)
        if (cal.timeInMillis <= now + 2000L) {
            cal.add(Calendar.DAY_OF_YEAR, 1)
        }
        return cal.timeInMillis
    }

    private fun pending(ctx: Context, slotMinutes: Int): PendingIntent {
        val i = Intent(ctx, AlarmReceiver::class.java).apply {
            action = ACTION_FIRE
            putExtra(EXTRA_SLOT, slotMinutes)
        }
        var flags = PendingIntent.FLAG_UPDATE_CURRENT
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags = flags or PendingIntent.FLAG_IMMUTABLE
        }
        return PendingIntent.getBroadcast(ctx, slotMinutes, i, flags)
    }

    fun canPost(ctx: Context): Boolean {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            return ctx.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) ==
                PackageManager.PERMISSION_GRANTED
        }
        return true
    }

    fun showNotification(ctx: Context) {
        if (!canPost(ctx)) return
        ensureChannel(ctx)
        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

        val open = Intent(ctx, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        var piFlags = PendingIntent.FLAG_UPDATE_CURRENT
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            piFlags = piFlags or PendingIntent.FLAG_IMMUTABLE
        }
        val contentPi = PendingIntent.getActivity(ctx, 0, open, piFlags)

        val title = ctx.getString(R.string.notify_title)
        val text = ctx.getString(R.string.notify_text)

        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            android.app.Notification.Builder(ctx, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            android.app.Notification.Builder(ctx)
        }
        builder
            .setSmallIcon(R.drawable.ic_notify)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(android.app.Notification.BigTextStyle().bigText(text))
            .setAutoCancel(true)
            .setContentIntent(contentPi)
            .setColor(0xFF4D6D.toInt())
            .setShowWhen(true)

        try {
            nm.notify(NOTIFICATION_ID, builder.build())
        } catch (_: Exception) {
        }
    }

    const val NOTIFICATION_ID = 8301900
    const val NEW_MEME_NOTIFICATION_ID = 8302001

    /** 백그라운드에서 1위가 바뀌었을 때 — "🔥 새 밈 떴다: {제목}" */
    fun showNewMeme(ctx: Context, title: String, sub: String) {
        if (!canPost(ctx)) return
        ensureNewMemeChannel(ctx)
        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

        val open = Intent(ctx, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        var piFlags = PendingIntent.FLAG_UPDATE_CURRENT
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            piFlags = piFlags or PendingIntent.FLAG_IMMUTABLE
        }
        val contentPi = PendingIntent.getActivity(ctx, 1, open, piFlags)

        val text = if (sub.isNotBlank()) sub else ctx.getString(R.string.new_meme_fallback)

        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            android.app.Notification.Builder(ctx, NEW_MEME_CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            android.app.Notification.Builder(ctx)
        }
        builder
            .setSmallIcon(R.drawable.ic_notify)
            .setContentTitle(ctx.getString(R.string.new_meme_title, title))
            .setContentText(text)
            .setStyle(android.app.Notification.BigTextStyle().bigText(text))
            .setAutoCancel(true)
            .setContentIntent(contentPi)
            .setColor(0xFF4D6D.toInt())
            .setShowWhen(true)

        try {
            nm.notify(NEW_MEME_NOTIFICATION_ID, builder.build())
        } catch (_: Exception) {
        }
    }
}
