package com.prometheus.entity
import android.content.Intent
import android.net.Uri
import android.os.*
import android.provider.Settings
import android.webkit.*
import androidx.appcompat.app.AppCompatActivity
class MainActivity : AppCompatActivity() {
 override fun onCreate(b: Bundle?) {
  super.onCreate(b)
  if (Build.VERSION.SDK_INT >= 23 && !(getSystemService(POWER_SERVICE) as PowerManager).isIgnoringBatteryOptimizations(packageName)) { try { startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName"))) } catch (_: Exception) {} }
  val si = Intent(this, PrometheusService::class.java)
  if (Build.VERSION.SDK_INT >= 26) startForegroundService(si) else startService(si)
  val wv = WebView(this)
  wv.settings.javaScriptEnabled = true; wv.settings.domStorageEnabled = true; wv.webViewClient = WebViewClient(); setContentView(wv)
  Handler(Looper.getMainLooper()).postDelayed({ wv.loadUrl("http://127.0.0.1:8080") }, 2000)
 }
}