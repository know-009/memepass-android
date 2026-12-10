package com.know.memepass

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** 알림 시각이 되면 알림을 띄우고, 다음 날 같은 시각을 다시 예약한다. */
class AlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val slot = intent.getIntExtra(NotifyScheduler.EXTRA_SLOT, -1)
        NotifyScheduler.showNotification(context)
        if (slot >= 0) {
            // 오늘 것을 지나 내일 것으로 다시 잡는다
            NotifyScheduler.schedule(context, slot)
        } else {
            NotifyScheduler.scheduleAll(context)
        }
    }
}
