#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""observer_ui.py — Prometheus v0.8 Tabbed Quantum Observatory (COSMIC_v0.4 Ready)"""

import json
import os
import threading
import time
import subprocess
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List


BASE_DIR = os.path.expanduser("~/entity_universe")
STATE_DIR = os.path.join(BASE_DIR, "state")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

CONTROL_PATH = os.path.join(STATE_DIR, "control.json")
LIVE_STATUS_PATH = os.path.join(STATE_DIR, "live_status.json")
GRAPH_PATH = os.path.join(STATE_DIR, "mind_graph.json")
THEORIES_PATH = os.path.join(STATE_DIR, "theories.json")
EPOCHS_PATH = os.path.join(STATE_DIR, "epochs.json")
RES_INBOX_PATH = os.path.join(STATE_DIR, "resonance_inbox.json")
RES_OUTBOX_PATH = os.path.join(STATE_DIR, "resonance_outbox.json")
TOOLS_PATH = os.path.join(BASE_DIR, "wisdom_archive", "tools_archive.json")
CHRONICLE_PATH = os.path.join(LOGS_DIR, "chronicle.log")

_UI_WRITE_LOCK = threading.Lock()


def _read_json(path: str, default: Any) -> Any:
    if not os.path.isfile(path): return default
    try:
        with open(path, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return default


def _atomic_write_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.ui.{os.getpid()}.{threading.get_ident()}"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _read_chronicle(limit: int = 45) -> List[str]:
    if not os.path.isfile(CHRONICLE_PATH): return []
    try:
        with open(CHRONICLE_PATH, "r", encoding="utf-8", errors="ignore") as f:
            return [ln.rstrip("\n") for ln in f if ln.strip()][-limit:][::-1]
    except Exception: return []


def _build_snapshot() -> Dict[str, Any]:
    live = _read_json(LIVE_STATUS_PATH, {})
    ctrl = _read_json(CONTROL_PATH, {"truce_active": False, "allow_internet_door": True})
    outbox = _read_json(RES_OUTBOX_PATH, [])
    graph = _read_json(GRAPH_PATH, {"nodes": {}, "edges": {}})
    theories = _read_json(THEORIES_PATH, {"theories": [], "shared_invariants": []})
    epochs = _read_json(EPOCHS_PATH, {"epochs": []})
    archive_map = _read_json(TOOLS_PATH, {}).get("tools", {})

    all_tools = list(archive_map.values()) if isinstance(archive_map, dict) else []
    compact_tools = [
        {"id": t.get("id"), "name": t.get("name"), "generation": t.get("generation", 0),
         "lineage": t.get("lineage", "seed"), "origin": t.get("origin", ""),
         "fitness": t.get("fitness", 0), "uses": t.get("uses", 0),
         "created_at": t.get("created_at", 0), "source": ""}
        for t in sorted(
            {x.get("id"): x for x in (
                sorted(all_tools, key=lambda z: float(z.get("created_at", 0)), reverse=True)[:30]
                + [z for z in all_tools if z.get("lineage") in ("crystallized_law", "adopted") or str(z.get("lineage","")).startswith("stateful_")]
            )}.values(),
            key=lambda x: float(x.get("created_at", 0)), reverse=True
        )
    ]
    nodes_raw = sorted(graph.get("nodes", {}).values(), key=lambda n: float(n.get("weight", 0.0)), reverse=True)[:65]
    keep_ids = {n.get("id") for n in nodes_raw}
    edges_raw = sorted(
        [e for e in graph.get("edges", {}).values() if e.get("source") in keep_ids and e.get("target") in keep_ids],
        key=lambda e: float(e.get("weight", 0.0)), reverse=True,
    )[:110]
    return {
        "server_time": time.time(), "live": live, "control": ctrl, "theories": theories, "epochs": epochs,
        "tools_catalog": compact_tools,
        "resonance_outbox": outbox[-14:][::-1] if isinstance(outbox, list) else [],
        "chronicle": _read_chronicle(45),
        "graph": {
            "total_nodes": len(graph.get("nodes", {})), "total_edges": len(graph.get("edges", {})),
            "nodes": [{"id": n.get("id"), "label": n.get("label"), "kind": n.get("kind"), "weight": n.get("weight", 0.5), "visits": n.get("visits", 1)} for n in nodes_raw],
            "edges": [{"source": e.get("source"), "target": e.get("target"), "relation": e.get("relation", ""), "weight": e.get("weight", 0.2)} for e in edges_raw],
        },
    }


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PROMETHEUS v1.0 — القمة الموزّعة</title>
<style>
  :root{--bg:#040711;--card:rgba(12,19,36,.92);--bd:rgba(56,189,248,.22);--txt:#e6f0ff;--mut:#8398bd;--cyan:#38bdf8;--violet:#a855f7;--ok:#22c55e;--warn:#f59e0b;--danger:#ef4444}
  *{box-sizing:border-box;font-family:system-ui,-apple-system,sans-serif}
  body{margin:0;color:var(--txt);padding:10px;background:radial-gradient(circle at 12% 8%,#101f40 0%,#040711 58%);background-attachment:fixed}
  .wrap{max-width:1080px;margin:auto;display:grid;gap:10px}
  .hud{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:12px 14px}
  .brand{display:flex;align-items:center;gap:9px}
  .dot{width:10px;height:10px;border-radius:50%;background:var(--cyan);box-shadow:0 0 12px var(--cyan);animation:p 1.8s infinite}
  @keyframes p{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.4;transform:scale(1.4)}}
  h1{margin:0;font-size:1.05rem;background:linear-gradient(90deg,#38bdf8,#c084fc);-webkit-background-clip:text;-webkit-text-fill-color:transparent}
  .sub{font-size:.72rem;color:var(--mut);font-family:monospace}
  .btns{display:flex;gap:6px;flex-wrap:wrap}
  button{cursor:pointer;border:none;border-radius:8px;padding:7px 12px;font-weight:700;font-size:.78rem;transition:.15s}
  .btn-truce{background:#dc2626;color:#fff}.btn-truce.paused{background:#16a34a;color:#03180a}
  .btn-door{background:#18243d;color:var(--txt);border:1px solid var(--bd)}
  .tabs{display:grid;grid-template-columns:repeat(5,1fr);gap:6px;position:sticky;top:6px;z-index:20;background:rgba(4,7,17,.92);padding:5px;border-radius:12px;border:1px solid rgba(56,189,248,.16)}
  .tab-btn{background:#0f182d;color:var(--mut);padding:8px 4px;font-size:.74rem;border:1px solid transparent;border-radius:8px}
  .tab-btn.active{background:linear-gradient(135deg,rgba(56,189,248,.22),rgba(168,85,247,.22));color:#fff;border-color:var(--cyan)}
  .panel{display:none;gap:10px}.panel.active{display:grid}
  .grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:10px}
  .card{background:var(--card);border:1px solid var(--bd);border-radius:13px;padding:12px}
  .card h2{margin:0 0 8px;font-size:.88rem;color:var(--cyan);display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid rgba(56,189,248,.14);padding-bottom:5px}
  .badge{padding:2px 8px;border-radius:999px;font-size:.7rem;font-weight:700;background:#1e293b}
  .CALM_FLOW_IN,.SUPPORTED,.CORROBORATED{background:rgba(34,197,94,.2);color:#86efac}
  .ACTIVE_TIDE_OUT,.TESTING{background:rgba(245,158,11,.2);color:#fde68a}
  .CRITICAL_REST,.TRUCE_PAUSED,.REFUTED{background:rgba(239,68,68,.2);color:#fecaca}
  .bar-bg{width:100%;height:8px;background:#060b16;border-radius:99px;overflow:hidden;margin:3px 0 8px}
  .bar-fill{height:100%;transition:width .35s}
  .kv{display:flex;justify-content:space-between;font-size:.8rem;margin:3px 0;gap:8px}
  .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(62px,1fr));gap:6px;text-align:center;margin-bottom:8px}
  .kpi{background:#070d1b;border:1px solid rgba(56,189,248,.14);border-radius:8px;padding:6px 3px}
  .kpi b{display:block;font-size:.98rem;color:var(--cyan)}.kpi span{font-size:.66rem;color:var(--mut)}
  .chips{display:flex;gap:5px;flex-wrap:wrap;margin-bottom:8px}
  .chip{background:#0d1629;color:var(--mut);border:1px solid rgba(56,189,248,.18);padding:4px 9px;border-radius:999px;font-size:.72rem;cursor:pointer}
  .chip.active{background:rgba(56,189,248,.22);color:#fff;border-color:var(--cyan)}
  .list{max-height:240px;overflow-y:auto;display:grid;gap:6px;font-size:.78rem}
  .item{background:#091022;border:1px solid rgba(56,189,248,.13);border-radius:8px;padding:7px 9px}
  .click{cursor:pointer}.click:hover{border-color:var(--cyan)}
  .thought{background:#071020;border-right:3px solid var(--violet);padding:8px 10px;border-radius:6px;font-size:.82rem;margin-top:6px}
  .term{font-family:monospace;font-size:.72rem;color:#7dd3fc;background:#03060e;border-radius:8px;padding:8px;max-height:150px;overflow-y:auto}
  canvas{width:100%;background:#03060e;border-radius:10px;border:1px solid rgba(56,189,248,.2);display:block}
  .res-form{display:flex;gap:7px;margin-bottom:8px}
  input[type=text]{flex:1;padding:8px 10px;border-radius:8px;border:1px solid var(--bd);background:#050a15;color:var(--txt)}
  .btn-send{background:linear-gradient(135deg,#38bdf8,#0284c7);color:#04101d}
  pre.codebox{background:#02050c;color:#a5f3fc;padding:9px;border-radius:8px;font-size:.72rem;overflow-x:auto;border:1px solid var(--violet);direction:ltr;text-align:left;margin:6px 0 0;max-height:240px}
  .mut{color:var(--mut);font-size:.73rem}.hl{color:#86efac;font-size:.76rem;margin-top:3px}
</style>
</head>
<body>
<div class="wrap">
  <div class="hud">
    <div class="brand"><div class="dot"></div><div><h1>PROMETHEUS v1.0 — القمة الموزّعة</h1><div class="sub" id="ident">CONNECTING...</div></div></div>
    <div class="btns">
      <button class="btn-door" style="border-color:#a855f7;color:#e9d5ff" onclick="runUIBenchmark()">⚡ قياس الأداء</button>
      <button id="btnTruce" class="btn-truce" onclick="toggleTruce()">هدنة</button>
      <button id="btnDoor" class="btn-door" onclick="toggleDoor()">الباب المفتوح</button>
    </div>
  </div>
  <div class="tabs">
    <button class="tab-btn active" onclick="showTab('pulse',this)">النبض</button>
    <button class="tab-btn" onclick="showTab('mind',this)">العقل</button>
    <button class="tab-btn" onclick="showTab('bridge',this)">الجسر</button>
    <button class="tab-btn" onclick="showTab('forge',this)">المصنع</button>
    <button class="tab-btn" onclick="showTab('res',this)">الرنين</button>
  </div>
  <div id="tab-pulse" class="panel active">
    <div class="grid2">
      <div class="card">
        <h2><span>التوازن الحيوي والمد والجزر</span><span id="tideBadge" class="badge">--</span></h2>
        <div class="kv"><span>البطارية والحرارة:</span><span id="batInfo">--</span></div>
        <div class="kv"><span>الذاكرة (RAM):</span><span id="ramInfo">--</span></div>
        <div class="kv"><span>الشاشة / الإنترنت:</span><span id="envInfo">--</span></div>
        <div class="kv"><span>الحقل الفيزيائي (حركة/مغناطيسية):</span><span id="physInfo" style="color:#7dd3fc">--</span></div>
        <div class="kv"><span>بيانات الأرض الحية (Open-Meteo):</span><span id="earthInfo" class="mut">--</span></div>
        <div class="kv"><span>الوضع الميتا-إدراكي (T):</span><span id="metaMode" style="color:#86efac">--</span></div>
        <div class="kv"><span>التفسير:</span><span id="tideReason" class="mut">--</span></div>
        <div class="thought" id="thoughtBox">بانتظار النبضة...</div>
      </div>
      <div class="card">
        <h2><span>المزاج المعرفي والخط الزمني</span><span class="mut" id="cycleCount">دورة 0</span></h2>
        <div class="kv"><span>الفضول</span><span id="curVal">0%</span></div>
        <div class="bar-bg"><div id="curBar" class="bar-fill" style="width:0%;background:#38bdf8"></div></div>
        <div class="kv"><span>الملل</span><span id="borVal">0%</span></div>
        <div class="bar-bg"><div id="borBar" class="bar-fill" style="width:0%;background:#f59e0b"></div></div>
        <div class="kv"><span>التقدم المعرفي (LP)</span><span id="lpVal">50%</span></div>
        <div class="bar-bg"><div id="lpBar" class="bar-fill" style="width:50%;background:#22c55e"></div></div>
        <canvas id="sparkCanvas" width="380" height="82"></canvas>
      </div>
    </div>
    <div class="card"><h2><span>التدفق اللحظي للنواة</span></h2><div class="term" id="actionTerm">[]</div></div>
  </div>
  <div id="tab-mind" class="panel">
    <div class="card">
      <h2><span>خريطة العقل التفاعلية (المس أي عقدة)</span><span class="mut" id="graphCounts">0 / 0</span></h2>
      <div class="chips" id="graphFilters">
        <button class="chip active" onclick="setGraphFilter('all',this)">الكل</button>
        <button class="chip" onclick="setGraphFilter('concept',this)">مفاهيم</button>
        <button class="chip" onclick="setGraphFilter('tool',this)">أدوات</button>
        <button class="chip" onclick="setGraphFilter('artifact',this)">آثار</button>
        <button class="chip" onclick="setGraphFilter('special',this)">شقيق/أحداث</button>
      </div>
      <canvas id="mindCanvas" width="600" height="310"></canvas>
      <div id="nodeDetail" class="item" style="margin-top:8px"><span class="mut">المس أي عقدة في الخريطة لعرض تفاصيلها وروابطها.</span></div>
    </div>
    <div class="grid2">
      <div class="card"><h2><span>النظريات ومراجعة المعتقدات (Z1)</span><span class="mut" id="epInfo">--</span></h2><div id="theoriesBox" class="list"></div></div>
      <div class="card"><h2><span>البديهيات والاستنتاجات (V / F / O)</span></h2><div class="kpis"><div class="kpi"><b id="kMath">0</b><span>رياضيات</span></div><div class="kpi"><b id="kLogic">0</b><span>منطق</span></div><div class="kpi"><b id="kProof">0</b><span>براهين</span></div><div class="kpi"><b id="kHyp">0</b><span>استدلال</span></div></div><div id="axiomsBox" class="list"></div></div>
    </div>
  </div>
  <div id="tab-bridge" class="panel">
    <div class="grid2">
      <div class="card">
        <h2><span>رادار أريادني (COSMIC_v0.4)</span><span id="solitude" class="badge">--</span></h2>
        <div id="siblingsBox" class="list" style="margin-bottom:8px"></div>
        <div id="sibProfilesBox" class="list" style="margin-bottom:8px"></div>
        <div class="kv"><span>الحلقة المغلقة (U):</span><span id="coupledLoop" style="color:#38bdf8">--</span></div>
        <div class="kv"><span>الاستجوابات المكشوفة (P):</span><span id="kProbe">0</span></div>
        <div class="kv"><span>التسليم عبر المد والجزر:</span><span id="handoffInfo" class="mut">--</span></div>
      </div>
      <div class="card">
        <h2><span>مذبذب فضاء الطور وحافة الفوضى (M / Z2)</span><span id="eocBadge" class="badge">--</span></h2>
        <div class="kv"><span>النظام الطوري:</span><span id="phaseRegime" style="color:#c084fc">--</span></div>
        <canvas id="phaseCanvas" width="380" height="165" style="margin-top:6px"></canvas>
      </div>
    </div>
    <div class="card"><h2><span>الثوابت الكونية المشتركة (SHARED_INVARIANT)</span></h2><div id="sharedBox" class="list"></div></div>
  </div>
  <div id="tab-forge" class="panel">
    <div class="card">
      <h2><span>أرشيف الحكمة ومصنع النار</span><span class="mut" id="totalTools">0 أداة</span></h2>
      <div class="kv"><span>ملخص:</span><span id="workTools" class="mut">--</span></div>
      <div class="chips" id="toolFilters" style="margin-top:6px">
        <button class="chip active" onclick="setToolFilter('working',this)">الذاكرة 10</button>
        <button class="chip" onclick="setToolFilter('recent',this)">الأحدث</button>
        <button class="chip" onclick="setToolFilter('crystallized_law',this)">متبلورة Q</button>
        <button class="chip" onclick="setToolFilter('stateful',this)">خلوية W</button>
        <button class="chip" onclick="setToolFilter('adopted',this)">من أريادني</button>
      </div>
      <div class="grid2">
        <div id="toolsList" class="list" style="max-height:280px"></div>
        <pre id="codeViewer" class="codebox"># اضغط على أي أداة من القائمة لعرض شيفرة بايثون الكاملة...</pre>
      </div>
    </div>
  </div>
  <div id="tab-res" class="panel">
    <div class="card">
      <h2><span>نافذة الرنين الذكية والتحدي العكسي (Y)</span></h2>
      <form class="res-form" onsubmit="sendResonance(event)">
        <input id="resInput" type="text" placeholder="متتالية، قضية منطقية، أو إجابة تحدي بروميثيوس..." maxlength="300">
        <button class="btn-send" type="submit">بث</button>
      </form>
      <div id="resOutbox" class="list"></div>
    </div>
    <div class="card">
      <h2><span>سجل التاريخ الخالد (chronicle.log)</span></h2>
      <div class="chips">
        <button class="chip active" onclick="setChronFilter('ALL',this)">الكل</button>
        <button class="chip" onclick="setChronFilter('AXIOM',this)">بديهيات ونظريات</button>
        <button class="chip" onclick="setChronFilter('TOOL',this)">أدوات وبلورة</button>
        <button class="chip" onclick="setChronFilter('COSMIC',this)">لقاءات وتحكيم</button>
      </div>
      <div id="chronicleList" class="list" style="max-height:260px"></div>
    </div>
  </div>
</div>
<script>
let currentControl={truce_active:false,allow_internet_door:true};
let graphFilter='all', toolFilter='working', chronFilter='ALL', selectedNodeId=null;
let lastSnap=null, graphPos=[], sparkHist=[];
const esc=s=>String(s??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
function showTab(id,btn){
  document.querySelectorAll('.panel').forEach(p=>p.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b=>b.classList.remove('active'));
  document.getElementById('tab-'+id).classList.add('active'); btn.classList.add('active');
  if(lastSnap){ if(id==='mind') drawGraph(lastSnap.graph||{}); if(id==='bridge') drawPhaseScope(lastSnap); }
}
function setGraphFilter(f,btn){ graphFilter=f; document.querySelectorAll('#graphFilters .chip').forEach(c=>c.classList.remove('active')); btn.classList.add('active'); if(lastSnap) drawGraph(lastSnap.graph||{}); }
function setToolFilter(f,btn){ toolFilter=f; document.querySelectorAll('#toolFilters .chip').forEach(c=>c.classList.remove('active')); btn.classList.add('active'); if(lastSnap) renderTools(lastSnap); }
function setChronFilter(f,btn){ chronFilter=f; btn.parentElement.querySelectorAll('.chip').forEach(c=>c.classList.remove('active')); btn.classList.add('active'); if(lastSnap) renderChron(lastSnap); }
function drawSparkline(){
  const c=document.getElementById('sparkCanvas'),ctx=c.getContext('2d'),W=c.width,H=c.height;
  ctx.clearRect(0,0,W,H); ctx.strokeStyle='rgba(56,189,248,.1)'; ctx.beginPath(); ctx.moveTo(0,H/2); ctx.lineTo(W,H/2); ctx.stroke();
  if(sparkHist.length<2) return;
  const plot=(k,col)=>{ ctx.strokeStyle=col; ctx.lineWidth=2; ctx.beginPath(); sparkHist.forEach((pt,i)=>{ const x=8+(i/Math.max(1,sparkHist.length-1))*(W-16), y=H-8-(Math.max(0,Math.min(1,pt[k]))*(H-16)); i===0?ctx.moveTo(x,y):ctx.lineTo(x,y); }); ctx.stroke(); };
  plot('cur','#38bdf8'); plot('lp','#22c55e');
}
function drawPhaseScope(snap){
  const c=document.getElementById('phaseCanvas'),ctx=c.getContext('2d'),W=c.width,H=c.height;
  ctx.fillStyle='rgba(3,6,14,.55)'; ctx.fillRect(0,0,W,H);
  ctx.strokeStyle='rgba(56,189,248,.12)'; ctx.beginPath(); ctx.moveTo(W/2,0); ctx.lineTo(W/2,H); ctx.moveTo(0,H/2); ctx.lineTo(W,H/2); ctx.stroke();
  const ob=snap.resonance_outbox||[], cyc=(snap.live?.mind?.cycle_count)||1;
  let pts=ob.find(r=>r.echo_signature&&r.echo_signature.length>=6)?.echo_signature||[];
  if(!pts.length) for(let i=0;i<30;i++) pts.push(0.5+0.42*Math.sin(i*0.45+cyc*0.2)*Math.cos(i*0.18));
  ctx.lineWidth=2; ctx.strokeStyle='#38bdf8'; ctx.beginPath();
  for(let i=0;i<pts.length-1;i++){ const x=18+Math.min(1,Math.max(0,Math.abs(pts[i])))*(W-36), y=H-14-Math.min(1,Math.max(0,Math.abs(pts[i+1])))*(H-28); i===0?ctx.moveTo(x,y):ctx.lineTo(x,y); }
  ctx.stroke();
  const lx=18+Math.min(1,Math.max(0,Math.abs(pts[pts.length-2])))*(W-36), ly=H-14-Math.min(1,Math.max(0,Math.abs(pts[pts.length-1])))*(H-28);
  ctx.fillStyle='#c084fc'; ctx.beginPath(); ctx.arc(lx,ly,4.5,0,Math.PI*2); ctx.fill();
}
function renderTools(snap){
  const tk=snap.live?.toolkit||{}, cat=snap.tools_catalog||[];
  let list=[];
  if(toolFilter==='working') list=tk.working_tools||[];
  else if(toolFilter==='recent') list=cat;
  else if(toolFilter==='stateful') list=cat.filter(t=>String(t.lineage||'').startsWith('stateful_'));
  else list=cat.filter(t=>t.lineage===toolFilter);
  const srcMap={}; cat.forEach(t=>srcMap[t.id]=t.source||'');
  window._toolsShown=list.map(t=>({...t,source:t.source||srcMap[t.id]||''}));
  document.getElementById('toolsList').innerHTML=window._toolsShown.map((t,i)=>`<div class="item click" onclick="showTool(${i})"><b>${esc(t.name)}</b> <span class="badge">G${t.generation}</span><div class="mut">${esc(t.lineage||'seed')} | كفاءة=${t.fitness} | استخدام=${t.uses||0}</div></div>`).join('')||'<div class="mut">لا توجد أدوات في هذه الفئة بعد.</div>';
}
async function showTool(i){ const t=(window._toolsShown||[])[i]; if(!t) return; const cv=document.getElementById('codeViewer'); cv.textContent='جاري جلب الشيفرة...'; try{ const d=await (await fetch('/api/tool?id='+encodeURIComponent(t.id))).json(); cv.textContent=`# ${t.name} | G${t.generation} | ${t.lineage}\n${d.source}`; }catch(e){ cv.textContent='# تعذر جلب الشيفرة'; } }
function drawGraph(g){
  const c=document.getElementById('mindCanvas'),ctx=c.getContext('2d'),W=c.width,H=c.height;
  ctx.clearRect(0,0,W,H);
  let nodes=g.nodes||[], edges=g.edges||[];
  if(graphFilter!=='all') nodes=nodes.filter(n=>graphFilter==='special'?['sibling','event','resonance','echo'].includes(n.kind):n.kind===graphFilter);
  const keep=new Set(nodes.map(n=>n.id));
  edges=edges.filter(e=>keep.has(e.source)&&keep.has(e.target));
  if(!nodes.length){ ctx.fillStyle='#8398bd'; ctx.font='13px sans-serif'; ctx.fillText('لا توجد عُقد ضمن هذه التصفية.',W/2-75,H/2); graphPos=[]; return; }
  const pos={}, cx=W/2, cy=H/2; graphPos=[];
  nodes.forEach((n,i)=>{
    const a=(i/nodes.length)*Math.PI*2, ring=i<8?55:(i<26?108:144);
    const x=cx+Math.cos(a)*ring*1.65, y=cy+Math.sin(a)*ring*0.86, r=Math.max(4,Math.min(12,3.5+(n.weight||0.5)*1.3));
    pos[n.id]={x,y,r,n}; graphPos.push(pos[n.id]);
  });
  edges.forEach(e=>{
    const a=pos[e.source],b=pos[e.target]; if(!a||!b) return;
    const hi=selectedNodeId&&(e.source===selectedNodeId||e.target===selectedNodeId);
    ctx.strokeStyle=hi?'rgba(251,191,36,.85)':(e.relation==='deduced_inference'?'rgba(226,238,255,.35)':'rgba(56,189,248,.16)');
    ctx.lineWidth=hi?2:1; ctx.beginPath(); ctx.moveTo(a.x,a.y); ctx.lineTo(b.x,b.y); ctx.stroke();
  });
  const cols={concept:'#38bdf8',artifact:'#22c55e',tool:'#c084fc',sibling:'#fbbf24',event:'#f59e0b',resonance:'#67e8f9',echo:'#fde047',file:'#64748b'};
  nodes.forEach((n,i)=>{
    const p=pos[n.id], col=cols[n.kind]||'#94a3b8';
    ctx.fillStyle=col; ctx.beginPath(); ctx.arc(p.x,p.y,p.r,0,Math.PI*2); ctx.fill();
    if(n.id===selectedNodeId||['sibling','event'].includes(n.kind)){ ctx.strokeStyle=n.id===selectedNodeId?'#fff':col; ctx.lineWidth=2; ctx.beginPath(); ctx.arc(p.x,p.y,p.r+4,0,Math.PI*2); ctx.stroke(); }
    if(i<10||n.id===selectedNodeId||['sibling','event'].includes(n.kind)){ ctx.fillStyle='#e6f0ff'; ctx.font='11px sans-serif'; ctx.fillText(String(n.label||'').slice(0,15),p.x+p.r+5,p.y+4); }
  });
}
document.addEventListener('DOMContentLoaded',()=>{
  const mc=document.getElementById('mindCanvas');
  mc.addEventListener('click',ev=>{
    const rect=mc.getBoundingClientRect();
    const mx=(ev.clientX-rect.left)*(mc.width/rect.width), my=(ev.clientY-rect.top)*(mc.height/rect.height);
    let hit=null, best=22;
    for(const p of graphPos){ const d=Math.hypot(mx-p.x,my-p.y); if(d<best){best=d; hit=p;} }
    if(!hit||!lastSnap) return;
    selectedNodeId=hit.n.id;
    const g=lastSnap.graph||{}, nbrs=[], nmap={};
    (g.nodes||[]).forEach(x=>nmap[x.id]=x.label);
    (g.edges||[]).forEach(e=>{ if(e.source===selectedNodeId) nbrs.push(nmap[e.target]||e.target); else if(e.target===selectedNodeId) nbrs.push(nmap[e.source]||e.source); });
    document.getElementById('nodeDetail').innerHTML=`<b>${esc(hit.n.label)}</b> <span class="badge">${esc(hit.n.kind)}</span><div class="mut">الوزن: ${hit.n.weight} | الزيارات: ${hit.n.visits||1}</div><div class="mut">مرتبطة بـ: ${esc(nbrs.slice(0,8).join('، ')||'لا روابط مرئية')}</div>`;
    drawGraph(g);
  });
});
function renderChron(snap){
  let lines=snap.chronicle||[];
  if(chronFilter==='AXIOM') lines=lines.filter(l=>/AXIOM|THEORY|INSIGHT|MATH|LOGIC/.test(l));
  else if(chronFilter==='TOOL') lines=lines.filter(l=>/TOOL|LAW_CRYST/.test(l));
  else if(chronFilter==='COSMIC') lines=lines.filter(l=>/EXISTENTIAL|COSMIC|OPPONENT|COUNTER|COUPLED|HANDOFF|SHARED/.test(l));
  document.getElementById('chronicleList').innerHTML=lines.map(l=>`<div class="item">${esc(l)}</div>`).join('')||'<div class="mut">لا توجد أحداث ضمن هذا الفلتر.</div>';
}
async function refresh(){
  try{
    const data=await (await fetch('/api/snapshot')).json(); lastSnap=data;
    const lv=data.live||{}, td=lv.tide||{}, md=lv.mind||{}, cg=lv.cognition||{}, tk=lv.toolkit||{}, idn=lv.identity||{};
    currentControl=data.control||currentControl;
    document.getElementById('ident').textContent=idn.node_id?`${idn.node_id} | ${idn.device_label} | ${cg.version||'v1.0'}`:'WAITING FOR CORE...';
    const bt=document.getElementById('btnTruce');
    bt.textContent=currentControl.truce_active?'استئناف':'هدنة'; bt.className=currentControl.truce_active?'btn-truce paused':'btn-truce';
    document.getElementById('btnDoor').textContent=(currentControl.allow_internet_door!==false)?'الباب: مفعل':'الباب: معطل';
    const tb=document.getElementById('tideBadge'); tb.textContent=td.tide||'--'; tb.className='badge '+(td.tide||'');
    const bat=td.battery||{}, mem=td.memory||{}, scr=td.screen||{};
    document.getElementById('batInfo').textContent=bat.percentage!==undefined?`${bat.percentage}% | ${bat.temperature}°C | ${bat.is_charging?'شحن':'بطارية'}`:'--';
    document.getElementById('ramInfo').textContent=mem.available_mb!==undefined?`${mem.available_mb} MB (${mem.free_pct}%)`:'--';
    document.getElementById('envInfo').textContent=`${scr.state||'--'} | إنترنت: ${md.internet_available?'متاح':'محلي'}`;
    const pf=td.physical_field||{};
    document.getElementById('physInfo').textContent=pf.available?`حركة=${pf.motion_energy??'--'} | مغناطيسية=${pf.mag_ut??'--'} µT`:`غير متاح (${pf.source||'idle'})`;
    document.getElementById('earthInfo').textContent=cg.last_earth_reading||'بانتظار قراءة الأرض';
    document.getElementById('metaMode').textContent=md.active_meta_mode||'EXPLORE';
    document.getElementById('tideReason').textContent=td.reason||'--';
    document.getElementById('thoughtBox').textContent=md.last_thought||'في سكون...';
    const cur=Math.round((md.curiosity||0)*100), bor=Math.round((md.boredom||0)*100), lp=Math.round((md.learning_progress??0.5)*100);
    document.getElementById('curVal').textContent=cur+'%'; document.getElementById('curBar').style.width=cur+'%';
    document.getElementById('borVal').textContent=bor+'%'; document.getElementById('borBar').style.width=bor+'%';
    document.getElementById('lpVal').textContent=lp+'%'; document.getElementById('lpBar').style.width=lp+'%';
    document.getElementById('cycleCount').textContent='دورة '+(md.cycle_count??0);
    sparkHist.push({cur:(md.curiosity||0),lp:(md.learning_progress??0.5)}); if(sparkHist.length>30) sparkHist.shift(); drawSparkline();
    document.getElementById('actionTerm').innerHTML=(lv.recent_actions||[]).slice().reverse().map(a=>`<div>${esc(a)}</div>`).join('')||'[]';
    const gc=md.graph_counts||data.graph||{};
    document.getElementById('graphCounts').textContent=`${gc.nodes??gc.total_nodes??0} / ${gc.edges??gc.total_edges??0}`;
    document.getElementById('kMath').textContent=cg.math_solved||0; document.getElementById('kLogic').textContent=cg.logic_solved||0;
    document.getElementById('kProof').textContent=cg.proofs_run||0; document.getElementById('kHyp').textContent=cg.hypotheses_count||0;
    const ths=(data.theories?.theories||[]), shs=(data.theories?.shared_invariants||[]), eps=(data.epochs?.epochs||[]);
    document.getElementById('epInfo').textContent=`حقبة ${eps.length}`;
    document.getElementById('theoriesBox').innerHTML=ths.slice(-8).reverse().map(t=>`<div class="item"><b>${esc(t.name||t.id)}</b> <span class="badge ${esc(t.status||'TESTING')}">${esc(t.status||'TESTING')}</span><div class="mut">${esc(t.summary||'')}</div></div>`).join('')||'<div class="mut">تُبنى النظريات تلقائياً في v0.8.</div>';
    document.getElementById('axiomsBox').innerHTML=(cg.axioms||[]).slice().reverse().map(a=>`<div class="item"><b style="color:#86efac">[بديهية]</b> ${esc(a.statement)}</div>`).join('')+(cg.recent_insights||[]).slice().reverse().map(i=>`<div class="item"><b>[${esc(i.kind)}]</b> ${esc(i.summary)}</div>`).join('');
    const sol=document.getElementById('solitude');
    sol.textContent=md.existential_solitude===false?'متصل بأريادني!':'عزلة وجودية'; sol.className=md.existential_solitude===false?'badge CALM_FLOW_IN':'badge';
    document.getElementById('siblingsBox').innerHTML=Object.values(md.siblings||{}).map(s=>`<div class="item"><b>${esc(s.device_label)}</b><div class="mut">${esc(s.stage)} | أصداء=${s.echoes_exchanged||0} | أدوات=${s.tools_exchanged||0}</div></div>`).join('')||'<div class="mut">بانتظار نبضات UDP 9999...</div>';
    document.getElementById('sibProfilesBox').innerHTML=Object.entries(md.sibling_profiles||{}).map(([sid,tr])=>`<div class="item"><b style="color:#fbbf24">تحليل أعمى (${esc(sid.slice(0,12))})</b>`+Object.entries(tr).map(([k,v])=>`<div class="mut">• ${esc(k)}: ${esc(v)}</div>`).join('')+`</div>`).join('');
    const cl=md.coupled_loop||{}; document.getElementById('coupledLoop').textContent=cl.regime?`${cl.regime} (Δ=${cl.final_delta})`:'--';
    document.getElementById('kProbe').textContent=cg.interrogations_detected||0;
    document.getElementById('handoffInfo').textContent=md.last_handoff||'جاهز للتداول';
    document.getElementById('phaseRegime').textContent=cg.last_phase_regime||'--';
    document.getElementById('eocBadge').textContent=cg.edge_of_chaos_score!==undefined?`حافة=${cg.edge_of_chaos_score}`:'M';
    document.getElementById('sharedBox').innerHTML=shs.slice(-8).reverse().map(x=>`<div class="item"><b style="color:#86efac">[ثابت مشترك]</b> ${esc(x.statement)}<div class="mut">ncd=${x.ncd_score??'--'} | ${esc(x.causal_note||'')}</div></div>`).join('')||'<div class="mut">ستظهر هنا القوانين المحكّمة بين بروميثيوس وأريادني عبر COSMIC_v0.4.</div>';
    document.getElementById('totalTools').textContent=(tk.total_archive_tools??0)+' أداة';
    document.getElementById('workTools').textContent=`عاملة=${tk.working_memory_count??0} | G${tk.max_generation??0} | بلورة=${tk.crystallized_count??0} | حالة=${tk.stateful_count??0} | مهداة=${tk.adopted_from_siblings??0} | مفردات=${tk.learned_primitives_count??0} | VM=${tk.micro_vm_count??0}`;
    renderTools(data);
    document.getElementById('resOutbox').innerHTML=(data.resonance_outbox||[]).map(r=>{
      let ex='';
      if(r.math_solutions?.[0]?.induced_law){const l=r.math_solutions[0].induced_law; ex+=`<div class="hl">قانون: ${esc(l.law)} | التنبؤ: [${esc((l.next_predictions||[]).join(', '))}]</div>`;}
      if(r.crystallized_tool) ex+=`<div class="hl">تبلورت كأداة: ${esc(r.crystallized_tool)}</div>`;
      if(r.logic_results?.[0]){const g=r.logic_results[0]; ex+=`<div class="hl">منطق: ${esc(g.verdict)} (${g.true_models}/${g.total_models})</div>`;}
      if(r.challenge_verdict) ex+=`<div class="hl">${esc(r.challenge_verdict)}</div>`;
      const tag=r.is_challenge?'<b style="color:#fbbf24">تحدي بروميثيوس (Y):</b> ':'<b>إشارتك:</b> ';
      return `<div class="item">${tag}${esc(r.input_text)}${ex}<div class="mut">أداة: ${esc(r.tool_used)}</div></div>`;
    }).join('')||'<div class="mut">لا رسائل رنين بعد.</div>';
    renderChron(data); drawGraph(data.graph||{}); drawPhaseScope(data);
  }catch(e){}
}
async function toggleTruce(){await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({truce_active:!currentControl.truce_active})});refresh();}
async function toggleDoor(){await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({allow_internet_door:!(currentControl.allow_internet_door!==false)})});refresh();}
async function sendResonance(ev){
  ev.preventDefault();
  const inp=document.getElementById('resInput'),txt=inp.value.trim();
  if(!txt)return;
  inp.value='';
  try{
    const res=await fetch('/api/resonance',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:txt})});
    const d=await res.json();
    if(d.instant_reply){
      const r=d.instant_reply, ob=document.getElementById('resOutbox');
      let ex='';
      if(r.math_solutions?.[0]?.induced_law){const l=r.math_solutions[0].induced_law; ex+=`<div class="hl">قانون: ${esc(l.law)} | التنبؤ: [${esc((l.next_predictions||[]).join(', '))}]</div>`;}
      if(r.crystallized_tool) ex+=`<div class="hl">تبلورت كأداة: ${esc(r.crystallized_tool)}</div>`;
      if(r.logic_results?.[0]){const g=r.logic_results[0]; ex+=`<div class="hl">منطق: ${esc(g.verdict)}</div>`;}
      const card=`<div class="item" style="border-color:#22c55e"><b>⚡ استجابة فورية (${r.latency_ms||0} ms):</b> ${esc(r.input_text)}${ex}<div class="mut">أداة: ${esc(r.tool_used)}</div></div>`;
      ob.insertAdjacentHTML('afterbegin', card);
    }
  }catch(e){}
  setTimeout(refresh, 400);
}
async function runUIBenchmark(){
  alert('جاري تشغيل الاختبار القياسي الشامل لبروميثيوس...');
  try{
    const d=await (await fetch('/api/run_benchmark',{method:'POST'})).json();
    alert(d.output || d.error || 'اكتمل الاختبار');
  }catch(e){ alert('تعذر تشغيل الاختبار'); }
}
refresh(); setInterval(refresh,3000);
</script></body></html>"""


class ObserverHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, code: int, obj: Any) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_body_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0 or length > 32768: return {}
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8", errors="ignore"))
            return data if isinstance(data, dict) else {}
        except Exception: return {}

    def do_GET(self) -> None:
        if self.path == "/" or self.path.startswith("/?"):
            raw = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif self.path.startswith("/api/snapshot"):
            self._send_json(200, _build_snapshot())
        elif self.path.startswith("/api/tool?"):
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1])
            tid = (qs.get("id") or [""])[0]
            t = _read_json(TOOLS_PATH, {}).get("tools", {}).get(tid, {})
            self._send_json(200, {"id": tid, "source": t.get("source", "# غير متوفر")})
        else:
            self._send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        if self.path == "/api/control":
            body = self._read_body_json()
            with _UI_WRITE_LOCK:
                ctrl = _read_json(CONTROL_PATH, {"truce_active": False, "allow_internet_door": True})
                if "truce_active" in body: ctrl["truce_active"] = bool(body["truce_active"])
                if "allow_internet_door" in body: ctrl["allow_internet_door"] = bool(body["allow_internet_door"])
                _atomic_write_json(CONTROL_PATH, ctrl)
            self._send_json(200, {"ok": True, "control": ctrl})
        elif self.path == "/api/resonance":
            body = self._read_body_json()
            text = str(body.get("text", "")).strip()[:300]
            if not text:
                self._send_json(400, {"ok": False, "error": "empty"}); return
            instant_reply = None
            try:
                req = urllib.request.Request(
                    "http://127.0.0",
                    data=json.dumps({"text": text}, ensure_ascii=False).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, timeout=2.0) as resp:
                    instant_reply = json.loads(resp.read().decode("utf-8", errors="ignore"))
            except Exception:
                pass
            if not instant_reply:
                with _UI_WRITE_LOCK:
                    inbox = _read_json(RES_INBOX_PATH, [])
                    if not isinstance(inbox, list): inbox = []
                    inbox.append({"id": f"res-{uuid.uuid4().hex[:10]}", "text": text, "timestamp": time.time()})
                    _atomic_write_json(RES_INBOX_PATH, inbox[-40:])
            self._send_json(200, {"ok": True, "instant_reply": instant_reply})
        elif self.path == "/api/run_benchmark":
            try:
                b_script = os.path.join(BASE_DIR, "benchmark_prometheus.py")
                p = subprocess.run(["python3", b_script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)
                self._send_json(200, {"ok": True, "output": p.stdout})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
        else:
            self._send_json(404, {"error": "not_found"})


def main() -> None:
    os.makedirs(STATE_DIR, exist_ok=True); os.makedirs(LOGS_DIR, exist_ok=True)
    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer(("127.0.0.1", 8080), ObserverHandler)
    print("المرصد الكوني (بروميثيوس v1.0) يعمل على: http://127.0.0.1:8080")
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()


if __name__ == "__main__":
    main()
