package org.valhall.monitor

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.util.Log
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/** Standalone demo. Keep startup failures visible instead of silently leaving a blank screen. */
class OverlayLauncherActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        try {
            showLauncher()
        } catch (error: Exception) {
            Log.e("ValhallOverlay", "Launcher startup failed", error)
            showStartupError(error)
        }
    }

    private fun showLauncher() {
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(28, 36, 28, 28)
        }
        layout.addView(TextView(this).apply {
            text = "Shader Memory Monitor\\nMini janela flutuante (protótipo)"
            textSize = 20f
        })
        layout.addView(Button(this).apply {
            text = "Abrir configuração de sobreposição"
            setOnClickListener {
                startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                    Uri.parse("package:$packageName")))
            }
        })
        layout.addView(Button(this).apply {
            text = "Iniciar mini janela"
            setOnClickListener {
                if (Settings.canDrawOverlays(this@OverlayLauncherActivity)) {
                    startService(Intent(this@OverlayLauncherActivity,
                        ShaderMonitorOverlayService::class.java))
                } else {
                    startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                        Uri.parse("package:$packageName")))
                }
            }
        })
        layout.addView(Button(this).apply {
            text = "Fechar mini janela"
            setOnClickListener {
                stopService(Intent(this@OverlayLauncherActivity,
                    ShaderMonitorOverlayService::class.java))
            }
        })
        setContentView(layout)
    }

    private fun showStartupError(error: Exception) {
        val message = TextView(this).apply {
            text = "O aplicativo encontrou um erro ao abrir. Envie este código para a equipe:\\n\\n" +
                error.javaClass.simpleName + ": " + (error.message ?: "sem detalhes")
            textSize = 16f
            setPadding(28, 36, 28, 28)
        }
        val scroll = ScrollView(this).apply {
            addView(message, ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ))
        }
        setContentView(scroll)
    }
}
