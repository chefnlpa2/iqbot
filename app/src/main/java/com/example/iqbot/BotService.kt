package com.example.iqbot

import android.app.*
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import androidx.core.app.NotificationCompat

class BotService : Service() {
    companion object {
        val buffer = mutableListOf<String>()
        var listener: (() -> Unit)? = null
        var statsListener: ((String) -> Unit)? = null
        var stateListener: (() -> Unit)? = null
        var lastStats = ""
        @Volatile var running = false

        fun addLog(msg: String) {
            synchronized(buffer) {
                buffer.add(msg)
                if (buffer.size > 300) buffer.removeAt(0)
            }
            listener?.invoke()
        }
    }

    private var worker: Thread? = null
    private var wake: PowerManager.WakeLock? = null
    private var notifId = 100

    // Llamados desde Python
    fun log(msg: String) = addLog(msg)

    fun stats(s: String) {
        lastStats = s
        statsListener?.invoke(s)
    }

    fun alerta(titulo: String, texto: String) {
        try {
            val n = NotificationCompat.Builder(this, "alertas")
                .setContentTitle(titulo)
                .setContentText(texto)
                .setSmallIcon(android.R.drawable.ic_dialog_info)
                .setAutoCancel(true)
                .setDefaults(NotificationCompat.DEFAULT_ALL)
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .build()
            (getSystemService(NOTIFICATION_SERVICE) as NotificationManager).notify(notifId++, n)
        } catch (_: Exception) {
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val nm = getSystemService(NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(NotificationChannel("bot", "Bot", NotificationManager.IMPORTANCE_LOW))
            nm.createNotificationChannel(NotificationChannel("alertas", "Señales y resultados", NotificationManager.IMPORTANCE_HIGH))
        }
        val n = NotificationCompat.Builder(this, "bot")
            .setContentTitle("IQ Bot en ejecución")
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setOngoing(true).build()
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else startForeground(1, n)

        if (running) return START_NOT_STICKY

        wake = (getSystemService(POWER_SERVICE) as PowerManager)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "iqbot:wake").apply { acquire() }

        val cfg = Config.toJson(this)
        val dir = filesDir.absolutePath
        running = true
        stateListener?.invoke()

        worker = Thread {
            try {
                Py.bot(this).callAttr("run_bot", cfg, dir, this)
            } catch (e: Exception) {
                log("Error: ${e.message}")
            }
            log("Bot detenido.")
            running = false
            stateListener?.invoke()
            stopSelf()
        }.also { it.start() }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        try { Py.bot(this).callAttr("stop") } catch (_: Exception) {}
        wake?.let { if (it.isHeld) it.release() }
        super.onDestroy()
    }

    override fun onBind(i: Intent?): IBinder? = null
}
