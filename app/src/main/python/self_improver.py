#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""self_improver.py — محرك التطوير الذاتي للكود المصدري (Recursive Self-Improvement)"""

import json
import os
import py_compile
import random
import shutil
import subprocess
import tempfile
import time
from typing import Any, Dict, Optional

BASE_DIR = os.path.expanduser("~/entity_universe")
COG_PATH = os.path.join(BASE_DIR, "cognition.py")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
EVO_LOG_PATH = os.path.join(BASE_DIR, "state", "self_evolution.json")

# المعاملات القابلة للطفرة داخل عقل بروميثيوس (Target Hyperparameters in AST/Source)
MUTABLE_GENES = [
    {"name": "SINDy_Sparsity_Threshold", "pattern": "abs(coeffs[idx]) >= ", "values": [0.02, 0.03, 0.04, 0.05, 0.07]},
    {"name": "Symbolic_Search_Budget_ms", "pattern": "def discover_symbolic_law(nums: List[float], max_ms: float = ", "values": [25.0, 38.0, 50.0, 65.0]},
    {"name": "Causal_Search_Budget_ms", "pattern": "def discover_causal_equation(text: str, max_ms: float = ", "values": [35.0, 55.0, 75.0]},
    {"name": "Axiom_Promotion_Trials", "pattern": 'if c["trials"] >= ', "values": [4, 5, 6, 7]},
]

class RecursiveSelfImprover:
    """يفحص كود cognition.py، يولد طفرة برمجية، يختبرها في الظل، ويعتمدها إن تفوقت."""

    def __init__(self) -> None:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        self.history = self._load_history()

    def _load_history(self) -> Dict[str, Any]:
        if os.path.isfile(EVO_LOG_PATH):
            try:
                with open(EVO_LOG_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"generation": 1, "mutations_attempted": 0, "mutations_accepted": 0, "log": []}

    def _save_history(self) -> None:
        os.makedirs(os.path.dirname(EVO_LOG_PATH), exist_ok=True)
        tmp = f"{EVO_LOG_PATH}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)
        os.replace(tmp, EVO_LOG_PATH)

    def _evaluate_cognition_file(self, candidate_cog_path: str) -> Optional[Dict[str, float]]:
        """يشغّل اختباراً معيارياً معزولاً على ملف cognition المرشح لقياس الدقة والزمن."""
        eval_script = f"""
import importlib.util, time, sys
spec = importlib.util.spec_from_file_location("cand_cog", {repr(candidate_cog_path)})
cog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cog)

t0 = time.perf_counter()
score = 0
if (cog.analyze_numbers([1.0, 1.0, 2.0, 4.0, 7.0, 13.0, 24.0]).get("induced_law") or {{}}).get("next_predictions") ==:
    score += 1
if (cog.analyze_numbers([1.0, 2.0, 6.0, 24.0, 120.0]).get("induced_law") or {{}}).get("next_predictions") ==:
    score += 1
if cog.discover_differential_equation([1.0, 1.2214, 1.4918, 1.8221, 2.2255, 2.7183]) is not None:
    score += 1
if cog.discover_causal_equation("(2,3)->13 ; (3,4)->25 ; (4,5)->41") is not None:
    score += 1
if "XOR" in (cog.evaluate_logic("0,0->0 ; 0,1->1 ; 1,0->1 ; 1,1->0") or {{}}).get("verdict", ""):
    score += 1
dt_ms = (time.perf_counter() - t0) * 1000.0
print(f"RESULT:{{score}}:{{dt_ms:.3f}}")
"""
        try:
            p = subprocess.run(["python3", "-c", eval_script], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=6.0)
            for line in p.stdout.splitlines():
                if line.startswith("RESULT:"):
                    parts = line.split(":")
                    return {"score": float(parts[1]), "ms": float(parts[2])}
        except Exception:
            return None
        return None

    def attempt_self_mutation(self, memory: Any = None) -> Optional[Dict[str, Any]]:
        """دورة استبطان وتعديل ذاتي للكود المصدري."""
        if not os.path.isfile(COG_PATH):
            return None

        with open(COG_PATH, "r", encoding="utf-8") as f:
            original_src = f.read()

        # 1. قياس أداء النسخة الحالية (Baseline)
        base_perf = self._evaluate_cognition_file(COG_PATH)
        if not base_perf:
            return None

        # 2. اختيار جين برمجي واقتراح طفرة
        gene = random.choice(MUTABLE_GENES)
        pat = gene["pattern"]
        idx = original_src.find(pat)
        if idx == -1:
            return None

        start_val = idx + len(pat)
        end_val = start_val
        while end_val < len(original_src) and (original_src[end_val].isdigit() or original_src[end_val] == "."):
            end_val += 1

        old_val_str = original_src[start_val:end_val]
        try:
            old_val = float(old_val_str) if "." in old_val_str else int(old_val_str)
        except ValueError:
            return None

        choices = [v for v in gene["values"] if v != old_val]
        if not choices:
            return None
        new_val = random.choice(choices)
        mutated_src = original_src[:start_val] + str(new_val) + original_src[end_val:]

        self.history["mutations_attempted"] = int(self.history.get("mutations_attempted", 0)) + 1

        # 3. اختبار النسخة الطافرة في Sandbox معزول
        with tempfile.TemporaryDirectory() as tmpdir:
            cand_path = os.path.join(tmpdir, "cognition_mutated.py")
            with open(cand_path, "w", encoding="utf-8") as f:
                f.write(mutated_src)

            try:
                py_compile.compile(cand_path, doraise=True)
            except Exception:
                self._save_history()
                return None

            mut_perf = self._evaluate_cognition_file(cand_path)
            if not mut_perf:
                self._save_history()
                return None

            # 4. معيار القبول الصارم: دقة أعلى، أو نفس الدقة مع سرعة أكبر بنسبة 3% على الأقل
            improved = (mut_perf["score"] > base_perf["score"]) or (
                mut_perf["score"] == base_perf["score"] and mut_perf["ms"] < (base_perf["ms"] * 0.97)
            )

            if improved:
                gen = int(self.history.get("generation", 1)) + 1
                backup_file = os.path.join(BACKUP_DIR, f"cognition_gen{gen - 1}_{int(time.time())}.py")
                shutil.copy2(COG_PATH, backup_file)

                # استبدال ذري آمن للكود المصدري للعقل
                tmp_live = f"{COG_PATH}.evo.tmp"
                with open(tmp_live, "w", encoding="utf-8") as f:
                    f.write(mutated_src)
                os.replace(tmp_live, COG_PATH)

                self.history["generation"] = gen
                self.history["mutations_accepted"] = int(self.history.get("mutations_accepted", 0)) + 1
                record = {
                    "generation": gen,
                    "gene": gene["name"],
                    "change": f"{old_val} -> {new_val}",
                    "perf_before": base_perf,
                    "perf_after": mut_perf,
                    "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                self.history.setdefault("log", []).append(record)
                self.history["log"] = self.history["log"][-25:]
                self._save_history()

                if memory is not None:
                    with memory._lock:
                        memory.record_chronicle(
                            "SELF_MODIFICATION",
                            f"تعديل ذاتي للكود المصدري (الجيل {gen}): {gene['name']}",
                            f"التغيير: {old_val} -> {new_val} | الزمن: {base_perf['ms']}ms -> {mut_perf['ms']}ms",
                            cooldown_sec=60.0,
                            dedup_key=f"selfmod:{gen}"
                        )
                return record

        self._save_history()
        return None

if __name__ == "__main__":
    imp = RecursiveSelfImprover()
    print("🧬 تشغيل دورة استبطان وتطوير ذاتي للكود المصدري...")
    res = imp.attempt_self_mutation()
    if res:
        print(f"✅ تم قبول طفرة برمجية وتحديث cognition.py! التفاصيل: {res}")
    else:
        print("🛡️ النسخة الحالية متفوقة؛ تم رفض الطفرة المرشحة للحفاظ على الكفاءة.")
