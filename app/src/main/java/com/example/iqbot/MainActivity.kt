package com.example.iqbot

import android.Manifest
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.widget.*
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat

class MainActivity : AppCompatActivity() {
    private lateinit var logView: TextView
    private lateinit var scroll: ScrollView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        logView = findViewById(R.id.log)
        scroll = findViewById(R.id.scroll)

        if (Build.VERSION.SDK_INT >= 33) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)
        }

        logView.text = BotService.buffer.toString()
        BotService.listener = { line ->
            runOnUiThread {
                logView.append(line + "\n")
                scroll.post { scroll.fullScroll(ScrollView.FOCUS_DOWN) }
            }
        }

        findViewById<Button>(R.id.start).setOnClickListener {
            val i = Intent(this, BotService::class.java).apply {
                putExtra("email", findViewById<EditText>(R.id.email).text.toString().trim())
                putExtra("password", findViewById<EditText>(R.id.password).text.toString())
                putExtra("monto", findViewById<EditText>(R.id.monto).text.toString().toDoubleOrNull() ?: 1.0)
                putExtra("sl", findViewById<EditText>(R.id.stoploss).text.toString().toDoubleOrNull() ?: 10.0)
                putExtra("tp", findViewById<EditText>(R.id.takeprofit).text.toString().toDoubleOrNull() ?: 10.0)
                putExtra("cuenta", if (findViewById<CheckBox>(R.id.real).isChecked) "REAL" else "PRACTICE")
            }
            ContextCompat.startForegroundService(this, i)
        }
        findViewById<Button>(R.id.stop).setOnClickListener {
            stopService(Intent(this, BotService::class.java))
        }
    }

    override fun onDestroy() {
        BotService.listener = null
        super.onDestroy()
    }
}
