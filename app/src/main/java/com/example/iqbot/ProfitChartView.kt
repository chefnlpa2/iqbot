package com.example.iqbot

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Shader
import android.util.AttributeSet
import android.view.View

class ProfitChartView @JvmOverloads constructor(
    context: Context, attrs: AttributeSet? = null
) : View(context, attrs) {

    private var datos: List<Double> = emptyList()

    private val linea = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#22C55E")
        style = Paint.Style.STROKE
        strokeWidth = 5f
        strokeJoin = Paint.Join.ROUND
        strokeCap = Paint.Cap.ROUND
    }
    private val relleno = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
    private val cero = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#263040")
        style = Paint.Style.STROKE
        strokeWidth = 2f
        pathEffect = DashPathEffect(floatArrayOf(12f, 12f), 0f)
    }
    private val texto = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#7D8590")
        textSize = 30f
    }

    fun setDatos(d: List<Double>) {
        datos = d
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val w = width.toFloat()
        val h = height.toFloat()
        if (datos.isEmpty()) {
            canvas.drawText("Sin operaciones todavía", 0f, h / 2f, texto)
            return
        }
        val pts = listOf(0.0) + datos
        val mn = minOf(pts.min(), 0.0)
        val mx = maxOf(pts.max(), 0.0)
        val rango = if (mx - mn > 0.0) mx - mn else 1.0
        val pad = 12f
        val n = pts.size - 1

        fun px(i: Int): Float = pad + (w - 2 * pad) * i / n
        fun py(v: Double): Float = pad + (h - 2 * pad) * (1f - ((v - mn) / rango).toFloat())

        val path = Path()
        pts.forEachIndexed { i, v ->
            if (i == 0) path.moveTo(px(i), py(v)) else path.lineTo(px(i), py(v))
        }
        val fill = Path(path)
        fill.lineTo(px(n), h)
        fill.lineTo(px(0), h)
        fill.close()

        relleno.shader = LinearGradient(
            0f, 0f, 0f, h,
            Color.parseColor("#4422C55E"), Color.parseColor("#0022C55E"),
            Shader.TileMode.CLAMP
        )
        canvas.drawPath(fill, relleno)
        canvas.drawLine(0f, py(0.0), w, py(0.0), cero)
        canvas.drawPath(path, linea)
        canvas.drawText(String.format("%+.2f", pts.last()), pad, texto.textSize + 2f, texto)
    }
}
