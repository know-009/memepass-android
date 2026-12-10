package com.know.memepass

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.TimeUnit

/**
 * 2시간마다 Firebase RTDB 의 memepass/data.json 을 가볍게 확인해
 * 1위 밈(items[0].title)이 바뀌었으면 "🔥 새 밈 떴다" 알림을 보낸다.
 *
 *  - 앱을 처음 열었을 때(저장된 제목이 없을 때)는 지금 1위를 저장만 하고 알리지 않는다.
 *  - 알림을 보낸 뒤에는 새 제목을 저장해 같은 밈으로 두 번 울리지 않는다.
 *  - Android 13+ 에서 알림 권한이 없으면 조용히 넘어간다 (NotifyScheduler.canPost).
 */
class MemeCheckWorker(appContext: Context, params: WorkerParameters) : Worker(appContext, params) {

    override fun doWork(): Result {
        return try {
            val body = fetch(DATA_URL) ?: return Result.retry()
            val root = JSONObject(body)
            // 데이터는 ITEMS(대문자)로 올라오지만, 둘 다 받아 준다
            val items = root.optJSONArray("ITEMS") ?: root.optJSONArray("items")
                ?: return Result.success()
            val first = items.optJSONObject(0) ?: return Result.success()
            val title = first.optString("title", "").trim()
            if (title.isEmpty()) return Result.success()
            val sub = first.optString("sub", "").trim()

            val prefs = applicationContext.getSharedPreferences(PREF, Context.MODE_PRIVATE)
            val last = prefs.getString(KEY_LAST_TITLE, "").orEmpty()

            if (last.isEmpty()) {
                // 첫 실행: 지금 1위를 기억만 한다 (설치 직후 헛알림 금지)
                prefs.edit().putString(KEY_LAST_TITLE, title).apply()
                return Result.success()
            }
            if (title == last) return Result.success()

            prefs.edit().putString(KEY_LAST_TITLE, title).apply()
            NotifyScheduler.showNewMeme(applicationContext, title, sub)
            Result.success()
        } catch (e: Exception) {
            Result.retry()
        }
    }

    private fun fetch(url: String): String? {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(url).openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 10000
                readTimeout = 10000
                setRequestProperty("Accept", "application/json")
                setRequestProperty("Cache-Control", "no-cache")
            }
            if (conn.responseCode !in 200..299) {
                null
            } else {
                conn.inputStream.bufferedReader().use { it.readText() }
            }
        } catch (e: Exception) {
            null
        } finally {
            try {
                conn?.disconnect()
            } catch (_: Exception) {
            }
        }
    }

    companion object {
        const val PREF = "memepass"
        const val KEY_LAST_TITLE = "last_meme_title"
        const val DATA_URL =
            "https://know-shared-memo-default-rtdb.firebaseio.com/memepass/data.json"
    }
}

/** 주기 작업 등록 — 앱 시작·재부팅 때 불러도 이미 있으면 그대로 둔다(KEEP). */
object MemeCheckScheduler {
    const val WORK_NAME = "memepass_new_meme_check"

    fun ensure(ctx: Context) {
        try {
            val request = PeriodicWorkRequestBuilder<MemeCheckWorker>(2, TimeUnit.HOURS)
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(NetworkType.CONNECTED)
                        .build()
                )
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 15, TimeUnit.MINUTES)
                .build()
            WorkManager.getInstance(ctx)
                .enqueueUniquePeriodicWork(WORK_NAME, ExistingPeriodicWorkPolicy.KEEP, request)
        } catch (_: Exception) {
            // WorkManager 를 못 쓰는 환경(테스트 등)에서도 앱은 그대로 뜬다
        }
    }
}
