package com.example.iqbot

import android.app.*
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import androidx.core.app.NotificationCompat
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

class BotService : Service() {
    companion object {
        val buffer = StringBuilder()
        var listener: ((String) -> Unit)? = null
    }

    private var worker: Thread? = null
    private var wake: PowerManager.WakeLock? = null

    fun log(msg: String) {
        buffer.append(msg).append("\n")
        listener?.invoke(msg)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val nm = getSystemService(NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(NotificationChannel("bot", "Bot", NotificationManager.IMPORTANCE_LOW))
        }
        val n = NotificationCompat.Builder(this, "bot")
            .setContentTitle("IQ Bot en ejecución")
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setOngoing(true).build()
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else startForeground(1, n)

        wake = (getSystemService(POWER_SERVICE) as PowerManager)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "iqbot:wake").apply { acquire() }

        val email = intent?.getStringExtra("email") ?: ""
        val pass = intent?.getStringExtra("password") ?: ""
        val monto = intent?.getDoubleExtra("monto", 1.0) ?: 1.0
        val sl = intent?.getDoubleExtra("sl", 10.0) ?: 10.0
        val tp = intent?.getDoubleExtra("tp", 10.0) ?: 10.0
        val cuenta = intent?.getStringExtra("cuenta") ?: "PRACTICE"

        if (!Python.isStarted()) Python.start(AndroidPlatform(this))
        worker?.interrupt()
        worker = Thread {
            try {
                Python.getInstance().getModule("bot")
                    .callAttr("run_bot", email, pass, cuenta, monto, sl, tp, this)
            } catch (e: Exception) {
                log("Error: ${e.message}")
            }
            log("Bot detenido.")
            stopSelf()
        }.also { it.start() }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        try { Python.getInstance().getModule("bot").callAttr("stop") } catch (_: Exception) {}
        wake?.let { if (it.isHeld) it.release() }
        super.onDestroy()
    }

    override fun onBind(i: Intent?): IBinder? = null
}
