#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mind_meld.py — الاندماج الجيني لشجرات التفكير بين العقلين (Cross-Mind AST Splicing)"""

import ast
import hashlib
import random
import time
from typing import Any, Dict, List, Optional

from toolkit import SafeToolSandbox

ALLOWED_VARS = {"x", "prev1", "prev2", "nxt1", "opp", "m"}

def extract_ast_chromosomes(source_code: str) -> List[str]:
    """تشريح دالة بايثون واستخراج التعبيرات الرياضية الآمنة ككروموسومات جينية."""
    chromosomes: List[str] = []
    try:
        tree = ast.parse(source_code)
    except Exception:
        return chromosomes

    for node in ast.walk(tree):
        if isinstance(node, (ast.BinOp, ast.Call, ast.IfExp)):
            try:
                expr = ast.unparse(node)
            except Exception:
                continue
            if len(expr) < 8 or len(expr) > 75:
                continue
            if "vec" in expr or "_sub_" in expr or "round(" in expr:
                continue
            # التحقق من أن جميع المتغيرات المستخدمة قياسية في بيئة الأدوات
            names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
            if names.issubset(ALLOWED_VARS | {"math", "abs", "min", "max"}):
                chromosomes.append(expr)
    return list(dict.fromkeys(chromosomes))

def splice_chimera_tool(
    toolkit: Any,
    local_gene: str,
    sibling_gene: str,
    sibling_label: str,
    memory: Any = None
) -> Optional[Dict[str, Any]]:
    """دمج جين من بروميثيوس مع جين من أريادني لتوليد أداة هجينة (Chimera) واختبارها."""
    if not local_gene or not sibling_gene:
        return None

    # أنماط الدمج الجيني بين شجرتي التفكير
    fusion_templates = [
        f"math.tanh(({local_gene}) + ({sibling_gene}))",
        f"(({local_gene}) * 0.55 + ({sibling_gene}) * 0.45)",
        f"(({local_gene}) if abs(x - m) > 0.12 else ({sibling_gene}))",
        f"math.sin(({local_gene}) - ({sibling_gene}))",
    ]
    fused_expr = random.choice(fusion_templates)

    src = (
        "def tool(vec):\n"
        "    n = len(vec)\n"
        "    m = sum(vec) / max(1, n)\n"
        "    return [\n"
        f"        round({fused_expr}, 5)\n"
        "        for i in range(n)\n"
        "        for x, prev1, prev2, nxt1, opp in [(vec[i], vec[(i - 1) % n], vec[(i - 2) % n], vec[(i + 1) % n], vec[n - 1 - i])]\n"
        "    ]"
    )

    code_hash = hashlib.sha256(src.encode("utf-8")).hexdigest()[:16]
    with toolkit._lock:
        if any(t.get("code_hash") == code_hash for t in toolkit.archive.values()):
            return None
        fn = SafeToolSandbox.compile_tool(src)
        if fn is None:
            return None
        ok, fitness = toolkit._test_candidate_fitness(fn, src)
        if not ok:
            return None

        tid = f"chimera_{code_hash[:8]}"
        name = f"هجين_{sibling_label[:6]}_{random.randint(10,99)}"
        entry = {
            "id": tid,
            "name": name,
            "generation": 2,
            "parents": ["local_ast", f"sibling:{sibling_label}"],
            "origin": f"mind_meld:{sibling_label}",
            "lineage": "chimera_mind_meld",
            "source": src,
            "fitness": round(min(2.0, fitness + 0.12), 4),
            "uses": 0,
            "created_at": time.time(),
            "code_hash": code_hash,
        }
        toolkit.archive[tid] = entry
        toolkit._compiled_cache[tid] = fn
        toolkit.save_archive()

    if memory is not None:
        with memory._lock:
            memory.add_or_strengthen_node(
                f"tool:{tid}", f"هجين:{name}", kind="tool", weight_delta=1.6,
                meta={"lineage": "chimera_mind_meld", "fitness": entry["fitness"]}
            )
            memory.record_chronicle(
                "MIND_MELD_CHIMERA",
                f"اندماج جيني بين العقلين مع ({sibling_label}) -> {name}",
                f"الجين_المحلي=[{local_gene[:28]}] × جين_الشقيق=[{sibling_gene[:28]}] | الكفاءة={entry['fitness']}",
                cooldown_sec=90.0,
                dedup_key=tid
            )
    return entry
