package com.example.iqbot

import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.RadioButton
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.appcompat.widget.SwitchCompat
import org.json.JSONArray

class SettingsActivity : AppCompatActivity() {
    private val campos = mapOf(
        R.id.f_activos to "activos", R.id.f_monto to "monto", R.id.f_exp to "exp",
        R.id.f_simul to "simul", R.id.f_tol to "tol", R.id.f_minsep to "minsep",
        R.id.f_maxsep to "maxsep", R.id.f_sl to "sl", R.id.f_tp to "tp",
        R.id.f_maxperd to "maxperd", R.id.f_pausa to "pausa", R.id.f_maxops to "maxops",
        R.id.f_hini to "hini", R.id.f_hfin to "hfin", R.id.f_reposo to "reposo"
    )

    private lateinit var swReal: SwitchCompat
    private lateinit var rbBin: RadioButton
    private lateinit var rbDig: RadioButton
    private lateinit var btnNormal: Button
    private lateinit var btnOtc: Button
    private lateinit var btnGuardar: Button
    private lateinit var banner: TextView
    private lateinit var back: TextView
    private lateinit var root: View

    private fun campo(id: Int) = findViewById<EditText>(id)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_settings)
        swReal = findViewById(R.id.sw_real)
        rbBin = findViewById(R.id.rb_bin)
        rbDig = findViewById(R.id.rb_dig)
        btnNormal = findViewById(R.id.btn_normal)
        btnOtc = findViewById(R.id.btn_otc)
        btnGuardar = findViewById(R.id.btn_guardar)
        banner = findViewById(R.id.banner)
        back = findViewById(R.id.back)
        root = findViewById(R.id.root)

        for ((id, k) in campos) campo(id).setText(Config.get(this, k))
        swReal.isChecked = Config.real(this)
        if (Config.get(this, "instrumento") == "digitales") rbDig.isChecked = true else rbBin.isChecked = true

        back.setOnClickListener { finish() }
        btnNormal.setOnClickListener { cargarLista("normal") }
        btnOtc.setOnClickListener { cargarLista("otc") }
        btnGuardar.setOnClickListener { guardar() }
        bloqueo()
    }

    override fun onResume() {
        super.onResume()
        bloqueo()
    }

    private fun bloqueo() {
        val run = BotService.running
        banner.visibility = if (run) View.VISIBLE else View.GONE
        habilitarArbol(root, !run)
        back.isEnabled = true
    }

    private fun guardar() {
        for ((id, k) in campos) Config.put(this, k, campo(id).text.toString().trim())
        Config.setReal(this, swReal.isChecked)
        Config.put(this, "instrumento", if (rbDig.isChecked) "digitales" else "binarias")
        val err = Config.validar(this)
        if (err != null) {
            Toast.makeText(this, err, Toast.LENGTH_LONG).show()
            return
        }
        Toast.makeText(this, "Ajustes guardados", Toast.LENGTH_SHORT).show()
        finish()
    }

    private fun cargarLista(mercado: String) {
        val inst = if (rbDig.isChecked) "digitales" else "binarias"
        val cuenta = if (swReal.isChecked) "REAL" else "PRACTICE"
        habilitar(btnNormal, false)
        habilitar(btnOtc, false)
        val boton = if (mercado == "otc") btnOtc else btnNormal
        val textoOriginal = boton.text
        boton.text = "Cargando…"
        Toast.makeText(this, "Cargando lista… puede tardar hasta 45 segundos", Toast.LENGTH_LONG).show()
        Thread {
            val r = try {
                Py.bot(this).callAttr("listar_activos", Sesion.email, Sesion.password, cuenta, inst, mercado).toString()
            } catch (e: Exception) {
                "ERR|${e.message}"
            }
            runOnUiThread {
                habilitar(btnNormal, true)
                habilitar(btnOtc, true)
                boton.text = textoOriginal
                if (r.startsWith("ERR|")) {
                    dialogo("Lista de activos", r.removePrefix("ERR|"))
                } else {
                    mostrarLista(JSONArray(r), mercado)
                }
            }
        }.start()
    }

    private fun mostrarLista(arr: JSONArray, mercado: String) {
        val actuales = campo(R.id.f_activos).text.toString().split(",")
            .map { it.trim().uppercase() }.filter { it.isNotEmpty() }.toSet()
        val nombres = List(arr.length()) { arr.getJSONObject(it).getString("n") }
        val items = Array(arr.length()) {
            val o = arr.getJSONObject(it)
            o.getString("n") + "  ·  " + o.getDouble("p") + "%"
        }
        val marcados = BooleanArray(arr.length()) { nombres[it].uppercase() in actuales }
        AlertDialog.Builder(this, R.style.DialogTheme)
            .setTitle(if (mercado == "otc") "OTC (mayor pago primero)" else "Mercado normal (mayor pago primero)")
            .setMultiChoiceItems(items, marcados) { _, i, on -> marcados[i] = on }
            .setPositiveButton("Usar (máx. 6)") { _, _ ->
                val sel = nombres.filterIndexed { i, _ -> marcados[i] }.take(6)
                if (sel.isNotEmpty()) campo(R.id.f_activos).setText(sel.joinToString(","))
            }
            .setNegativeButton("Cancelar", null)
            .show()
    }
}
