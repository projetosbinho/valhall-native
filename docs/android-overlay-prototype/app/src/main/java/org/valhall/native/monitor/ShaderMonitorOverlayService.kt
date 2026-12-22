package org.valhall.monitor

import android.app.Service
import android.content.Intent
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.SeekBar
import android.widget.TextView
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.Executors
import java.util.concurrent.ScheduledExecutorService
import java.util.concurrent.TimeUnit

/** Floating project monitor: live public GitHub CI status, opacity and real window resizing. */
class ShaderMonitorOverlayService : Service() {
    private lateinit var windowManager: WindowManager
    private var overlay: View? = null
    private val mainHandler = Handler(Looper.getMainLooper())
    private val networkExecutor: ScheduledExecutorService = Executors.newSingleThreadScheduledExecutor()
    private var statusView: TextView? = null
    private var updatedView: TextView? = null
    private var activeRunsView: TextView? = null
    private var progressView: TextView? = null
    private var progressBar: ProgressBar? = null
    private var refreshStarted = false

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
            minimumHeight = dp(220)
        }

        val params = WindowManager.LayoutParams(
            dp(290),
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
            text = "Varhall Shader Memory"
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

        progressView = TextView(this).apply {
            text = "Progresso dos marcos: 50%"
            setTextColor(Color.WHITE)
            textSize = 19f
            typeface = android.graphics.Typeface.DEFAULT_BOLD
            setPadding(0, dp(1), 0, dp(5))
        }
        root.addView(progressView)

        progressBar = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
            progress = 50
            progressTintList = android.content.res.ColorStateList.valueOf(0xFF39D98A.toInt())
            progressBackgroundTintList = android.content.res.ColorStateList.valueOf(0x554A6178)
            minimumHeight = dp(8)
        }
        root.addView(progressBar, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(9)).apply {
            bottomMargin = dp(12)
        })

        statusView = TextView(this).apply {
            text = "GitHub: conectando..."
            setTextColor(0xFFE8F0FF.toInt())
            textSize = 13f
            setPadding(0, 0, 0, dp(5))
        }
        root.addView(statusView)

        activeRunsView = TextView(this).apply {
            text = "Workflows ativos: —"
            setTextColor(0xFFD4DDF2.toInt())
            textSize = 12f
            setPadding(0, 0, 0, dp(3))
        }
        root.addView(activeRunsView)

        updatedView = TextView(this).apply {
            text = "Aguardando primeira atualização"
            setTextColor(0xFFB5C2DA.toInt())
            textSize = 11f
        }
        root.addView(updatedView)

        val opacityRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            visibility = View.GONE
            setPadding(0, dp(8), 0, dp(2))
        }
        val opacityBar = SeekBar(this).apply {
            max = 100
            progress = 95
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

        // Flexible space keeps the footer anchored to the lower edge as the window grows.
        root.addView(View(this), LinearLayout.LayoutParams(1, 0, 1f))

        val footer = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.END or Gravity.CENTER_VERTICAL
            setPadding(0, dp(7), 0, 0)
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
        val resizeHandle = TextView(this).apply {
            text = "◢"
            textSize = 22f
            gravity = Gravity.CENTER
            setTextColor(0xFFE6EEFF.toInt())
            contentDescription = "Arraste o canto para redimensionar a janela"
            isClickable = true
            isFocusable = true
            setPadding(dp(5), dp(5), dp(2), dp(2))
        }
        footer.addView(opacityButton, LinearLayout.LayoutParams(dp(36), dp(36)).apply {
            marginEnd = dp(8)
        })
        footer.addView(resizeHandle, LinearLayout.LayoutParams(dp(42), dp(42)))
        root.addView(footer)

        opacityButton.setOnClickListener {
            val show = opacityRow.visibility != View.VISIBLE
            opacityRow.visibility = if (show) View.VISIBLE else View.GONE
            opacityButton.contentDescription =
                if (show) "Ocultar controle de transparência" else "Mostrar controle de transparência"
        }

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

        // Resize the actual WindowManager bounds, not just the rendered View scale.
        resizeHandle.setOnTouchListener(object : View.OnTouchListener {
            private var startWidth = 0
            private var startHeight = 0
            private var startRawX = 0f
            private var startRawY = 0f
            override fun onTouch(view: View, event: MotionEvent): Boolean {
                when (event.action) {
                    MotionEvent.ACTION_DOWN -> {
                        startWidth = root.width
                        startHeight = root.height
                        startRawX = event.rawX
                        startRawY = event.rawY
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        val metrics = resources.displayMetrics
                        val maxWidth = metrics.widthPixels - dp(24)
                        val maxHeight = metrics.heightPixels - dp(48)
                        params.width = (startWidth + (event.rawX - startRawX).toInt())
                            .coerceIn(dp(240), maxWidth)
                        params.height = (startHeight + (event.rawY - startRawY).toInt())
                            .coerceIn(dp(220), maxHeight)
                        if (root.isAttachedToWindow) windowManager.updateViewLayout(root, params)
                        return true
                    }
                    MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> return true
                }
                return false
            }
        })

        // Drag the title to move the floating window without affecting its size.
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
        startGitHubRefresh()
    }

    private fun startGitHubRefresh() {
        if (refreshStarted) return
        refreshStarted = true
        networkExecutor.scheduleWithFixedDelay({
            try {
                val endpoint = URL("https://api.github.com/repos/projetoskleberson/valhall-native/actions/runs?per_page=10")
                val connection = endpoint.openConnection() as HttpURLConnection
                connection.connectTimeout = 10000
                connection.readTimeout = 10000
                connection.requestMethod = "GET"
                connection.setRequestProperty("Accept", "application/vnd.github+json")
                connection.setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
                connection.setRequestProperty("User-Agent", "Valhall-Shader-Memory-Monitor")
                val body = connection.inputStream.bufferedReader().use { it.readText() }
                connection.disconnect()

                val rootJson = JSONObject(body)
                val runs = rootJson.optJSONArray("workflow_runs")
                var active = 0
                var latestName = "Nenhum workflow encontrado"
                var latestStatus = "Sem execuções"
                var latestConclusion = ""
                var latestTime = ""
                if (runs != null && runs.length() > 0) {
                    for (i in 0 until runs.length()) {
                        val run = runs.getJSONObject(i)
                        if (run.optString("status") != "completed") active++
                    }
                    val latest = runs.getJSONObject(0)
                    latestName = latest.optString("name", "Workflow")
                    latestStatus = latest.optString("status", "desconhecido")
                    latestConclusion = latest.optString("conclusion", "")
                    latestTime = latest.optString("updated_at", latest.optString("created_at", ""))
                }
                val name = latestName
                val status = latestStatus
                val conclusion = latestConclusion
                val activeCount = active
                val time = latestTime
                mainHandler.post {
                    if (overlay?.isAttachedToWindow != true) return@post
                    val resultLabel = when {
                        status != "completed" -> "Em execução"
                        conclusion == "success" -> "Sucesso"
                        conclusion == "failure" -> "Falhou"
                        conclusion.isNotBlank() -> conclusion
                        else -> "Concluído"
                    }
                    statusView?.text = "Último workflow: $name — $resultLabel"
                    activeRunsView?.text = "Workflows ativos: $activeCount"
                    val formatted = try {
                        val parsed = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US)
                            .parse(time.take(19))
                        "Atualizado: " + SimpleDateFormat("dd/MM HH:mm", Locale("pt", "BR")).format(parsed ?: Date())
                    } catch (_: Exception) {
                        "Atualizado agora"
                    }
                    updatedView?.text = formatted + " · consulta a cada 60 s"
                }
            } catch (_: Exception) {
                mainHandler.post {
                    if (overlay?.isAttachedToWindow == true) {
                        statusView?.text = "GitHub: sem conexão no momento"
                        updatedView?.text = "Tentaremos novamente em 60 s"
                    }
                }
            }
        }, 0, 60, TimeUnit.SECONDS)
    }

    override fun onDestroy() {
        networkExecutor.shutdownNow()
        overlay?.let { if (it.isAttachedToWindow) windowManager.removeView(it) }
        overlay = null
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}