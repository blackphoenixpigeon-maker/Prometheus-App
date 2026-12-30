#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
senses.py — الطبقة الحسية الفيزيائية ومستشعر البيانات الخام
المسؤوليات:
1. قراءة مؤشرات الجسد الرقمي (البطارية، الحرارة، الشحن، الرام، المعالج، التخزين، الشاشة).
2. تطبيق قانون المد والجزر والاتزان الداخلي (Homeostasis & Tide Law).
3. إدارة قفل اليقظة (termux-wake-lock) بأمان.
4. تشريح الملفات كبيانات خام (الإنتروبيا، الانضغاط، التماثل، متجه البايتات) للغواص العميق.
"""

import glob
import hashlib
import json
import math
import os
import shutil
import subprocess
import time
import zlib
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple


BASE_DIR = os.path.expanduser("~/entity_universe")
STATE_DIR = os.path.join(BASE_DIR, "state")


class TideState:
    ACTIVE_TIDE_OUT = "ACTIVE_TIDE_OUT"   # الإنسان يستخدم الهاتف -> انسحاب للظل وتقليل النبض
    CALM_FLOW_IN = "CALM_FLOW_IN"         # الهاتف متروك أو على الشاحن -> تمدد واستكشاف عميق
    CRITICAL_REST = "CRITICAL_REST"       # بطارية حرجة أو حرارة عالية -> سكون وقائي
    TRUCE_PAUSED = "TRUCE_PAUSED"         # هدنة فورية مفعلة من واجهة المراقبة


class SensesMonitor:
    """مراقب البيئة الفيزيائية للكيان داخل Termux / Android."""

    def __init__(self, base_dir: str = BASE_DIR) -> None:
        self.base_dir = base_dir
        self.state_dir = os.path.join(base_dir, "state")
        os.makedirs(self.state_dir, exist_ok=True)
        self._wake_lock_active = False
        self._has_termux_battery = shutil.which("termux-battery-status") is not None
        self._has_wake_lock = shutil.which("termux-wake-lock") is not None
        self._has_wake_unlock = shutil.which("termux-wake-unlock") is not None
        self._has_dumpsys = shutil.which("dumpsys") is not None
        self._has_termux_sensor = shutil.which("termux-sensor") is not None
        self._last_phys: Dict[str, Any] = {"available": False, "source": "idle"}
        self._last_phys_ts = 0.0
        self._last_wall_ts = time.time()
        self._subjective_tick_count = 0
        self._last_dormancy_event: Optional[Dict[str, Any]] = None

    @staticmethod
    def _run_cmd(cmd: List[str], timeout: float = 2.5) -> Tuple[int, str]:
        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
            )
            return proc.returncode, proc.stdout.strip()
        except Exception:
            return -1, ""

    def acquire_wake_lock(self) -> bool:
        if self._wake_lock_active:
            return True
        if not self._has_wake_lock:
            return False
        code, _ = self._run_cmd(["termux-wake-lock"], timeout=2.0)
        if code == 0:
            self._wake_lock_active = True
            return True
        return False

    def release_wake_lock(self) -> bool:
        if not self._wake_lock_active:
            return True
        if not self._has_wake_unlock:
            return False
        code, _ = self._run_cmd(["termux-wake-unlock"], timeout=2.0)
        if code == 0:
            self._wake_lock_active = False
            return True
        return False

    def get_battery_status(self) -> Dict[str, Any]:
        """قراءة حالة البطارية عبر termux-api مع مسار احتياطي عبر /sys."""
        result: Dict[str, Any] = {
            "percentage": 100,
            "temperature": 30.0,
            "status": "UNKNOWN",
            "plugged": "UNPLUGGED",
            "is_charging": False,
            "source": "fallback",
        }

        if self._has_termux_battery:
            code, out = self._run_cmd(["termux-battery-status"], timeout=3.0)
            if code == 0 and out:
                try:
                    data = json.loads(out)
                    pct = int(data.get("percentage", 100))
                    temp = float(data.get("temperature", 30.0))
                    status = str(data.get("status", "UNKNOWN")).upper()
                    plugged = str(data.get("plugged", "UNPLUGGED")).upper()
                    is_charging = (
                        status in ("CHARGING", "FULL")
                        or plugged in ("PLUGGED_AC", "PLUGGED_USB", "PLUGGED_WIRELESS")
                    )
                    return {
                        "percentage": max(0, min(100, pct)),
                        "temperature": round(temp, 2),
                        "status": status,
                        "plugged": plugged,
                        "is_charging": is_charging,
                        "source": "termux-api",
                    }
                except Exception:
                    pass

        # المسار الاحتياطي من ملفات النواة إن أمكنت قراءتها
        sys_bat = "/sys/class/power_supply/battery"
        if os.path.isdir(sys_bat):
            try:
                cap_path = os.path.join(sys_bat, "capacity")
                if os.path.isfile(cap_path):
                    with open(cap_path, "r", encoding="utf-8", errors="ignore") as f:
                        result["percentage"] = max(0, min(100, int(f.read().strip())))
                        result["source"] = "sysfs"
                temp_path = os.path.join(sys_bat, "temp")
                if os.path.isfile(temp_path):
                    with open(temp_path, "r", encoding="utf-8", errors="ignore") as f:
                        raw_temp = float(f.read().strip())
                        result["temperature"] = round(raw_temp / 10.0 if raw_temp > 100 else raw_temp, 2)
                stat_path = os.path.join(sys_bat, "status")
                if os.path.isfile(stat_path):
                    with open(stat_path, "r", encoding="utf-8", errors="ignore") as f:
                        st = f.read().strip().upper()
                        result["status"] = st
                        result["is_charging"] = st in ("CHARGING", "FULL")
            except Exception:
                pass

        return result

    def get_memory_info(self) -> Dict[str, Any]:
        """قراءة الذاكرة العشوائية (RAM) من /proc/meminfo."""
        total_kb = 0
        avail_kb = 0
        free_kb = 0
        buffers_kb = 0
        cached_kb = 0

        try:
            with open("/proc/meminfo", "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    parts = line.split(":")
                    if len(parts) < 2:
                        continue
                    key = parts[0].strip()
                    val_tokens = parts[1].strip().split()
                    if not val_tokens:
                        continue
                    val = int(val_tokens[0])
                    if key == "MemTotal":
                        total_kb = val
                    elif key == "MemAvailable":
                        avail_kb = val
                    elif key == "MemFree":
                        free_kb = val
                    elif key == "Buffers":
                        buffers_kb = val
                    elif key == "Cached":
                        cached_kb = val
        except Exception:
            pass

        if avail_kb <= 0 and total_kb > 0:
            avail_kb = free_kb + buffers_kb + cached_kb

        if total_kb <= 0:
            return {
                "total_mb": 0.0,
                "available_mb": 0.0,
                "free_pct": 50.0,
            }

        free_pct = max(0.0, min(100.0, (avail_kb / total_kb) * 100.0))
        return {
            "total_mb": round(total_kb / 1024.0, 1),
            "available_mb": round(avail_kb / 1024.0, 1),
            "free_pct": round(free_pct, 1),
        }

    def get_cpu_load(self) -> Dict[str, Any]:
        """قراءة حمل المعالج النسبي."""
        cpu_count = os.cpu_count() or 1
        try:
            load1, load5, load15 = os.getloadavg()
        except Exception:
            load1, load5, load15 = 0.0, 0.0, 0.0

        norm_load = max(0.0, load1 / float(cpu_count))
        return {
            "load_1m": round(load1, 2),
            "load_5m": round(load5, 2),
            "load_15m": round(load15, 2),
            "cpu_count": cpu_count,
            "normalized_load": round(norm_load, 2),
        }

    def get_storage_info(self, path: Optional[str] = None) -> Dict[str, Any]:
        target = path or self.base_dir
        try:
            usage = shutil.disk_usage(target)
            free_pct = (usage.free / usage.total) * 100.0 if usage.total > 0 else 0.0
            return {
                "total_gb": round(usage.total / (1024 ** 3), 2),
                "free_gb": round(usage.free / (1024 ** 3), 2),
                "free_pct": round(free_pct, 1),
            }
        except Exception:
            return {"total_gb": 0.0, "free_gb": 0.0, "free_pct": 0.0}

    def detect_screen_state(
        self,
        battery_info: Optional[Dict[str, Any]] = None,
        cpu_info: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        محاولة رصد حالة الشاشة بطبقات متدرجة تحترم قيود أندرويد الحديثة:
        1. فحص dumpsys power / display إن كان متاحاً.
        2. فحص ملفات إضاءة الشاشة في /sys/class/backlight أو leds.
        3. تقدير استدلالي آمن عند حجب الصلاحيات من النظام.
        """
        if self._has_dumpsys:
            code, out = self._run_cmd(["dumpsys", "power"], timeout=1.5)
            if code == 0 and out:
                lower = out.lower()
                if "mwakefulness=awake" in lower or "display power: state=on" in lower:
                    return {"state": "ON", "method": "dumpsys_power", "confidence": 0.95}
                if "mwakefulness=asleep" in lower or "mwakefulness=dozing" in lower or "display power: state=off" in lower:
                    return {"state": "OFF", "method": "dumpsys_power", "confidence": 0.95}

            code2, out2 = self._run_cmd(["dumpsys", "display"], timeout=1.5)
            if code2 == 0 and out2:
                lower2 = out2.lower()
                if "mscreenstate=on" in lower2 or "state=on" in lower2:
                    return {"state": "ON", "method": "dumpsys_display", "confidence": 0.90}
                if "mscreenstate=off" in lower2 or "state=off" in lower2:
                    return {"state": "OFF", "method": "dumpsys_display", "confidence": 0.90}

        backlight_patterns = [
            "/sys/class/backlight/*/brightness",
            "/sys/class/leds/lcd-backlight/brightness",
            "/sys/class/leds/*backlight*/brightness",
        ]
        for pattern in backlight_patterns:
            for bpath in glob.glob(pattern):
                try:
                    with open(bpath, "r", encoding="utf-8", errors="ignore") as f:
                        val = int(f.read().strip())
                        return {
                            "state": "ON" if val > 0 else "OFF",
                            "method": "sys_backlight",
                            "confidence": 0.85,
                        }
                except Exception:
                    continue

        # تقدير استدلالي لطيف إذا منع أندرويد قراءة الشاشة مباشرة
        if battery_info is None:
            battery_info = self.get_battery_status()
        if cpu_info is None:
            cpu_info = self.get_cpu_load()

        if battery_info.get("is_charging"):
            return {"state": "UNKNOWN", "method": "heuristic_charging", "confidence": 0.4}

        if cpu_info.get("normalized_load", 0.0) > 0.75:
            return {"state": "UNKNOWN", "method": "heuristic_busy", "confidence": 0.5}

        return {"state": "UNKNOWN", "method": "heuristic_idle", "confidence": 0.3}

    def get_physical_field(self, cooldown_sec: float = 45.0) -> Dict[str, Any]:
        """قراءة اختيارية لطيفة لمجسات الحركة والمغناطيسية عبر termux-sensor."""
        now = time.time()
        if (now - self._last_phys_ts) < cooldown_sec:
            return self._last_phys
        self._last_phys_ts = now
        if not self._has_termux_sensor:
            self._last_phys = {"available": False, "source": "no_termux_sensor"}
            return self._last_phys
        code, out = self._run_cmd(["termux-sensor", "-n", "1", "-s", "accelerometer,magnetic"], timeout=3.0)
        if code != 0 or not out:
            self._last_phys = {"available": False, "source": "unavailable"}
            return self._last_phys
        try:
            data = json.loads(out)
            res: Dict[str, Any] = {"available": True, "source": "termux-sensor", "ts": now}
            for k, v in data.items():
                vals = v.get("values") if isinstance(v, dict) else None
                if not isinstance(vals, list) or len(vals) < 3:
                    continue
                kl = k.lower()
                x, y, z = float(vals[0]), float(vals[1]), float(vals[2])
                mag = math.sqrt(x * x + y * y + z * z)
                if "accel" in kl and "motion_energy" not in res:
                    res["accel_mag"] = round(mag, 3)
                    res["motion_energy"] = round(abs(mag - 9.81), 3)
                elif "mag" in kl and "mag_ut" not in res:
                    res["mag_ut"] = round(mag, 2)
            self._last_phys = res
            return res
        except Exception:
            self._last_phys = {"available": False, "source": "parse_err"}
            return self._last_phys


    def compute_subjective_time(self, expected_interval: float = 3.0) -> Dict[str, Any]:
        """حساب الساعة الذاتية ورصد السبات القسري الناتج عن إغلاق النظام أو تعليق أندرويد."""
        now = time.time()
        delta_wall = now - self._last_wall_ts
        self._last_wall_ts = now
        self._subjective_tick_count += 1

        dormancy_detected = False
        gap_sec = 0.0
        # إذا كان الفارق أكبر من 5 أضعاف النبضة، فهذا سبات للنظام وليس تغيراً في البيئة
        if delta_wall > max(15.0, expected_interval * 5.0):
            dormancy_detected = True
            gap_sec = round(delta_wall, 2)
            self._last_dormancy_event = {
                "detected_at": now,
                "gap_sec": gap_sec,
                "tick": self._subjective_tick_count
            }

        return {
            "subjective_ticks": self._subjective_tick_count,
            "wall_timestamp": now,
            "dormancy_detected": dormancy_detected,
            "dormancy_gap_sec": gap_sec,
            "last_dormancy": self._last_dormancy_event
        }

    def compute_relative_stress(self, battery: Dict[str, Any], memory: Dict[str, Any], cpu: Dict[str, Any]) -> float:
        """تطبيع الإجهاد الفيزيائي إلى مؤشر نسبي لا-بُعدي [0.0 - 1.0] لمعايرة الفارق بين الهاتف والتابلت."""
        temp = float(battery.get("temperature", 30.0))
        temp_stress = max(0.0, min(1.0, (temp - 32.0) / 12.0))  # 32C=0.0 -> 44C=1.0

        ram_free_pct = float(memory.get("free_pct", 50.0))
        ram_stress = max(0.0, min(1.0, (25.0 - ram_free_pct) / 20.0))  # 25%=0.0 -> 5%=1.0

        cpu_load = float(cpu.get("normalized_load", 0.3))
        cpu_stress = max(0.0, min(1.0, cpu_load / 1.5))

        # مركب الإجهاد الكلي الموزون
        total_stress = 0.45 * temp_stress + 0.30 * ram_stress + 0.25 * cpu_stress
        return round(max(0.0, min(1.0, total_stress)), 4)

    def evaluate_tide(self, truce_active: bool = False) -> Dict[str, Any]:
        """تقييم حالة الجسد والبيئة وتحديد إيقاع النبض وميزانية الموارد."""
        battery = self.get_battery_status()
        memory = self.get_memory_info()
        cpu = self.get_cpu_load()
        storage = self.get_storage_info()
        screen = self.detect_screen_state(battery, cpu)

        pct = battery["percentage"]
        temp = battery["temperature"]
        is_charging = battery["is_charging"]
        ram_free_pct = memory["free_pct"]
        norm_load = cpu["normalized_load"]
        screen_state = screen["state"]

        if truce_active:
            tide = TideState.TRUCE_PAUSED
            pulse_interval = 3.0
            metabolic_budget = 0.0
            reason = "هدنة فورية مفعلة من الإنسان"
        elif temp >= 43.0 or (pct <= 15 and not is_charging) or ram_free_pct <= 10.0:
            tide = TideState.CRITICAL_REST
            pulse_interval = 20.0
            metabolic_budget = 0.05
            reason = f"حالة وقاية حرجة (بطارية={pct}%، حرارة={temp}C، رام متاح={ram_free_pct}%)"
        elif screen_state == "ON":
            tide = TideState.ACTIVE_TIDE_OUT
            if is_charging:
                pulse_interval = 6.0
                metabolic_budget = 0.25
                reason = "الشاشة مضاءة مع وجود شاحن -> انسحاب جزئي للظل"
            else:
                pulse_interval = 12.0
                metabolic_budget = 0.12
                reason = "الإنسان يستخدم الهاتف -> انسحاب كامل للظل"
        elif screen_state == "OFF":
            tide = TideState.CALM_FLOW_IN
            if is_charging:
                pulse_interval = 1.5
                metabolic_budget = 1.0
                reason = "الشاشة مطفأة وعلى الشاحن -> مدّ معرفي كامل"
            else:
                pulse_interval = 2.8
                metabolic_budget = 0.70
                reason = "الشاشة مطفأة -> استكشاف هادئ متزن"
        else:
            # الشاشة UNKNOWN بسبب قيود الصلاحيات
            if is_charging:
                tide = TideState.CALM_FLOW_IN
                pulse_interval = 2.0
                metabolic_budget = 0.85
                reason = "الهاتف على الشاحن (حالة الشاشة محجوبة) -> مدّ معرفي"
            elif norm_load > 0.75:
                tide = TideState.ACTIVE_TIDE_OUT
                pulse_interval = 8.0
                metabolic_budget = 0.20
                reason = "حمل معالج مرتفع يُرجّح نشاط المستخدم -> تباطؤ احترامي"
            else:
                tide = TideState.CALM_FLOW_IN
                pulse_interval = 3.5
                metabolic_budget = 0.55
                reason = "البيئة مستقرة وهادئة -> استكشاف متدرج"

        ret_dict = {
            "timestamp": time.time(),
            "tide": tide,
            "reason": reason,
            "pulse_interval": pulse_interval,
            "metabolic_budget": metabolic_budget,
            "battery": battery,
            "memory": memory,
            "cpu": cpu,
            "storage": storage,
            "screen": screen,
            "wake_lock_active": self._wake_lock_active,
            "relative_stress": self.compute_relative_stress(battery, memory, cpu),
            "subjective_clock": self.compute_subjective_time(pulse_interval),
        }
        if hasattr(self, "get_physical_field"):
            ret_dict["physical_field"] = self.get_physical_field() if tide == TideState.CALM_FLOW_IN else getattr(self, "_last_phys", {})
        return ret_dict


def probe_file_raw(filepath: str, max_bytes: int = 65536) -> Optional[Dict[str, Any]]:
    """
    تشريح الملف كبيانات خام (للغواص العميق ومختبر الأدوات):
    يقيس الإنتروبيا، نسبة الانضغاط، التماثل البنيوي، نسبة النص القابل للقراءة،
    ويولد متجهاً رقمياً مكوناً من 32 قيمة لتغذية الأدوات الرياضية للكيان.
    """
    try:
        if not os.path.isfile(filepath) or os.path.islink(filepath):
            return None
        st = os.stat(filepath)
        file_size = st.st_size
        mtime = st.st_mtime

        if file_size == 0:
            return {
                "path": filepath,
                "size_bytes": 0,
                "sampled_bytes": 0,
                "mtime": mtime,
                "entropy": 0.0,
                "compression_ratio": 1.0,
                "symmetry_score": 1.0,
                "printable_ratio": 1.0,
                "unique_byte_ratio": 0.0,
                "is_text_like": True,
                "sha256_prefix": hashlib.sha256(b"").hexdigest()[:16],
                "signal_vector": [0.0] * 32,
            }

        with open(filepath, "rb") as f:
            data = f.read(max_bytes)

        n = len(data)
        if n == 0:
            return None

        # 1. إنتروبيا شانون (0.0 .. 8.0 بت/بايت)
        counts = Counter(data)
        entropy = 0.0
        for cnt in counts.values():
            p = cnt / n
            entropy -= p * math.log2(p)

        # 2. نسبة الانضغاط عبر zlib
        compressed = zlib.compress(data, level=6)
        compression_ratio = len(compressed) / float(n)

        # 3. درجة التماثل البنيوي (مقارنة النصف الأول بعكس النصف الثاني)
        half = min(n // 2, 4096)
        if half > 0:
            left = data[:half]
            right = data[-half:][::-1]
            diff_sum = sum(abs(a - b) for a, b in zip(left, right))
            symmetry_score = 1.0 - (diff_sum / (half * 255.0))
        else:
            symmetry_score = 1.0

        # 4. نسبة البايتات النصية القابلة للطباعة أو UTF-8 متعدد البايتات
        printable_count = sum(
            1 for b in data
            if b in (9, 10, 13) or (32 <= b <= 126) or b >= 128
        )
        printable_ratio = printable_count / float(n)

        null_ratio = counts.get(0, 0) / float(n)
        is_text_like = (printable_ratio >= 0.85) and (null_ratio < 0.02)

        # 5. متجه إشارة مكون من 32 خانة (0.0 .. 1.0) للتحليل الرياضي بالأدوات
        bins = 32
        signal_vector: List[float] = []
        step = max(1, n // bins)
        for i in range(bins):
            start = (i * n) // bins
            end = ((i + 1) * n) // bins
            if end <= start:
                end = min(n, start + 1)
            chunk = data[start:end] if start < n else b"\x00"
            avg_val = sum(chunk) / (len(chunk) * 255.0) if chunk else 0.0
            signal_vector.append(round(avg_val, 5))

        return {
            "path": filepath,
            "size_bytes": file_size,
            "sampled_bytes": n,
            "mtime": mtime,
            "entropy": round(entropy, 4),
            "compression_ratio": round(compression_ratio, 4),
            "symmetry_score": round(max(0.0, min(1.0, symmetry_score)), 4),
            "printable_ratio": round(printable_ratio, 4),
            "unique_byte_ratio": round(len(counts) / 256.0, 4),
            "is_text_like": is_text_like,
            "sha256_prefix": hashlib.sha256(data).hexdigest()[:16],
            "signal_vector": signal_vector,
        }
    except (PermissionError, OSError, ValueError):
        return None


if __name__ == "__main__":
    monitor = SensesMonitor()
    snapshot = monitor.evaluate_tide(truce_active=False)
    print("=== اختبار الحواس الفيزيائية للكيان ===")
    print(json.dumps(snapshot, ensure_ascii=False, indent=2))
    self_probe = probe_file_raw(__file__)
    if self_probe:
        preview = {k: v for k, v in self_probe.items() if k != "signal_vector"}
        preview["signal_vector_len"] = len(self_probe["signal_vector"])
        print("\n=== اختبار تشريح البيانات الخام (senses.py) ===")
        print(json.dumps(preview, ensure_ascii=False, indent=2))
