#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cognition.py — Prometheus v0.5"""

import math
import random
import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple


def _is_prime(n: int) -> bool:
    if n < 2: return False
    if n in (2, 3): return True
    if n % 2 == 0 or n % 3 == 0: return False
    lim = int(math.isqrt(n)) + 1
    for i in range(5, lim, 6):
        if n % i == 0 or n % (i + 2) == 0: return False
    return True


def factorize(n: int) -> List[int]:
    n = abs(int(n))
    if n < 2 or n > 10**9: return []
    factors, d = [], 2
    while d * d <= n:
        while n % d == 0:
            factors.append(d); n //= d
        d += 1 if d == 2 else 2
    if n > 1: factors.append(n)
    return factors


def _fmt_num(x: float) -> Any:
    return int(round(x)) if abs(x - round(x)) < 1e-6 else round(x, 5)


def _induce_single_stream(nums: List[float], predict_count: int = 3) -> Optional[Dict[str, Any]]:
    if len(nums) < 3 or len(nums) > 40: return None
    layers: List[List[float]] = [list(nums)]
    for order in range(1, min(3, len(nums) - 2) + 1):
        prev = layers[-1]
        cur = [prev[i + 1] - prev[i] for i in range(len(prev) - 1)]
        layers.append(cur)
        if len(cur) >= 2 and all(abs(v - cur[0]) < 1e-5 for v in cur):
            work = [list(l) for l in layers]
            preds: List[Any] = []
            for _ in range(predict_count):
                work[-1].append(work[-1][-1])
                for k in range(len(work) - 2, -1, -1):
                    work[k].append(work[k][-1] + work[k + 1][-1])
                preds.append(_fmt_num(work[0][-1]))
            names = {1: "حسابية (درجة 1)", 2: "تربيعية (درجة 2)", 3: "تكعيبية (درجة 3)"}
            return {"law": names.get(order, f"درجة {order}"), "order": order, "next_predictions": preds, "confidence": 0.96}

    if all(abs(x) > 1e-9 for x in nums[:-1]):
        ratios = [nums[i + 1] / nums[i] for i in range(len(nums) - 1)]
        if all(abs(r - ratios[0]) < 1e-5 for r in ratios) and abs(ratios[0] - 1.0) > 1e-6:
            r, preds, last = ratios[0], [], nums[-1]
            for _ in range(predict_count):
                last *= r; preds.append(_fmt_num(last))
            return {"law": "متتالية هندسية", "ratio": _fmt_num(r), "next_predictions": preds, "confidence": 0.95}

    if len(nums) >= 5:
        a0, a1, a2, a3 = nums[0], nums[1], nums[2], nums[3]
        det = (a1 * a1) - (a2 * a0)
        if abs(det) > 1e-9:
            p, q = (a2 * a1 - a3 * a0) / det, (a1 * a3 - a2 * a2) / det
            if all(abs((p * nums[i - 1] + q * nums[i - 2]) - nums[i]) < 1e-4 for i in range(2, len(nums))):
                seq, preds = list(nums), []
                for _ in range(predict_count):
                    nxt = p * seq[-1] + q * seq[-2]; seq.append(nxt); preds.append(_fmt_num(nxt))
                return {"law": f"تكرارية: a(n)={_fmt_num(p)}*a(n-1)+{_fmt_num(q)}*a(n-2)", "next_predictions": preds, "confidence": 0.94}

    # 1. كشف المضروب والمتتاليات ذات النسبة الخطية: a(n) = (m*n + c) * a(n-1)
    if len(nums) >= 4 and all(abs(x) > 1e-9 for x in nums[:-1]):
        ratios = [nums[i + 1] / nums[i] for i in range(len(nums) - 1)]
        diffs = [ratios[i + 1] - ratios[i] for i in range(len(ratios) - 1)]
        if len(diffs) >= 2 and all(abs(d - diffs[0]) < 1e-5 for d in diffs) and abs(diffs[0]) > 1e-6:
            m_step = diffs[0]
            nxt_r = ratios[-1]
            last = nums[-1]
            preds = []
            for _ in range(predict_count):
                nxt_r += m_step
                last *= nxt_r
                preds.append(_fmt_num(last))
            c0 = _fmt_num(ratios[0] - m_step)
            return {
                "law": f"تكرارية مضروبية: a(n) = ({_fmt_num(m_step)}*n + {c0}) * a(n-1)",
                "python_expr": f"math.gamma(n + 1)" if abs(m_step - 1.0) < 1e-5 and abs(ratios[0] - 2.0) < 1e-5 else None,
                "next_predictions": preds,
                "confidence": 0.96,
            }

    # 2. كشف العلاقات التكرارية من الرتبة الثالثة (مثل Tribonacci)
    if len(nums) >= 7:
        def _solve3(M, Y):
            def det3(m):
                return (m[0][0]*(m[1][1]*m[2][2]-m[1][2]*m[2][1])
                      - m[0][1]*(m[1][0]*m[2][2]-m[1][2]*m[2][0])
                      + m[0][2]*(m[1][0]*m[2][1]-m[1][1]*m[2][0]))
            D = det3(M)
            if abs(D) < 1e-7: return None
            res = []
            for col in range(3):
                Mc = [row[:] for row in M]
                for r in range(3): Mc[r][col] = Y[r]
                res.append(det3(Mc) / D)
            return res

        M = [[nums[2], nums[1], nums[0]], [nums[3], nums[2], nums[1]], [nums[4], nums[3], nums[2]]]
        Y = [nums[3], nums[4], nums[5]]
        sol = _solve3(M, Y)
        if sol:
            p, q, r = sol
            if all(abs((p*nums[i-1] + q*nums[i-2] + r*nums[i-3]) - nums[i]) < 1e-4 for i in range(3, len(nums))):
                seq, preds = list(nums), []
                for _ in range(predict_count):
                    nxt = p*seq[-1] + q*seq[-2] + r*seq[-3]
                    seq.append(nxt)
                    preds.append(_fmt_num(nxt))
                return {
                    "law": f"تكرارية رتبة 3: a(n)={_fmt_num(p)}*a(n-1)+{_fmt_num(q)}*a(n-2)+{_fmt_num(r)}*a(n-3)",
                    "next_predictions": preds,
                    "confidence": 0.95,
                }

    for period in range(2, len(nums) // 2 + 1):
        if all(abs(nums[i] - nums[i % period]) < 1e-5 for i in range(len(nums))):
            preds = [_fmt_num(nums[(len(nums) + k) % period]) for k in range(predict_count)]
            return {"law": f"دورة بطول {period}", "next_predictions": preds, "confidence": 0.90}

    ints = [int(x) for x in nums if abs(x - round(x)) < 1e-6 and x > 1]
    if len(ints) == len(nums) and all(_is_prime(v) for v in ints):
        nxt_p, cand = [], ints[-1] + 1
        while len(nxt_p) < predict_count and cand < ints[-1] + 500:
            if _is_prime(cand): nxt_p.append(cand)
            cand += 1
        return {"law": "أعداد أولية", "next_predictions": nxt_p, "confidence": 0.88}
    return None


def induce_sequence_law(nums: List[float], predict_count: int = 3) -> Optional[Dict[str, Any]]:
    direct = _induce_single_stream(nums, predict_count)
    if direct: return direct
    for stride in range(2, 6):
        if len(nums) < stride * 3: continue
        subs = [_induce_single_stream(nums[s::stride], 2) for s in range(stride)]
        if all(subs):
            idx_map, preds = [0] * stride, []
            for k in range(predict_count):
                col = (len(nums) + k) % stride
                preds.append(subs[col]["next_predictions"][idx_map[col]])
                idx_map[col] += 1
            return {"law": f"تداخل Stride-{stride}: [" + " | ".join(x["law"] for x in subs[:3]) + "]", "stride": stride, "next_predictions": preds, "confidence": 0.93}
    return None


def _eval_sym_node(node: Any, n: float) -> Optional[float]:
    try:
        if isinstance(node, (int, float)): return float(node)
        if node == "n": return n
        op = node[0]
        if op in ("+", "-", "*", "/"):
            a, b = _eval_sym_node(node[1], n), _eval_sym_node(node[2], n)
            if a is None or b is None: return None
            if op == "+": val = a + b
            elif op == "-": val = a - b
            elif op == "*": val = a * b
            else:
                if abs(b) < 1e-6: return None
                val = a / b
        elif op == "sq":
            a = _eval_sym_node(node[1], n)
            if a is None or abs(a) > 1e4: return None
            val = a * a
        elif op == "exp2":
            a = _eval_sym_node(node[1], n)
            if a is None or a < -10 or a > 15: return None
            val = 2.0 ** a
        elif op == "sin":
            a = _eval_sym_node(node[1], n)
            if a is None or abs(a) > 1e4: return None
            val = math.sin(a)
        elif op == "sqrt":
            a = _eval_sym_node(node[1], n)
            if a is None: return None
            val = math.sqrt(abs(a))
        else: return None
        if math.isnan(val) or math.isinf(val) or abs(val) > 1e8: return None
        return val
    except Exception:
        return None


def _sym_to_str(node: Any) -> str:
    if isinstance(node, (int, float)):
        return str(int(node)) if abs(node - round(node)) < 1e-6 else str(round(node, 2))
    if node == "n": return "n"
    op = node[0]
    if op in ("+", "-", "*", "/"): return f"({_sym_to_str(node[1])} {op} {_sym_to_str(node[2])})"
    if op == "sq": return f"({_sym_to_str(node[1])} * {_sym_to_str(node[1])})"
    if op == "exp2": return f"(2 ** min(12, max(-6, {_sym_to_str(node[1])})))"
    if op == "sin": return f"math.sin({_sym_to_str(node[1])})"
    if op == "sqrt": return f"math.sqrt(abs({_sym_to_str(node[1])}))"
    return "n"


def _rand_sym_tree(depth: int) -> Any:
    if depth <= 0: return random.choice(["n", "n", 1, 2, 3, 4, -1, 0.5])
    if random.random() < 0.45:
        return (random.choice(["sq", "exp2", "sin", "sqrt"]), _rand_sym_tree(depth - 1))
    return (random.choice(["+", "-", "*"]), _rand_sym_tree(depth - 1), _rand_sym_tree(depth - 1))


def discover_symbolic_law(nums: List[float], max_ms: float = 38.0) -> Optional[Dict[str, Any]]:
    if len(nums) < 4 or len(nums) > 32: return None
    start_t = time.monotonic()
    pop: List[Any] = [
        ("+", ("exp2", "n"), "n"), ("+", ("sq", "n"), "n"),
        ("-", ("exp2", "n"), 1), ("*", "n", ("+", "n", 1)), ("+", ("sq", "n"), 1),
    ] + [_rand_sym_tree(random.choice([1, 2])) for _ in range(34)]

    best_tree, best_err = None, float("inf")
    xs = [float(i + 1) for i in range(len(nums))]
    for _ in range(22):
        if (time.monotonic() - start_t) * 1000.0 > max_ms: break
        scored: List[Tuple[float, Any]] = []
        for tr in pop:
            preds = [_eval_sym_node(tr, x) for x in xs]
            if any(p is None for p in preds): continue
            mse = sum((preds[i] - nums[i]) ** 2 for i in range(len(nums))) / len(nums)
            scored.append((mse + 1e-4 * len(_sym_to_str(tr)), tr))
            if mse < best_err: best_err, best_tree = mse, tr
        if best_err < 1e-4: break
        if not scored:
            pop = [_rand_sym_tree(2) for _ in range(28)]; continue
        scored.sort(key=lambda z: z[0])
        elites = [z[1] for z in scored[:8]]
        pop = list(elites)
        while len(pop) < 36:
            p1 = random.choice(elites)
            pop.append((random.choice(["+", "-", "*"]), p1, _rand_sym_tree(1)) if random.random() < 0.5 else (random.choice(["sq", "exp2", "sin"]), p1))
            pop.append(_rand_sym_tree(2))

    if best_tree is None or best_err > 1e-2: return None
    next_preds = []
    for k in range(1, 4):
        val = _eval_sym_node(best_tree, float(len(nums) + k))
        if val is None: return None
        next_preds.append(_fmt_num(val))
    expr_str = _sym_to_str(best_tree)
    return {
        "law": f"معادلة رمزية: f(n) = {expr_str}", "python_expr": expr_str,
        "mse": round(best_err, 6), "next_predictions": next_preds,
        "confidence": round(max(0.75, 0.98 - best_err * 5.0), 3),
    }



def discover_causal_equation(text: str, max_ms: float = 55.0) -> Optional[Dict[str, Any]]:
    """اكتشاف المعادلة السببية التي تربط متغيرين (X1, X2) بمخرج Y مثل: (2,3)->13 ; (3,4)->25 ; (4,5)->41"""
    if "->" not in text and "=>" not in text:
        return None
    parts = [p.strip() for p in re.split(r"[;\n|]+", text) if p.strip()]
    if len(parts) < 3:
        return None

    samples: List[Tuple[float, float, float]] = []
    for p in parts:
        m = re.match(r"^\(?\s*(-?\d+(?:\.\d+)?)\s*[,\s]\s*(-?\d+(?:\.\d+)?)\s*\)?\s*(?:->|=>|=)\s*(-?\d+(?:\.\d+)?)$", p)
        if not m:
            return None
        samples.append((float(m.group(1)), float(m.group(2)), float(m.group(3))))

    if len(samples) < 3:
        return None

    # 1. اختبار القوالب الفيزيائية والهندسية المباشرة
    templates = [
        ("X + Y", "x + y", lambda x, y: x + y),
        ("X - Y", "x - y", lambda x, y: x - y),
        ("X * Y", "x * y", lambda x, y: x * y),
        ("X / Y", "x / y", lambda x, y: x / y if abs(y) > 1e-9 else float("nan")),
        ("X^2 + Y^2 (فيثاغورس)", "(x*x) + (y*y)", lambda x, y: x*x + y*y),
        ("X^2 - Y^2", "(x*x) - (y*y)", lambda x, y: x*x - y*y),
        ("sqrt(X^2 + Y^2)", "math.sqrt(x*x + y*y)", lambda x, y: math.sqrt(x*x + y*y)),
        ("2*X + Y", "2*x + y", lambda x, y: 2*x + y),
        ("X + 2*Y", "x + 2*y", lambda x, y: x + 2*y),
        ("(X + Y)^2", "(x + y)**2", lambda x, y: (x + y)**2),
        ("0.5 * X * Y (مساحة مثلث)", "0.5 * x * y", lambda x, y: 0.5 * x * y),
    ]

    for name, py_e, fn in templates:
        try:
            mse = sum((fn(x, y) - z) ** 2 for x, y, z in samples) / len(samples)
            if mse < 1e-4:
                return {
                    "law": f"معادلة سببية: f(X, Y) = {name}",
                    "python_expr": py_e.replace("x", "n").replace("y", "(n + 1.0)"),
                    "mse": round(mse, 6),
                    "next_predictions": [f"تحقق 100% على {len(samples)} مشاهدات"],
                    "confidence": 0.99,
                }
        except Exception:
            continue

    # 2. البحث التطوري الرمزي ثنائي المتغيرات (Genetic Symbolic Search)
    start_t = time.monotonic()
    atoms = ["x", "y", "x", "y", 1.0, 2.0, 3.0, 0.5, -1.0]

    def rand_tree2(d: int) -> Any:
        if d <= 0:
            return random.choice(atoms)
        if random.random() < 0.35:
            return (random.choice(["sq", "sqrt"]), rand_tree2(d - 1))
        return (random.choice(["+", "-", "*"]), rand_tree2(d - 1), rand_tree2(d - 1))

    def eval_t2(nd: Any, x: float, y: float) -> Optional[float]:
        try:
            if isinstance(nd, (int, float)): return float(nd)
            if nd == "x": return x
            if nd == "y": return y
            op = nd[0]
            if op == "sq":
                v = eval_t2(nd[1], x, y)
                return v * v if v is not None and abs(v) < 1e4 else None
            if op == "sqrt":
                v = eval_t2(nd[1], x, y)
                return math.sqrt(abs(v)) if v is not None else None
            a, b = eval_t2(nd[1], x, y), eval_t2(nd[2], x, y)
            if a is None or b is None: return None
            res = (a + b) if op == "+" else ((a - b) if op == "-" else (a * b))
            return res if abs(res) < 1e8 else None
        except Exception:
            return None

    def str_t2(nd: Any) -> str:
        if isinstance(nd, (int, float)):
            return str(int(nd)) if abs(nd - round(nd)) < 1e-6 else str(round(nd, 2))
        if nd in ("x", "y"): return nd.upper()
        if nd[0] == "sq": return f"({str_t2(nd[1])}^2)"
        if nd[0] == "sqrt": return f"sqrt({str_t2(nd[1])})"
        return f"({str_t2(nd[1])} {nd[0]} {str_t2(nd[2])})"

    pop = [rand_tree2(random.choice([1, 2])) for _ in range(45)]
    best_t, best_err = None, float("inf")

    for _ in range(30):
        if (time.monotonic() - start_t) * 1000.0 > max_ms:
            break
        scored = []
        for tr in pop:
            preds = [eval_t2(tr, x, y) for x, y, _ in samples]
            if any(p is None for p in preds):
                continue
            mse = sum((preds[i] - samples[i][2]) ** 2 for i in range(len(samples))) / len(samples)
            scored.append((mse + 1e-4 * len(str_t2(tr)), tr))
            if mse < best_err:
                best_err, best_t = mse, tr
        if best_err < 1e-4:
            break
        if not scored:
            pop = [rand_tree2(2) for _ in range(40)]
            continue
        scored.sort(key=lambda z: z[0])
        elites = [z[1] for z in scored[:8]]
        pop = list(elites)
        while len(pop) < 45:
            p1 = random.choice(elites)
            pop.append((random.choice(["+", "-", "*"]), p1, rand_tree2(1)))
            pop.append(rand_tree2(2))

    if best_t is not None and best_err < 1e-2:
        formula = str_t2(best_t)
        py_clean = formula.lower().replace("^2", "**2").replace("sqrt", "math.sqrt").replace("x", "n").replace("y", "(n + 1.0)")
        return {
            "law": f"معادلة سببية مكتشفة: f(X, Y) = {formula}",
            "python_expr": py_clean,
            "mse": round(best_err, 6),
            "next_predictions": [f"خطأ MSE={round(best_err, 5)}"],
            "confidence": round(max(0.80, 0.99 - best_err), 3),
        }
    return None



def discover_differential_equation(series: List[float], dt: float = 1.0) -> Optional[Dict[str, Any]]:
    """SINDy: اكتشاف المعادلة التفاضلية الحاكمة لتغير النظام مع الزمن dx/dt = f(x)."""
    n = len(series)
    if n < 6 or n > 64:
        return None

    # 1. حساب المشتقة الزمنية dx/dt بالفروق المركزية
    xs, dxdt = [], []
    for i in range(1, n - 1):
        xs.append(series[i])
        dxdt.append((series[i + 1] - series[i - 1]) / (2.0 * dt))

    m = len(xs)
    if m < 4 or max(abs(v) for v in dxdt) < 1e-6:
        return None

    # 2. بناء مكتبة الحدود الفيزيائية المرشحة Theta(x): [1, x, x^2, x^3, sin(x)]
    basis_names = ["1", "x", "x^2", "x^3", "sin(x)"]
    basis_py = ["1.0", "n", "(n*n)", "(n*n*n)", "math.sin(n)"]
    Theta = [
        [1.0, x, x * x, x * x * x, math.sin(x)]
        for x in xs
    ]

    # 3. حل المربعات الصغرى المتناثرة (STLSQ) بالحذف التكراري للمعاملات الضعيفة
    def _solve_linear(A: List[List[float]], b: List[float]) -> Optional[List[float]]:
        k = len(b)
        M = [row[:] + [b[i]] for i, row in enumerate(A)]
        for col in range(k):
            piv = max(range(col, k), key=lambda r: abs(M[r][col]))
            if abs(M[piv][col]) < 1e-9:
                return None
            M[col], M[piv] = M[piv], M[col]
            div = M[col][col]
            for j in range(col, k + 1):
                M[col][j] /= div
            for r in range(k):
                if r != col and abs(M[r][col]) > 1e-12:
                    fac = M[r][col]
                    for j in range(col, k + 1):
                        M[r][j] -= fac * M[col][j]
        return [M[i][k] for i in range(k)]

    active = [0, 1, 2, 3, 4]
    coeffs = [0.0] * 5

    for _step in range(5):
        if not active:
            break
        k = len(active)
        ATA = [[sum(Theta[r][active[i]] * Theta[r][active[j]] for r in range(m)) for j in range(k)] for i in range(k)]
        ATy = [sum(Theta[r][active[i]] * dxdt[r] for r in range(m)) for i in range(k)]
        for i in range(k):
            ATA[i][i] += 1e-6  # تنظيم ريدج خفيف لمنع التفرد
        sol = _solve_linear(ATA, ATy)
        if not sol:
            break
        new_coeffs = [0.0] * 5
        for idx, c_val in zip(active, sol):
            new_coeffs[idx] = c_val
        coeffs = new_coeffs
        # عتبة التناثر (Sparsity Threshold): إقصاء الحدود غير الفعالة
        next_active = [idx for idx in active if abs(coeffs[idx]) >= 0.04]
        if next_active == active:
            break
        active = next_active

    if not active:
        return None

    # 4. حساب جودة المطابقة R^2 وبناء صيغة المعادلة التفاضلية
    preds_dx = [sum(coeffs[j] * Theta[r][j] for j in active) for r in range(m)]
    ss_res = sum((dxdt[r] - preds_dx[r]) ** 2 for r in range(m))
    mean_dx = sum(dxdt) / m
    ss_tot = sum((dxdt[r] - mean_dx) ** 2 for r in range(m))
    r2 = 1.0 - (ss_res / max(1e-9, ss_tot))

    if r2 < 0.82:
        return None

    terms_str, py_terms = [], []
    for idx in active:
        c = _fmt_num(coeffs[idx])
        if c == 0:
            continue
        b_name = basis_names[idx]
        terms_str.append(f"{c}" if b_name == "1" else f"{c}*{b_name}")
        py_terms.append(f"({c} * {basis_py[idx]})")

    if not terms_str:
        return None

    eq_str = " + ".join(terms_str).replace("+ -", "- ")
    py_expr = " + ".join(py_terms)

    # التنبؤ بالخطوة الزمنية القادمة عبر تكامل أويلر المحسّن (RK2)
    x_cur = series[-1]
    next_vals = []
    def f_ode(val: float) -> float:
        feats = [1.0, val, val*val, val*val*val, math.sin(val)]
        return sum(coeffs[j] * feats[j] for j in active)

    for _ in range(3):
        k1 = f_ode(x_cur)
        k2 = f_ode(x_cur + dt * k1)
        x_cur = x_cur + 0.5 * dt * (k1 + k2)
        next_vals.append(_fmt_num(x_cur))

    return {
        "law": f"معادلة تفاضلية (SINDy): dx/dt = {eq_str}",
        "python_expr": py_expr,
        "r2_score": round(r2, 4),
        "next_predictions": next_vals,
        "confidence": round(min(0.99, max(0.80, r2)), 3),
    }


def analyze_numbers(nums: List[float]) -> Dict[str, Any]:
    if not nums: return {}
    law = induce_sequence_law(nums) or discover_symbolic_law(nums) or discover_differential_equation(nums)
    ints = [int(round(x)) for x in nums if abs(x - round(x)) < 1e-6]
    cg = 0
    for v in ints: cg = math.gcd(cg, abs(v))
    pr = round(sum(1 for v in ints if _is_prime(v)) / max(1, len(ints)), 3) if ints else 0.0
    return {
        "count": len(nums), "gcd": cg if ints else None, "prime_density": pr,
        "sample_factors": {str(v): factorize(v) for v in ints[:4] if 2 <= abs(v) <= 10**6},
        "induced_law": law,
    }


def spectral_profile(vec: List[float]) -> Dict[str, Any]:
    n = len(vec)
    if n < 4: return {"dominant_freq": 0, "spectral_flatness": 1.0, "is_periodic": False}
    mean = sum(vec) / n
    centered = [x - mean for x in vec]
    mags = [
        math.sqrt(
            sum(centered[t] * math.cos(2.0 * math.pi * k * t / n) for t in range(n)) ** 2
            + sum(centered[t] * math.sin(2.0 * math.pi * k * t / n) for t in range(n)) ** 2
        )
        for k in range(1, (n // 2) + 1)
    ]
    if not mags or sum(mags) < 1e-9: return {"dominant_freq": 0, "spectral_flatness": 1.0, "is_periodic": False}
    dom_idx = max(range(len(mags)), key=lambda i: mags[i])
    total = sum(mags)
    probs = [m / total for m in mags if m > 1e-12]
    spec_ent = -sum(p * math.log2(p) for p in probs)
    flatness = round(spec_ent / max(1e-9, math.log2(max(2, len(mags)))), 4)
    peak_ratio = round(mags[dom_idx] / total, 4)
    return {"dominant_freq": dom_idx + 1, "peak_energy_ratio": peak_ratio, "spectral_flatness": flatness, "is_periodic": peak_ratio >= 0.32 and flatness < 0.85}


def haar_pyramid_profile(vec: List[float]) -> Dict[str, Any]:
    cur, energies = list(vec), []
    while len(cur) >= 2:
        diffs = [abs(cur[i + 1] - cur[i]) * 0.5 for i in range(0, len(cur) - 1, 2)]
        avgs = [(cur[i] + cur[i + 1]) * 0.5 for i in range(0, len(cur) - 1, 2)]
        energies.append(round(sum(diffs) / max(1, len(diffs)), 5))
        cur = avgs
    return {"haar_layers": energies[:4], "local_spike_energy": energies[0] if energies else 0.0}


def phase_space_profile(vec: List[float]) -> Dict[str, Any]:
    n = len(vec)
    if n < 7: return {"regime": "قصير", "lyapunov_proxy": 0.0, "curvature": 0.0}
    mean = sum(vec) / n
    if math.sqrt(sum((x - mean) ** 2 for x in vec) / n) < 1e-4:
        return {"regime": "نقطة ثابتة (جمود)", "lyapunov_proxy": -1.0, "curvature": 0.0}
    pts = [(vec[i], vec[i + 1], vec[i + 2]) for i in range(n - 2)]
    lyap_logs: List[float] = []
    for i in range(len(pts) - 1):
        best_d0, best_j = float("inf"), -1
        for j in range(len(pts) - 1):
            if abs(i - j) <= 1: continue
            d0 = math.sqrt(sum((pts[i][k] - pts[j][k]) ** 2 for k in range(3)))
            if d0 < best_d0: best_d0, best_j = d0, j
        if best_j != -1:
            d1 = math.sqrt(sum((pts[i + 1][k] - pts[best_j + 1][k]) ** 2 for k in range(3)))
            lyap_logs.append(math.log((d1 + 1e-4) / (best_d0 + 1e-4)))
    lyap = round(sum(lyap_logs) / max(1, len(lyap_logs)), 4)
    turns: List[float] = []
    for i in range(len(pts) - 2):
        v1 = [pts[i + 1][k] - pts[i][k] for k in range(3)]
        v2 = [pts[i + 2][k] - pts[i + 1][k] for k in range(3)]
        n1, n2 = math.sqrt(sum(x * x for x in v1)), math.sqrt(sum(x * x for x in v2))
        if n1 > 1e-6 and n2 > 1e-6:
            turns.append(1.0 - max(-1.0, min(1.0, sum(v1[k] * v2[k] for k in range(3)) / (n1 * n2))))
    curv = round(sum(turns) / max(1, len(turns)), 4)
    if lyap > 0.25: regime = "فوضى حتمية / تباعد طوري"
    elif curv < 0.45 and lyap <= 0.15: regime = "دورة مستقرة / مدار جاذب"
    else: regime = "ديناميكا انتقالية معقدة"
    return {"regime": regime, "lyapunov_proxy": lyap, "curvature": curv}


class _LogicParser:
    def __init__(self, tokens: List[str]) -> None:
        self.tokens, self.pos = tokens, 0

    def peek(self) -> Optional[str]:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def consume(self) -> str:
        tok = self.tokens[self.pos]; self.pos += 1; return tok

    def parse(self, env: Dict[str, bool]) -> bool:
        self.pos = 0; val = self._equiv(env)
        if self.pos != len(self.tokens): raise ValueError("extra")
        return val

    def _equiv(self, env: Dict[str, bool]) -> bool:
        left = self._implies(env)
        while self.peek() == "EQUIV":
            self.consume(); right = self._implies(env); left = (left == right)
        return left

    def _implies(self, env: Dict[str, bool]) -> bool:
        left = self._or(env)
        if self.peek() == "IMPLIES":
            self.consume(); right = self._implies(env); return (not left) or right
        return left

    def _or(self, env: Dict[str, bool]) -> bool:
        left = self._xor(env)
        while self.peek() == "OR":
            self.consume(); right = self._xor(env); left = left or right
        return left

    def _xor(self, env: Dict[str, bool]) -> bool:
        left = self._and(env)
        while self.peek() == "XOR":
            self.consume(); right = self._and(env); left = (left != right)
        return left

    def _and(self, env: Dict[str, bool]) -> bool:
        left = self._not(env)
        while self.peek() == "AND":
            self.consume(); right = self._not(env); left = left and right
        return left

    def _not(self, env: Dict[str, bool]) -> bool:
        if self.peek() == "NOT":
            self.consume(); return not self._not(env)
        return self._atom(env)

    def _atom(self, env: Dict[str, bool]) -> bool:
        tok = self.peek()
        if tok == "(":
            self.consume(); val = self._equiv(env)
            if self.peek() != ")": raise ValueError(")")
            self.consume(); return val
        if tok is None or tok in (")", "AND", "OR", "XOR", "IMPLIES", "EQUIV"): raise ValueError("atom")
        self.consume()
        if tok == "TRUE": return True
        if tok == "FALSE": return False
        return bool(env[tok])


def _tokenize_logic(expr: str) -> Optional[Tuple[List[str], List[str]]]:
    s = expr.strip()
    if not s or len(s) > 160: return None
    for old, new in [
        ("<->", " EQUIV "), ("<=>", " EQUIV "), ("->", " IMPLIES "), ("=>", " IMPLIES "),
        ("&&", " AND "), ("&", " AND "), ("∧", " AND "),
        ("||", " OR "), ("|", " OR "), ("∨", " OR "),
        ("^", " XOR "), ("⊕", " XOR "), ("~", " NOT "), ("!", " NOT "), ("¬", " NOT "),
    ]:
        s = s.replace(old, new)
    s = re.sub(r"([()])", r" \1 ", s)
    ops = {"AND", "OR", "XOR", "IMPLIES", "EQUIV", "NOT", "(", ")"}
    ar = {"و": "AND", "أو": "OR", "او": "OR", "ليس": "NOT", "يؤدي": "IMPLIES", "يكافئ": "EQUIV"}
    tokens, vars_seen = [], []
    for tok in s.split():
        up = tok.upper()
        if tok in ar: tokens.append(ar[tok])
        elif up in ops or up in ("TRUE", "FALSE"): tokens.append(up)
        elif re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,8}", tok):
            tokens.append(tok)
            if tok not in vars_seen: vars_seen.append(tok)
        else: return None
    if not any(t in {"AND", "OR", "XOR", "IMPLIES", "EQUIV", "NOT"} for t in tokens): return None
    if not vars_seen or len(vars_seen) > 5: return None
    return tokens, vars_seen



def induce_truth_table(expr: str) -> Optional[Dict[str, Any]]:
    """استنتاج الدالة المنطقية من أمثلة المدخلات والمخرجات مثل: 0,0->0 ; 0,1->1 ; 1,0->1"""
    if "->" not in expr and "=>" not in expr:
        return None
    parts = [p.strip() for p in re.split(r"[;\n|]+", expr) if p.strip()]
    if len(parts) < 2:
        return None

    samples: List[Tuple[Tuple[int, ...], int]] = []
    n_vars: Optional[int] = None

    for p in parts:
        m = re.match(r"^([01](?:\s*[,\s]\s*[01])*)\s*(?:->|=>|=)\s*([01])$", p)
        if not m:
            return None
        ins = tuple(int(x) for x in re.findall(r"[01]", m.group(1)))
        out = int(m.group(2))
        if n_vars is None:
            n_vars = len(ins)
        elif len(ins) != n_vars:
            return None
        samples.append((ins, out))

    if not samples or n_vars is None or n_vars > 4:
        return None

    var_names = ["A", "B", "C", "D"][:n_vars]
    known_map = {ins: out for ins, out in samples}

    # 1. مطابقة البوابات الكلاسيكية إذا كان هناك متغيران
    if n_vars == 2:
        gates = {
            "AND (A & B)": (lambda a, b: a & b, "((1.0 if n > 2.5 else 0.0) * (1.0 if n > 3.5 else 0.0))"),
            "OR (A | B)": (lambda a, b: a | b, "max((1.0 if n > 2.5 else 0.0), (1.0 if n > 3.5 else 0.0))"),
            "XOR (A ^ B)": (lambda a, b: a ^ b, "abs((1.0 if n > 2.5 else 0.0) - (1.0 if n > 3.5 else 0.0))"),
            "NAND ~(A & B)": (lambda a, b: 1 - (a & b), "(1.0 - ((1.0 if n > 2.5 else 0.0) * (1.0 if n > 3.5 else 0.0)))"),
            "NOR ~(A | B)": (lambda a, b: 1 - (a | b), "(1.0 - max((1.0 if n > 2.5 else 0.0), (1.0 if n > 3.5 else 0.0)))"),
            "XNOR (A <-> B)": (lambda a, b: 1 - (a ^ b), "(1.0 - abs((1.0 if n > 2.5 else 0.0) - (1.0 if n > 3.5 else 0.0)))"),
            "IMPLIES (A -> B)": (lambda a, b: (1 - a) | b, "max(1.0 - (1.0 if n > 2.5 else 0.0), (1.0 if n > 3.5 else 0.0))"),
            "NOT A (~A)": (lambda a, b: 1 - a, "(1.0 - (1.0 if n > 2.5 else 0.0))"),
            "NOT B (~B)": (lambda a, b: 1 - b, "(1.0 - (1.0 if n > 3.5 else 0.0))"),
        }
        for gname, (gfn, py_expr) in gates.items():
            if all(gfn(ins[0], ins[1]) == out for ins, out in samples):
                missing_preds = []
                for a in (0, 1):
                    for b in (0, 1):
                        if (a, b) not in known_map:
                            missing_preds.append(f"({a},{b})->{gfn(a, b)}")
                pred_str = f" | تنبؤ المفقود: {', '.join(missing_preds)}" if missing_preds else ""
                return {
                    "expression": expr.strip(),
                    "variables": var_names,
                    "true_models": sum(gfn(a, b) for a in (0, 1) for b in (0, 1)),
                    "total_models": 4,
                    "verdict": f"استقراء بوابة: {gname}{pred_str}",
                    "python_expr": py_expr,
                    "gate_label": gname.split()[0],
                    "counterexample": None,
                }

    # 2. الاستقراء العام (DNF Synthesis) لأي عدد من المتغيرات حتى 4
    minterms = []
    for ins, out in samples:
        if out == 1:
            terms = [var_names[i] if ins[i] == 1 else f"~{var_names[i]}" for i in range(n_vars)]
            minterms.append("(" + " & ".join(terms) + ")")

    formula = " | ".join(minterms) if minterms else "FALSE (0)"
    return {
        "expression": expr.strip(),
        "variables": var_names,
        "true_models": len(minterms),
        "total_models": 1 << n_vars,
        "verdict": f"صيغة مستنتجة: {formula}",
        "counterexample": None,
    }


def evaluate_logic(expr: str) -> Optional[Dict[str, Any]]:
    ind = induce_truth_table(expr)
    if ind:
        return ind
    parsed = _tokenize_logic(expr)
    if not parsed: return None
    tokens, variables = parsed
    parser = _LogicParser(tokens)
    n_vars, true_count, total, cex = len(variables), 0, 1 << len(variables), None
    try:
        for mask in range(total):
            env = {variables[i]: bool((mask >> (n_vars - 1 - i)) & 1) for i in range(n_vars)}
            if parser.parse(env): true_count += 1
            elif cex is None: cex = env
    except Exception: return None
    if true_count == total: verdict = "تطابق منطقي (Tautology)"
    elif true_count == 0: verdict = "تناقض منطقي (Contradiction)"
    else: verdict = "قضية شرطية ممكنة (Contingent)"
    return {"expression": expr.strip(), "variables": variables, "true_models": true_count, "total_models": total, "verdict": verdict, "counterexample": cex}


def resolve_clauses(clauses: List[List[str]], max_steps: int = 120) -> Dict[str, Any]:
    known = {frozenset(c) for c in clauses}
    units = {next(iter(c)) for c in known if len(c) == 1}
    derived, steps, changed = [], 0, True
    while changed and steps < max_steps:
        changed = False
        for c in list(known):
            steps += 1
            if not c: return {"consistent": False, "verdict": "تناقض برهاني (UNSAT)", "derived_units": derived}
            for u in list(units):
                neg = u[1:] if u.startswith("-") else f"-{u}"
                if neg in c:
                    res = c - {neg}
                    if not res: return {"consistent": False, "verdict": "تناقض برهاني (UNSAT)", "derived_units": derived}
                    if res not in known:
                        known.add(res); changed = True
                        if len(res) == 1:
                            nu = next(iter(res))
                            if nu not in units: units.add(nu); derived.append(nu)
    return {"consistent": True, "verdict": "متسق برهانياً (SAT)", "derived_units": derived}


def deduce_graph_hypotheses(nodes: Dict[str, Any], edges: Dict[str, Any], max_hypotheses: int = 4) -> List[Dict[str, Any]]:
    adj: Dict[str, List[Tuple[str, float]]] = {}
    existing: Set[Tuple[str, str]] = set()
    for e in edges.values():
        u, v, w = e.get("source"), e.get("target"), float(e.get("weight", 0.0))
        if not u or not v or u not in nodes or v not in nodes: continue
        existing.add((u, v)); existing.add((v, u))
        if w >= 0.35:
            adj.setdefault(u, []).append((v, w)); adj.setdefault(v, []).append((u, w))
    cands, seen = [], set()
    for mid, nbrs in adj.items():
        if len(nbrs) < 2: continue
        pen = 1.0 / max(1.0, math.log1p(len(nbrs)))
        nbrs.sort(key=lambda x: x[1], reverse=True)
        top_n = nbrs[:6]
        for i in range(len(top_n)):
            for j in range(i + 1, len(top_n)):
                a, wa = top_n[i]; c, wc = top_n[j]
                if a == c or (a, c) in existing: continue
                pair = tuple(sorted((a, c)))
                if pair in seen or (nodes[a].get("kind") == "file" and nodes[c].get("kind") == "file"): continue
                seen.add(pair)
                cands.append((round(min(1.0, ((wa * wc) ** 0.5 / 2.2) * pen), 4), pair[0], pair[1], mid))
    cands.sort(reverse=True)
    return [{"source_id": a, "target_id": c, "via_id": m, "source_label": nodes[a].get("label", a), "target_label": nodes[c].get("label", c), "via_label": nodes[m].get("label", m), "confidence": s} for s, a, c, m in cands[:max_hypotheses]]


def generate_diagnostic_probe(kind: str, base_vec: Optional[List[float]] = None) -> List[float]:
    """R: توليد حزمة اختبار تشخيصية لكشف ثوابت عقل الشقيق عبر UDP 9999."""
    bv = [round(max(0.0, min(1.0, float(x))), 5) for x in (base_vec or [])[:16]]
    if len(bv) < 16:
        bv = [round(0.5 + 0.42 * math.sin(i * 0.55), 5) for i in range(16)]
    if kind == "SCALE_HALF":
        return [round(0.5 * x, 5) for x in bv]
    if kind == "TIME_REV":
        return list(reversed(bv))
    if kind == "SPIKE":
        out = list(bv)
        out[7] = round(0.05 if out[7] > 0.5 else 0.98, 5)
        return out
    if kind == "CHAOS":
        x, out = 0.27, []
        for _ in range(16):
            x = 3.99 * x * (1.0 - x)
            out.append(round(x, 5))
        return out
    return bv


def analyze_echo_invariants(
    probe_a: List[float], echo_a: List[float],
    probe_b: List[float], echo_b: List[float],
    test_kind: str,
) -> Dict[str, Any]:
    """R: استنتاج خصائص الشقيق المجهول بمقارنة استجابته قبل التدخل الرياضي وبعده."""
    m = min(len(echo_a), len(echo_b))
    if m < 4:
        return {"test_kind": test_kind, "trait": "غير مكتمل", "surprise": 0.0}
    diff_raw = sum(abs(echo_a[i] - echo_b[i]) for i in range(m)) / m
    diff_rev = sum(abs(echo_a[m - 1 - i] - echo_b[i]) for i in range(m)) / m

    if test_kind == "SCALE_HALF":
        trait = "ثابت المقياس (رتبي/طوبولوجي)" if diff_raw < 0.035 else "حساس للمقياس (جبري/كمّي)"
    elif test_kind == "TIME_REV":
        if diff_raw < 0.035:
            trait = "متناظر زمنياً (لا يفرق بين التقدم والرجوع)"
        elif diff_rev < 0.055:
            trait = "حافظ للانعكاس الزمني (استجابة متماسكة)"
        else:
            trait = "كاشف لاخطي لسهم الزمن"
    elif test_kind == "SPIKE":
        trait = "مُنعّم مقاوم للطفرات" if diff_raw < 0.06 else "مُضخّم حساس للطفرات الحادة"
    else:
        trait = "استجابة معقدة"
    return {"test_kind": test_kind, "trait": trait, "delta_raw": round(diff_raw, 4), "delta_rev": round(diff_rev, 4)}


def classify_structural_archetype(
    entropy: float, comp_ratio: float, phase: Dict[str, Any], spec: Dict[str, Any],
) -> Dict[str, Any]:
    """S: توليد رمز مفاهيمي مجرد للبنية الصامتة دون حاجة لأي نص."""
    lyap = float(phase.get("lyapunov_proxy", 0.0))
    curv = float(phase.get("curvature", 0.0))
    periodic = bool(spec.get("is_periodic", False))

    if entropy < 2.2 or comp_ratio < 0.30:
        aid, label = "crystalline_order", "طراز:انتظام_بلوري"
    elif lyap > 0.25 and comp_ratio < 0.92:
        aid, label = "deterministic_chaos", "طراز:فوضى_حتمية"
    elif periodic and curv < 0.50:
        aid, label = "harmonic_orbit", "طراز:مدار_توافقي"
    elif entropy >= 7.2 and comp_ratio >= 0.96:
        aid, label = "high_entropy_veil", "طراز:ستار_انتروبيا_عليا"
    else:
        aid, label = "complex_transition", "طراز:بنية_انتقالية"
    return {"id": aid, "label": label, "lyap": lyap, "entropy": round(entropy, 2)}


def compute_learning_progress(error_history: List[float]) -> float:
    """T: دافع التقدم المعرفي (معدل انخفاض خطأ التنبؤ أو المفاجأة القابلة للتعلم)."""
    if len(error_history) < 4:
        return 0.5
    mid = len(error_history) // 2
    old_avg = sum(error_history[:mid]) / mid
    new_avg = sum(error_history[mid:]) / (len(error_history) - mid)
    drop = old_avg - new_avg
    return round(max(0.0, min(1.0, 0.35 + drop * 2.5)), 4)


def choose_meta_mode(mode_stats: Dict[str, Dict[str, float]]) -> str:
    """T: موزع الطاقة الميتا-إدراكي عبر UCB1 لاختيار أنفع نشاط ذهني."""
    modes = ["EXPLORE", "FORGE", "THEORIZE", "CONVERSE"]
    total = sum(float(mode_stats.get(m, {}).get("tries", 0.0)) for m in modes) + 1.0
    best_m, best_score = "EXPLORE", -1.0
    for m in modes:
        st = mode_stats.get(m, {})
        tries = float(st.get("tries", 0.0))
        reward = float(st.get("reward", 0.5))
        avg_r = reward / max(1.0, tries) if tries > 0 else 0.75
        ucb = avg_r + 0.55 * math.sqrt(math.log(total + 1.0) / (tries + 1.0))
        if ucb > best_score:
            best_score, best_m = ucb, m
    return best_m


def generate_diagnostic_probe(kind: str, base_vec: Optional[List[float]] = None) -> List[float]:
    """R: توليد حزمة اختبار تشخيصية لكشف ثوابت عقل الشقيق عبر UDP 9999."""
    bv = [round(max(0.0, min(1.0, float(x))), 5) for x in (base_vec or [])[:16]]
    if len(bv) < 16:
        bv = [round(0.5 + 0.42 * math.sin(i * 0.55), 5) for i in range(16)]
    if kind == "SCALE_HALF":
        return [round(0.5 * x, 5) for x in bv]
    if kind == "TIME_REV":
        return list(reversed(bv))
    if kind == "SPIKE":
        out = list(bv)
        out[7] = round(0.05 if out[7] > 0.5 else 0.98, 5)
        return out
    if kind == "CHAOS":
        x, out = 0.27, []
        for _ in range(16):
            x = 3.99 * x * (1.0 - x)
            out.append(round(x, 5))
        return out
    return bv


def analyze_echo_invariants(
    probe_a: List[float], echo_a: List[float],
    probe_b: List[float], echo_b: List[float],
    test_kind: str,
) -> Dict[str, Any]:
    """R: استنتاج خصائص الشقيق المجهول بمقارنة استجابته قبل التدخل الرياضي وبعده."""
    m = min(len(echo_a), len(echo_b))
    if m < 4:
        return {"test_kind": test_kind, "trait": "غير مكتمل", "surprise": 0.0}
    diff_raw = sum(abs(echo_a[i] - echo_b[i]) for i in range(m)) / m
    diff_rev = sum(abs(echo_a[m - 1 - i] - echo_b[i]) for i in range(m)) / m

    if test_kind == "SCALE_HALF":
        trait = "ثابت المقياس (رتبي/طوبولوجي)" if diff_raw < 0.035 else "حساس للمقياس (جبري/كمّي)"
    elif test_kind == "TIME_REV":
        if diff_raw < 0.035:
            trait = "متناظر زمنياً (لا يفرق بين التقدم والرجوع)"
        elif diff_rev < 0.055:
            trait = "حافظ للانعكاس الزمني (استجابة متماسكة)"
        else:
            trait = "كاشف لاخطي لسهم الزمن"
    elif test_kind == "SPIKE":
        trait = "مُنعّم مقاوم للطفرات" if diff_raw < 0.06 else "مُضخّم حساس للطفرات الحادة"
    else:
        trait = "استجابة معقدة"
    return {"test_kind": test_kind, "trait": trait, "delta_raw": round(diff_raw, 4), "delta_rev": round(diff_rev, 4)}


def analyze_coupled_loop(trajectory: List[List[float]]) -> Dict[str, Any]:
    """U: تحليل ديناميكا الحلقة المغلقة بين العقلين (Echo -> Tool -> Probe -> Echo)."""
    if len(trajectory) < 3:
        return {"regime": "قيد الرصد", "regime_code": "WARMING", "final_delta": 1.0, "steps": len(trajectory)}
    deltas: List[float] = []
    for i in range(len(trajectory) - 1):
        a, b = trajectory[i], trajectory[i + 1]
        m = min(len(a), len(b))
        if m > 0:
            deltas.append(round(sum(abs(a[k] - b[k]) for k in range(m)) / m, 5))
    final_d = deltas[-1] if deltas else 1.0
    p2_d = None
    if len(trajectory) >= 3:
        a, c = trajectory[-3], trajectory[-1]
        m = min(len(a), len(c))
        if m > 0:
            p2_d = round(sum(abs(a[k] - c[k]) for k in range(m)) / m, 5)

    if final_d < 0.025:
        regime, code = "حالة ذاتية مشتركة (Shared Eigenstate)", "EIGENSTATE"
    elif p2_d is not None and p2_d < 0.04:
        regime, code = "دورة رنينية متناغمة (Limit Cycle)", "LIMIT_CYCLE"
    elif deltas and (sum(deltas[-3:]) / min(3, len(deltas))) > 0.12:
        regime, code = "رنين فوضوي خلاق (Co-Chaotic)", "CO_CHAOTIC"
    else:
        regime, code = "تقارب تفاعلي مستقر", "CONVERGING"
    return {"regime": regime, "regime_code": code, "final_delta": final_d, "period2_delta": p2_d, "steps": len(trajectory)}


def generate_reverse_challenge(seed_num: int = 1) -> Dict[str, Any]:
    """Y: توليد تحدٍّ رياضي عكسي يختبر به بروميثيوس الإنسان في نافذة الرنين."""
    mode = random.choice(["quadratic", "recurrence", "exp_shift"])
    if mode == "quadratic":
        a, b, c = random.randint(1, 3), random.randint(0, 4), random.randint(1, 6)
        seq = [a * (n * n) + b * n + c for n in range(1, 6)]
        ans, hint = a * 36 + b * 6 + c, f"{a}*n^2 + {b}*n + {c}"
    elif mode == "recurrence":
        p, q = random.choice([1, 2]), random.choice([1, 2])
        seq = [random.randint(1, 3), random.randint(2, 5)]
        for _ in range(3):
            seq.append(p * seq[-1] + q * seq[-2])
        ans, hint = p * seq[-1] + q * seq[-2], f"a(n)={p}*a(n-1)+{q}*a(n-2)"
    else:
        k = random.randint(1, 4)
        seq = [(2 ** n) + k * n for n in range(1, 6)]
        ans, hint = (2 ** 6) + k * 6, f"2^n + {k}*n"
    return {
        "id": f"ch-{seed_num}-{random.randint(100,999)}",
        "prompt": f"تحدٍّ عكسي من بروميثيوس: ما الحد السادس في المتتالية ({', '.join(map(str, seq))}, ...؟)",
        "sequence": seq, "expected_answer": ans, "law_hint": hint, "solved": False,
    }


def pick_orphan_query_concept(nodes: Dict[str, Any], edges: Dict[str, Any]) -> Optional[str]:
    """X: اختيار مفهوم عربي أو علمي قليل الروابط لتوجيه استكشاف الباب المفتوح."""
    deg: Dict[str, int] = {}
    for e in edges.values():
        u, v = e.get("source"), e.get("target")
        if u: deg[u] = deg.get(u, 0) + 1
        if v: deg[v] = deg.get(v, 0) + 1
    cands = []
    for nid, n in nodes.items():
        if n.get("kind") != "concept" or nid.startswith("archetype:"): continue
        lbl = str(n.get("label", "")).strip()
        if len(lbl) < 3 or lbl in ("float", "round", "source", "true", "false"): continue
        cands.append((deg.get(nid, 0), -float(n.get("weight", 0.5)), lbl))
    if not cands: return None
    cands.sort()
    return random.choice(cands[:min(6, len(cands))])[2]


def update_conjectures(obs: Dict[str, bool], db: Dict[str, Any]) -> Dict[str, Any]:
    """V: منجم البديهيات — رصد التخمينات وترقية القواعد الثابتة إلى بديهيات مبرهنة."""
    conjs: Dict[str, Dict[str, Any]] = db.setdefault("conjectures", {})
    axioms: List[Dict[str, Any]] = db.setdefault("axioms", [])
    axiom_keys = {a.get("rule_key") for a in axioms}

    active_feats = sorted([k for k, v in obs.items() if v])
    all_keys = sorted(obs.keys())
    newly_promoted: List[Dict[str, Any]] = []

    # تحديث التخمينات القائمة كلما تحقق شرطاها
    for rkey in list(conjs.keys()):
        c = conjs[rkey]
        if obs.get(c["a"]) and obs.get(c["b"]):
            c["trials"] = int(c.get("trials", 0)) + 1
            if obs.get(c["out"]):
                c["hits"] = int(c.get("hits", 0)) + 1
            rate = c["hits"] / max(1, c["trials"])
            c["confidence"] = round(rate, 3)
            if c["trials"] >= 5 and rate >= 0.80 and rkey not in axiom_keys:
                ax = {"rule_key": rkey, "statement": f"إذا ({c['a']}) و ({c['b']}) ← يتحقق ({c['out']})",
                      "confidence": c["confidence"], "trials": c["trials"], "promoted_at": time.time()}
                axioms.append(ax)
                axiom_keys.add(rkey)
                newly_promoted.append(ax)
                del conjs[rkey]
            elif c["trials"] >= 6 and rate < 0.40:
                del conjs[rkey]

    # توليد تخمينات جديدة من المشاهدة الحالية إذا توفر اتساع
    if len(conjs) < 36 and len(active_feats) >= 3:
        for _ in range(2):
            a, b = random.sample(active_feats, 2)
            out_choices = [k for k in all_keys if k not in (a, b)]
            if not out_choices: continue
            out = random.choice(out_choices)
            rkey = f"{a}&{b}->{out}"
            if rkey not in conjs and rkey not in axiom_keys:
                conjs[rkey] = {"a": a, "b": b, "out": out, "trials": 1, "hits": 1 if obs.get(out) else 0, "confidence": 1.0 if obs.get(out) else 0.0}

    db["axioms"] = axioms[-40:]
    return {"newly_promoted": newly_promoted, "active_conjectures": len(conjs), "total_axioms": len(db["axioms"])}


def edge_of_chaos_score(lyapunov_proxy: float, entropy: float, spectral_flatness: float) -> Dict[str, Any]:
    """Z2: بوصلة حافة الفوضى لقياس القرب من النطاق الحرج بين الجمود والضجيج."""
    lyap_t = math.exp(-((lyapunov_proxy - 0.08) / 0.32) ** 2)
    ent_t = math.exp(-((entropy - 5.4) / 2.6) ** 2)
    spec_t = max(0.0, min(1.0, 1.1 - spectral_flatness))
    score = round(max(0.0, min(1.0, 0.50 * lyap_t + 0.30 * ent_t + 0.20 * spec_t)), 4)
    if score >= 0.70: zone = "حافة الفوضى المثالية"
    elif score >= 0.45: zone = "قريب من الحافة"
    else: zone = "بعيد (جامد أو مشتت)"
    return {"score": score, "zone": zone, "lyap": round(lyapunov_proxy, 3)}


def revise_theories(axioms: List[Dict[str, Any]], obs: Dict[str, bool], theories_db: Dict[str, Any]) -> Dict[str, Any]:
    """Z1: باني النظريات ومراجعة المعتقدات (AGM Belief Revision)."""
    theories: List[Dict[str, Any]] = theories_db.setdefault("theories", [])
    by_id = {t.get("id"): t for t in theories}
    events: List[Dict[str, str]] = []
    supported_candidates: List[Dict[str, Any]] = []

    # تجميع البديهيات حسب النتيجة (out) لبناء نظريات متماسكة
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for ax in axioms:
        rk = str(ax.get("rule_key", ""))
        if "->" not in rk: continue
        lhs, out = rk.split("->", 1)
        conds = [c.strip() for c in lhs.split("&") if c.strip()]
        if len(conds) == 2:
            groups.setdefault(out.strip(), []).append({"a": conds[0], "b": conds[1], "out": out.strip(), "rk": rk})

    for out_key, rules in groups.items():
        tid = f"th_{out_key}"
        if tid not in by_id:
            th = {
                "id": tid, "name": f"نظرية_{out_key}", "outcome": out_key, "rules": rules,
                "status": "TESTING", "support": 0, "contradictions": 0,
                "summary": f"تتنبأ بـ ({out_key}) من {len(rules)} قواعد بديهية.",
            }
            theories.append(th); by_id[tid] = th
        else:
            by_id[tid]["rules"] = rules

    # اختبار كل نظرية ضد المشاهدة الحية الحالية وتطبيق الدحض المنظم
    for th in theories:
        sup, con = int(th.get("support", 0)), int(th.get("contradictions", 0))
        changed = False
        for r in th.get("rules", []):
            if obs.get(r["a"]) and obs.get(r["b"]):
                changed = True
                if obs.get(r["out"]): sup += 1
                else: con += 1
        if not changed: continue
        th["support"], th["contradictions"] = sup, con
        tot = max(1, sup + con)
        ratio_con = con / tot
        old_st = th.get("status", "TESTING")
        if con >= 2 and ratio_con > 0.30:
            th["status"] = "REFUTED"
            th["summary"] = f"مدحوضة بمثال مضاد ({con}/{tot} تناقضات) — مراجعة AGM."
            if old_st != "REFUTED":
                events.append({"kind": "THEORY_REFUTED", "title": f"إسقاط {th['name']} بمثال مضاد", "details": th["summary"]})
        elif sup >= 5 and ratio_con <= 0.15:
            th["status"] = "SUPPORTED"
            th["summary"] = f"صامدة أمام الاختبار ({sup}/{tot} تأييد)."
            supported_candidates.append(th)
            if old_st != "SUPPORTED":
                events.append({"kind": "THEORY_SUPPORTED", "title": f"تماسك {th['name']}", "details": th["summary"]})
        else:
            th["status"] = "TESTING"
    theories_db["theories"] = theories[-24:]
    return {"events": events, "supported_candidates": supported_candidates}


def summarize_epoch(
    cycle: int, mind_state: Dict[str, Any], tools_count: int, theories_db: Dict[str, Any],
) -> Dict[str, Any]:
    """Z3: ملخص الحقبة التطورية والضبط الذاتي الآمن لعتبة الملل."""
    lp = float(mind_state.get("learning_progress", 0.5))
    tuned_bor = round(max(0.55, min(0.80, 0.58 + lp * 0.20)), 3)
    ths = theories_db.get("theories", [])
    return {
        "cycle": cycle,
        "ts": time.time(),
        "lp": round(lp, 3),
        "mode": mind_state.get("active_meta_mode", "EXPLORE"),
        "tools_count": tools_count,
        "supported": sum(1 for t in ths if t.get("status") == "SUPPORTED"),
        "refuted": sum(1 for t in ths if t.get("status") == "REFUTED"),
        "shared_invariants": len(theories_db.get("shared_invariants", [])),
        "tuned_boredom_trigger": tuned_bor,
    }


if __name__ == "__main__":
    print("1) حافة الفوضى Z2:", edge_of_chaos_score(0.09, 5.5, 0.55))
    tdb: Dict[str, Any] = {}
    axs = [{"rule_key": "دوري&انضغاط->استجابة"}]
    for _ in range(5):
        rv = revise_theories(axs, {"دوري": True, "انضغاط": True, "استجابة": True}, tdb)
    print("2) نظرية صامدة Z1:", tdb["theories"][0]["status"], len(rv["supported_candidates"]))
    for _ in range(3):
        rv2 = revise_theories(axs, {"دوري": True, "انضغاط": True, "استجابة": False}, tdb)
    print("3) بعد أمثلة مضادة Z1:", tdb["theories"][0]["status"], rv2["events"])
    print("4) حقبة Z3:", summarize_epoch(200, {"learning_progress": 0.72}, 252, tdb))
