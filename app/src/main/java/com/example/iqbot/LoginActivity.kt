package com.example.iqbot

import android.content.Intent
import android.os.Bundle
import android.text.method.HideReturnsTransformationMethod
import android.text.method.PasswordTransformationMethod
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity

class LoginActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        if (Sesion.email.isNotEmpty() && BotService.running) {
            startActivity(Intent(this, MainActivity::class.java))
            finish()
            return
        }

        setContentView(R.layout.activity_login)
        val email = findViewById<EditText>(R.id.email)
        val pass = findViewById<EditText>(R.id.password)
        val err = findViewById<TextView>(R.id.error)
        val btn = findViewById<Button>(R.id.entrar)
        email.setText(Config.get(this, "email"))

        val toggle = findViewById<TextView>(R.id.toggle_pass)
        var visible = false
        toggle.setOnClickListener {
            visible = !visible
            pass.transformationMethod = if (visible) HideReturnsTransformationMethod.getInstance() else PasswordTransformationMethod.getInstance()
            toggle.text = if (visible) "Ocultar" else "Mostrar"
            pass.setSelection(pass.text.length)
        }

        btn.setOnClickListener {
            val e = email.text.toString().trim()
            val p = pass.text.toString()
            if (e.isEmpty() || p.isEmpty()) {
                err.text = "Completa email y contraseña"
                return@setOnClickListener
            }
            err.text = ""
            habilitar(btn, false)
            btn.text = "Conectando…"
            Thread {
                val r = try {
                    Py.bot(this).callAttr("probar_conexion", e, p, "PRACTICE").toString()
                } catch (ex: Exception) {
                    "ERR|${ex.message}"
                }
                runOnUiThread {
                    habilitar(btn, true)
                    btn.text = "Entrar"
                    if (r.startsWith("OK|")) {
                        Sesion.email = e
                        Sesion.password = p
                        Config.put(this, "email", e)
                        startActivity(Intent(this, MainActivity::class.java))
                        finish()
                    } else {
                        err.text = r.removePrefix("ERR|")
                    }
                }
            }.start()
        }
    }
}
