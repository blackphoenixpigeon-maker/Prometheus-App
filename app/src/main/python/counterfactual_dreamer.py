#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""counterfactual_dreamer.py — محرك الأحلام المضادة للواقع واكتشاف السببية الحقيقية (Pearl's Causal Ladder)"""

import json
import os
import random
import time
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.expanduser("~/entity_universe")
DREAM_LOG_PATH = os.path.join(BASE_DIR, "state", "causal_dreams.json")

class CounterfactualDreamer:
    """يجري محاكاة عكسية على تجارب الكيان لفصل السبب الحقيقي عن الارتباط العابر."""

    def __init__(self) -> None:
        self.episodes: List[Dict[str, bool]] = []
        self.db = self._load_db()

    def _load_db(self) -> Dict[str, Any]:
        if os.path.isfile(DREAM_LOG_PATH):
            try:
                with open(DREAM_LOG_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"dreams_run": 0, "causal_laws": [], "spurious_correlations": []}

    def _save_db(self) -> None:
        os.makedirs(os.path.dirname(DREAM_LOG_PATH), exist_ok=True)
        tmp = f"{DREAM_LOG_PATH}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.db, f, ensure_ascii=False, indent=2)
        os.replace(tmp, DREAM_LOG_PATH)

    def record_episode(self, obs: Dict[str, bool]) -> None:
        """تخزين لقطة سببية من العالم الحقيقي لإعادة تمثيلها في الحلم لاحقاً."""
        if not obs or len(obs) < 3:
            return
        self.episodes.append(dict(obs))
        self.episodes = self.episodes[-60:]

    def dream_step(self, axioms: List[Dict[str, Any]], memory: Any = None) -> Optional[Dict[str, Any]]:
        """تشغيل حلم مضاد للواقع: ماذا لو عكسنا السبب X في الماضي؟"""
        if len(self.episodes) < 6:
            return None

        self.db["dreams_run"] = int(self.db.get("dreams_run", 0)) + 1

        # اختيار فرضية أو زوج من المتغيرات لاختباره سببياً
        keys = list(self.episodes[-1].keys())
        if len(keys) < 2:
            return None

        cause_var, effect_var = random.sample(keys, 2)
        if axioms and random.random() < 0.65:
            ax = random.choice(axioms)
            rk = str(ax.get("rule_key", ""))
            if "->" in rk:
                lhs, out = rk.split("->", 1)
                conds = [c.strip() for c in lhs.split("&") if c.strip()]
                if conds and out.strip() in keys:
                    cand_c = random.choice(conds)
                    if cand_c in keys:
                        cause_var, effect_var = cand_c, out.strip()

        # 1. حساب الارتباط السطحي (Observation)
        both_true = sum(1 for ep in self.episodes if ep.get(cause_var) and ep.get(effect_var))
        cause_true = sum(1 for ep in self.episodes if ep.get(cause_var))
        cause_false_effect_true = sum(1 for ep in self.episodes if not ep.get(cause_var) and ep.get(effect_var))
        cause_false = sum(1 for ep in self.episodes if not ep.get(cause_var))

        if cause_true < 2 or cause_false < 2:
            return None

        p_eff_given_cause = both_true / cause_true
        p_eff_given_no_cause = cause_false_effect_true / cause_false

        # 2. التدخل المضاد للواقع (Counterfactual Necessity - PN):
        # هل يختفي الأثر عند غياب السبب؟
        pn = round(max(0.0, min(1.0, (p_eff_given_cause - p_eff_given_no_cause) / max(1e-6, p_eff_given_cause))), 3)

        known_laws = {x["rule"] for x in self.db.get("causal_laws", [])}
        known_spurious = {x["rule"] for x in self.db.get("spurious_correlations", [])}
        rule_id = f"{cause_var} => {effect_var}"

        # إذا كان الارتباط قوياً ظاهرياً لكن الأثر يحدث حتى بدون السبب -> ارتباط زائف!
        if p_eff_given_cause >= 0.65 and pn < 0.35 and rule_id not in known_spurious:
            entry = {"rule": rule_id, "pn": pn, "verdict": "ارتباط زائف (ليس سبباً ضرورياً)", "ts": time.time()}
            self.db.setdefault("spurious_correlations", []).append(entry)
            self.db["spurious_correlations"] = self.db["spurious_correlations"][-20:]
            self._save_db()
            if memory is not None:
                with memory._lock:
                    memory.record_chronicle(
                        "COUNTERFACTUAL_PRUNE",
                        f"حلم مضاد للواقع: كشف ارتباط زائف ({cause_var} ⇏ {effect_var})",
                        f"الضرورة السببية PN={pn} (الأثر يحدث دون هذا السبب)",
                        cooldown_sec=300.0,
                        dedup_key=f"cf_sp:{rule_id}"
                    )
            return {"kind": "SPURIOUS", "summary": f"كشفتُ في الحلم أن ({cause_var}) ليس سبباً حقيقياً لـ ({effect_var}) [PN={pn}]"}

        # إذا اختفى الأثر بغياب السبب بدرجة عالية -> قانون سببي حتمي!
        if p_eff_given_cause >= 0.70 and pn >= 0.72 and rule_id not in known_laws:
            entry = {"rule": rule_id, "pn": pn, "verdict": "قانون سببي ضروري (Causal Necessity)", "ts": time.time()}
            self.db.setdefault("causal_laws", []).append(entry)
            self.db["causal_laws"] = self.db["causal_laws"][-25:]
            self._save_db()
            if memory is not None:
                with memory._lock:
                    memory.add_or_strengthen_node(f"concept:{cause_var}", cause_var, kind="concept", weight_delta=0.8)
                    memory.add_or_strengthen_node(f"concept:{effect_var}", effect_var, kind="concept", weight_delta=0.8)
                    memory.link_nodes(f"concept:{cause_var}", f"concept:{effect_var}", relation="causes_necessarily", weight_delta=1.2)
                    memory.record_chronicle(
                        "COUNTERFACTUAL_LAW",
                        f"برهان سببي من الحلم: ({cause_var}) سبب ضروري لـ ({effect_var})",
                        f"درجة الضرورة السببية PN={pn}",
                        cooldown_sec=180.0,
                        dedup_key=f"cf_law:{rule_id}"
                    )
            return {"kind": "CAUSAL_LAW", "summary": f"برهنتُ في الحلم أن ({cause_var}) سبب ضروري لـ ({effect_var}) [PN={pn}]"}

        self._save_db()
        return None
