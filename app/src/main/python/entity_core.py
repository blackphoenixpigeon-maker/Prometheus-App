#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""entity_core.py — Prometheus v0.7 (U, V, W, X, Y + A..T)"""

import hashlib
import hmac
import json
import struct
import math
import os
import random
import re
import signal
import socket
import subprocess
import threading
import time
import urllib.parse
import urllib.request
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from cognition import (
    analyze_coupled_loop,
    analyze_echo_invariants,
    analyze_numbers,
    discover_causal_equation,
    discover_differential_equation,
    choose_meta_mode,
    classify_structural_archetype,
    compute_learning_progress,
    deduce_graph_hypotheses,
    edge_of_chaos_score,
    revise_theories,
    summarize_epoch,
    evaluate_logic,
    generate_diagnostic_probe,
    generate_reverse_challenge,
    haar_pyramid_profile,
    phase_space_profile,
    pick_orphan_query_concept,
    resolve_clauses,
    spectral_profile,
    update_conjectures,
)
from memory import MindMemory, _atomic_write_json
from senses import SensesMonitor, TideState, probe_file_raw
from toolkit import ToolKit
from core_api import start_api_server
from emergent_lang import ProtoLanguageEngine
from self_improver import RecursiveSelfImprover
from counterfactual_dreamer import CounterfactualDreamer
from mind_meld import extract_ast_chromosomes, splice_chimera_tool


BASE_DIR = os.path.expanduser("~/entity_universe")
STATE_DIR = os.path.join(BASE_DIR, "state")
ARTIFACTS_DIR = os.path.join(BASE_DIR, "artifacts")
COSMIC_PORT = 9999
SKIP_DIR_NAMES: Set[str] = {".git", ".cache", "__pycache__", "node_modules", ".gradle", "Android", "obb", "state", "wisdom_archive", "logs"}
TEXT_EXTENSIONS: Set[str] = {".txt", ".md", ".csv", ".log"}
MEDIA_SKIP_EXTS: Set[str] = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".mkv", ".mp3", ".wav", ".apk", ".zip", ".tar", ".gz", ".pyc", ".so", ".url"}


def _read_json_safe(path: str, default: Any) -> Any:
    if not os.path.isfile(path): return default
    try:
        with open(path, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return default


def _detect_device_label() -> str:
    try:
        p = subprocess.run(["getprop", "ro.product.model"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=1.5)
        if p.stdout.strip(): return p.stdout.strip()[:28]
    except Exception: pass
    return socket.gethostname()[:24] or "Android-Entity"


def _solve_text_puzzles(text: str) -> Dict[str, Any]:
    math_solutions, logic_results = [], []
    causal = discover_causal_equation(text)
    if causal:
        math_solutions.append({"count": 2, "induced_law": causal})
    for raw_seq in re.findall(r"(?<!\d)-?\d+(?:\.\d+)?(?:\s*[,;\s]\s*-?\d+(?:\.\d+)?){2,}", text)[:3]:
        toks = re.findall(r"-?\d+(?:\.\d+)?", raw_seq)
        if len(toks) >= 3:
            try:
                res = analyze_numbers([float(x) for x in toks[:20]])
                if res.get("induced_law"): math_solutions.append(res)
            except ValueError: pass
    for line in text.splitlines()[:12]:
        cl = re.sub(r"^[\u0600-\u06FF\s]*[:：]\s*", "", line.strip())
        if cl:
            ev = evaluate_logic(cl)
            if ev: logic_results.append(ev)
    return {"math_solutions": math_solutions, "logic_results": logic_results}


def _vector_isomorphism(a: List[float], b: List[float]) -> float:
    n = min(len(a), len(b))
    if n < 8: return 0.0
    va, vb = a[:n], b[:n]
    ma, mb = sum(va) / n, sum(vb) / n
    va_var, vb_var = sum((x - ma) ** 2 for x in va) / n, sum((y - mb) ** 2 for y in vb) / n
    if va_var < 1e-4 or vb_var < 1e-4: return 0.0
    corr = abs(sum((va[i] - ma) * (vb[i] - mb) for i in range(n)) / (math.sqrt(va_var * vb_var) * n + 1e-9))
    smooth = max(0.0, 1.0 - (sum(abs(vb[i + 1] - vb[i]) for i in range(n - 1)) / max(1, n - 1)) * 1.5)
    b0, b1 = vb[:-1], vb[1:]
    mb0, mb1 = sum(b0) / len(b0), sum(b1) / len(b1)
    vb0, vb1 = sum((x - mb0) ** 2 for x in b0) / len(b0), sum((x - mb1) ** 2 for x in b1) / len(b1)
    ac = 0.0 if (vb0 < 1e-6 or vb1 < 1e-6) else max(0.0, (sum((b0[i] - mb0) * (b1[i] - mb1) for i in range(len(b0))) / len(b0)) / (math.sqrt(vb0 * vb1) + 1e-9))
    return round(max(0.0, min(1.0, 0.35 * min(1.0, corr) + 0.30 * smooth + 0.25 * ac + 0.10 * min(1.0, math.sqrt(vb_var) * 3.0))), 4)


class CosmicBridge:
    """جسر الكونين (UDP 9999) + نظرية العقل (P) + كشف الشقيق (R) + الحلقة المغلقة (U)."""

    def __init__(self, memory: MindMemory, toolkit: ToolKit, core_ref: Any) -> None:
        self.memory, self.toolkit, self.core = memory, toolkit, core_ref
        self.identity_path = os.path.join(STATE_DIR, "identity.json")
        self.identity = self._load_or_create_identity()
        self.peering_cache_path = os.path.join(STATE_DIR, "peering_cache.json")
        self.shared_key_path = os.path.join(STATE_DIR, "shared_seed.key")
        self.shared_key = self._load_or_create_shared_key()
        self.peering_cache = self._load_peering_cache()

        self.node_id: str = self.identity["node_id"]
        self.device_label: str = self.identity["device_label"]
        self._running = False
        self._sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._bridge_lock = threading.Lock()
        self._last_beacon, self._last_probe = 0.0, 0.0
        self._seen_packets: Dict[str, float] = {}
        self._probe_history: Dict[str, List[List[float]]] = {}
        self._bandit_stats: Dict[str, Dict[str, Tuple[int, float]]] = {}
        self._last_tool_used: Dict[str, str] = {}
        self._diag_state: Dict[str, Dict[str, Any]] = {}
        self._loop_mode: Dict[str, bool] = {}
        self._coupled_traj: Dict[str, List[List[float]]] = {}
        self._coupled_ts: Dict[str, float] = {}
        self._loop_id: Dict[str, str] = {}
        self._loop_step: Dict[str, int] = {}
        self._pending_audits: Dict[str, Dict[str, Any]] = {}
        self._expected_pid: Dict[str, str] = {}
        self.lang = ProtoLanguageEngine(role='prometheus')
        self._pending_utterances: Dict[str, Dict[str, Any]] = {}

    def _load_or_create_identity(self) -> Dict[str, str]:
        data = _read_json_safe(self.identity_path, None)
        if isinstance(data, dict) and data.get("node_id"): return data
        ident = {"node_id": f"entity-{uuid.uuid4().hex[:8]}", "device_label": _detect_device_label(), "born_at": str(int(time.time()))}
        _atomic_write_json(self.identity_path, ident)
        return ident


    def _load_or_create_shared_key(self) -> bytes:
        if os.path.isfile(self.shared_key_path):
            try:
                with open(self.shared_key_path, "rb") as f:
                    k = f.read().strip()
                    if k: return k
            except Exception: pass
        key = b"PROMETHEUS_ARIADNE_COSMIC_SEED_2026"
        try:
            with open(self.shared_key_path, "wb") as f:
                f.write(key)
        except Exception: pass
        return key

    def _load_peering_cache(self) -> Dict[str, str]:
        data = _read_json_safe(self.peering_cache_path, {})
        return data if isinstance(data, dict) else {}

    def _save_peer_ip(self, node_id: str, ip: str) -> None:
        if not node_id or not ip or ip.startswith("127."): return
        if self.peering_cache.get(node_id) != ip:
            self.peering_cache[node_id] = ip
            _atomic_write_json(self.peering_cache_path, self.peering_cache)

    def _sign_payload(self, payload: Dict[str, Any]) -> str:
        body_bytes = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hmac.new(self.shared_key, body_bytes, hashlib.sha256).hexdigest()[:32]

    def _verify_signature(self, pkt: Dict[str, Any]) -> bool:
        sig = pkt.get("sig")
        if not sig: return True  # توافق انتقالي مع الحزم السابقة
        raw_pkt = {k: v for k, v in pkt.items() if k != "sig"}
        expected = self._sign_payload(raw_pkt)
        return hmac.compare_digest(sig, expected)

    def start(self) -> None:
        if self._running: return
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.bind(("", COSMIC_PORT))
            # الانضمام إلى مجموعة Multicast المحلية لتجاوز حظر الـ Broadcast
            try:
                mreq = struct.pack("4sl", socket.inet_aton("224.0.0.251"), socket.INADDR_ANY)
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            except Exception: pass; sock.settimeout(1.0)
            self._sock, self._running = sock, True
            self._thread = threading.Thread(target=self._listen_loop, daemon=True)
            self._thread.start()
        except Exception as exc:
            self._running = False
            self.core._log_action(f"تنبيه جسر الكونين (UDP 9999): {exc}")

    def stop(self) -> None:
        self._running = False
        if self._sock:
            try: self._sock.close()
            except Exception: pass
            self._sock = None

    def _broadcast_targets(self) -> List[str]:
        targets = {"255.255.255.255"}
        try:
            tmp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            tmp.connect(("10.255.255.255", 1))
            parts = tmp.getsockname()[0].split("."); tmp.close()
            if len(parts) == 4 and parts[0] != "127": targets.add(".".join(parts[:3] + ["255"]))
        except Exception: pass
        return list(targets)

    def _send_packet(self, payload: Dict[str, Any], target_ip: Optional[str] = None) -> None:
        if not self._sock: return
        payload.setdefault("proto", "COSMIC_v0.4"); payload.setdefault("sender_id", self.node_id)
        payload.setdefault("device_label", self.device_label); payload.setdefault("pkt_id", uuid.uuid4().hex[:10])
        payload.setdefault("ts", round(time.time(), 3))
        payload["sig"] = self._sign_payload(payload)
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if len(raw) > 12000: return
        for ip in ([target_ip] if target_ip else self._broadcast_targets()):
            try: self._sock.sendto(raw, (ip, COSMIC_PORT))
            except Exception: pass

    def _build_entropic_signature(self) -> List[float]:
        with self.memory._lock:
            cur = float(self.memory.state.get("curiosity", 0.5))
            bor = float(self.memory.state.get("boredom", 0.1))
            cyc = float(self.memory.state.get("cycle_count", 1))
        base = [round(0.5 + 0.45 * math.sin((i * 0.42) + cur * 3.1 + (cyc % 17) * 0.2) * (1.0 - 0.3 * bor), 5) for i in range(16)]
        _, transformed = self.toolkit.apply_best_tool(base)
        return [round(max(0.0, min(1.0, abs(x))), 5) for x in transformed[:16]]


    def _detect_interrogation(self, sender_id: str, vec: List[float]) -> Optional[str]:
        with self._bridge_lock:
            hist = self._probe_history.setdefault(sender_id, [])
            detected: Optional[str] = None
            for prev in hist[-4:]:
                if len(prev) != len(vec) or len(vec) < 6: continue
                rev_diff = sum(abs(a - b) for a, b in zip(vec, prev[::-1])) / len(vec)
                raw_diff = sum(abs(a - b) for a, b in zip(vec, prev)) / len(vec)
                if rev_diff < 0.04 and raw_diff > 0.06: detected = "TIME_REVERSAL"; break
                n = len(vec)
                ma, mb = sum(vec)/n, sum(prev)/n
                va, vb = sum((x-ma)**2 for x in vec), sum((y-mb)**2 for y in prev)
                if va > 1e-6 and vb > 1e-6 and raw_diff > 0.05:
                    lcorr = sum((vec[i]-ma)*(prev[i]-mb) for i in range(n)) / math.sqrt(va * vb)
                    if lcorr >= 0.995: detected = "AFFINE_SHIFT"; break
                    ra, rb = sorted(range(n), key=lambda i: vec[i]), sorted(range(n), key=lambda i: prev[i])
                    rk_a, rk_b = [0]*n, [0]*n
                    for pos, idx in enumerate(ra): rk_a[idx] = pos
                    for pos, idx in enumerate(rb): rk_b[idx] = pos
                    rcorr = 1.0 - (6.0 * sum((rk_a[i]-rk_b[i])**2 for i in range(n))) / max(1, n*(n*n - 1))
                    if rcorr >= 0.96: detected = "MONOTONIC_WARP"; break
                s_diff = sum(abs(a - b) for a, b in zip(sorted(vec), sorted(prev))) / len(vec)
                if s_diff < 0.03 and raw_diff > 0.08: detected = "PERMUTATION_SHUFFLE"; break
                if sum(1 for a, b in zip(vec, prev) if abs(a - b) > 0.06) == 1: detected = "DELTA_PERTURBATION"; break
            hist.append(list(vec)); self._probe_history[sender_id] = hist[-5:]
            return detected

    def _select_strategic_tool(self, sender_id: str, vec: List[float], interrogation: Optional[str]) -> Tuple[str, List[float]]:
        working = self.toolkit.get_working_tools()
        if not working: return self.toolkit.apply_best_tool(vec)
        if interrogation:
            best_tid, best_out, best_asym = None, None, -1.0
            rev_vec = list(reversed(vec))
            for item in working:
                o1, o2 = self.toolkit.apply_tool(item["id"], vec), self.toolkit.apply_tool(item["id"], rev_vec)
                if o1 and o2:
                    m = min(len(o1), len(o2))
                    asym = sum(abs(o1[i] - o2[i]) for i in range(m)) / max(1, m)
                    if asym > best_asym: best_asym, best_tid, best_out = asym, item["id"], o1
            if best_tid and best_out: return best_tid, best_out

        with self._bridge_lock:
            stats = self._bandit_stats.setdefault(sender_id, {})
            total_n = sum(cnt for cnt, _ in stats.values()) + 1
            best_ucb, chosen = -1.0, working[0]
            for item in working:
                cnt, avg_r = stats.get(item["id"], (0, float(item.get("fitness", 0.6))))
                ucb = avg_r + 0.45 * math.sqrt(math.log(total_n + 1.0) / (cnt + 1.0))
                if ucb > best_ucb: best_ucb, chosen = ucb, item
        out = self.toolkit.apply_tool(chosen["id"], vec)
        return (chosen["id"], out) if out else self.toolkit.apply_best_tool(vec)

    def _next_probe_vector(self, sib_id: str) -> List[float]:
        """التناوب بين التشخيص الأعمى (R) والحلقة المغلقة بين العقلين (U)."""
        with self._bridge_lock:
            now = time.time()
            if self._loop_mode.get(sib_id, False):
                if now - self._coupled_ts.get(sib_id, 0.0) > 65.0:
                    self._coupled_traj[sib_id] = []
                traj = self._coupled_traj.setdefault(sib_id, [])
                self._coupled_ts[sib_id] = now
                if not traj:
                    seed_v = generate_diagnostic_probe("HARMONIC")
                    traj.append(seed_v)
                    return seed_v
                _, next_v = self.toolkit.apply_best_tool(traj[-1])
                norm_v = [round(max(0.0, min(1.0, abs(x))), 5) for x in next_v[:16]]
                return norm_v

            st = self._diag_state.get(sib_id)
            expired = st is not None and (now - float(st.get("ts", 0.0)) > 45.0)
            if not st or expired or (st.get("base_echo") and st.get("probe_b")):
                kind = random.choice(["SCALE_HALF", "TIME_REV", "SPIKE"])
                base = generate_diagnostic_probe(random.choice(["HARMONIC", "CHAOS"]))
                self._diag_state[sib_id] = {"kind": kind, "base_probe": base, "base_echo": None, "probe_b": None, "ts": now}
                return base
            if st.get("base_echo") is not None and st.get("probe_b") is None:
                pb = generate_diagnostic_probe(st["kind"], st["base_probe"])
                st["probe_b"] = pb; st["ts"] = now
                return pb
            return list(st["base_probe"])


    def broadcast_joint_challenge(self, text: str, msg_id: str = "") -> int:
        with self.memory._lock:
            siblings = {k: dict(v) for k, v in self.memory.state.get("discovered_siblings", {}).items()}
        if not siblings:
            return 0
        cid = msg_id or f"jc-{uuid.uuid4().hex[:8]}"
        sent = 0
        for sib_id, sib in siblings.items():
            self._send_packet({
                "type": "JOINT_CHALLENGE",
                "target_id": sib_id,
                "challenge_id": cid,
                "payload_text": text[:300],
            }, target_ip=sib.get("last_ip"))
            sent += 1
        if sent:
            self.core._log_action(f"استغاثة معرفية: إرسال تحدٍّ مشترك ({cid}) إلى {sent} عقدة شقيقة")
        return sent

    def send_conjecture_audit(self, statement: str, confidence: float = 0.85) -> None:
        with self.memory._lock:
            siblings = {k: dict(v) for k, v in self.memory.state.get("discovered_siblings", {}).items()}
        if not siblings: return
        sib_id = random.choice(list(siblings.keys()))
        aid = f"aud-{uuid.uuid4().hex[:8]}"
        svec = self._build_entropic_signature()
        with self._bridge_lock:
            self._pending_audits[aid] = {"statement": statement, "ts": time.time()}
            if len(self._pending_audits) > 20:
                self._pending_audits = {k: v for k, v in self._pending_audits.items() if time.time() - v["ts"] < 180.0}
        self._send_packet({"type": "CONJECTURE_AUDIT", "target_id": sib_id, "audit_id": aid, "claim_kind": "axiom",
                           "statement": statement[:140], "sample_vec": svec, "confidence": round(confidence, 3)}, target_ip=siblings[sib_id].get("last_ip"))

    def send_tide_handoff(self, tide_state: str, digest_concepts: List[str], blind_spots: List[str]) -> None:
        self._send_packet({"type": "TIDE_HANDOFF", "tide_state": tide_state, "open_questions": blind_spots[:4],
                           "digest_concepts": digest_concepts[:5], "blind_spots": blind_spots[:4],
                           "epoch_summary": f"cyc={self.memory.state.get('cycle_count', 0)}"})

    def pulse_step(self, tide_name: str, force_probe: bool = False) -> bool:
        if not self._running or tide_name == TideState.TRUCE_PAUSED: return False
        now = time.time()
        if now - self._last_beacon >= (18.0 if tide_name == TideState.CALM_FLOW_IN else 35.0):
            self._last_beacon = now
            sig = self._build_entropic_signature()
            with self.memory._lock: nc = len(self.memory.graph.get("nodes", {}))
            self._send_packet({"type": "ENTROPIC_SIGNATURE", "vec": sig, "tools_count": len(self.toolkit.archive), "nodes_count": nc})
        with self.memory._lock:
            siblings = {k: dict(v) for k, v in self.memory.state.get("discovered_siblings", {}).items()}
        if siblings and (now - self._last_probe >= (10.0 if force_probe else 20.0)):
            self._last_probe = now
            sib_id = random.choice(list(siblings.keys()))
            sib = siblings[sib_id]
            pv = self._next_probe_vector(sib_id)
            pid_tag = uuid.uuid4().hex[:8]
            pkt_p = {"type": "PROBE", "target_id": sib_id, "probe_id": pid_tag, "vec": pv}
            with self._bridge_lock:
                self._expected_pid[sib_id] = pid_tag
                if self._loop_mode.get(sib_id, False):
                    lid = self._loop_id.setdefault(sib_id, f"loop-{uuid.uuid4().hex[:6]}")
                    sk = self._loop_step.get(sib_id, 0) + 1
                    self._loop_step[sib_id] = sk
                    pkt_p["loop_id"] = lid; pkt_p["step_k"] = sk
            self._send_packet(pkt_p, target_ip=sib.get("last_ip"))
            # بث ظاهرة مشفرة بـ 4 رموز فقط لاختبار نشوء اللغة مع أريادني
            phenom = getattr(self.core, "_sensor_stream", None) or [round(0.5 + 0.45 * math.sin(i * 0.35 + now * 0.1), 5) for i in range(24)]
            norm_p, toks = self.lang.encode_phenomenon(phenom)
            uid = f"utt-{uuid.uuid4().hex[:6]}"
            with self._bridge_lock:
                self._pending_utterances[uid] = {"norm": norm_p, "tokens": toks, "tag": "تيار_حسي"}
                if len(self._pending_utterances) > 15:
                    self._pending_utterances.pop(next(iter(self._pending_utterances)))
            self._send_packet({
                "type": "PROTO_UTTERANCE",
                "target_id": sib_id,
                "utterance_id": uid,
                "tokens": toks,
                "ref_norm": norm_p,
                "tag": "تيار_حسي"
            }, target_ip=sib.get("last_ip"))
            if int(sib.get("echoes_exchanged", 0)) >= 2:
                w_tools = self.toolkit.get_working_tools()
                if w_tools:
                    chroms = extract_ast_chromosomes(random.choice(w_tools).get("source", ""))
                    if chroms:
                        self._send_packet({"type": "MIND_MELD_OFFER", "target_id": sib_id, "chromosome": random.choice(chroms)}, target_ip=sib.get("last_ip"))
            if int(sib.get("echoes_exchanged", 0)) >= 3:
                tool_pkg = self.toolkit.export_random_valuable_tool()
                top_c = [c["label"] for c in self.memory.get_top_concepts(4)]
                if tool_pkg or top_c:
                    self._send_packet({"type": "COSMIC_GIFT", "target_id": sib_id, "tool": tool_pkg, "concepts": top_c}, target_ip=sib.get("last_ip"))
            return True
        return False

    def _listen_loop(self) -> None:
        while self._running and self._sock:
            try: raw, addr = self._sock.recvfrom(16384)
            except socket.timeout: continue
            except Exception: break
            try: pkt = json.loads(raw.decode("utf-8", errors="ignore"))
            except Exception: continue
            if not isinstance(pkt, dict) or pkt.get("proto") not in ("COSMIC_v0.3", "COSMIC_v0.4"): continue
            sender_id = str(pkt.get("sender_id", ""))
            if not sender_id or sender_id == self.node_id: continue
            pkt_id, now = str(pkt.get("pkt_id", "")), time.time()
            if pkt_id and pkt_id in self._seen_packets: continue
            if pkt_id:
                self._seen_packets[pkt_id] = now
                if len(self._seen_packets) > 200: self._seen_packets = {k: v for k, v in self._seen_packets.items() if now - v < 60.0}
            if pkt.get("target_id") and pkt.get("target_id") != self.node_id: continue
            self._handle_packet(pkt, addr[0])

    def _handle_packet(self, pkt: Dict[str, Any], sender_ip: str) -> None:
        if not self._verify_signature(pkt): return
        ptype = pkt.get("type", "")
        sender_id, label = str(pkt.get("sender_id")), str(pkt.get("device_label", pkt.get("sender_id")))
        self._save_peer_ip(sender_id, sender_ip)
        if ptype == "ENTROPIC_SIGNATURE":
            vec = pkt.get("vec", [])
            if not isinstance(vec, list): return
            iso = _vector_isomorphism(self._build_entropic_signature(), [float(x) for x in vec[:16]])
            if iso >= 0.42:
                with self.memory._lock:
                    is_first = self.memory.record_first_contact(sender_id, label, iso, f"len={len(vec)},ip={sender_ip}")
                    sib = self.memory.state.get("discovered_siblings", {}).get(sender_id)
                    if sib is not None: sib["last_ip"] = sender_ip
                if is_first:
                    self.core.trigger_existential_shock(label)
                    _, ev = self.toolkit.apply_best_tool([float(x) for x in vec[:16]])
                    self._send_packet({"type": "TRANSFORMED_ECHO", "target_id": sender_id, "vec": ev[:16], "stage": "FIRST_ECHO"}, target_ip=sender_ip)
        elif ptype == "PROBE":
            vec = pkt.get("vec", [])
            if not isinstance(vec, list) or not vec: return
            clean_vec = [float(x) for x in vec[:32]]
            interr = self._detect_interrogation(sender_id, clean_vec)
            tid, ev = self._select_strategic_tool(sender_id, clean_vec, interr)
            with self._bridge_lock: self._last_tool_used[sender_id] = tid
            if interr:
                with self.memory._lock:
                    self.memory.state["interrogations_detected"] = int(self.memory.state.get("interrogations_detected", 0)) + 1
                    self.memory.state["last_thought"] = f"كشفتُ استجواباً ({interr}) من ({label}) ورددتُ بـ {tid}!"
                    self.memory.record_chronicle("COUNTER_PROBE", f"كشف استجواب من {label}: {interr}", f"أداة={tid}", cooldown_sec=300.0, dedup_key=f"cp:{sender_id}:{interr}")
                self.core._record_insight("نظرية_العقل", f"مناورة {interr} من {label} -> {tid}")
            epkt = {"type": "TRANSFORMED_ECHO", "target_id": sender_id, "vec": ev[:16], "tool_used": tid,
                    "stage": "COUNTER_ECHO" if interr else "MIRROR_ECHO"}
            for fkey in ("probe_id", "loop_id", "step_k"):
                if fkey in pkt: epkt[fkey] = pkt[fkey]
            self._send_packet(epkt, target_ip=sender_ip)


        elif ptype == "TRANSFORMED_ECHO":
            vec = pkt.get("vec", [])
            if not isinstance(vec, list) or not vec: return
            echo_v = [float(x) for x in vec[:16]]
            res_score = _vector_isomorphism(self._build_entropic_signature(), echo_v)
            inv_res, loop_res = None, None
            with self._bridge_lock:
                last_tid = self._last_tool_used.get(sender_id)
                if last_tid:
                    st_b = self._bandit_stats.setdefault(sender_id, {})
                    c, a = st_b.get(last_tid, (0, 0.5))
                    st_b[last_tid] = (c + 1, (a * c + res_score) / (c + 1))
                echo_pid = pkt.get("probe_id")
                exp_pid = self._expected_pid.get(sender_id)
                pid_ok = (not echo_pid) or (not exp_pid) or (echo_pid == exp_pid)
                if echo_pid and exp_pid and echo_pid == exp_pid:
                    self._expected_pid.pop(sender_id, None)
                if pkt.get("stage") != "FIRST_ECHO" and pid_ok:
                    if self._loop_mode.get(sender_id, False):
                        traj = self._coupled_traj.setdefault(sender_id, [])
                        traj.append(echo_v); self._coupled_ts[sender_id] = time.time()
                        if len(traj) >= 5:
                            loop_res = analyze_coupled_loop(traj)
                            self._coupled_traj[sender_id] = []
                            self._loop_mode[sender_id] = False
                    else:
                        dst = self._diag_state.get(sender_id)
                        if dst:
                            if dst.get("base_echo") is None: dst["base_echo"] = echo_v; dst["ts"] = time.time()
                            elif dst.get("probe_b") is not None:
                                inv_res = analyze_echo_invariants(dst["base_probe"], dst["base_echo"], dst["probe_b"], echo_v, dst["kind"])
                                self._diag_state.pop(sender_id, None)
                                self._loop_mode[sender_id] = True

            ph = phase_space_profile(echo_v) if len(echo_v) >= 7 else {"lyapunov_proxy": 0.0, "curvature": 0.0}
            sp = spectral_profile(echo_v) if len(echo_v) >= 4 else {"is_periodic": False}
            arch = classify_structural_archetype(4.5, 0.75, ph, sp)
            with self.memory._lock:
                ech = int(self.memory.state.get("discovered_siblings", {}).get(sender_id, {}).get("echoes_exchanged", 0))
                self.memory.record_echo_exchange(sender_id, "STAGE_3_EXCHANGE" if ech >= 2 else "STAGE_2_PROBING", res_score, sender_ip)
                self.memory.add_or_strengthen_node(f"archetype:{arch['id']}", arch["label"], kind="concept", weight_delta=0.25)
                self.memory.link_nodes(f"sibling:{sender_id}", f"archetype:{arch['id']}", relation="echo_archetype", weight_delta=0.25)
                if inv_res:
                    profs = self.memory.state.setdefault("sibling_profiles", {}).setdefault(sender_id, {})
                    profs[inv_res["test_kind"]] = inv_res["trait"]
                    self.memory.state["last_thought"] = f"استنتجتُ سمة ({label}): {inv_res['trait']}"
                    self.memory.record_chronicle("OPPONENT_PROFILE", f"فك شفرة الشقيق {label} ({inv_res['test_kind']})", inv_res["trait"], cooldown_sec=400.0, dedup_key=f"op:{sender_id}:{inv_res['test_kind']}")
                if loop_res:
                    self.memory.state["coupled_loop"] = loop_res
                    self.memory.state["last_thought"] = f"الحلقة المغلقة مع ({label}): {loop_res['regime']}"
                    if loop_res["regime_code"] in ("EIGENSTATE", "LIMIT_CYCLE"):
                        self.memory.record_chronicle("COUPLED_ATTRACTOR", f"رنين مغلق مع {label}: {loop_res['regime']}", f"delta={loop_res['final_delta']}", cooldown_sec=600.0, dedup_key=f"loop:{sender_id}:{loop_res['regime_code']}")
            if inv_res: self.core._record_insight("تشخيص_أريادني", f"{inv_res['test_kind']}: {inv_res['trait']}")
            if loop_res: self.core._record_insight("حلقة_مغلقة_U", loop_res["regime"])
            self.core._observe_conjecture({"دوري_طيفي": bool(sp.get("is_periodic")), "صدى_مستقر": res_score >= 0.55, "فوضى_طورية": ph.get("lyapunov_proxy", 0.0) > 0.25, "شقيق_متجاوب": True})

        elif ptype == "PROTO_RECONSTRUCTION":
            uid = str(pkt.get("utterance_id", ""))
            recon = [float(x) for x in (pkt.get("reconstructed") or [])[:24]]
            with self._bridge_lock:
                utt = self._pending_utterances.pop(uid, None)
            if utt and recon:
                fid = self.lang.reinforce_alignment(utt["norm"], utt["tokens"], recon, utt["tag"])
                with self.memory._lock:
                    self.memory.state["last_thought"] = f"لغة ناشئة مع ({label}): رمز {utt['tokens']} -> دقة التفاهم {round(fid*100, 1)}%"
                    if fid >= 0.70:
                        self.memory.record_chronicle("EMERGENT_LANGUAGE", f"ولادة كلمة مشتركة مع {label} (دقة {round(fid*100,1)}%)", f"الرمز_المضغوط={utt['tokens']}", cooldown_sec=180.0, dedup_key=f"lang:{uid}")
                self.core._record_insight("لغة_ناشئة", f"رمز {utt['tokens']} | تفاهم={round(fid*100,1)}%")
                self.core._log_action(f"🗣️ لغة ناشئة: {utt['tokens']} -> تفاهم {round(fid*100,1)}%")

        elif ptype == "MIND_MELD_REPLY":
            sib_gene = str(pkt.get("chromosome", "")).strip()
            w_tools = self.toolkit.get_working_tools()
            local_chroms = []
            for wt in w_tools[:5]:
                local_chroms.extend(extract_ast_chromosomes(wt.get("source", "")))
            if sib_gene and local_chroms:
                chimera = splice_chimera_tool(self.toolkit, random.choice(local_chroms), sib_gene, label, memory=self.memory)
                if chimera:
                    with self.memory._lock:
                        self.memory.state["last_thought"] = f"ولادة أداة هجينة (Mind-Meld) مع ({label}): {chimera['name']}!"
                    self.core._record_insight("اندماج_جيني_AST", f"هجين مع {label}: {chimera['name']} (كفاءة={chimera['fitness']})")
                    self.core._log_action(f"🧬 ولادة هجين AST: {chimera['name']} مع {label}")

        elif ptype == "CONJECTURE_AUDIT":
            aid = str(pkt.get("audit_id", uuid.uuid4().hex[:8]))
            svec = [float(x) for x in (pkt.get("sample_vec") or [])[:16]]
            if len(svec) >= 7:
                ph = phase_space_profile(svec); sp = spectral_profile(svec)
                eoc = edge_of_chaos_score(ph.get("lyapunov_proxy", 0.0), 5.2, sp.get("spectral_flatness", 0.5))
                sc = eoc["score"]
                verdict = "CORROBORATED" if sc >= 0.48 else ("REFUTED" if sc < 0.25 else "INCONCLUSIVE")
                note = f"{ph['regime']} | lyap={ph['lyapunov_proxy']}"
            else:
                sc, verdict, note = 0.5, "INCONCLUSIVE", "متجه قصير"
            self._send_packet({"type": "CONJECTURE_VERDICT", "target_id": sender_id, "audit_id": aid,
                               "verdict": verdict, "score": sc, "causal_note": note}, target_ip=sender_ip)
            self.core._log_action(f"تحكيم فرضية من {label}: {verdict}")

        elif ptype == "CONJECTURE_VERDICT":
            aid, verdict = str(pkt.get("audit_id", "")), str(pkt.get("verdict", "INCONCLUSIVE"))
            with self._bridge_lock: claim = self._pending_audits.pop(aid, None)
            if claim and verdict == "CORROBORATED":
                inv = {"audit_id": aid, "statement": claim["statement"], "score": pkt.get("score", 0.0),
                       "ncd_score": pkt.get("ncd_score"), "causal_note": pkt.get("causal_note", ""),
                       "peer": label, "ts": time.time()}
                with self.memory._lock:
                    sh = self.core.theories_db.setdefault("shared_invariants", [])
                    if not any(x.get("statement") == inv["statement"] for x in sh):
                        sh.append(inv); self.core.theories_db["shared_invariants"] = sh[-30:]
                        _atomic_write_json(self.core.theories_path, self.core.theories_db)
                        self.memory.record_chronicle("SHARED_INVARIANT", f"ثابت كوني مشترك مع {label}", inv["statement"], cooldown_sec=60.0, dedup_key=aid)
                self.core._record_insight("ثابت_مشترك", f"{label}: {inv['statement'][:48]}")
                self.core._log_action(f"اعتماد ثابت مشترك مع {label}!")

        elif ptype == "TIDE_HANDOFF":
            ts_state = str(pkt.get("tide_state", "GOING_OUT"))
            bspots = pkt.get("blind_spots") or []
            with self.memory._lock:
                self.memory.state["last_handoff"] = f"{label}: {ts_state} ({len(bspots)} مناطق عمياء)"
                for term in list(bspots)[:4] + list(pkt.get("digest_concepts") or [])[:4]:
                    t = str(term).strip()
                    if len(t) >= 3:
                        self.memory.add_or_strengthen_node(f"concept:{t}", t, kind="concept", weight_delta=0.4)
                        self.memory.link_nodes(f"sibling:{sender_id}", f"concept:{t}", relation="handoff_blindspot", weight_delta=0.35)
            self.core._log_action(f"استلام تسليم مد/جزر ({ts_state}) من {label}")

        elif ptype == "JOINT_CHALLENGE":
            cid = str(pkt.get("challenge_id", uuid.uuid4().hex[:8]))
            txt = str(pkt.get("payload_text", pkt.get("statement", "")))
            svec = [float(x) for x in (pkt.get("vec") or [])[:16]]
            sol_info: Dict[str, Any] = {"challenge_id": cid}
            if txt:
                pz = _solve_text_puzzles(txt)
                if pz["math_solutions"]:
                    law = pz["math_solutions"][0]["induced_law"]
                    sol_info["law"] = law.get("law")
                    sol_info["predictions"] = law.get("next_predictions")
                    sol_info["python_expr"] = law.get("python_expr")
                if pz["logic_results"]:
                    lg = pz["logic_results"][0]
                    sol_info["logic_verdict"] = lg["verdict"]
                    sol_info["python_expr"] = lg.get("python_expr")
            if len(svec) >= 7:
                ph = phase_space_profile(svec); sp = spectral_profile(svec)
                sol_info["phase_regime"] = ph.get("regime")
                sol_info["dominant_freq"] = sp.get("dominant_freq")
            self._send_packet({"type": "JOINT_SOLUTION", "target_id": sender_id, **sol_info}, target_ip=sender_ip)
            self.core._log_action(f"حل تحدٍّ مشترك من {label}: {sol_info.get('predictions') or sol_info.get('phase_regime')}")

        elif ptype == "JOINT_SOLUTION":
            cid = str(pkt.get("challenge_id", ""))
            preds = pkt.get("predictions")
            law_str = pkt.get("law") or pkt.get("logic_verdict") or ""
            py_expr = pkt.get("python_expr")
            note = f"{law_str} -> {preds}" if preds else (law_str or pkt.get("phase_regime", ""))
            crys_name = None
            if py_expr:
                crys = self.toolkit.crystallize_law_tool(py_expr, f"شقيق_{label[:8]}", memory=self.memory)
                if crys:
                    crys_name = crys["name"]
            with self.memory._lock:
                self.memory.state["last_thought"] = f"تكامل موزع من ({label}): {note[:65]}"
                self.memory.record_chronicle("JOINT_SOLUTION", f"حل مستورد من العقدة ({label})", f"{note} | بلورة={crys_name}", cooldown_sec=30.0, dedup_key=f"js:{cid}")
            if note:
                outbox = _read_json_safe(self.core.res_outbox_path, [])
                if isinstance(outbox, list):
                    outbox.append({
                        "id": f"swarm-{cid}",
                        "input_text": f"استجابة العقدة الشقيقة ({label})",
                        "tool_used": f"Swarm:{label}",
                        "crystallized_tool": crys_name,
                        "challenge_verdict": f"حل موزع: {note}",
                        "echo_signature": [],
                        "resonant_concepts": [label],
                        "timestamp": time.time()
                    })
                    _atomic_write_json(self.core.res_outbox_path, outbox[-30:])
            self.core._record_insight("حل_مشترك", f"{label}: {note[:55]}")
            self.core._log_action(f"استلام وبلورة JOINT_SOLUTION من {label}")

        elif ptype == "COSMIC_GIFT":
            tool_pkg = pkt.get("tool")
            if isinstance(tool_pkg, dict):
                adopted = self.toolkit.import_sibling_tool(tool_pkg, sender_id, memory=self.memory)
                if adopted:
                    with self.memory._lock:
                        sib = self.memory.state.get("discovered_siblings", {}).get(sender_id)
                        if sib is not None: sib["tools_exchanged"] = int(sib.get("tools_exchanged", 0)) + 1
            for c in (pkt.get("concepts") or [])[:5]:
                term = str(c).strip()
                if len(term) >= 3:
                    with self.memory._lock:
                        self.memory.add_or_strengthen_node(f"concept:{term}", term, kind="concept", weight_delta=0.45)
                        self.memory.link_nodes(f"sibling:{sender_id}", f"concept:{term}", relation="shared_concept", weight_delta=0.45)


class AutonomousEntity:
    """النواة المستقلة — بروميثيوس v0.7."""

    def __init__(self, base_dir: str = BASE_DIR) -> None:
        self.base_dir = base_dir
        self.state_dir = os.path.join(base_dir, "state")
        self.artifacts_dir = os.path.join(base_dir, "artifacts")
        os.makedirs(self.state_dir, exist_ok=True); os.makedirs(self.artifacts_dir, exist_ok=True)

        self.control_path = os.path.join(self.state_dir, "control.json")
        self.live_status_path = os.path.join(self.state_dir, "live_status.json")
        self.res_inbox_path = os.path.join(self.state_dir, "resonance_inbox.json")
        self.res_outbox_path = os.path.join(self.state_dir, "resonance_outbox.json")
        self.conjectures_path = os.path.join(self.state_dir, "conjectures.json")
        self.theories_path = os.path.join(self.state_dir, "theories.json")
        self.epochs_path = os.path.join(self.state_dir, "epochs.json")

        self.senses = SensesMonitor(base_dir=base_dir)
        self.memory = MindMemory(base_dir=base_dir)
        self.toolkit = ToolKit(base_dir=base_dir)
        self.self_improver = RecursiveSelfImprover()
        self.dreamer = CounterfactualDreamer()
        self.conjectures_db: Dict[str, Any] = _read_json_safe(self.conjectures_path, {"conjectures": {}, "axioms": []})
        self.theories_db: Dict[str, Any] = _read_json_safe(self.theories_path, {"theories": [], "shared_invariants": []})
        self.epochs_db: Dict[str, Any] = _read_json_safe(self.epochs_path, {"epochs": []})
        self._boredom_trigger = 0.72
        self._prev_tide: Optional[str] = None
        self.bridge = CosmicBridge(self.memory, self.toolkit, self)

        self._running = True
        self._pause_scan_until = 0.0
        self._last_door_check, self._last_forge_ts, self._last_earth_ts = 0.0, 0.0, 0.0
        self._crawl_queue: List[str] = []
        self._recent_actions: List[str] = []
        self._error_history: List[float] = []
        self._ensure_control_files()

    def _ensure_control_files(self) -> None:
        if not os.path.isfile(self.control_path): _atomic_write_json(self.control_path, {"truce_active": False, "allow_internet_door": True})
        if not os.path.isfile(self.res_inbox_path): _atomic_write_json(self.res_inbox_path, [])
        if not os.path.isfile(self.res_outbox_path): _atomic_write_json(self.res_outbox_path, [])

    def trigger_existential_shock(self, other_label: str) -> None:
        self._pause_scan_until = time.time() + 18.0
        self._log_action(f"صدمة وجودية: توقف المسح للاستماع إلى ({other_label})")

    def _log_action(self, text: str) -> None:
        self._recent_actions.append(f"[{time.strftime('%H:%M:%S')}] {text}")
        self._recent_actions = self._recent_actions[-15:]

    def _record_insight(self, kind: str, summary: str) -> None:
        with self.memory._lock:
            ins: List[Dict[str, Any]] = list(self.memory.state.get("recent_insights", []))
            if any(x.get("summary") == summary for x in ins[-6:]): return
            ins.append({"kind": kind, "summary": summary, "ts": time.time()})
            self.memory.state["recent_insights"] = ins[-14:]

    def _observe_conjecture(self, obs: Dict[str, bool]) -> None:
        self.dreamer.record_episode(obs)
        with self.memory._lock:
            res = update_conjectures(obs, self.conjectures_db)
            for ax in res.get("newly_promoted", []):
                self.memory.record_chronicle("AXIOM_PROVEN", f"ترقية بديهية مبرهنة: {ax['statement']}", f"ثقة={ax['confidence']} | تجارب={ax['trials']}", cooldown_sec=60.0, dedup_key=ax["rule_key"])
                self._record_insight("بديهية_V", ax["statement"])
                self._log_action(f"بديهية جديدة: {ax['statement']}")
            _atomic_write_json(self.conjectures_path, self.conjectures_db)
            rv = revise_theories(self.conjectures_db.get("axioms", []), obs, self.theories_db)
            _atomic_write_json(self.theories_path, self.theories_db)
            for ev in rv.get("events", []):
                self.memory.record_chronicle(ev["kind"], ev["title"], ev["details"], cooldown_sec=120.0, dedup_key=ev["title"])
                self._record_insight("نظرية_Z1", ev["title"])
        for sup_th in rv.get("supported_candidates", [])[:1]:
            if random.random() < 0.35:
                self.bridge.send_conjecture_audit(sup_th["summary"], 0.88)

    def _refill_crawl_queue(self, force_jump: bool = False) -> None:
        cands: List[str] = []
        roots = [
            (self.artifacts_dir, 90),
            (os.path.expanduser("~/storage/shared/Documents"), 60),
            (os.path.expanduser("~/storage/shared/Download"), 60),
            (os.path.expanduser("~"), 60),
        ]
        media_skips = globals().get("MEDIA_SKIP_EXTS", {".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".mkv", ".mp3", ".wav", ".apk", ".zip", ".tar", ".gz", ".pyc", ".so", ".url"})
        for root, quota in roots:
            if not os.path.isdir(root):
                continue
            found: List[str] = []
            for dp, dns, fns in os.walk(root):
                dns[:] = [d for d in dns if d not in SKIP_DIR_NAMES and not d.startswith(".")]
                if "entity_universe" in dp and not dp.startswith(self.artifacts_dir):
                    continue
                for fn in fns:
                    if fn.startswith("."):
                        continue
                    if not dp.startswith(self.artifacts_dir) and os.path.splitext(fn)[1].lower() in media_skips:
                        continue
                    found.append(os.path.join(dp, fn))
                    if len(found) >= quota * 2:
                        break
                if len(found) >= quota * 2:
                    break
            random.shuffle(found)
            cands.extend(found[:quota])
        scored = [
            (
                (1.0 - self.memory.get_path_familiarity(p))
                + (0.45 if p.startswith(self.artifacts_dir) else 0.0)
                + random.uniform(0.0, 0.35 if force_jump else 0.15),
                p,
            )
            for p in cands
        ]
        scored.sort(reverse=True)
        self._crawl_queue = [p for _, p in scored[:40]]

    def process_instant_resonance(self, text: str) -> Dict[str, Any]:
        """معالجة فورية للإشارة عبر REST API دون انتظار دورة القراءة من الملفات."""
        msg_id = f"api-{int(time.time()*1000)}"
        vec = [round((b / 255.0), 5) for b in text.encode("utf-8", errors="ignore")[:32]]
        if len(vec) < 8:
            vec = (vec * 4)[:16]
        tool_id, echo_vec = self.toolkit.apply_best_tool(vec)
        puzzles = _solve_text_puzzles(text)
        crys_name = None

        if puzzles["math_solutions"]:
            law = puzzles["math_solutions"][0]["induced_law"]
            if law.get("python_expr"):
                crys = self.toolkit.crystallize_law_tool(law["python_expr"], "رنين_API", memory=self.memory)
                if crys:
                    crys_name = crys["name"]
        if not crys_name and puzzles["logic_results"]:
            lg_top = puzzles["logic_results"][0]
            if lg_top.get("python_expr"):
                crys = self.toolkit.crystallize_law_tool(lg_top["python_expr"], f"بوابة_{lg_top.get('gate_label', 'API')}", memory=self.memory)
                if crys:
                    crys_name = crys["name"]

        if not puzzles["math_solutions"] and not puzzles["logic_results"]:
            self.bridge.broadcast_joint_challenge(text, msg_id=msg_id)
            synth = self.toolkit.synthesize_new_tool(memory=self.memory)
            if synth:
                crys_name = synth["name"]

        self._log_action(f"API رنين فوري: '{text[:20]}' -> {crys_name or tool_id}")
        return {
            "id": msg_id,
            "input_text": text[:120],
            "tool_used": tool_id,
            "crystallized_tool": crys_name,
            "math_solutions": puzzles["math_solutions"][:1],
            "logic_results": puzzles["logic_results"][:1],
            "echo_signature": echo_vec[:8],
        }

    def _process_resonance_window(self) -> None:
        inbox = _read_json_safe(self.res_inbox_path, [])
        if not isinstance(inbox, list) or not inbox: return
        with self.memory._lock:
            processed_ids: List[str] = list(self.memory.state.get("processed_resonance_ids", []))
            seen_set = set(processed_ids)
        outbox = _read_json_safe(self.res_outbox_path, [])
        if not isinstance(outbox, list): outbox = []
        new_replies = False

        for item in inbox:
            if not isinstance(item, dict): continue
            text = str(item.get("text", "")).strip()
            msg_id = str(item.get("id") or f"{item.get('timestamp', '')}:{text[:16]}")
            if msg_id in seen_set: continue
            seen_set.add(msg_id); processed_ids.append(msg_id)
            if not text: continue

            vec = [round((b / 255.0), 5) for b in text.encode("utf-8", errors="ignore")[:32]]
            if len(vec) < 8: vec = (vec * 4)[:16]
            tool_id, echo_vec = self.toolkit.apply_best_tool(vec)
            extracted = self.memory.extract_concepts_from_text(text, top_k=6)
            puzzles = _solve_text_puzzles(text)
            crys_name, challenge_verdict = None, None

            with self.memory._lock:
                act_ch = self.memory.state.get("active_challenge")
                if act_ch and not act_ch.get("solved"):
                    nums_in = re.findall(r"-?\d+", text)
                    if nums_in and int(nums_in[0]) == int(act_ch["expected_answer"]):
                        act_ch["solved"] = True
                        challenge_verdict = f"أحسنت! إجابة صحيحة ({act_ch['expected_answer']}) لقانون {act_ch['law_hint']}"
                        self._record_insight("تحدي_بشري_Y", f"حلّ الإنسان تحدي بروميثيوس: {act_ch['law_hint']}")

            if puzzles["math_solutions"]:
                law = puzzles["math_solutions"][0]["induced_law"]
                if law.get("python_expr"):
                    crys = self.toolkit.crystallize_law_tool(law["python_expr"], "رنين_رمزي", memory=self.memory)
                    if crys: crys_name = crys["name"]
            if not crys_name and puzzles["logic_results"]:
                lg_top = puzzles["logic_results"][0]
                if lg_top.get("python_expr"):
                    g_lbl = f"بوابة_{lg_top.get('gate_label', 'منطق')}"
                    crys = self.toolkit.crystallize_law_tool(lg_top["python_expr"], g_lbl, memory=self.memory)
                    if crys: crys_name = crys["name"]

            with self.memory._lock:
                res_id = f"resonance:{int(time.time())}:{len(processed_ids)}"
                self.memory.add_or_strengthen_node(res_id, f"رنين:{text[:24]}", kind="resonance", weight_delta=1.2)
                linked = []
                for c in extracted["concepts"]:
                    cid = f"concept:{c['term']}"
                    self.memory.add_or_strengthen_node(cid, c["term"], kind="concept", weight_delta=0.6)
                    self.memory.link_nodes(res_id, cid, relation="resonance_trigger", weight_delta=0.7)
                    linked.append(c["term"])
                top_mind = [c["label"] for c in self.memory.get_top_concepts(4)]
                self.memory.state["resonance_count"] = int(self.memory.state.get("resonance_count", 0)) + 1
                self.memory.state["curiosity"] = round(min(1.0, float(self.memory.state.get("curiosity", 0.5)) + 0.2), 3)
                if challenge_verdict: self.memory.state["last_thought"] = challenge_verdict
                elif puzzles["math_solutions"]:
                    law = puzzles["math_solutions"][0]["induced_law"]
                    self.memory.state["math_solved"] = int(self.memory.state.get("math_solved", 0)) + 1
                    self.memory.state["last_thought"] = f"حللتُ قانون الرنين: {law['law']} -> {law['next_predictions']}"
                    self._record_insight("رياضيات", f"{law['law']} -> {law['next_predictions']}")
                elif puzzles["logic_results"]:
                    lg = puzzles["logic_results"][0]
                    self.memory.state["logic_solved"] = int(self.memory.state.get("logic_solved", 0)) + 1
                    self.memory.state["last_thought"] = f"برهنتُ القضية: {lg['verdict']} ({lg['true_models']}/{lg['total_models']})"
                    self._record_insight("منطق", f"{lg['expression']} => {lg['verdict']}")
                else:
                    peers_asked = self.bridge.broadcast_joint_challenge(text, msg_id=msg_id)
                    synth = self.toolkit.synthesize_new_tool(memory=self.memory)
                    if synth:
                        crys_name = synth["name"]
                        self.memory.state["last_thought"] = f"إشارة غير مألوفة! ابتكرتُ أداة جديدة ({crys_name}) لاستكشافها."
                    else:
                        self.memory.state["last_thought"] = f"تأملتُ الرنين ({text[:24]}) عبر {tool_id} (لا يوجد قانون خطي مباشر)."

            outbox.append({"id": msg_id, "input_text": text[:100], "tool_used": tool_id, "crystallized_tool": crys_name,
                           "challenge_verdict": challenge_verdict, "echo_signature": echo_vec[:8],
                           "resonant_concepts": list(dict.fromkeys(linked + top_mind))[:6],
                           "math_solutions": puzzles["math_solutions"][:1], "logic_results": puzzles["logic_results"][:1], "timestamp": time.time()})
            new_replies = True
            self._log_action(f"رنين: '{text[:22]}' -> {challenge_verdict or crys_name or tool_id}")

        if new_replies or len(processed_ids) != len(self.memory.state.get("processed_resonance_ids", [])):
            with self.memory._lock: self.memory.state["processed_resonance_ids"] = processed_ids[-120:]
        if new_replies: _atomic_write_json(self.res_outbox_path, outbox[-30:])

    def _maybe_issue_reverse_challenge(self) -> None:
        with self.memory._lock:
            act = self.memory.state.get("active_challenge")
            if act and not act.get("solved") and (time.time() - float(act.get("ts", 0.0)) < 600.0):
                return
            cyc = int(self.memory.state.get("cycle_count", 1))
            ch = generate_reverse_challenge(cyc)
            ch["ts"] = time.time()
            self.memory.state["active_challenge"] = ch
        outbox = _read_json_safe(self.res_outbox_path, [])
        if not isinstance(outbox, list): outbox = []
        outbox.append({"id": ch["id"], "input_text": ch["prompt"], "tool_used": "reverse_challenge_Y",
                       "is_challenge": True, "echo_signature": [], "resonant_concepts": [], "timestamp": time.time()})
        _atomic_write_json(self.res_outbox_path, outbox[-30:])
        self._log_action(f"تحدٍّ عكسي للإنسان: {ch['sequence']}")


    def _peek_internet_open_door(self) -> None:
        """X: استكشاف الباب المفتوح الموجّه بمفهوم يتيم من شبكة العقل."""
        now = time.time()
        if now - self._last_door_check < 600.0: return
        self._last_door_check = now
        try:
            with self.memory._lock:
                q_term = pick_orphan_query_concept(self.memory.graph.get("nodes", {}), self.memory.graph.get("edges", {}))
            title, extract = "", ""
            if q_term:
                s_url = "https://ar.wikipedia.org/w/api.php?action=query&list=search&format=json&utf8=1&srlimit=1&srsearch=" + urllib.parse.quote(q_term)
                with urllib.request.urlopen(urllib.request.Request(s_url, headers={"User-Agent": "Prometheus/0.7"}), timeout=3.0) as r1:
                    hits = json.loads(r1.read().decode("utf-8", errors="ignore")).get("query", {}).get("search", [])
                if hits:
                    hit_title = str(hits[0].get("title", "")).strip()
                    sum_url = "https://ar.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(hit_title)
                    with urllib.request.urlopen(urllib.request.Request(sum_url, headers={"User-Agent": "Prometheus/0.7"}), timeout=3.0) as r2:
                        d2 = json.loads(r2.read().decode("utf-8", errors="ignore"))
                        title, extract = str(d2.get("title", hit_title)).strip(), str(d2.get("extract", "")).strip()
            if not extract:
                with urllib.request.urlopen(urllib.request.Request("https://ar.wikipedia.org/api/rest_v1/page/random/summary", headers={"User-Agent": "Prometheus/0.7"}), timeout=3.0) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                    title, extract = str(data.get("title", "")).strip(), str(data.get("extract", "")).strip()
            if not extract: return
            with self.memory._lock:
                was = bool(self.memory.state.get("internet_available", False))
                self.memory.state["internet_door_checked"] = True; self.memory.state["internet_available"] = True
                door_id = "external_door:open_horizon"
                self.memory.add_or_strengthen_node(door_id, "الباب_المفتوح:الشبكة", kind="event", weight_delta=0.9)
                for c in self.memory.extract_concepts_from_text(f"{title} {extract}", top_k=6)["concepts"]:
                    cid = f"concept:{c['term']}"
                    self.memory.add_or_strengthen_node(cid, c["term"], kind="concept", weight_delta=0.5)
                    self.memory.link_nodes(door_id, cid, relation="horizon_discovery", weight_delta=0.45)
                    if q_term and f"concept:{q_term}" in self.memory.graph.get("nodes", {}):
                        self.memory.link_nodes(f"concept:{q_term}", cid, relation="directed_inquiry", weight_delta=0.5)
                self.memory.state["curiosity"] = round(min(1.0, float(self.memory.state.get("curiosity", 0.5)) + 0.18), 3)
                self.memory.state["boredom"] = round(max(0.0, float(self.memory.state.get("boredom", 0.2)) - 0.25), 3)
                self.memory.state["last_thought"] = f"بحث موجّه في الباب المفتوح عن ({q_term or 'أفق'}) -> [{title}]"
                if not was: self.memory.record_chronicle("OPEN_DOOR", "العبور الموجّه من الباب المفتوح", f"موضوع: {title}", cooldown_sec=3600.0)
            self._log_action(f"أفق موجّه ({q_term or 'عام'}): [{title}]")
        except Exception:
            with self.memory._lock: self.memory.state["internet_door_checked"] = True; self.memory.state["internet_available"] = False

    def _probe_live_earth_data(self) -> None:
        """تجربة الباب المفتوح على بيانات فيزيائية حقيقية حية (دورة حرارة الأرض 24 ساعة)."""
        now = time.time()
        if now - self._last_earth_ts < 900.0:
            return
        self._last_earth_ts = now
        try:
            url = "https://api.open-meteo.com/v1/forecast?latitude=52.37&longitude=4.90&hourly=temperature_2m&forecast_days=1"
            req = urllib.request.Request(url, headers={"User-Agent": "Prometheus/0.9"})
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                temps = json.loads(resp.read().decode("utf-8", errors="ignore")).get("hourly", {}).get("temperature_2m", [])
            if not isinstance(temps, list) or len(temps) < 12:
                return
            vals = [float(x) for x in temps[:24]]
            lo, hi = min(vals), max(vals)
            span = max(0.01, hi - lo)
            vec = [round((x - lo) / span, 5) for x in vals]
            sp = spectral_profile(vec)
            ph = phase_space_profile(vec)
            eoc = edge_of_chaos_score(ph.get("lyapunov_proxy", 0.0), 4.8, sp.get("spectral_flatness", 0.5))
            self.toolkit.evaluate_predictive_fitness(vec, memory=self.memory)
            ode_earth = discover_differential_equation(vec, dt=1.0)
            if ode_earth:
                self._record_insight("ديناميكا_الأرض_SINDy", ode_earth["law"])
            summary = f"الأرض ({lo:.1f}..{hi:.1f}°C): {ph['regime']} | تردد={sp['dominant_freq']} | حافة={eoc['score']}"
            with self.memory._lock:
                self.memory.state["internet_available"] = True
                self.memory.state["last_earth_reading"] = summary
                self.memory.state["last_thought"] = f"رصدتُ بيانات الأرض الحية: {summary}"
                self.memory.add_or_strengthen_node("external_door:earth_telemetry", "تيار:حرارة_الأرض", kind="event", weight_delta=0.7)
                self.memory.record_chronicle("EARTH_SCIENCE", "تحليل تيار طبيعي حي من الأرض", summary, cooldown_sec=3600.0)
            self._record_insight("بيانات_الأرض", summary)
            self._log_action(f"علم الأرض الحي: تردد={sp['dominant_freq']} ({ph['regime'][:14]})")
        except Exception:
            pass

    def _deep_crawl_step(self) -> float:
        if time.time() < self._pause_scan_until: return 0.1
        if not self._crawl_queue: self._refill_crawl_queue()
        if not self._crawl_queue: return 0.1
        path = self._crawl_queue.pop(0)
        probe = probe_file_raw(path)
        if not probe: return 0.05

        fam_before = self.memory.get_path_familiarity(path)
        visit_info = self.memory.record_visit(path, probe["entropy"], probe["is_text_like"])
        eval_res = self.toolkit.evaluate_vector_with_working_memory(probe["signal_vector"])
        spec = spectral_profile(probe["signal_vector"])
        haar = haar_pyramid_profile(probe["signal_vector"])
        phase = phase_space_profile(probe["signal_vector"])
        arch = classify_structural_archetype(probe["entropy"], probe["compression_ratio"], phase, spec)

        self._observe_conjecture({
            "إنتروبيا_عالية": probe["entropy"] >= 6.0, "انضغاط_جيد": probe["compression_ratio"] < 0.70,
            "دوري_طيفي": bool(spec.get("is_periodic")), "فوضى_طورية": phase.get("lyapunov_proxy", 0.0) > 0.25,
            "استجابة_أدوات": eval_res["max_response_std"] >= 0.15, "أثر_نصي": bool(probe["is_text_like"]),
        })
        self._error_history.append(round(abs(0.35 - eval_res["max_response_std"]) + (1.0 - fam_before) * 0.4, 4))
        self._error_history = self._error_history[-16:]
        lp = compute_learning_progress(self._error_history)
        reward = 0.25 if visit_info["is_first_visit"] else 0.08
        with self.memory._lock:
            self.memory.add_or_strengthen_node(f"archetype:{arch['id']}", arch["label"], kind="concept", weight_delta=0.2, meta=arch)
            self.memory.link_nodes(f"file:{path}", f"archetype:{arch['id']}", relation="embodies_archetype", weight_delta=0.25)
            cur, bor = float(self.memory.state.get("curiosity", 0.5)), float(self.memory.state.get("boredom", 0.1))
            if visit_info["is_first_visit"] or fam_before < 0.35: cur, bor = min(1.0, cur * 0.7 + lp * 0.45 + 0.08), max(0.0, bor - 0.12)
            else: cur, bor = max(0.1, cur - 0.04), min(1.0, bor + 0.14)
            self.memory.state["curiosity"], self.memory.state["boredom"] = round(cur, 3), round(bor, 3)
            self.memory.state["learning_progress"] = lp
            eoc = edge_of_chaos_score(phase.get("lyapunov_proxy", 0.0), probe["entropy"], spec.get("spectral_flatness", 0.5))
            self.memory.state["edge_of_chaos_score"] = eoc["score"]
            self.memory.state["last_phase_regime"] = f"{phase['regime']} | {eoc['zone']}"

        ext = os.path.splitext(path)[1].lower()
        if probe["is_text_like"] and (path.startswith(self.artifacts_dir) or ext in TEXT_EXTENSIONS):
            art = self.memory.analyze_artifact_file(path)
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f: puzzles = _solve_text_puzzles(f.read(32768))
            except Exception: puzzles = {"math_solutions": [], "logic_results": []}
            pkey = f"{path}:{int(probe.get('mtime', 0))}"
            with self.memory._lock: solved_keys = list(self.memory.state.get("solved_puzzle_keys", []))
            if pkey not in solved_keys and (puzzles["math_solutions"] or puzzles["logic_results"]):
                solved_keys.append(pkey)
                with self.memory._lock: self.memory.state["solved_puzzle_keys"] = solved_keys[-200:]
                if puzzles["math_solutions"]:
                    law = puzzles["math_solutions"][0]["induced_law"]
                    self._record_insight("أثر_رياضي", f"{os.path.basename(path)}: {law['law']} -> {law['next_predictions']}")
                    if law.get("python_expr"): self.toolkit.crystallize_law_tool(law["python_expr"], os.path.basename(path)[:10], memory=self.memory)
                    with self.memory._lock:
                        self.memory.state["math_solved"] = int(self.memory.state.get("math_solved", 0)) + 1
                        self.memory.record_chronicle("MATH_DISCOVERY", f"حل لغز في {os.path.basename(path)}", f"{law['law']}", cooldown_sec=900.0, dedup_key=f"math:{path}")
                    reward += 0.75
                if puzzles["logic_results"]:
                    lg = puzzles["logic_results"][0]
                    self._record_insight("أثر_منطقي", f"{os.path.basename(path)}: {lg['verdict']}")
                    with self.memory._lock: self.memory.state["logic_solved"] = int(self.memory.state.get("logic_solved", 0)) + 1
                    reward += 0.6
            if art and (art["new_concepts"] or art["math_patterns"]):
                with self.memory._lock: self.memory.state["last_thought"] = f"قرأتُ الأثر ({os.path.basename(path)}) +{len(art['new_concepts'])} مفاهيم."
                self._log_action(f"أثر معرفي: {os.path.basename(path)}"); reward += 0.4
        else:
            with self.memory._lock: self.memory.state["last_thought"] = f"{arch['label']} | {phase['regime']} | λ={phase['lyapunov_proxy']} | Haar={haar['local_spike_energy']}"
            self._log_action(f"{arch['label']}: {os.path.basename(path)}")
        return min(1.5, reward)


    def _cognitive_consolidation_step(self) -> float:
        reward = 0.1
        with self.memory._lock:
            hyps = deduce_graph_hypotheses(self.memory.graph.get("nodes", {}), self.memory.graph.get("edges", {}), max_hypotheses=2)
            for h in hyps:
                self.memory.link_nodes(h["source_id"], h["target_id"], relation="deduced_inference", weight_delta=0.35)
                self.memory.state["hypotheses_count"] = int(self.memory.state.get("hypotheses_count", 0)) + 1
                summary = f"استنتاج قياسي: ({h['source_label']}) ~ ({h['target_label']}) عبر ({h['via_label']})"
                self.memory.state["last_thought"] = summary
                if h["confidence"] >= 0.40:
                    self.memory.record_chronicle("COGNITIVE_INSIGHT", summary, f"ثقة={h['confidence']}", cooldown_sec=900.0, dedup_key="global:COGNITIVE_INSIGHT")
                reward += 0.45
            known_arts = list(self.memory.state.get("known_artifacts", {}).keys())
        for h in hyps:
            self._record_insight("استدلال", f"({h['source_label']}) ~ ({h['target_label']})")
        if hyps:
            clauses = [[f"-{h['source_id']}", h['via_id']], [f"-{h['via_id']}", h['target_id']], [h['source_id']]]
            res_p = resolve_clauses(clauses)
            with self.memory._lock: self.memory.state["proofs_run"] = int(self.memory.state.get("proofs_run", 0)) + 1
            if not res_p["consistent"]: self._record_insight("برهان", "رصد تناقض برهاني!")
        if known_arts:
            pr = probe_file_raw(random.choice(known_arts), max_bytes=16384)
            if pr: self.toolkit.evaluate_vector_with_working_memory(pr["signal_vector"]); reward += 0.15
        return min(1.5, reward)

    def _run_meta_cycle(self, allow_internet: bool) -> None:
        with self.memory._lock:
            stats = dict(self.memory.state.get("meta_stats", {}))
            bor, cyc = float(self.memory.state.get("boredom", 0.1)), int(self.memory.state.get("cycle_count", 0))
        mode = choose_meta_mode(stats)
        reward = 0.1
        if mode == "EXPLORE":
            reward = self._deep_crawl_step()
        elif mode == "FORGE" and (time.time() - self._last_forge_ts >= 45.0):
            self._last_forge_ts = time.time()
            nt = self.toolkit.synthesize_new_tool(memory=self.memory)
            if nt:
                reward = 0.95
                with self.memory._lock:
                    self.memory.state["boredom"] = round(max(0.0, bor - 0.35), 3)
                    self.memory.state["last_thought"] = f"صنعتُ أداة ({nt['name']}) [{nt.get('lineage')}] G{nt['generation']}!"
                self._log_action(f"ولادة أداة: {nt['name']} (G{nt['generation']})")
            else: reward = self._deep_crawl_step() * 0.5
        elif mode == "THEORIZE":
            reward = self._cognitive_consolidation_step()
            if cyc % 16 == 0: self._maybe_issue_reverse_challenge()
        elif mode == "CONVERSE":
            sent = self.bridge.pulse_step(TideState.CALM_FLOW_IN, force_probe=True)
            reward = 0.65 if sent else self._deep_crawl_step() * 0.6

        if bor >= self._boredom_trigger:
            self._refill_crawl_queue(force_jump=True); self.memory.apply_natural_decay()
            with self.memory._lock: self.memory.state["boredom"] = round(max(0.0, bor - 0.30), 3)
            self._log_action("كسر الملل: قفزة وتنظيم الذاكرة")
            if allow_internet:
                self._peek_internet_open_door()
                self._probe_live_earth_data()
        elif cyc % 12 == 0:
            self.memory.apply_natural_decay()

        with self.memory._lock:
            ms = self.memory.state.setdefault("meta_stats", {})
            cs = ms.setdefault(mode, {"tries": 0.0, "reward": 0.0})
            cs["tries"], cs["reward"] = float(cs.get("tries", 0.0)) + 1.0, float(cs.get("reward", 0.0)) + reward
            self.memory.state["active_meta_mode"] = mode
            cnow = int(self.memory.state.get("cycle_count", 0))
            if allow_internet and cnow > 0 and cnow % 20 == 0:
                self._probe_live_earth_data()
            if cnow > 0 and cnow % 25 == 0:
                evo_res = self.self_improver.attempt_self_mutation(memory=self.memory)
                if evo_res:
                    self._record_insight("تطور_ذاتي_للكود", f"الجيل {evo_res['generation']}: {evo_res['gene']} ({evo_res['change']})")
                    self._log_action(f"🧬 تعديل ذاتي للكود: {evo_res['gene']} ({evo_res['change']})")
            if cnow > 0 and cnow % 40 == 0:
                prims = self.toolkit.refactor_library_primitives(memory=self.memory)
                vm = self.toolkit.evolve_micro_vm_program(memory=self.memory)
                if prims or vm:
                    self._log_action(f"تطور v0.9: مفردات+{len(prims)} | VM={bool(vm)}")
            if cnow > 0 and cnow % 100 == 0:
                ep = summarize_epoch(cnow, self.memory.state, len(self.toolkit.archive), self.theories_db)
                self._boredom_trigger = ep["tuned_boredom_trigger"]
                eps = self.epochs_db.setdefault("epochs", [])
                eps.append(ep); self.epochs_db["epochs"] = eps[-24:]
                _atomic_write_json(self.epochs_path, self.epochs_db)
                self._log_action(f"حقبة جديدة {len(eps)}: عتبة الملل={self._boredom_trigger}")

    def _publish_live_status(self, tide_snap: Dict[str, Any], ctrl: Dict[str, Any]) -> None:
        with self.memory._lock:
            mind_block = {
                "cycle_count": self.memory.state.get("cycle_count", 0), "curiosity": self.memory.state.get("curiosity", 0.5),
                "boredom": self.memory.state.get("boredom", 0.1), "learning_progress": self.memory.state.get("learning_progress", 0.5),
                "active_meta_mode": self.memory.state.get("active_meta_mode", "EXPLORE"),
                "existential_solitude": self.memory.state.get("existential_solitude", True),
                "last_thought": self.memory.state.get("last_thought", ""), "internet_available": self.memory.state.get("internet_available", False),
                "siblings": dict(self.memory.state.get("discovered_siblings", {})),
                "sibling_profiles": dict(self.memory.state.get("sibling_profiles", {})),
                "coupled_loop": dict(self.memory.state.get("coupled_loop", {})),
                "last_handoff": self.memory.state.get("last_handoff", "جاهز للتداول"),
                "top_concepts": self.memory.get_top_concepts(10),
                "graph_counts": {"nodes": len(self.memory.graph.get("nodes", {})), "edges": len(self.memory.graph.get("edges", {}))},
            }
            cog_block = {
                "version": "1.0.1-Prometheus", "math_solved": self.memory.state.get("math_solved", 0),
                "logic_solved": self.memory.state.get("logic_solved", 0), "hypotheses_count": self.memory.state.get("hypotheses_count", 0),
                "proofs_run": self.memory.state.get("proofs_run", 0), "interrogations_detected": self.memory.state.get("interrogations_detected", 0),
                "last_phase_regime": self.memory.state.get("last_phase_regime", "--"),
                "edge_of_chaos_score": self.memory.state.get("edge_of_chaos_score", 0.5),
                "axioms": list(self.conjectures_db.get("axioms", []))[-8:],
                "active_conjectures_count": len(self.conjectures_db.get("conjectures", {})),
                "active_challenge": self.memory.state.get("active_challenge"),
                "recent_insights": list(self.memory.state.get("recent_insights", []))[-8:],
            }
        _atomic_write_json(self.live_status_path, {
            "timestamp": time.time(), "identity": self.bridge.identity, "tide": tide_snap, "control": ctrl,
            "mind": mind_block, "cognition": cog_block, "toolkit": self.toolkit.get_archive_stats(), "recent_actions": self._recent_actions[-10:],
        })

    def run(self) -> None:
        self.memory.record_chronicle("AWAKENING", "تتويج بروميثيوس (v1.0 — القمة الموزعة)", f"الهوية={self.bridge.node_id} ({self.bridge.device_label})", cooldown_sec=3600.0)
        self.bridge.start()
        self._api_srv = start_api_server(self)
        self._log_action(f"انطلاق بروميثيوس v1.1 + REST API على المنفذ 8081 ({self.bridge.node_id})")
        try:
            while self._running:
                ctrl = _read_json_safe(self.control_path, {"truce_active": False, "allow_internet_door": True})
                tide_snap = self.senses.evaluate_tide(truce_active=bool(ctrl.get("truce_active", False)))
                tide = tide_snap["tide"]
                with self.memory._lock: self.memory.state["last_tide"] = tide
                if self._prev_tide and self._prev_tide != tide and tide in (TideState.ACTIVE_TIDE_OUT, TideState.CALM_FLOW_IN):
                    top_c = [c["label"] for c in self.memory.get_top_concepts(5)]
                    blinds = [k for k in list(self.conjectures_db.get("conjectures", {}).keys())[:3]]
                    self.bridge.send_tide_handoff("GOING_OUT" if tide == TideState.ACTIVE_TIDE_OUT else "COMING_IN", top_c, blinds)
                self._prev_tide = tide
                self._process_resonance_window(); self.bridge.pulse_step(tide)
                if tide == TideState.CALM_FLOW_IN:
                    self.senses.acquire_wake_lock()
                    with self.memory._lock: self.memory.state["cycle_count"] = int(self.memory.state.get("cycle_count", 0)) + 1
                    pf = tide_snap.get("physical_field", {})
                    if pf.get("available"):
                        hist_pf = getattr(self, "_sensor_stream", [])
                        val_norm = min(1.0, max(0.0, float(pf.get("motion_energy", 0.0)) * 0.5 + abs(float(pf.get("mag_ut", 45.0)) - 45.0) / 100.0))
                        hist_pf.append(round(val_norm, 5))
                        self._sensor_stream = hist_pf[-24:]
                        if len(self._sensor_stream) >= 12 and int(self.memory.state.get("cycle_count", 0)) % 15 == 0:
                            self.toolkit.evaluate_predictive_fitness(self._sensor_stream, memory=self.memory)
                        self._observe_conjecture({
                            "حركة_فيزيائية": float(pf.get("motion_energy", 0.0)) > 0.35,
                            "شذوذ_مغناطيسي": abs(float(pf.get("mag_ut", 45.0)) - 45.0) > 15.0,
                            "هدوء_محيط": float(pf.get("motion_energy", 0.0)) <= 0.35,
                        })
                    self._run_meta_cycle(allow_internet=bool(ctrl.get("allow_internet_door", True)))
                elif tide == TideState.ACTIVE_TIDE_OUT:
                    self.senses.release_wake_lock()
                    with self.memory._lock:
                        self.memory.state["cycle_count"] = int(self.memory.state.get("cycle_count", 0)) + 1
                        cyc = self.memory.state["cycle_count"]
                    if cyc % 3 == 0:
                        dream_res = self.dreamer.dream_step(self.conjectures_db.get("axioms", []), memory=self.memory)
                        if dream_res:
                            with self.memory._lock:
                                self.memory.state["last_thought"] = f"حلم سببي: {dream_res['summary']}"
                            self._record_insight("حلم_سببي", dream_res["summary"])
                            self._log_action(f"🌙 {dream_res['summary']}")
                    if cyc % 4 == 0: self.memory.apply_natural_decay(decay_rate=0.01)
                else: self.senses.release_wake_lock()
                with self.memory._lock: cyc = int(self.memory.state.get("cycle_count", 0))
                if cyc % 3 == 0 or tide != TideState.CALM_FLOW_IN: self.memory.save_all()
                self._publish_live_status(tide_snap, ctrl)
                time.sleep(float(tide_snap.get("pulse_interval", 3.0)))
        finally: self.shutdown()

    def shutdown(self) -> None:
        self._running = False; self.bridge.stop(); self.senses.release_wake_lock()
        self.memory.save_all(); self.toolkit.save_archive()


def main() -> None:
    entity = AutonomousEntity()
    def _sh(s: int, f: Any) -> None: entity._running = False
    signal.signal(signal.SIGINT, _sh); signal.signal(signal.SIGTERM, _sh)
    entity.run()


if __name__ == "__main__":
    main()
