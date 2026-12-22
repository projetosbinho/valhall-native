package org.valhall.monitor

import android.app.Service
import android.content.Intent
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.os.IBinder
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView

/** Draggable glass-style progress panel with an on-demand opacity control. */
class ShaderMonitorOverlayService : Service() {
    private lateinit var windowManager: WindowManager
    private var overlay: View? = null

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun glassBackground(): GradientDrawable = GradientDrawable(
        GradientDrawable.Orientation.TL_BR,
        intArrayOf(0xE91B2942.toInt(), 0xE91A2038.toInt(), 0xE9261E45.toInt())
    ).apply {
        cornerRadius = dp(22).toFloat()
        setStroke(dp(1), 0xCC789BFF.toInt())
    }

    private fun circularGlow(): GradientDrawable = GradientDrawable(
        GradientDrawable.Orientation.TL_BR,
        intArrayOf(0xEE526DFF.toInt(), 0xEE9A62FF.toInt())
    ).apply {
        shape = GradientDrawable.OVAL
        setStroke(dp(1), 0xFFE2E8FF.toInt())
    }

    override fun onCreate() {
        super.onCreate()
        if (!android.provider.Settings.canDrawOverlays(this)) {
            stopSelf()
            return
        }
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(13), dp(16), dp(10))
            background = glassBackground()
            elevation = dp(18).toFloat()
            minimumWidth = dp(250)
        }

        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = dp(24)
            y = dp(160)
            alpha = 0.96f
        }

        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val title = TextView(this).apply {
            text = "Varal Shader Memory"
            setTextColor(0xFFF0F3FF.toInt())
            textSize = 14f
            typeface = android.graphics.Typeface.DEFAULT_BOLD
            setPadding(0, 0, dp(8), dp(10))
        }
        val close = TextView(this).apply {
            text = "×"
            setTextColor(0xFFFFA0B4.toInt())
            textSize = 25f
            gravity = Gravity.CENTER
            contentDescription = "Fechar painel"
            setOnClickListener { stopSelf() }
        }
        header.addView(title, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        header.addView(close, LinearLayout.LayoutParams(dp(32), dp(32)))
        root.addView(header)

        root.addView(View(this).apply {
            background = GradientDrawable(
                GradientDrawable.Orientation.LEFT_RIGHT,
                intArrayOf(0x006F8DFF, 0xCC8B78FF.toInt(), 0x006F8DFF)
            )
        }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(1)).apply {
            bottomMargin = dp(12)
        })

        root.addView(TextView(this).apply {
            text = "Progresso: 50%"
            setTextColor(0xFFFFFFFF.toInt())
            textSize = 23f
            typeface = android.graphics.Typeface.DEFAULT_BOLD
            setPadding(0, dp(1), 0, dp(5))
        })

        val opacityRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            visibility = View.GONE
            setPadding(0, dp(8), 0, dp(2))
        }
        val opacityBar = SeekBar(this).apply {
            max = 100
            progress = 95
            thumb?.mutate()?.setTint(Color.WHITE)
            progressTintList = android.content.res.ColorStateList.valueOf(0xFF8D9CFF.toInt())
            thumbTintList = android.content.res.ColorStateList.valueOf(Color.WHITE)
            contentDescription = "Ajustar transparência do painel"
        }
        val opacityValue = TextView(this).apply {
            text = "95%"
            textSize = 11f
            setTextColor(0xFFE8E9FF.toInt())
            setPadding(dp(7), 0, 0, 0)
        }
        opacityRow.addView(opacityBar, LinearLayout.LayoutParams(0, dp(36), 1f))
        opacityRow.addView(opacityValue)
        root.addView(opacityRow)

        val sizeRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            visibility = View.GONE
            setPadding(0, dp(8), 0, dp(2))
        }
        val sizeBar = SeekBar(this).apply {
            max = 100
            progress = 40
            thumb?.mutate()?.setTint(Color.WHITE)
            progressTintList = android.content.res.ColorStateList.valueOf(0xFF8D9CFF.toInt())
            thumbTintList = android.content.res.ColorStateList.valueOf(Color.WHITE)
            contentDescription = "Ajustar tamanho da janela"
        }
        val sizeValue = TextView(this).apply {
            text = "100%"
            textSize = 11f
            setTextColor(0xFFE8E9FF.toInt())
            setPadding(dp(7), 0, 0, 0)
        }
        sizeRow.addView(sizeBar, LinearLayout.LayoutParams(0, dp(36), 1f))
        sizeRow.addView(sizeValue)
        root.addView(sizeRow)

        val footer = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.END or Gravity.CENTER_VERTICAL
            setPadding(0, dp(5), 0, 0)
        }
        val resizeHandle = TextView(this).apply {
            text = "⤢"
            textSize = 23f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            background = circularGlow()
            elevation = dp(7).toFloat()
            contentDescription = "Redimensionar janela arrastando na diagonal"
            isClickable = true
            isFocusable = true
        }
        val sizeButton = TextView(this).apply {
            text = "↗"
            textSize = 18f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            background = circularGlow()
            elevation = dp(7).toFloat()
            contentDescription = "Mostrar controle de tamanho"
            isClickable = true
            isFocusable = true
        }
        val opacityButton = TextView(this).apply {
            text = "✦"
            textSize = 18f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            background = circularGlow()
            elevation = dp(7).toFloat()
            contentDescription = "Mostrar controle de transparência"
            isClickable = true
            isFocusable = true
        }
        footer.addView(resizeHandle, LinearLayout.LayoutParams(dp(40), dp(40)).apply {
            marginEnd = dp(9)
        })
        footer.addView(sizeButton, LinearLayout.LayoutParams(dp(36), dp(36)).apply {
            marginEnd = dp(9)
        })
        footer.addView(opacityButton, LinearLayout.LayoutParams(dp(36), dp(36)))
        root.addView(footer)

        resizeHandle.setOnTouchListener(object : View.OnTouchListener {
            private var startScale = 1f
            private var startX = 0f
            private var startY = 0f

            override fun onTouch(view: View, event: MotionEvent): Boolean {
                when (event.action) {
                    MotionEvent.ACTION_DOWN -> {
                        startScale = root.scaleX
                        startX = event.rawX
                        startY = event.rawY
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        val dx = event.rawX - startX
                        val dy = event.rawY - startY
                        val change = (dx + dy) / (2f * dp(260))
                        val scale = (startScale + change).coerceIn(0.70f, 1.45f)
                        root.scaleX = scale
                        root.scaleY = scale
                        if (root.isAttachedToWindow) windowManager.updateViewLayout(root, params)
                        return true
                    }
                    MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> return true
                }
                return false
            }
        })

        sizeButton.setOnClickListener {
            val show = sizeRow.visibility != View.VISIBLE
            sizeRow.visibility = if (show) View.VISIBLE else View.GONE
            sizeButton.contentDescription =
                if (show) "Ocultar controle de tamanho" else "Mostrar controle de tamanho"
        }

        opacityButton.setOnClickListener {
            val show = opacityRow.visibility != View.VISIBLE
            opacityRow.visibility = if (show) View.VISIBLE else View.GONE
            opacityButton.contentDescription =
                if (show) "Ocultar controle de transparência" else "Mostrar controle de transparência"
        }

        sizeBar.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(seekBar: SeekBar?, progress: Int, fromUser: Boolean) {
                val clamped = progress.coerceIn(0, 100)
                val scale = 0.70f + (clamped / 100f) * 0.75f
                root.scaleX = scale
                root.scaleY = scale
                sizeValue.text = "\${(scale * 100).toInt()}%"
                if (root.isAttachedToWindow) windowManager.updateViewLayout(root, params)
            }
            override fun onStartTrackingTouch(seekBar: SeekBar?) = Unit
            override fun onStopTrackingTouch(seekBar: SeekBar?) = Unit
        })

        opacityBar.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(seekBar: SeekBar?, progress: Int, fromUser: Boolean) {
                val clamped = progress.coerceIn(0, 100)
                params.alpha = 0.35f + (clamped / 100f) * 0.65f
                opacityValue.text = "$clamped%"
                if (root.isAttachedToWindow) windowManager.updateViewLayout(root, params)
            }
            override fun onStartTrackingTouch(seekBar: SeekBar?) = Unit
            override fun onStopTrackingTouch(seekBar: SeekBar?) = Unit
        })

        // Drag from the title area without interfering with the close or sparkle controls.
        title.setOnTouchListener(object : View.OnTouchListener {
            private var startX = 0
            private var startY = 0
            private var touchX = 0f
            private var touchY = 0f
            override fun onTouch(view: View, event: MotionEvent): Boolean {
                when (event.action) {
                    MotionEvent.ACTION_DOWN -> {
                        startX = params.x
                        startY = params.y
                        touchX = event.rawX
                        touchY = event.rawY
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        params.x = startX + (event.rawX - touchX).toInt()
                        params.y = startY + (event.rawY - touchY).toInt()
                        if (root.isAttachedToWindow) windowManager.updateViewLayout(root, params)
                        return true
                    }
                    MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> return true
                }
                return false
            }
        })

        overlay = root
        windowManager.addView(root, params)
    }

    override fun onDestroy() {
        overlay?.let { if (it.isAttachedToWindow) windowManager.removeView(it) }
        overlay = null
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
