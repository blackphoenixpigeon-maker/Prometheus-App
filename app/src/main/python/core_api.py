#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""core_api.py — خادم REST API فوري لربط نواة بروميثيوس بالواجهات والأنظمة الخارجية"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
from typing import Any, Dict

API_PORT = 8081

class PrometheusAPIHandler(BaseHTTPRequestHandler):
    core_ref: Any = None

    def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, format: str, *args: Any) -> None:
        pass  # كتم سجلات HTTP المزعجة في الطرفية

    def do_OPTIONS(self) -> None:
        self._send_json(200, {"status": "ok"})

    def do_GET(self) -> None:
        if self.path == "/api/status":
            try:
                with open(self.core_ref.live_status_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._send_json(200, data)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
        elif self.path == "/api/tools":
            self._send_json(200, self.core_ref.toolkit.get_archive_stats())
        else:
            self._send_json(404, {"error": "endpoint_not_found"})

    def do_POST(self) -> None:
        if self.path == "/api/resonate":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8", errors="ignore")
            try:
                data = json.loads(body) if body else {}
            except Exception:
                self._send_json(400, {"error": "invalid_json"})
                return

            text = str(data.get("text", "")).strip()
            if not text:
                self._send_json(400, {"error": "empty_text"})
                return

            # معالجة فورية مباشرة في الذاكرة دون انتظار دورة الملفات
            t0 = time.perf_counter()
            reply = self.core_ref.process_instant_resonance(text)
            reply["latency_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            self._send_json(200, reply)
        else:
            self._send_json(404, {"error": "endpoint_not_found"})

def start_api_server(core_ref: Any, port: int = API_PORT) -> ThreadingHTTPServer:
    PrometheusAPIHandler.core_ref = core_ref
    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer(("127.0.0.1", port), PrometheusAPIHandler)
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    return server
