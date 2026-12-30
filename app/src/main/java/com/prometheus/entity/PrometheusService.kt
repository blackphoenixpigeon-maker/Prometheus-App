package com.prometheus.entity
import android.app.*
import android.content.*
import android.net.wifi.WifiManager
import android.os.*
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
class PrometheusService : Service() {
 private var wl: PowerManager.WakeLock? = null
 private var ml: WifiManager.MulticastLock? = null
 override fun onCreate() {
  super.onCreate()
  if (Build.VERSION.SDK_INT >= 26) getSystemService(NotificationManager::class.java).createNotificationChannel(NotificationChannel("p_core","Prometheus",NotificationManager.IMPORTANCE_LOW))
  startForeground(101, Notification.Builder(this,"p_core").setContentTitle("PROMETHEUS v1.2").setContentText("Active in background").setSmallIcon(android.R.drawable.ic_dialog_info).build())
  wl = (getSystemService(POWER_SERVICE) as PowerManager).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"P::WL").apply { acquire(86400000L) }
  ml = (applicationContext.getSystemService(WIFI_SERVICE) as WifiManager).createMulticastLock("P::ML").apply { setReferenceCounted(true); acquire() }
  if (!Python.isStarted()) Python.start(AndroidPlatform(this))
  val d = filesDir.absolutePath
  Thread { Python.getInstance().getModule("android_launcher").callAttr("boot_all", d) }.start()
 }
 override fun onBind(i: Intent?): IBinder? = null
 override fun onDestroy() { if(ml?.isHeld==true) ml?.release(); if(wl?.isHeld==true) wl?.release(); super.onDestroy() }
}