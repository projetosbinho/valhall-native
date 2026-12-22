package org.valhall.native.monitor

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

/**
 * Standalone demo launcher. User must explicitly grant overlay permission
 * in Android Settings and tap Start; the app never silently enables it.
 */
class OverlayLauncherActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(28, 36, 28, 28)
        }
        layout.addView(TextView(this).apply {
            text = "Shader Memory Monitor\nMini janela flutuante (protótipo)"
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
}
