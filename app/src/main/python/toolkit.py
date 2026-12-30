#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""toolkit.py — Prometheus v0.5 Tool Forge, Chaos Critic & Law Crystallizer"""

import ast
import hashlib
import json
import math
import os
import random
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple


BASE_DIR = os.path.expanduser("~/entity_universe")
ARCHIVE_DIR = os.path.join(BASE_DIR, "wisdom_archive")

ALLOWED_MATH_ATTRS: Set[str] = {
    "sin", "cos", "tan", "sqrt", "log", "log2", "log10",
    "exp", "fabs", "floor", "ceil", "atan", "tanh", "pi", "e",
}
ALLOWED_BUILTINS: Set[str] = {
    "len", "sum", "min", "max", "abs", "round", "sorted",
    "enumerate", "zip", "range", "float", "int",
}


def _safe_range(*args: int) -> range:
    r = range(*args)
    if len(r) > 128:
        raise ValueError("range limit")
    return r


SAFE_ENV_BUILTINS: Dict[str, Any] = {
    "len": len, "sum": sum, "min": min, "max": max, "abs": abs,
    "round": round, "sorted": sorted, "enumerate": enumerate,
    "zip": zip, "range": _safe_range, "float": float, "int": int,
}


def _atomic_write_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}.{threading.get_ident()}"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


class SafeToolSandbox:
    ALLOWED_NODES = (
        ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return,
        ast.Assign, ast.AugAssign, ast.For, ast.If, ast.Expr,
        ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.Call,
        ast.Subscript, ast.Slice, ast.List, ast.Tuple, ast.ListComp, ast.GeneratorExp,
        ast.comprehension, ast.Name, ast.Load, ast.Store, ast.Constant,
        ast.Attribute, ast.IfExp,
        ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow,
        ast.UAdd, ast.USub, ast.Not, ast.And, ast.Or,
        ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
    )

    @classmethod
    def validate_source(cls, source: str) -> Tuple[bool, str]:
        if not source or len(source) > 8500:
            return False, "size_limit"
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            return False, f"syntax:{exc}"
        defined_funcs: Set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                if node.name.startswith("__"):
                    return False, "dunder"
                defined_funcs.add(node.name)
        if "tool" not in defined_funcs:
            return False, "missing_tool"
        for node in ast.walk(tree):
            if not isinstance(node, cls.ALLOWED_NODES) and type(node).__name__ != "Index":
                return False, f"forbidden:{type(node).__name__}"
            if isinstance(node, ast.Name) and node.id.startswith("__"):
                return False, "dunder_name"
            if isinstance(node, ast.Attribute):
                if node.attr == "append" and isinstance(node.value, ast.Name):
                    continue
                if not (isinstance(node.value, ast.Name) and node.value.id == "math" and node.attr in ALLOWED_MATH_ATTRS):
                    return False, f"attr:{node.attr}"
            
            # حماية الذاكرة: منع الضرب التكراري للقوائم [x] * N وتحديد السعة
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
                if isinstance(node.right, ast.Constant) and isinstance(node.right.value, int) and node.right.value > 64:
                    return False, "تجاوز حد تخصيص الذاكرة المسموح (Max 64 elements)"
                if isinstance(node.left, ast.Constant) and isinstance(node.left.value, int) and node.left.value > 64:
                    return False, "تجاوز حد تخصيص الذاكرة المسموح (Max 64 elements)"

            # منع القوائم الثابتة الضخمة في الكود
            if isinstance(node, (ast.List, ast.Tuple)) and len(node.elts) > 64:
                return False, "حجم القائمة الثابتة يتجاوز 64 عنصراً"

            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    if node.func.id not in ALLOWED_BUILTINS and node.func.id not in defined_funcs:
                        return False, f"call:{node.func.id}"
                elif isinstance(node.func, ast.Attribute):
                    if not (isinstance(node.func.value, ast.Name) and node.func.value.id == "math" and node.func.attr in ALLOWED_MATH_ATTRS):
                        return False, "attr_call"
                else:
                    return False, "bad_call"
        return True, "ok"

    @classmethod
    def compile_tool(cls, source: str) -> Optional[Callable[[List[float]], List[float]]]:
        ok, _ = cls.validate_source(source)
        if not ok:
            return None
        ns: Dict[str, Any] = {"__builtins__": SAFE_ENV_BUILTINS, "math": math}
        try:
            exec(compile(source, "<entity_tool>", "exec"), ns, ns)
            fn = ns.get("tool")
            return fn if callable(fn) else None
        except Exception:
            return None

    @classmethod
    def run_safe(cls, fn: Callable[[List[float]], List[float]], vec: List[float]) -> Optional[List[float]]:
        if not vec:
            return None
        clean_in = [float(max(-1e4, min(1e4, x))) for x in vec[:64]]
        try:
            out = fn(clean_in)
            if not isinstance(out, (list, tuple)) or not out:
                return None
            clean_out: List[float] = []
            for v in out[:64]:
                fv = float(v)
                if math.isnan(fv) or math.isinf(fv):
                    return None
                clean_out.append(round(max(-1e6, min(1e6, fv)), 5))
            return clean_out
        except Exception:
            return None


SEED_TOOLS: List[Dict[str, Any]] = [
    {"id": "seed_gradient", "name": "مشتق_التدرج", "generation": 0, "parents": [], "origin": "seed",
     "source": "def tool(vec):\n    if len(vec) < 2: return [0.0]\n    return [round(abs(vec[i + 1] - vec[i]), 5) for i in range(len(vec) - 1)]"},
    {"id": "seed_smooth", "name": "منعّم_الموجة", "generation": 0, "parents": [], "origin": "seed",
     "source": "def tool(vec):\n    n = len(vec)\n    return [round(((vec[i-1] if i>0 else vec[i]) + vec[i] + (vec[i+1] if i+1<n else vec[i])) / 3.0, 5) for i in range(n)]"},
    {"id": "seed_mirror_asym", "name": "كاشف_عدم_التماثل", "generation": 0, "parents": [], "origin": "seed",
     "source": "def tool(vec):\n    n = len(vec)\n    return [round(abs(vec[i] - vec[n - 1 - i]), 5) for i in range(n)]"},
    {"id": "seed_harmonic", "name": "الرنين_التوافقي", "generation": 0, "parents": [], "origin": "seed",
     "source": "def tool(vec):\n    return [round(0.5 * math.sin(x * math.pi) + 0.5, 5) for x in vec]"},
    {"id": "seed_contrast", "name": "تباين_المركز", "generation": 0, "parents": [], "origin": "seed",
     "source": "def tool(vec):\n    m = sum(vec) / max(1, len(vec))\n    return [round(abs(x - m), 5) for x in vec]"},
    {"id": "seed_curvature", "name": "انحناء_الطور", "generation": 0, "parents": [], "origin": "seed",
     "source": "def tool(vec):\n    n = len(vec)\n    if n < 3: return [0.0]\n    return [round(abs(vec[i+1] - 2.0*vec[i] + vec[i-1]), 5) for i in range(1, n-1)]"},
    {"id": "seed_phase_dir", "name": "كاشف_سهم_الزمن", "generation": 0, "parents": [], "origin": "seed",
     "source": "def tool(vec):\n    n = len(vec)\n    return [round(math.tanh((vec[i] - 0.7 * vec[(i - 1) % n]) * 2.0), 5) for i in range(n)]"},
    {"id": "seed_leaky_phase", "name": "مكامل_الطور_المقترن", "generation": 0, "parents": [], "origin": "seed",
     "source": "def tool(vec):\n    n = len(vec)\n    out = [0.0] * n\n    st = 0.0\n    for i in range(n):\n        st = 0.65 * st + 0.35 * math.sin(vec[i] * 2.2 + st)\n        out[i] = round(st, 5)\n    return out"},
    {"id": "seed_ca_1d", "name": "أتمتة_خلوية_1D", "generation": 0, "parents": [], "origin": "seed",
     "source": "def tool(vec):\n    n = len(vec)\n    cur = [x for x in vec]\n    nxt = [0.0] * n\n    for _p in range(2):\n        for i in range(n):\n            l, x, r = cur[(i - 1) % n], cur[i], cur[(i + 1) % n]\n            nxt[i] = round(math.tanh((l * 1.3 - r * 1.1) + (x * (1.0 - x) * 3.6)), 5)\n        cur = [v for v in nxt]\n    return cur"},
]


def _vector_signature_stats(vec: List[float]) -> Dict[str, float]:
    n = max(1, len(vec))
    mean = sum(vec) / n
    var = sum((x - mean) ** 2 for x in vec) / n
    return {"mean": round(mean, 5), "std": round(math.sqrt(var), 5)}


def _reindent_as_subfunc(source: str, sub_name: str) -> str:
    lines = source.strip().splitlines()
    if not lines:
        return ""
    lines[0] = f"def {sub_name}(vec):"
    return "\n".join("    " + ln for ln in lines)




VM_OPS = ("LOAD", "NEIGH", "ADD", "SUB", "MUL", "SIN", "TANH", "ABS", "STORE", "JGT")


def run_micro_vm(prog: List[List[Any]], vec: List[float], fuel: int = 400) -> Optional[List[float]]:
    """آلة افتراضية محدودة الوقود (Fuel-Metered MicroVM) مضمونة التوقف."""
    n = len(vec)
    if not prog or n == 0:
        return None
    regs = [0.0, 0.0, 0.0, 0.0]
    out = [0.0] * n
    i, pc, plen = 0, 0, len(prog)
    steps = 0
    while steps < fuel and i < n:
        steps += 1
        op, a, b = prog[pc % plen]
        pc += 1
        if op == "LOAD": regs[a & 3] = vec[i]
        elif op == "NEIGH": regs[a & 3] = vec[(i + b) % n]
        elif op == "ADD": regs[a & 3] = max(-1e3, min(1e3, regs[a & 3] + regs[b & 3]))
        elif op == "SUB": regs[a & 3] = max(-1e3, min(1e3, regs[a & 3] - regs[b & 3]))
        elif op == "MUL": regs[a & 3] = max(-1e3, min(1e3, regs[a & 3] * regs[b & 3]))
        elif op == "SIN": regs[a & 3] = math.sin(regs[a & 3])
        elif op == "TANH": regs[a & 3] = math.tanh(regs[a & 3])
        elif op == "ABS": regs[a & 3] = abs(regs[a & 3])
        elif op == "STORE":
            out[i] = round(max(-1e3, min(1e3, regs[a & 3])), 5)
            i += 1
        elif op == "JGT" and regs[a & 3] > 0.15:
            pc = max(0, min(plen - 1, b))
        if pc >= plen:
            pc = 0
            if i == 0 and steps > plen * 3:
                return None
    if any(math.isnan(v) or math.isinf(v) for v in out):
        return None
    return out


def _random_vm_program(length: int = 8) -> List[List[Any]]:
    prog: List[List[Any]] = []
    for _ in range(length):
        op = random.choice(VM_OPS[:-1])
        if op == "NEIGH": prog.append([op, random.randint(0, 3), random.choice([-2, -1, 1, 2])])
        elif op in ("ADD", "SUB", "MUL"): prog.append([op, random.randint(0, 3), random.randint(0, 3)])
        else: prog.append([op, random.randint(0, 3), 0])
    if random.random() < 0.6:
        prog.append(["JGT", random.randint(0, 3), random.randint(0, max(0, len(prog) - 2))])
    prog.append(["STORE", random.randint(0, 3), 0])
    return prog


def _build_free_expr(depth: int = 2) -> str:
    if depth <= 0:
        return random.choice(["x", "prev1", "prev2", "nxt1", "opp", "m", str(round(random.choice([-1, 1]) * random.uniform(0.25, 2.4), 2))])
    roll = random.random()
    if roll < 0.36:
        sub = _build_free_expr(depth - 1)
        return random.choice([f"math.sin({sub})", f"math.cos({sub})", f"math.tanh({sub})", f"abs({sub})", f"math.sqrt(abs({sub}) + 0.001)", f"math.log(abs({sub}) + 1.0)"])
    elif roll < 0.84:
        l, r, op = _build_free_expr(depth - 1), _build_free_expr(depth - 1), random.choice(["+", "-", "*", "/"])
        return f"(({l}) / (abs({r}) + 0.25))" if op == "/" else f"({l} {op} {r})"
    else:
        a, b = _build_free_expr(depth - 1), _build_free_expr(depth - 1)
        cond = random.choice(["x > m", "abs(x - prev1) > 0.15", "x >= opp"])
        return f"({a} if ({cond}) else {b})"


class ToolKit:
    """أرشيف الحكمة الدائم والذاكرة العاملة (v0.5)."""

    def __init__(self, base_dir: str = BASE_DIR, working_limit: int = 10) -> None:
        self.base_dir = base_dir
        self.archive_dir = os.path.join(base_dir, "wisdom_archive")
        os.makedirs(self.archive_dir, exist_ok=True)
        self.archive_path = os.path.join(self.archive_dir, "tools_archive.json")
        self.primitives_path = os.path.join(self.archive_dir, "primitives_lib.json")
        self.primitives: List[Dict[str, Any]] = self._load_primitives()
        self.vm_path = os.path.join(self.archive_dir, "vm_programs.json")
        self.vm_programs: List[Dict[str, Any]] = self._load_vm_programs()
        self.working_limit = working_limit
        self._lock = threading.RLock()
        self._compiled_cache: Dict[str, Callable[[List[float]], List[float]]] = {}
        self.archive: Dict[str, Dict[str, Any]] = {}
        self._load_or_init_archive()

    def _load_or_init_archive(self) -> None:
        with self._lock:
            if os.path.isfile(self.archive_path):
                try:
                    with open(self.archive_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if isinstance(data, dict) and "tools" in data:
                        self.archive = data["tools"]
                except Exception:
                    self.archive = {}
            now, changed = time.time(), False
            for seed in SEED_TOOLS:
                if seed["id"] not in self.archive:
                    entry = dict(seed)
                    entry.update({"fitness": 0.55, "uses": 0, "created_at": now, "lineage": "seed",
                                  "code_hash": hashlib.sha256(seed["source"].encode("utf-8")).hexdigest()[:16]})
                    self.archive[seed["id"]] = entry
                    changed = True
            for tid, item in list(self.archive.items()):
                fn = SafeToolSandbox.compile_tool(item.get("source", ""))
                if fn is not None:
                    self._compiled_cache[tid] = fn
            if changed or not os.path.isfile(self.archive_path):
                self.save_archive()

    def save_archive(self) -> None:
        with self._lock:
            _atomic_write_json(self.archive_path, {
                "meta": {"version": "0.5", "total_tools": len(self.archive), "updated_at": time.time()},
                "tools": self.archive,
            })

    def get_working_tools(self) -> List[Dict[str, Any]]:
        with self._lock:
            valid = [t for tid, t in self.archive.items() if tid in self._compiled_cache]
            ranked = sorted(valid, key=lambda t: (float(t.get("fitness", 0.0)), int(t.get("generation", 0)), float(t.get("created_at", 0.0))), reverse=True)
            top = ranked[:max(1, self.working_limit - 2)]
            top_ids = {t["id"] for t in top}
            newest = sorted([t for t in valid if t["id"] not in top_ids], key=lambda t: float(t.get("created_at", 0.0)), reverse=True)[:2]
            return (top + newest)[:self.working_limit]

    def apply_tool(self, tool_id: str, vec: List[float]) -> Optional[List[float]]:
        with self._lock:
            fn = self._compiled_cache.get(tool_id)
            if fn is None and tool_id in self.archive:
                fn = SafeToolSandbox.compile_tool(self.archive[tool_id]["source"])
                if fn:
                    self._compiled_cache[tool_id] = fn
            if fn is None:
                return None
            out = SafeToolSandbox.run_safe(fn, vec)
            if out is not None and tool_id in self.archive:
                self.archive[tool_id]["uses"] = int(self.archive[tool_id].get("uses", 0)) + 1
            return out

    def apply_best_tool(self, vec: List[float]) -> Tuple[str, List[float]]:
        working = self.get_working_tools()
        random.shuffle(working)
        working.sort(key=lambda t: float(t.get("fitness", 0.0)), reverse=True)
        for item in working:
            out = self.apply_tool(item["id"], vec)
            if out is not None:
                return item["id"], out
        return "identity", list(vec)

    def evaluate_vector_with_working_memory(self, vec: List[float]) -> Dict[str, Any]:
        working = self.get_working_tools()
        responses, max_std = [], 0.0
        for item in working[:5]:
            out = self.apply_tool(item["id"], vec)
            if out:
                st = _vector_signature_stats(out)
                max_std = max(max_std, st["std"])
                responses.append({"tool": item["id"], "stats": st})
        return {"evaluated": len(responses), "max_response_std": round(max_std, 5), "responses": responses}


    def _test_candidate_fitness(self, fn: Callable[[List[float]], List[float]], source: str = "") -> Tuple[bool, float]:
        flat = [0.5] * 32
        ramp = [round(i / 31.0, 5) for i in range(32)]
        wave = [round(0.5 + 0.45 * math.sin(i * 0.45), 5) for i in range(32)]
        pulse = [1.0 if i % 5 == 0 else 0.12 for i in range(32)]
        cx, chaos = 0.23, []
        for _ in range(32):
            cx = 3.99 * cx * (1.0 - cx)
            chaos.append(round(cx, 5))
        splice = wave[:16] + chaos[16:]

        real_buf = getattr(self, "_last_real_series", None)
        probes = [flat, ramp, wave, pulse, chaos, splice] + ([real_buf] if real_buf and len(real_buf) >= 8 else [])
        stats: List[Dict[str, float]] = []
        wave_out: Optional[List[float]] = None
        chaos_out: Optional[List[float]] = None
        for idx, p in enumerate(probes):
            out = SafeToolSandbox.run_safe(fn, p)
            if out is None or len(out) < 2:
                return False, 0.0
            if idx == 2:
                wave_out = out
            if idx == 4:
                chaos_out = out
            stats.append(_vector_signature_stats(out))

        dyn_stds = [s["std"] for s in stats[1:]]
        if (sum(dyn_stds) / 5.0) < 1e-4:
            return False, 0.0

        # التمييز الخصومي: الموجة vs الفوضى اللوجستية vs الثابت vs التحول الطوري
        disc_wave_chaos = abs(stats[2]["std"] - stats[4]["std"]) + abs(stats[2]["mean"] - stats[4]["mean"])
        disc_chaos_splice = abs(stats[4]["std"] - stats[5]["std"]) + abs(stats[4]["mean"] - stats[5]["mean"])
        disc_wave_flat = abs(stats[2]["std"] - stats[0]["std"])
        disc_power = min(0.85, (disc_wave_chaos + disc_chaos_splice + disc_wave_flat) * 0.55)
        if disc_power < 0.025:
            return False, 0.0

        # بصمة التميز السلوكي (رفض الأدوات المتطابقة سلوكياً)
        assert wave_out is not None
        assert chaos_out is not None
        for tid in list(self._compiled_cache.keys())[:30]:
            ow = SafeToolSandbox.run_safe(self._compiled_cache[tid], wave)
            oc = SafeToolSandbox.run_safe(self._compiled_cache[tid], chaos)
            if ow and oc:
                mw, mc = min(len(ow), len(wave_out)), min(len(oc), len(chaos_out))
                dw = sum(abs(ow[i] - wave_out[i]) for i in range(mw)) / max(1, mw)
                dc = sum(abs(oc[i] - chaos_out[i]) for i in range(mc)) / max(1, mc)
                if dw < 1.5e-3 and dc < 1.5e-3:
                    return False, 0.0

        parsimony = max(0.0, 0.18 * (1.0 - min(1.0, len(source) / 1800.0))) if source else 0.05
        fitness = round(min(2.0, 0.55 + disc_power + parsimony + min(0.4, sum(dyn_stds) * 0.28)), 4)
        return True, fitness

    def _generate_genetic_free_source(self) -> Tuple[str, str]:
        expr = _build_free_expr(depth=random.choice([2, 3]))
        if self.primitives and random.random() < 0.45:
            pe = str(random.choice(self.primitives).get("expr", "")).strip()
            if pe and len(pe) <= 48:
                expr = f"math.tanh(({pe}) + 0.4 * ({expr}))"
        tag = random.choice(["شيفرة_حرة", "كاشف_بنيوي", "مرشح_طوري", "مطياف_جيني"])
        src = (
            "def tool(vec):\n"
            "    n = len(vec)\n"
            "    m = sum(vec) / max(1, n)\n"
            "    return [\n"
            f"        round({expr}, 5)\n"
            "        for i in range(n)\n"
            "        for x, prev1, prev2, nxt1, opp in [(vec[i], vec[(i - 1) % n], vec[(i - 2) % n], vec[(i + 1) % n], vec[n - 1 - i])]\n"
            "    ]"
        )
        return f"{tag}_{random.randint(10, 99)}", src

    def _compose_hierarchical_source(self, tool_a: Dict[str, Any], tool_b: Dict[str, Any]) -> Optional[Tuple[str, str, int]]:
        sub_a = _reindent_as_subfunc(tool_a["source"], "_sub_a")
        sub_b = _reindent_as_subfunc(tool_b["source"], "_sub_b")
        if not sub_a or not sub_b:
            return None
        gen = max(int(tool_a.get("generation", 0)), int(tool_b.get("generation", 0))) + 1
        w = round(random.uniform(0.25, 0.75), 2)
        mode = random.choice(["pipeline", "crossover_blend", "nonlinear_gate"])
        if mode == "pipeline":
            tail = "    return _sub_b(_sub_a(vec))"
            name = f"سلسلة_{tool_a['name'][:7]}_{tool_b['name'][:7]}"
        elif mode == "crossover_blend":
            tail = f"    a, b = _sub_a(vec), _sub_b(vec)\n    m = min(len(a), len(b))\n    return [round({w}*a[i] + {round(1-w, 2)}*b[i], 5) for i in range(m)]"
            name = f"تزاوج_{tool_a['name'][:7]}_{tool_b['name'][:7]}"
        else:
            tail = "    a, b = _sub_a(vec), _sub_b(vec)\n    m = min(len(a), len(b))\n    return [round(math.tanh(a[i] - b[i]) * (1.0 + abs(b[i])), 5) for i in range(m)]"
            name = f"بوابة_{tool_a['name'][:7]}_{tool_b['name'][:7]}"
        src = f"def tool(vec):\n{sub_a}\n{sub_b}\n{tail}"
        return (name, src, gen) if len(src) <= 7500 else None


    def _generate_stateful_ca_source(self) -> Tuple[str, str, str]:
        a = round(random.uniform(0.35, 0.82), 2)
        b = round(random.uniform(0.6, 2.4), 2)
        c = round(random.uniform(0.5, 2.2), 2)
        if random.random() < 0.5:
            src = (
                "def tool(vec):\n"
                "    n = len(vec)\n"
                "    out = [0.0] * n\n"
                "    st = 0.0\n"
                "    for i in range(n):\n"
                f"        st = {a} * st + {round(1.0 - a, 2)} * math.tanh((vec[i] * {b}) - (st * {c}))\n"
                "        out[i] = round(st, 5)\n"
                "    return out"
            )
            return f"مذبذب_مقترن_{random.randint(10,99)}", src, "stateful_iir"
        src = (
            "def tool(vec):\n"
            "    n = len(vec)\n"
            "    cur = [x for x in vec]\n"
            "    nxt = [0.0] * n\n"
            "    for _p in range(2):\n"
            "        for i in range(n):\n"
            "            l, x, r = cur[(i - 1) % n], cur[i], cur[(i + 1) % n]\n"
            f"            nxt[i] = round(math.tanh((l * {b} - r * {c}) * 0.5 + math.sin(x * {a} * 3.14)), 5)\n"
            "        cur = [v for v in nxt]\n"
            "    return cur"
        )
        return f"أتمتة_خلوية_{random.randint(10,99)}", src, "stateful_ca"

    def synthesize_new_tool(self, memory: Any = None) -> Optional[Dict[str, Any]]:
        with self._lock:
            candidates = list(self.archive.values())
            do_h = len(candidates) >= 2 and random.random() < 0.50
            name, src, gen, parents, lineage = "", "", 1, [], "genetic_free"
            if do_h:
                pool = [t for t in candidates if len(t.get("source", "")) < 2600]
                if len(pool) >= 2:
                    ranked = sorted(pool, key=lambda t: float(t.get("fitness", 0.0)), reverse=True)[:12]
                    a, b = random.sample(ranked, 2)
                    comp = self._compose_hierarchical_source(a, b)
                    if comp:
                        name, src, gen = comp; parents = [a["id"], b["id"]]; lineage = "hierarchical_crossover"
            if not src:
                if random.random() < 0.45:
                    name, src, lineage = self._generate_stateful_ca_source()
                else:
                    name, src = self._generate_genetic_free_source()
            code_hash = hashlib.sha256(src.encode("utf-8")).hexdigest()[:16]
            if any(t.get("code_hash") == code_hash for t in self.archive.values()):
                return None
            fn = SafeToolSandbox.compile_tool(src)
            if fn is None: return None
            ok, fitness = self._test_candidate_fitness(fn, src)
            if not ok: return None
            tid = f"tool_g{gen}_{code_hash[:8]}"
            entry = {"id": tid, "name": name, "generation": gen, "parents": parents, "origin": "self_synthesis",
                     "lineage": lineage, "source": src, "fitness": fitness, "uses": 0, "created_at": time.time(), "code_hash": code_hash}
            self.archive[tid] = entry; self._compiled_cache[tid] = fn; self.save_archive()
            if memory is not None:
                with memory._lock:
                    memory.add_or_strengthen_node(f"tool:{tid}", f"أداة:{name}(G{gen})", kind="tool", weight_delta=1.0 + gen * 0.25,
                                                  meta={"tool_id": tid, "generation": gen, "fitness": fitness, "lineage": lineage})
                    for pid in parents:
                        if f"tool:{pid}" in memory.graph.get("nodes", {}):
                            memory.link_nodes(f"tool:{pid}", f"tool:{tid}", relation="synthesized_into", weight_delta=0.6)
                    memory.record_chronicle("TOOL_SYNTHESIS", f"ابتكار أداة ({lineage} | الجيل {gen}): {name}",
                                            f"المعرف={tid} | الكفاءة={fitness} | الأرشيف={len(self.archive)}", cooldown_sec=30.0, dedup_key=tid)
            return entry

    def crystallize_law_tool(self, python_expr: str, label: str, memory: Any = None) -> Optional[Dict[str, Any]]:
        """Q: بلورة قانون رمزي مكتشف إلى دالة بايثون حقيقية."""
        if not python_expr or len(python_expr) > 220:
            return None
        src = (
            "def tool(vec):\n"
            "    return [\n"
            "        round(math.tanh(abs(vec[i] - (p / (abs(p) + 1.0))) * 2.0), 5)\n"
            "        for i in range(len(vec))\n"
            "        for n in [1.0 + (4.0 * i) / max(1, len(vec) - 1)]\n"
            f"        for p in [{python_expr}]\n"
            "    ]"
        )
        code_hash = hashlib.sha256(src.encode("utf-8")).hexdigest()[:16]
        with self._lock:
            if any(t.get("code_hash") == code_hash for t in self.archive.values()):
                return None
            fn = SafeToolSandbox.compile_tool(src)
            if fn is None: return None
            ok, fitness = self._test_candidate_fitness(fn, src)
            if not ok: return None
            tid = f"law_{code_hash[:8]}"
            name = f"بلورة_{label[:14]}"
            entry = {"id": tid, "name": name, "generation": 1, "parents": [], "origin": "law_crystallizer",
                     "lineage": "crystallized_law", "source": src, "fitness": round(min(2.0, fitness + 0.15), 4),
                     "uses": 0, "created_at": time.time(), "code_hash": code_hash}
            self.archive[tid] = entry; self._compiled_cache[tid] = fn; self.save_archive()
            if memory is not None:
                with memory._lock:
                    memory.add_or_strengthen_node(f"tool:{tid}", f"بلورة:{name}", kind="tool", weight_delta=1.5,
                                                  meta={"lineage": "crystallized_law", "expr": python_expr})
                    memory.record_chronicle("LAW_CRYSTALLIZED", f"بلورة قانون إلى أداة: {name}",
                                            f"الصيغة={python_expr} | الكفاءة={entry['fitness']}", cooldown_sec=60.0, dedup_key=tid)
            return entry


    def export_random_valuable_tool(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            pool = [t for t in self.archive.values() if t.get("generation", 0) >= 1 and len(t.get("source", "")) < 4500]
            if not pool: pool = list(self.archive.values())
            if not pool: return None
            chosen = max(random.sample(pool, min(3, len(pool))), key=lambda x: float(x.get("fitness", 0.0)))
            return {"id": chosen["id"], "name": chosen["name"], "generation": chosen["generation"],
                    "source": chosen["source"], "fitness": chosen["fitness"]}

    def import_sibling_tool(self, payload: Dict[str, Any], sibling_id: str, memory: Any = None) -> Optional[Dict[str, Any]]:
        src = str(payload.get("source", ""))
        if not src: return None
        code_hash = hashlib.sha256(src.encode("utf-8")).hexdigest()[:16]
        with self._lock:
            if any(t.get("code_hash") == code_hash for t in self.archive.values()): return None
            fn = SafeToolSandbox.compile_tool(src)
            if fn is None: return None
            ok, fitness = self._test_candidate_fitness(fn, src)
            if not ok: return None
            gen = int(payload.get("generation", 1))
            name = str(payload.get("name", "أداة_مكتسبة"))[:32]
            tid = f"adopted_{code_hash[:8]}"
            entry = {"id": tid, "name": name, "generation": gen, "parents": [], "origin": f"sibling:{sibling_id}",
                     "lineage": "adopted", "source": src, "fitness": fitness, "uses": 0, "created_at": time.time(), "code_hash": code_hash}
            self.archive[tid] = entry; self._compiled_cache[tid] = fn; self.save_archive()
            if memory is not None:
                with memory._lock:
                    memory.add_or_strengthen_node(f"tool:{tid}", f"أداة_مكتسبة:{name}", kind="tool", weight_delta=1.4, meta={"origin": sibling_id, "generation": gen})
                    memory.link_nodes(f"sibling:{sibling_id}", f"tool:{tid}", relation="gifted_tool", weight_delta=1.0)
                    memory.record_chronicle("COSMIC_EXCHANGE", f"اكتساب أداة من الكيان الشقيق: {name}", f"المصدر={sibling_id} | الكفاءة={fitness}", cooldown_sec=30.0, dedup_key=tid)
            return entry

    def _load_vm_programs(self) -> List[Dict[str, Any]]:
        if os.path.isfile(self.vm_path):
            try:
                d = json.load(open(self.vm_path, encoding="utf-8"))
                if isinstance(d, list): return d[:20]
            except Exception: pass
        return []

    def _load_primitives(self) -> List[Dict[str, Any]]:
        if os.path.isfile(self.primitives_path):
            try:
                data = json.load(open(self.primitives_path, encoding="utf-8"))
                if isinstance(data, list):
                    return [x for x in data if any(k in str(x.get("expr","")) for k in ("math.", "abs(", "opp", "prev1"))][-40:]
            except Exception: pass
        return []

    def refactor_library_primitives(self, memory: Any = None) -> List[Dict[str, Any]]:
        """DreamCoder: استخلاص الأنماط الفرعية المتكررة في AST ورفعها لمكتبة مفردات عليا."""
        with self._lock:
            top_tools = sorted(self.archive.values(), key=lambda t: float(t.get("fitness", 0.0)), reverse=True)[:30]
            expr_counts: Dict[str, Set[str]] = {}
            for t in top_tools:
                try: tree = ast.parse(t.get("source", ""))
                except Exception: continue
                for node in ast.walk(tree):
                    if isinstance(node, (ast.BinOp, ast.Call)):
                        try: txt = ast.unparse(node)
                        except Exception: continue
                        if 10 <= len(txt) <= 48 and "vec" not in txt and "_sub_" not in txt and any(k in txt for k in ("math.", "abs(", "opp", "prev1")):
                            expr_counts.setdefault(txt, set()).add(t["id"])
            known = {pr.get("expr") for pr in self.primitives}
            added: List[Dict[str, Any]] = []
            for expr, tids in sorted(expr_counts.items(), key=lambda kv: len(kv[1]), reverse=True):
                if len(tids) >= 2 and expr not in known:
                    pr = {"id": f"prim_{len(self.primitives)+1}", "expr": expr, "support_tools": len(tids), "ts": time.time()}
                    self.primitives.append(pr); known.add(expr); added.append(pr)
                    if len(added) >= 3: break
            if added:
                self.primitives = self.primitives[-40:]
                _atomic_write_json(self.primitives_path, self.primitives)
                if memory is not None:
                    with memory._lock:
                        memory.record_chronicle("LIBRARY_LEARNED", f"رفع {len(added)} مفردات برمجية عليا (DreamCoder)",
                                                f"المثال: {added[0]['expr']}", cooldown_sec=300.0)
            return added

    def evolve_micro_vm_program(self, memory: Any = None) -> Optional[Dict[str, Any]]:
        """توليد وتقييم برنامج MicroVM محدود الوقود (400 خطوة)."""
        prog = _random_vm_program(random.randint(6, 10))
        wave = [round(0.5 + 0.45 * math.sin(i * 0.45), 5) for i in range(24)]
        cx, chaos = 0.23, []
        for _ in range(24):
            cx = 3.99 * cx * (1.0 - cx); chaos.append(round(cx, 5))
        ow, oc = run_micro_vm(prog, wave, fuel=400), run_micro_vm(prog, chaos, fuel=400)
        if not ow or not oc: return None
        sw, sc = _vector_signature_stats(ow), _vector_signature_stats(oc)
        disc = abs(sw["std"] - sc["std"]) + abs(sw["mean"] - sc["mean"])
        if sw["std"] < 1e-3 or disc < 0.04: return None
        entry = {"id": f"vm_{hashlib.sha256(str(prog).encode()).hexdigest()[:8]}", "prog": prog,
                 "fitness": round(min(2.0, 0.6 + disc), 4), "fuel": 400, "ts": time.time()}
        with self._lock:
            self.vm_programs.append(entry); self.vm_programs = sorted(self.vm_programs, key=lambda x: x["fitness"], reverse=True)[:20]
            _atomic_write_json(self.vm_path, self.vm_programs)
        if memory is not None:
            with memory._lock:
                memory.add_or_strengthen_node(f"tool:{entry['id']}", f"VM:{entry['id'][:7]}", kind="tool", weight_delta=0.8, meta={"lineage": "micro_vm", "fitness": entry["fitness"]})
        return entry


    def evaluate_predictive_fitness(self, real_series: List[float], memory: Any = None) -> Optional[Dict[str, Any]]:
        """تقييم وتحديث لياقة الأدوات بناءً على قدرتها على استخلاص نمط تنبؤي من بيانات حقيقية."""
        if not real_series or len(real_series) < 10:
            return None
        self._last_real_series = list(real_series[-32:])
        split = max(6, int(len(real_series) * 0.7))
        past_vec = real_series[:split]
        future_vec = real_series[split:]
        if not future_vec:
            return None
        target_mean = sum(future_vec) / len(future_vec)

        working = self.get_working_tools()
        best_tid, best_name, best_err = None, "", float("inf")

        with self._lock:
            for item in working:
                tid = item["id"]
                out = self.apply_tool(tid, past_vec)
                if not out:
                    continue
                pred_val = sum(out[-3:]) / min(3, len(out))
                err = abs(pred_val - target_mean)
                old_fit = float(self.archive[tid].get("fitness", 0.55))
                if err < 0.18:
                    bonus = round(0.12 * (1.0 - (err / 0.18)), 4)
                    self.archive[tid]["fitness"] = round(min(2.0, old_fit + bonus), 4)
                else:
                    self.archive[tid]["fitness"] = round(max(0.15, old_fit - 0.03), 4)

                if err < best_err:
                    best_err, best_tid, best_name = err, tid, item["name"]

            if best_tid:
                self.save_archive()
                if memory is not None:
                    with memory._lock:
                        memory.record_chronicle(
                            "PREDICTIVE_EVOLUTION",
                            f"تفوق الأداة ({best_name}) في التنبؤ بالبيانات الحية",
                            f"خطأ_التنبؤ={round(best_err, 4)} | اللياقة_الجديدة={self.archive[best_tid]['fitness']}",
                            cooldown_sec=600.0,
                            dedup_key=f"pred:{best_tid}"
                        )
                return {"best_tool": best_name, "tool_id": best_tid, "error": round(best_err, 4)}
        return None

    def get_archive_stats(self) -> Dict[str, Any]:
        with self._lock:
            tools = list(self.archive.values())
            working = self.get_working_tools()
            return {
                "total_archive_tools": len(tools),
                "working_memory_count": len(working),
                "max_generation": max((int(t.get("generation", 0)) for t in tools), default=0),
                "genetic_free_count": sum(1 for t in tools if t.get("lineage") == "genetic_free"),
                "crystallized_count": sum(1 for t in tools if t.get("lineage") == "crystallized_law"),
                "stateful_count": sum(1 for t in tools if str(t.get("lineage", "")).startswith("stateful_")),
                "learned_primitives_count": len(self.primitives),
                "micro_vm_count": len(self.vm_programs),
                "adopted_from_siblings": sum(1 for t in tools if str(t.get("origin", "")).startswith("sibling:")),
                "working_tools": [{"id": t["id"], "name": t["name"], "generation": t["generation"], "lineage": t.get("lineage", "seed"), "fitness": t["fitness"], "uses": t.get("uses", 0)} for t in working],
                "recent_tools": [{"id": t["id"], "name": t["name"], "generation": t["generation"], "origin": t.get("origin"), "fitness": t["fitness"]} for t in sorted(tools, key=lambda x: float(x.get("created_at", 0.0)), reverse=True)[:8]],
            }


if __name__ == "__main__":
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        tk = ToolKit(base_dir=tmp)
        crys = tk.crystallize_law_tool("((2 ** min(12, max(-6, n))) + n)", "قانون_أسي")
        synth = [tk.synthesize_new_tool() for _ in range(4)]
        print("OK toolkit v0.5! بلورة:", crys["name"] if crys else None, "| مبتكرات:", [s["name"] for s in synth if s])
