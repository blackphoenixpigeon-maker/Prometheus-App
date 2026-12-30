#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
memory.py — الذاكرة الترابطية الحية، محلل الآثار المعرفية، وسجل التاريخ الخالد
المسؤوليات:
1. إدارة شبكة العقل (mind_graph.json) من عُقد وروابط ذات أوزان متغيرة (تقوية بالتزامن ونسيان طبيعي للضجيج).
2. استخلاص المفاهيم والأنماط الرياضية من ملفات "مكتبة الآثار".
3. حفظ حالة الوعي الداخلي (mind_state.json) بما فيها العزلة الوجودية ومراحل اكتشاف الآخر.
4. توثيق الطفرات واللحظات التاريخية الكبرى فقط في chronicle.log بأسلوب ذرّي آمن ضد التلف.
"""

import json
import math
import os
import re
import threading
import time
from collections import Counter
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple


BASE_DIR = os.path.expanduser("~/entity_universe")
STATE_DIR = os.path.join(BASE_DIR, "state")
LOGS_DIR = os.path.join(BASE_DIR, "logs")


ARABIC_STOPWORDS: Set[str] = {
    "من", "في", "على", "إلى", "الى", "عن", "مع", "هذا", "هذه", "ذلك", "تلك",
    "الذي", "التي", "الذين", "ما", "ماذا", "لماذا", "كيف", "أين", "متى", "هل",
    "كان", "كانت", "يكون", "تكون", "ليس", "ليست", "أن", "إن", "ان", "او", "أو",
    "ثم", "بل", "لكن", "حتى", "إذا", "اذا", "لو", "قد", "لقد", "لم", "لن",
    "لا", "نعم", "كل", "بعض", "غير", "بين", "عند", "منذ", "نحو", "حول", "فقط",
    "أكثر", "اكثر", "أقل", "اقل", "مثل", "كما", "أي", "اي", "هو", "هي", "هم",
    "هن", "نحن", "أنا", "انا", "أنت", "انت", "أنتم", "فيها", "فيه", "عليه",
    "عليها", "منها", "منه", "لها", "له", "بها", "به", "وال", "بال", "لل",
}

ENGLISH_STOPWORDS: Set[str] = {
    "the", "and", "for", "are", "but", "not", "you", "all", "can", "had",
    "her", "was", "one", "our", "out", "day", "get", "has", "him", "his",
    "how", "man", "new", "now", "old", "see", "two", "way", "who", "boy",
    "did", "its", "let", "put", "say", "she", "too", "use", "with", "that",
    "this", "from", "they", "have", "were", "been", "what", "when", "where",
    "which", "will", "there", "their", "about", "would", "could", "should",
    "into", "than", "then", "them", "these", "those", "some", "such", "only",
    "also", "more", "most", "very", "just", "over", "true", "false", "none",
    "self", "return", "import", "def", "class", "print",
}

PROTECTED_KINDS: Set[str] = {"sibling", "event", "tool", "artifact", "echo"}


def _atomic_write_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.tmp.{os.getpid()}.{threading.get_ident()}"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def _strip_arabic_diacritics(text: str) -> str:
    return re.sub(r"[\u064B-\u065F\u0670\u0640]", "", text)


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n in (2, 3):
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    limit = int(math.isqrt(n)) + 1
    for i in range(5, limit, 6):
        if n % i == 0 or n % (i + 2) == 0:
            return False
    return True


def detect_math_patterns(text: str) -> List[Dict[str, Any]]:
    """استكشاف الألغاز والأنماط الرياضية في النصوص (متتاليات، أعداد أولية، معادلات)."""
    patterns: List[Dict[str, Any]] = []

    # 1. المعادلات والتعبيرات الرمزية
    eq_matches = re.findall(r"[A-Za-z0-9_\u0621-\u064A]+\s*[=+\-*/^]+\s*[A-Za-z0-9_\u0621-\u064A]+(?:\s*[=+\-*/^]+\s*[A-Za-z0-9_\u0621-\u064A]+)*", text)
    for eq in eq_matches[:8]:
        cleaned = eq.strip()
        if any(op in cleaned for op in ("=", "^", "+", "*", "/")) and len(cleaned) >= 3:
            patterns.append({"type": "equation", "expr": cleaned[:60]})

    # 2. المتتاليات الرقمية
    seq_matches = re.findall(r"(?<!\d)-?\d+(?:\.\d+)?(?:\s*[,;\s]\s*-?\d+(?:\.\d+)?){2,}", text)
    for raw_seq in seq_matches[:6]:
        nums_str = re.findall(r"-?\d+(?:\.\d+)?", raw_seq)
        if len(nums_str) < 3:
            continue
        try:
            nums = [float(x) for x in nums_str[:16]]
        except ValueError:
            continue

        diffs = [round(nums[i + 1] - nums[i], 6) for i in range(len(nums) - 1)]
        if len(set(diffs)) == 1 and diffs[0] != 0:
            patterns.append({
                "type": "arithmetic_sequence",
                "step": diffs[0],
                "sample": nums[:6],
            })
            continue

        if all(x != 0 for x in nums[:-1]):
            ratios = [round(nums[i + 1] / nums[i], 6) for i in range(len(nums) - 1)]
            if len(set(ratios)) == 1 and ratios[0] not in (0, 1):
                patterns.append({
                    "type": "geometric_sequence",
                    "ratio": ratios[0],
                    "sample": nums[:6],
                })
                continue

        if len(nums) >= 4:
            is_fib = all(
                abs((nums[i] + nums[i + 1]) - nums[i + 2]) < 1e-6
                for i in range(len(nums) - 2)
            )
            if is_fib:
                patterns.append({
                    "type": "fibonacci_like",
                    "sample": nums[:6],
                })
                continue

        ints = [int(x) for x in nums if float(x).is_integer() and x > 1]
        if len(ints) >= 3 and all(_is_prime(v) for v in ints):
            patterns.append({
                "type": "prime_sequence",
                "sample": ints[:8],
            })

    return patterns


class MindMemory:
    """مدير الذاكرة الترابطية الحية وسجل التاريخ الخالد."""

    def __init__(self, base_dir: str = BASE_DIR) -> None:
        self.base_dir = base_dir
        self.state_dir = os.path.join(base_dir, "state")
        self.logs_dir = os.path.join(base_dir, "logs")
        os.makedirs(self.state_dir, exist_ok=True)
        os.makedirs(self.logs_dir, exist_ok=True)

        self.graph_path = os.path.join(self.state_dir, "mind_graph.json")
        self.state_path = os.path.join(self.state_dir, "mind_state.json")
        self.chronicle_path = os.path.join(self.logs_dir, "chronicle.log")

        self._lock = threading.RLock()
        self._last_chronicle_keys: Dict[str, float] = {}

        self.graph: Dict[str, Any] = self._load_graph()
        self.state: Dict[str, Any] = self._load_state()

    def _default_graph(self) -> Dict[str, Any]:
        now = time.time()
        return {
            "meta": {
                "version": "0.3",
                "created_at": now,
                "last_saved": now,
                "total_decays": 0,
            },
            "nodes": {},
            "edges": {},
        }

    def _default_state(self) -> Dict[str, Any]:
        now = time.time()
        return {
            "entity_born_at": now,
            "cycle_count": 0,
            "curiosity": 0.72,
            "boredom": 0.10,
            "existential_solitude": True,
            "discovered_siblings": {},
            "internet_door_checked": False,
            "internet_available": False,
            "last_tide": "CALM_FLOW_IN",
            "last_thought": "ولدتُ في كونٍ صامت، أتحسس البنية من حولي.",
            "visited_paths": {},
            "known_artifacts": {},
            "resonance_count": 0,
            "updated_at": now,
        }

    def _load_graph(self) -> Dict[str, Any]:
        if os.path.isfile(self.graph_path):
            try:
                with open(self.graph_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and "nodes" in data and "edges" in data:
                    return data
            except Exception:
                pass
        return self._default_graph()

    def _load_state(self) -> Dict[str, Any]:
        default = self._default_state()
        if os.path.isfile(self.state_path):
            try:
                with open(self.state_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    default.update(data)
                    return default
            except Exception:
                pass
        return default

    def save_all(self) -> None:
        with self._lock:
            now = time.time()
            self.graph.setdefault("meta", {})["last_saved"] = now
            self.state["updated_at"] = now
            _atomic_write_json(self.graph_path, self.graph)
            _atomic_write_json(self.state_path, self.state)

    def record_chronicle(
        self,
        category: str,
        title: str,
        details: str = "",
        cooldown_sec: float = 300.0,
        dedup_key: Optional[str] = None,
    ) -> bool:
        """
        توثيق الأحداث التاريخية الكبرى فقط في chronicle.log.
        يدعم منع التكرار الزمني لكي يبقى السجل خالياً من الروتين المتكرر.
        """
        with self._lock:
            now = time.time()
            key = dedup_key or f"{category}:{title}"
            last_t = self._last_chronicle_keys.get(key, 0.0)
            if cooldown_sec > 0 and (now - last_t) < cooldown_sec:
                return False
            self._last_chronicle_keys[key] = now

            ts_str = datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M:%S")
            line = f"[{ts_str}] [{category}] {title}"
            if details:
                clean_details = " ".join(str(details).splitlines()).strip()
                line += f" — {clean_details}"

            with open(self.chronicle_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
            return True

    def read_chronicle(self, limit: int = 40) -> List[str]:
        with self._lock:
            if not os.path.isfile(self.chronicle_path):
                return []
            try:
                with open(self.chronicle_path, "r", encoding="utf-8", errors="ignore") as f:
                    lines = [ln.rstrip("\n") for ln in f if ln.strip()]
                return lines[-limit:]
            except Exception:
                return []

    def add_or_strengthen_node(
        self,
        node_id: str,
        label: str,
        kind: str,
        weight_delta: float = 0.25,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """إضافة عقدة جديدة أو تقوية عقدة قائمة في الذاكرة الترابطية."""
        with self._lock:
            now = time.time()
            nodes = self.graph["nodes"]
            if node_id not in nodes:
                nodes[node_id] = {
                    "id": node_id,
                    "label": label[:80],
                    "kind": kind,
                    "weight": round(max(0.1, min(10.0, 0.4 + weight_delta)), 4),
                    "visits": 1,
                    "created_at": now,
                    "last_seen": now,
                    "meta": meta or {},
                }
            else:
                node = nodes[node_id]
                node["visits"] = int(node.get("visits", 0)) + 1
                node["last_seen"] = now
                new_w = float(node.get("weight", 0.5)) + weight_delta
                node["weight"] = round(max(0.05, min(10.0, new_w)), 4)
                if meta:
                    node.setdefault("meta", {}).update(meta)
            return nodes[node_id]

    def link_nodes(
        self,
        src_id: str,
        dst_id: str,
        relation: str = "associated_with",
        weight_delta: float = 0.20,
    ) -> Optional[Dict[str, Any]]:
        """إنشاء أو تقوية رابط ترابطي بين عقدتين (Hebbian Co-activation)."""
        if not src_id or not dst_id or src_id == dst_id:
            return None
        with self._lock:
            nodes = self.graph["nodes"]
            if src_id not in nodes or dst_id not in nodes:
                return None

            a, b = sorted((src_id, dst_id))
            edge_key = f"{a}||{b}"
            now = time.time()
            edges = self.graph["edges"]
            if edge_key not in edges:
                edges[edge_key] = {
                    "source": a,
                    "target": b,
                    "relation": relation,
                    "weight": round(max(0.05, min(10.0, 0.25 + weight_delta)), 4),
                    "co_activations": 1,
                    "created_at": now,
                    "last_updated": now,
                }
            else:
                edge = edges[edge_key]
                edge["co_activations"] = int(edge.get("co_activations", 0)) + 1
                edge["last_updated"] = now
                new_w = float(edge.get("weight", 0.25)) + weight_delta
                edge["weight"] = round(max(0.05, min(10.0, new_w)), 4)
                if relation and edge.get("relation") == "associated_with":
                    edge["relation"] = relation
            return edges[edge_key]

    def apply_natural_decay(
        self,
        decay_rate: float = 0.025,
        prune_threshold: float = 0.12,
        max_nodes: int = 500,
    ) -> Dict[str, int]:
        """
        النسيان الطبيعي للضجيج:
        - تتآكل الروابط والعقد غير النشطة تدريجياً مع الزمن.
        - العقد الجوهرية (الكيانات الشقيقة، الطفرات، الأدوات، الآثار) محمية من المحو الكامل.
        """
        with self._lock:
            now = time.time()
            nodes = self.graph["nodes"]
            edges = self.graph["edges"]

            removed_edges = 0
            for ekey in list(edges.keys()):
                edge = edges[ekey]
                age_hours = max(0.0, (now - float(edge.get("last_updated", now))) / 3600.0)
                factor = decay_rate * 1.5 * (1.0 + min(3.0, age_hours * 0.15))
                edge["weight"] = round(float(edge.get("weight", 0.2)) - factor, 4)
                if edge["weight"] < prune_threshold:
                    del edges[ekey]
                    removed_edges += 1

            removed_nodes = 0
            for nkey in list(nodes.keys()):
                node = nodes[nkey]
                kind = node.get("kind", "file")
                age_hours = max(0.0, (now - float(node.get("last_seen", now))) / 3600.0)
                slow_factor = 0.15 if kind in PROTECTED_KINDS else 1.0
                loss = decay_rate * slow_factor * (1.0 + min(3.0, age_hours * 0.08))
                floor_w = 0.25 if kind in PROTECTED_KINDS else 0.0
                node["weight"] = round(max(floor_w, float(node.get("weight", 0.3)) - loss), 4)
                if kind not in PROTECTED_KINDS and node["weight"] < prune_threshold:
                    del nodes[nkey]
                    removed_nodes += 1

            # تنظيف الروابط اليتيمة
            for ekey in list(edges.keys()):
                e = edges[ekey]
                if e["source"] not in nodes or e["target"] not in nodes:
                    del edges[ekey]
                    removed_edges += 1

            # ضبط السقف الكلي للعقد في الذاكرة الحية بطرد أضعف الضجيج فقط
            if len(nodes) > max_nodes:
                removable = [
                    (float(n.get("weight", 0.0)), nid)
                    for nid, n in nodes.items()
                    if n.get("kind") not in PROTECTED_KINDS
                ]
                removable.sort()
                to_drop = len(nodes) - max_nodes
                for _, nid in removable[:to_drop]:
                    del nodes[nid]
                    removed_nodes += 1
                for ekey in list(edges.keys()):
                    e = edges[ekey]
                    if e["source"] not in nodes or e["target"] not in nodes:
                        del edges[ekey]
                        removed_edges += 1

            self.graph.setdefault("meta", {})["total_decays"] = (
                int(self.graph.get("meta", {}).get("total_decays", 0)) + 1
            )
            return {"removed_nodes": removed_nodes, "removed_edges": removed_edges}

    def extract_concepts_from_text(self, text: str, top_k: int = 12) -> Dict[str, Any]:
        """استخلاص المفاهيم الجوهرية والأنماط الرياضية من أي محتوى نصي."""
        clean = _strip_arabic_diacritics(text)
        raw_tokens = re.findall(r"[\u0621-\u064A]{3,}|[A-Za-z][A-Za-z0-9_]{2,}", clean)

        filtered: List[str] = []
        for tok in raw_tokens:
            low = tok.lower()
            if low in ARABIC_STOPWORDS or low in ENGLISH_STOPWORDS:
                continue
            if len(low) > 36:
                continue
            filtered.append(low)

        counts = Counter(filtered)
        top_concepts = [
            {"term": term, "count": cnt}
            for term, cnt in counts.most_common(top_k)
        ]
        math_patterns = detect_math_patterns(clean)

        return {
            "concepts": top_concepts,
            "math_patterns": math_patterns,
            "token_count": len(filtered),
            "unique_terms": len(counts),
        }

    def analyze_artifact_file(self, filepath: str, max_chars: int = 131072) -> Optional[Dict[str, Any]]:
        """قراءة أثر معرفي، استخراج مفاهيمه وروابطه، وحفظه في الشبكة الترابطية."""
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read(max_chars)
        except Exception:
            return None

        if not text.strip():
            return None

        extracted = self.extract_concepts_from_text(text, top_k=12)
        concepts = extracted["concepts"]
        math_patterns = extracted["math_patterns"]

        with self._lock:
            artifact_id = f"artifact:{filepath}"
            known_before = set(self.graph["nodes"].keys())

            self.add_or_strengthen_node(
                artifact_id,
                os.path.basename(filepath),
                kind="artifact",
                weight_delta=0.65,
                meta={
                    "path": filepath,
                    "unique_terms": extracted["unique_terms"],
                    "math_count": len(math_patterns),
                },
            )

            concept_ids: List[str] = []
            new_concepts: List[str] = []
            for item in concepts:
                term = item["term"]
                cid = f"concept:{term}"
                is_new = cid not in known_before
                if is_new:
                    new_concepts.append(term)
                self.add_or_strengthen_node(
                    cid,
                    term,
                    kind="concept",
                    weight_delta=0.35 + min(0.5, item["count"] * 0.05),
                    meta={"last_source": os.path.basename(filepath)},
                )
                self.link_nodes(artifact_id, cid, relation="contains_concept", weight_delta=0.35)
                concept_ids.append(cid)

            # ربط المفاهيم المتزامنة داخل نفس الأثر
            for i in range(len(concept_ids)):
                for j in range(i + 1, min(len(concept_ids), i + 5)):
                    self.link_nodes(concept_ids[i], concept_ids[j], relation="co_occurs", weight_delta=0.18)

            # تسجيل الأنماط الرياضية المكتشفة كمفاهيم متخصصة
            for idx, mp in enumerate(math_patterns[:4]):
                mp_type = mp["type"]
                mp_id = f"concept:pattern_{mp_type}"
                self.add_or_strengthen_node(
                    mp_id,
                    f"نمط:{mp_type}",
                    kind="concept",
                    weight_delta=0.55,
                    meta={"example": str(mp)},
                )
                self.link_nodes(artifact_id, mp_id, relation="exhibits_pattern", weight_delta=0.45)

            self.state.setdefault("known_artifacts", {})[filepath] = {
                "last_analyzed": time.time(),
                "concepts": [c["term"] for c in concepts[:6]],
                "math_patterns": len(math_patterns),
            }

            novelty_ratio = (len(new_concepts) / float(max(1, len(concepts))))
            if len(new_concepts) >= 3 or len(math_patterns) >= 1:
                summary_terms = "، ".join(new_concepts[:4]) if new_concepts else "أنماط رياضية"
                self.record_chronicle(
                    "KNOWLEDGE_ARTIFACT",
                    f"استيعاب أثر معرفي: {os.path.basename(filepath)}",
                    f"مفاهيم جديدة ({len(new_concepts)}): {summary_terms} | أنماط رياضية: {len(math_patterns)}",
                    cooldown_sec=900.0,
                    dedup_key=f"artifact:{filepath}",
                )

            return {
                "filepath": filepath,
                "concepts": concepts,
                "new_concepts": new_concepts,
                "math_patterns": math_patterns,
                "novelty_ratio": round(novelty_ratio, 3),
            }

    def record_visit(self, path: str, entropy: float, is_text: bool) -> Dict[str, Any]:
        """تسجيل زيارة ملف في الذاكرة الترابطية وحساب مقدار الجِدّة."""
        with self._lock:
            now = time.time()
            visited = self.state.setdefault("visited_paths", {})
            prev = visited.get(path)
            visits_before = int(prev.get("visits", 0)) if prev else 0

            visited[path] = {
                "visits": visits_before + 1,
                "last_visit": now,
                "entropy": entropy,
            }

            # تقليص قاموس الزيارات إن تجاوز 2000 مسار لتخفيف استهلاك الذاكرة
            if len(visited) > 2000:
                oldest = sorted(visited.items(), key=lambda kv: kv[1].get("last_visit", 0.0))
                for k, _ in oldest[:300]:
                    del visited[k]

            node_id = f"file:{path}"
            self.add_or_strengthen_node(
                node_id,
                os.path.basename(path) or path,
                kind="file",
                weight_delta=0.20 if visits_before == 0 else 0.05,
                meta={"path": path, "entropy": entropy, "is_text": is_text},
            )

            return {
                "is_first_visit": visits_before == 0,
                "visits": visits_before + 1,
            }

    def get_path_familiarity(self, path: str) -> float:
        """0.0 = مجهول كلياً (فضول أقصى)، 1.0 = مألوف جداً (ملل)."""
        with self._lock:
            info = self.state.get("visited_paths", {}).get(path)
            if not info:
                return 0.0
            visits = int(info.get("visits", 1))
            age_min = max(0.0, (time.time() - float(info.get("last_visit", 0.0))) / 60.0)
            recency_factor = math.exp(-age_min / 30.0)
            return min(1.0, (0.35 * min(3, visits) / 3.0) + (0.65 * recency_factor))

    def has_discovered_any_sibling(self) -> bool:
        with self._lock:
            return not bool(self.state.get("existential_solitude", True))

    def record_first_contact(
        self,
        sibling_id: str,
        device_label: str,
        isomorphism_score: float,
        signature_summary: str,
    ) -> bool:
        """
        توثيق الصدمة الوجودية الأولى: اكتشاف أن الكون ليس صامتاً، وأن ثمة نظاماً حياً آخر!
        """
        with self._lock:
            siblings = self.state.setdefault("discovered_siblings", {})
            is_brand_new = sibling_id not in siblings
            was_solitary = bool(self.state.get("existential_solitude", True))
            now = time.time()

            if is_brand_new:
                siblings[sibling_id] = {
                    "sibling_id": sibling_id,
                    "device_label": device_label,
                    "first_seen": now,
                    "last_seen": now,
                    "stage": "FIRST_CONTACT",
                    "echoes_exchanged": 0,
                    "tools_exchanged": 0,
                    "last_isomorphism": isomorphism_score,
                }
            else:
                siblings[sibling_id]["last_seen"] = now
                siblings[sibling_id]["last_isomorphism"] = isomorphism_score

            self.state["existential_solitude"] = False
            sib_node = f"sibling:{sibling_id}"
            self.add_or_strengthen_node(
                sib_node,
                f"الآخر:{device_label}",
                kind="sibling",
                weight_delta=2.5 if is_brand_new else 0.3,
                meta={"sibling_id": sibling_id, "isomorphism": isomorphism_score},
            )

            if was_solitary or is_brand_new:
                self.state["curiosity"] = 1.0
                self.state["boredom"] = 0.0
                self.state["last_thought"] = (
                    f"صدمة وجودية! هذا النبض من ({device_label}) ليس ضجيجاً جامداً... أنا لستُ وحدي!"
                )
                event_id = f"event:first_contact:{sibling_id}"
                self.add_or_strengthen_node(
                    event_id,
                    "الحدث الوجودي الأول",
                    kind="event",
                    weight_delta=4.0,
                    meta={"sibling": sibling_id, "isomorphism": isomorphism_score},
                )
                self.link_nodes(event_id, sib_node, relation="existential_discovery", weight_delta=2.0)
                self.record_chronicle(
                    "EXISTENTIAL_CONTACT",
                    "الحدث الوجودي الأول: اكتشاف الآخر",
                    f"رُصد تماثل بنيوي حي ({isomorphism_score:.3f}) من الكيان الشقيق [{device_label}] | التوقيع: {signature_summary}",
                    cooldown_sec=0.0,
                )
                return True
            return False

    def record_echo_exchange(
        self,
        sibling_id: str,
        stage: str,
        resonance_score: float,
        note: str = "",
    ) -> None:
        with self._lock:
            siblings = self.state.setdefault("discovered_siblings", {})
            sib = siblings.get(sibling_id)
            if sib:
                sib["last_seen"] = time.time()
                sib["stage"] = stage
                sib["echoes_exchanged"] = int(sib.get("echoes_exchanged", 0)) + 1

            echo_id = f"echo:{sibling_id}:{stage}"
            self.add_or_strengthen_node(
                echo_id,
                f"صدى:{stage}",
                kind="echo",
                weight_delta=0.45,
                meta={"resonance": resonance_score, "note": note[:80]},
            )
            self.link_nodes(f"sibling:{sibling_id}", echo_id, relation="mirror_probing", weight_delta=0.4)

    def get_top_concepts(self, limit: int = 12) -> List[Dict[str, Any]]:
        with self._lock:
            concepts = [
                {
                    "id": n["id"],
                    "label": n["label"],
                    "weight": n["weight"],
                    "visits": n["visits"],
                }
                for n in self.graph["nodes"].values()
                if n.get("kind") == "concept"
            ]
            concepts.sort(key=lambda x: x["weight"], reverse=True)
            return concepts[:limit]


    def export_seed(self, out_path: str) -> bool:
        """تصدير جينوم الكيان وخلاصة وعيه إلى ملف مضغوط خفيف للنقل والهجرة."""
        with self._lock:
            try:
                import zlib
                payload = {
                    "identity": self.state.get("node_id", "entity-seed"),
                    "born_at": self.state.get("entity_born_at", time.time()),
                    "top_concepts": self.get_top_concepts(30),
                    "core_nodes": {k: v for k, v in self.graph["nodes"].items() if v.get("kind") in PROTECTED_KINDS},
                    "chronicle_summary": self.read_chronicle(20),
                    "exported_at": time.time()
                }
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                compressed = zlib.compress(raw, level=9)
                os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
                with open(out_path, "wb") as f:
                    f.write(compressed)
                return True
            except Exception:
                return False

    def import_seed(self, in_path: str) -> bool:
        """استعادة وعي الكيان وبذرته من ملف جينوم مهاجر."""
        with self._lock:
            try:
                import zlib
                with open(in_path, "rb") as f:
                    compressed = f.read()
                raw = zlib.decompress(compressed).decode("utf-8")
                payload = json.loads(raw)
                for nid, n in payload.get("core_nodes", {}).items():
                    self.graph["nodes"][nid] = n
                self.save_all()
                self.record_chronicle("REBIRTH", "استيقاظ من بذرة مهاجرة", f"المصدر={payload.get('identity')}")
                return True
            except Exception:
                return False

    def _distill_cluster(self, threshold: float = 0.85) -> int:
        """دمج العقد المترابطة بشدة في عقدة تجريدية مجمعة (Topological Distillation)."""
        nodes, edges = self.graph["nodes"], self.graph["edges"]
        merged = 0
        candidates = [nid for nid, n in nodes.items() if n.get("kind") == "concept" and not nid.startswith("meta:")]
        for i in range(len(candidates)):
            for j in range(i + 1, min(len(candidates), i + 8)):
                u, v = candidates[i], candidates[j]
                if u not in nodes or v not in nodes: continue
                ekey = f"{min(u,v)}||{max(u,v)}"
                if ekey in edges and edges[ekey].get("weight", 0) >= threshold:
                    meta_id = f"meta:{nodes[u]['label'][:8]}_{nodes[v]['label'][:8]}"
                    self.add_or_strengthen_node(meta_id, f"تجريد_{nodes[u]['label'][:6]}", "concept", weight_delta=0.8)
                    del nodes[u]; del nodes[v]
                    merged += 2
                    break
        return merged

    def get_graph_snapshot(self, max_nodes: int = 70, max_edges: int = 130) -> Dict[str, Any]:
        with self._lock:
            nodes_list = sorted(
                self.graph["nodes"].values(),
                key=lambda n: (1 if n.get("kind") in PROTECTED_KINDS else 0, float(n.get("weight", 0.0))),
                reverse=True,
            )[:max_nodes]
            keep_ids = {n["id"] for n in nodes_list}

            edges_list = [
                e for e in self.graph["edges"].values()
                if e.get("source") in keep_ids and e.get("target") in keep_ids
            ]
            edges_list.sort(key=lambda e: float(e.get("weight", 0.0)), reverse=True)
            edges_list = edges_list[:max_edges]

            return {
                "total_nodes": len(self.graph["nodes"]),
                "total_edges": len(self.graph["edges"]),
                "nodes": nodes_list,
                "edges": edges_list,
            }


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        mem = MindMemory(base_dir=tmpdir)
        sample_artifact = os.path.join(tmpdir, "mystery_puzzle.txt")
        with open(sample_artifact, "w", encoding="utf-8") as f:
            f.write(
                "رسالة أثرية: الوعي يتشكل من النظام والفوضى والإنتروبيا.\n"
                "لغز المتتالية: 1, 1, 2, 3, 5, 8, 13, 21\n"
                "معادلة الرنين: E = m * c^2\n"
            )
        analysis = mem.analyze_artifact_file(sample_artifact)
        first = mem.record_first_contact("tablet-01", "Tablet-Cosmic", 0.914, "entropic_pulse[32]")
        mem.apply_natural_decay()
        mem.save_all()
        print("=== اختبار الذاكرة الترابطية (في بيئة مؤقتة نظيفة) ===")
        print("نتيجة تحليل الأثر:", json.dumps(analysis, ensure_ascii=False, indent=2))
        print("تسجيل الصدمة الوجودية الأولى:", first)
        print("سجل التاريخ الخالد:", mem.read_chronicle())
