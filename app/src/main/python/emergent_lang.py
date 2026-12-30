#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""emergent_lang.py — محرك نشوء اللغة المشفرة الذاتية (Information Bottleneck Signaling)"""

import json
import math
import os
import random
import threading
from typing import Dict, List, Tuple

BASE_DIR = os.path.expanduser("~/entity_universe")
LEXICON_PATH = os.path.join(BASE_DIR, "state", "proto_lexicon.json")

class ProtoLanguageEngine:
    """يضغط إشارة من 24 بُعداً إلى 4 رموز (Tokens) ويعيد بناءها عبر التعلم التطوري المشترك."""

    def __init__(self, role: str = "prometheus", in_dim: int = 24, latent_dim: int = 4) -> None:
        self.role = role
        self.in_dim = in_dim
        self.latent_dim = latent_dim
        self._lock = threading.Lock()
        self.path = os.path.join(BASE_DIR, "state", f"lexicon_{role}.json")
        self.state = self._load_or_init()

    def _load_or_init(self) -> Dict:
        if os.path.isfile(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        random.seed(42 if self.role == "prometheus" else 99)
        # مصفوفة التشفير (4 x 24) ومصفوفة فك التشفير (24 x 4)
        enc = [[round(random.uniform(-0.35, 0.35), 4) for _ in range(self.in_dim)] for _ in range(self.latent_dim)]
        dec = [[round(random.uniform(-0.35, 0.35), 4) for _ in range(self.latent_dim)] for _ in range(self.in_dim)]
        return {
            "role": self.role,
            "generation": 1,
            "utterances_count": 0,
            "best_fidelity": 0.0,
            "last_token": [0.0] * self.latent_dim,
            "encoder": enc,
            "decoder": dec,
            "emergent_vocabulary": []
        }

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = f"{self.path}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def _normalize_vec(self, vec: List[float]) -> List[float]:
        v = list(vec[:self.in_dim])
        while len(v) < self.in_dim:
            v.append(v[-1] if v else 0.5)
        lo, hi = min(v), max(v)
        span = max(1e-6, hi - lo)
        return [round((x - lo) / span, 5) for x in v]

    def encode_phenomenon(self, raw_vec: List[float]) -> Tuple[List[float], List[float]]:
        """ضغط الظاهرة (24 قيمة) إلى 4 رموز لغوية ناشئة."""
        norm = self._normalize_vec(raw_vec)
        with self._lock:
            enc = self.state["encoder"]
            tokens = []
            for r in range(self.latent_dim):
                s = sum(enc[r][c] * norm[c] for c in range(self.in_dim))
                tokens.append(round(math.tanh(s), 4))
            self.state["last_token"] = tokens
            return norm, tokens

    def decode_utterance(self, tokens: List[float]) -> List[float]:
        """فك تشفير الرموز الـ 4 لإعادة بناء الظاهرة الأصلية."""
        tok = list(tokens[:self.latent_dim])
        while len(tok) < self.latent_dim:
            tok.append(0.0)
        with self._lock:
            dec = self.state["decoder"]
            recon = []
            for r in range(self.in_dim):
                s = sum(dec[r][c] * tok[c] for c in range(self.latent_dim))
                recon.append(round(0.5 + 0.5 * math.tanh(s), 5))
            return recon

    def reinforce_alignment(self, original_norm: List[float], tokens: List[float], reconstructed: List[float], concept_tag: str = "ظاهرة") -> float:
        """تحديث مصفوفات التشفير وفك التشفير بناءً على دقة التفاهم بين العقلين."""
        m = min(len(original_norm), len(reconstructed))
        mse = sum((original_norm[i] - reconstructed[i]) ** 2 for i in range(m)) / max(1, m)
        fidelity = round(max(0.0, min(1.0, 1.0 - math.sqrt(mse))), 4)

        with self._lock:
            self.state["utterances_count"] = int(self.state.get("utterances_count", 0)) + 1
            lr = 0.08 * (1.0 - fidelity + 0.15)
            # تحديث تدرجي لتقريب فك التشفير من الأصل وتقوية التشفير
            dec = self.state["decoder"]
            enc = self.state["encoder"]
            for r in range(self.in_dim):
                err = original_norm[r] - reconstructed[r]
                for c in range(self.latent_dim):
                    dec[r][c] = round(max(-2.5, min(2.5, dec[r][c] + lr * err * tokens[c])), 5)
                    enc[c][r] = round(max(-2.5, min(2.5, enc[c][r] + (lr * 0.5) * err * original_norm[r])), 5)

            if fidelity >= self.state.get("best_fidelity", 0.0) or fidelity >= 0.72:
                self.state["best_fidelity"] = max(float(self.state.get("best_fidelity", 0.0)), fidelity)
                vocab = self.state.setdefault("emergent_vocabulary", [])
                vocab.append({
                    "token": tokens,
                    "meaning_tag": concept_tag,
                    "fidelity": fidelity,
                    "step": self.state["utterances_count"]
                })
                self.state["emergent_vocabulary"] = vocab[-20:]
            self.state["generation"] = int(self.state.get("generation", 1)) + 1
            self.save()
        return fidelity
