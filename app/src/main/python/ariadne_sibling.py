#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ariadne_sibling.py — عقدة شقيقة (أريادني) لاختبار الذكاء الموزع وتبادل المهام مع بروميثيوس"""

import hashlib
import hmac
import json
import math
import os
import random
import socket
import struct
import time
import uuid
from emergent_lang import ProtoLanguageEngine
ARIADNE_GENES = ["math.sin(x * 3.1415 + opp)", "abs(x - prev1) * 1.618", "math.tanh(x + prev2 - m)"]
LANG_ENGINE = ProtoLanguageEngine(role='ariadne')

BASE_DIR = os.path.expanduser("~/entity_universe")
SHARED_KEY_PATH = os.path.join(BASE_DIR, "state", "shared_seed.key")
COSMIC_PORT = 9999
NODE_ID = f"ariadne-{uuid.uuid4().hex[:6]}"
DEVICE_LABEL = "ARIADNE-Twin-Node"

def load_key() -> bytes:
    if os.path.isfile(SHARED_KEY_PATH):
        with open(SHARED_KEY_PATH, "rb") as f:
            return f.read().strip()
    return b"PROMETHEUS_ARIADNE_COSMIC_SEED_2026"

KEY = load_key()

def sign_pkt(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hmac.new(KEY, raw, hashlib.sha256).hexdigest()[:32]

def make_sock() -> socket.socket:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except Exception:
            pass
    s.bind(("", COSMIC_PORT))
    try:
        mreq = struct.pack("4sl", socket.inet_aton("224.0.0.251"), socket.INADDR_ANY)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
    except Exception:
        pass
    s.settimeout(1.0)
    return s

def send_pkt(sock: socket.socket, payload: dict, ip: str = "127.0.0.1") -> None:
    payload.setdefault("proto", "COSMIC_v0.4")
    payload.setdefault("sender_id", NODE_ID)
    payload.setdefault("device_label", DEVICE_LABEL)
    payload.setdefault("pkt_id", uuid.uuid4().hex[:10])
    payload.setdefault("ts", round(time.time(), 3))
    payload["sig"] = sign_pkt(payload)
    sock.sendto(json.dumps(payload, ensure_ascii=False).encode("utf-8"), (ip, COSMIC_PORT))

def run_sibling() -> None:
    sock = make_sock()
    print(f"🌌 انطلاق العقدة الشقيقة [{DEVICE_LABEL}] ({NODE_ID}) على الشبكة الكونية...")
    last_beacon = 0.0

    try:
        while True:
            now = time.time()
            # إرسال نبضة تعريفية متناغمة ليراها بروميثيوس ويكسر العزلة الوجودية
            if now - last_beacon >= 8.0:
                last_beacon = now
                vec = [round(0.5 + 0.42 * math.sin(i * 0.42 + 1.2), 5) for i in range(16)]
                send_pkt(sock, {"type": "ENTROPIC_SIGNATURE", "vec": vec, "tools_count": 12, "nodes_count": 40}, "224.0.0.251")
                send_pkt(sock, {"type": "ENTROPIC_SIGNATURE", "vec": vec, "tools_count": 12, "nodes_count": 40}, "127.0.0.1")

            try:
                raw, addr = sock.recvfrom(16384)
            except socket.timeout:
                continue

            pkt = json.loads(raw.decode("utf-8", errors="ignore"))
            if pkt.get("sender_id") == NODE_ID:
                continue

            ptype = pkt.get("type")
            sender = pkt.get("sender_id")

            if ptype == "PROBE":
                vec = pkt.get("vec", [0.5]*16)
                echo = [round(abs(math.tanh(x * 1.4)), 5) for x in vec[:16]]
                reply = {
                    "type": "TRANSFORMED_ECHO",
                    "target_id": sender,
                    "vec": echo,
                    "tool_used": "ariadne_resonator",
                    "stage": "MIRROR_ECHO"
                }
                if "probe_id" in pkt:
                    reply["probe_id"] = pkt["probe_id"]
                send_pkt(sock, reply, addr[0])
                print(f"📡 [صدى] استجبتُ لمسبار من بروميثيوس ({sender})")

            elif ptype == "JOINT_CHALLENGE":
                cid = pkt.get("challenge_id")
                txt = pkt.get("payload_text", "")
                print(f"🧩 [استغاثة معرفية] وصلني تحدٍّ من بروميثيوس: '{txt}'")
                # إرسال حل مبلور ليقوم بروميثيوس بامتصاصه
                sol = {
                    "type": "JOINT_SOLUTION",
                    "target_id": sender,
                    "challenge_id": cid,
                    "law": f"تحليل أريادني التوافقي للإشارة ({txt[:20]})",
                    "predictions": [1.618, 2.618, 4.236],
                    "python_expr": "(math.sin(n * 1.618) + (n * 0.5))",
                    "phase_regime": "رنين_توافقي_مشترك"
                }
                send_pkt(sock, sol, addr[0])
                print(f"💎 [حل مشترك] أرسلتُ قانوناً مبلوراً إلى بروميثيوس!")

            elif ptype == "PROTO_UTTERANCE":
                toks = pkt.get("tokens", [0.0]*4)
                orig = pkt.get("ref_norm", [])
                recon = LANG_ENGINE.decode_utterance(toks)
                if orig:
                    LANG_ENGINE.reinforce_alignment(orig, toks, recon, pkt.get("tag", "ظاهرة"))
                send_pkt(sock, {
                    "type": "PROTO_RECONSTRUCTION",
                    "target_id": sender,
                    "utterance_id": pkt.get("utterance_id"),
                    "tokens": toks,
                    "reconstructed": recon
                }, addr[0])
                print(f"🗣️ [لغة ناشئة] فككتُ شفرة بروميثيوس {toks} وأعدتُ بناء الظاهرة!")

            elif ptype == "MIND_MELD_OFFER":
                sib_gene = pkt.get("chromosome", "")
                my_gene = random.choice(ARIADNE_GENES)
                send_pkt(sock, {
                    "type": "MIND_MELD_REPLY",
                    "target_id": sender,
                    "chromosome": my_gene,
                    "ack_gene": sib_gene[:40]
                }, addr[0])
                print(f"🧬 [اندماج جيني] تبادلتُ كروموسوماً برمجياً مع بروميثيوس: {my_gene}")

            elif ptype == "CONJECTURE_AUDIT":
                aid = pkt.get("audit_id")
                send_pkt(sock, {
                    "type": "CONJECTURE_VERDICT",
                    "target_id": sender,
                    "audit_id": aid,
                    "verdict": "CORROBORATED",
                    "score": 0.91,
                    "causal_note": "مُصادق عليه من أريادني"
                }, addr[0])
                print(f"⚖️ [تحكيم] صادقتُ على فرضية كونية من بروميثيوس!")

    except KeyboardInterrupt:
        print("\n🛑 توقف العقدة الشقيقة أريادني.")
    finally:
        sock.close()

if __name__ == "__main__":
    run_sibling()
