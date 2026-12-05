package com.example.iqbot

import android.content.Context
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.CompoundButton
import android.widget.EditText
import androidx.appcompat.app.AlertDialog
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.util.TimeZone

object Sesion {
    var email: String = ""
    var password: String = ""
}

object Py {
    fun bot(c: Context): PyObject {
        if (!Python.isStarted()) Python.start(AndroidPlatform(c.applicationContext))
        return Python.getInstance().getModule("bot")
    }
}

fun habilitar(v: View, on: Boolean) {
    v.isEnabled = on
    v.alpha = if (on) 1f else 0.4f
}

fun habilitarArbol(v: View, on: Boolean) {
    if (v is ViewGroup) {
        for (i in 0 until v.childCount) habilitarArbol(v.getChildAt(i), on)
    } else {
        v.isEnabled = on
        if (v is EditText || v is Button || v is CompoundButton) v.alpha = if (on) 1f else 0.5f
    }
}

fun Context.dialogo(titulo: String, mensaje: String) {
    AlertDialog.Builder(this, R.style.DialogTheme)
        .setTitle(titulo)
        .setMessage(mensaje)
        .setPositiveButton("Cerrar", null)
        .show()
}

object Config {
    private val defaults = mapOf(
        "instrumento" to "binarias", "activos" to "EURUSD", "monto" to "1",
        "sl" to "10", "tp" to "10", "tol" to "0.00015", "minsep" to "20", "maxsep" to "60",
        "exp" to "1", "simul" to "2", "maxperd" to "3", "pausa" to "30", "maxops" to "20",
        "hini" to "", "hfin" to "", "email" to "", "reposo" to "15"
    )

    private fun prefs(c: Context) = c.getSharedPreferences("cfg", Context.MODE_PRIVATE)

    fun get(c: Context, k: String): String = prefs(c).getString(k, null) ?: defaults[k] ?: ""
    fun put(c: Context, k: String, v: String) { prefs(c).edit().putString(k, v).apply() }
    fun real(c: Context): Boolean = prefs(c).getBoolean("real", false)
    fun setReal(c: Context, v: Boolean) { prefs(c).edit().putBoolean("real", v).apply() }
    fun cuenta(c: Context): String = if (real(c)) "REAL" else "PRACTICE"

    fun validar(c: Context): String? {
        val minS = get(c, "minsep").toIntOrNull()
        val maxS = get(c, "maxsep").toIntOrNull()
        if (minS == null || maxS == null || minS >= maxS) return "La separación mínima debe ser menor que la máxima"
        if (get(c, "activos").split(",").none { it.isNotBlank() }) return "Elige al menos un activo en Ajustes"
        if ((get(c, "monto").toDoubleOrNull() ?: 0.0) <= 0.0) return "El monto debe ser mayor que 0"
        if (get(c, "tol").toDoubleOrNull() == null) return "Tolerancia inválida"
        val horaOk = Regex("^([01]?[0-9]|2[0-3]):[0-5][0-9]$")
        for (k in listOf("hini", "hfin")) {
            val v = get(c, k)
            if (v.isNotEmpty() && !horaOk.matches(v)) return "Hora inválida (usa HH:MM)"
        }
        if (get(c, "hini").isEmpty() != get(c, "hfin").isEmpty()) return "Completa hora de inicio y de fin, o deja ambas vacías"
        return null
    }

    fun toJson(c: Context): String {
        val o = JSONObject()
        o.put("email", Sesion.email)
        o.put("password", Sesion.password)
        o.put("cuenta", cuenta(c))
        for (k in listOf("instrumento", "activos", "hini", "hfin")) o.put(k, get(c, k))
        o.put("monto", get(c, "monto").toDoubleOrNull() ?: 1.0)
        o.put("sl", get(c, "sl").toDoubleOrNull() ?: 10.0)
        o.put("tp", get(c, "tp").toDoubleOrNull() ?: 10.0)
        o.put("tol", get(c, "tol").toDoubleOrNull() ?: 0.00015)
        for ((k, d) in listOf("minsep" to 20, "maxsep" to 60, "exp" to 1, "simul" to 2, "maxperd" to 3, "pausa" to 30, "maxops" to 20, "reposo" to 15)) {
            o.put(k, get(c, k).toIntOrNull() ?: d)
        }
        o.put("tz", TimeZone.getDefault().getOffset(System.currentTimeMillis()) / 60000)
        return o.toString()
    }
}
