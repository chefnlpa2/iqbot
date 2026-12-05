package com.example.iqbot

import android.Manifest
import android.content.Intent
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.widget.Button
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import org.json.JSONArray

class MainActivity : AppCompatActivity() {
    private lateinit var logView: TextView
    private lateinit var statsView: TextView
    private lateinit var chart: ProfitChartView
    private lateinit var btnToggle: Button
    private lateinit var btnSettings: Button
    private lateinit var btnTest: Button
    private lateinit var btnHist: Button
    private lateinit var btnLogout: Button
    private lateinit var badge: TextView
    private lateinit var subtitle: TextView
    private var listo = false
    private var deteniendo = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Sesion.email.isEmpty()) {
            startActivity(Intent(this, LoginActivity::class.java))
            finish()
            return
        }
        setContentView(R.layout.activity_main)
        logView = findViewById(R.id.log)
        statsView = findViewById(R.id.stats)
        chart = findViewById(R.id.chart)
        btnToggle = findViewById(R.id.toggle)
        btnSettings = findViewById(R.id.btn_settings)
        btnTest = findViewById(R.id.btn_test)
        btnHist = findViewById(R.id.btn_hist)
        btnLogout = findViewById(R.id.btn_logout)
        badge = findViewById(R.id.badge)
        subtitle = findViewById(R.id.subtitle)
        listo = true

        if (Build.VERSION.SDK_INT >= 33) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)
        }

        btnToggle.setOnClickListener { if (BotService.running) detener() else iniciar() }
        btnSettings.setOnClickListener { startActivity(Intent(this, SettingsActivity::class.java)) }
        btnTest.setOnClickListener { probar() }
        btnHist.setOnClickListener { historial() }
        btnLogout.setOnClickListener {
            Sesion.email = ""
            Sesion.password = ""
            startActivity(Intent(this, LoginActivity::class.java))
            finish()
        }
    }

    override fun onResume() {
        super.onResume()
        if (!listo) return
        BotService.listener = { runOnUiThread { renderLog() } }
        BotService.statsListener = { _ -> runOnUiThread { refrescar() } }
        BotService.stateListener = { runOnUiThread { actualizarEstado() } }
        renderLog()
        refrescar()
        actualizarEstado()
    }

    override fun onPause() {
        BotService.listener = null
        BotService.statsListener = null
        BotService.stateListener = null
        super.onPause()
    }

    private fun renderLog() {
        val lineas = synchronized(BotService.buffer) { BotService.buffer.takeLast(80).reversed() }
        logView.text = lineas.joinToString("\n")
    }

    private fun refrescar() {
        try {
            val m = Py.bot(this)
            statsView.text = m.callAttr("resumen", filesDir.absolutePath).toString()
            val arr = JSONArray(m.callAttr("curva", filesDir.absolutePath).toString())
            chart.setDatos(List(arr.length()) { arr.getDouble(it) })
        } catch (e: Exception) {
            statsView.text = "Sin estadísticas todavía"
        }
    }

    private fun actualizarEstado() {
        val run = BotService.running
        if (!run) deteniendo = false
        subtitle.text = "${Sesion.email} · ${Config.cuenta(this)}"
        badge.text = if (run) (if (deteniendo) "● Deteniendo…" else "● Activo") else "● Detenido"
        badge.setTextColor(Color.parseColor(if (run) "#22C55E" else "#7D8590"))
        btnToggle.text = if (run) "Detener" else "Iniciar"
        btnToggle.setBackgroundResource(if (run) R.drawable.btn_danger else R.drawable.btn_primary)
        btnToggle.setTextColor(Color.parseColor(if (run) "#FFFFFF" else "#06210F"))
        habilitar(btnToggle, !deteniendo)
        habilitar(btnTest, !run)
        habilitar(btnLogout, !run)
    }

    private fun iniciar() {
        val err = Config.validar(this)
        if (err != null) {
            Toast.makeText(this, err, Toast.LENGTH_LONG).show()
            return
        }
        if (Config.real(this)) {
            AlertDialog.Builder(this, R.style.DialogTheme)
                .setTitle("Cuenta REAL")
                .setMessage("Vas a operar con dinero real. ¿Continuar?")
                .setPositiveButton("Sí, iniciar") { _, _ -> arrancar() }
                .setNegativeButton("Cancelar", null)
                .show()
        } else {
            arrancar()
        }
    }

    private fun arrancar() {
        habilitar(btnToggle, false)
        ContextCompat.startForegroundService(this, Intent(this, BotService::class.java))
        btnToggle.postDelayed({ actualizarEstado() }, 3000)
    }

    private fun detener() {
        deteniendo = true
        BotService.addLog("Deteniendo… si hay operaciones abiertas se espera su resultado.")
        try { Py.bot(this).callAttr("stop") } catch (_: Exception) {}
        actualizarEstado()
    }

    private fun probar() {
        habilitar(btnTest, false)
        val cuenta = Config.cuenta(this)
        Thread {
            val r = try {
                Py.bot(this).callAttr("probar_conexion", Sesion.email, Sesion.password, cuenta).toString()
            } catch (e: Exception) {
                "ERR|${e.message}"
            }
            runOnUiThread {
                habilitar(btnTest, !BotService.running)
                if (r.startsWith("OK|")) {
                    val p = r.split("|")
                    dialogo("Probar conexión", "Conexión correcta\n\nCuenta: $cuenta\nSaldo: ${p.getOrElse(1) { "?" }} ${p.getOrElse(2) { "" }}")
                } else {
                    dialogo("Probar conexión", r.removePrefix("ERR|"))
                }
            }
        }.start()
    }

    private fun historial() {
        val t = try {
            Py.bot(this).callAttr("ultimas", filesDir.absolutePath, 15).toString()
        } catch (e: Exception) {
            "No se pudo leer el historial"
        }
        dialogo("Últimas operaciones", "fecha, activo, tipo, monto, resultado\n\n$t")
    }
}
