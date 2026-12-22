package org.valhall.monitor

import android.app.Service
import android.content.Intent
import android.graphics.PixelFormat
import android.os.IBinder
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView

/** Draggable overlay with an adjustable opacity control. Progress remains a fixed estimate. */
class ShaderMonitorOverlayService : Service() {
    private lateinit var windowManager: WindowManager
    private var overlay: View? = null

    override fun onCreate() {
        super.onCreate()
        if (!android.provider.Settings.canDrawOverlays(this)) {
            stopSelf()
            return
        }
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(18, 14, 18, 14)
            setBackgroundColor(0xEE182331.toInt())
        }
        val dragHandle = TextView(this).apply {
            text = "Valhall · Shader Memory   ⠿"
            setTextColor(0xFFE7EFF8.toInt())
            textSize = 14f
            setPadding(0, 0, 0, 10)
        }
        root.addView(dragHandle)
        root.addView(TextView(this).apply {
            text = "Progresso técnico: 50%"
            setTextColor(0xFF55D6A1.toInt())
            textSize = 18f
        })
        root.addView(TextView(this).apply {
            text = "Opacidade"
            setTextColor(0xFF9FB0C2.toInt())
            textSize = 12f
            setPadding(0, 10, 0, 0)
        })

        val opacityRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val decrease = TextView(this).apply {
            text = "−"
            textSize = 22f
            setTextColor(0xFFE7EFF8.toInt())
            setPadding(8, 4, 12, 4)
        }
        val increase = TextView(this).apply {
            text = "+"
            textSize = 22f
            setTextColor(0xFFE7EFF8.toInt())
            setPadding(12, 4, 8, 4)
        }
        val opacityValue = TextView(this).apply {
            text = "100%"
            textSize = 12f
            setTextColor(0xFFE7EFF8.toInt())
            setPadding(8, 0, 0, 0)
        }
        val opacityBar = SeekBar(this).apply {
            max = 100
            progress = 100
            contentDescription = "Ajustar opacidade da janela"
        }
        fun applyOpacity(value: Int) {
            val clamped = value.coerceIn(0, 100)
            val alpha = 0.35f + (clamped / 100f) * 0.65f
            root.alpha = alpha
            opacityValue.text = "$clamped%"
        }
        opacityBar.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(seekBar: SeekBar?, progress: Int, fromUser: Boolean) {
                applyOpacity(progress)
            }
            override fun onStartTrackingTouch(seekBar: SeekBar?) = Unit
            override fun onStopTrackingTouch(seekBar: SeekBar?) = Unit
        })
        decrease.setOnClickListener { opacityBar.progress = (opacityBar.progress - 10).coerceAtLeast(0) }
        increase.setOnClickListener { opacityBar.progress = (opacityBar.progress + 10).coerceAtMost(100) }
        opacityRow.addView(decrease)
        opacityRow.addView(opacityBar, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        opacityRow.addView(increase)
        opacityRow.addView(opacityValue)
        root.addView(opacityRow)

        root.addView(TextView(this).apply {
            text = "Arraste pelo título · toque X para fechar"
            setTextColor(0xFF9FB0C2.toInt())
            textSize = 11f
            setPadding(0, 8, 0, 0)
        })
        root.addView(TextView(this).apply {
            text = "X"
            setTextColor(0xFFFF7272.toInt())
            textSize = 18f
            gravity = Gravity.END
            setOnClickListener { stopSelf() }
        })

        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = 24
            y = 160
        }
        dragHandle.setOnTouchListener(object : View.OnTouchListener {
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
                        windowManager.updateViewLayout(root, params)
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
