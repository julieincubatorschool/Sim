"""HTML template for the self-contained simulation dashboard.

build_dashboard.py injects the run JSON into the /*DATA*/ placeholder. The result
is a single file with no external requests — safe to open via file:// anywhere.
"""

HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CS Operating System — Simulation Dashboard</title>
<style>
  :root{
    --bg:#f7f8fa; --panel:#ffffff; --ink:#1a1d21; --muted:#5c6470; --line:#e4e7eb;
    --accent:#3b6ef5; --good:#1a9d63; --warn:#c47f16; --bad:#d1453b; --chip:#eef1f6;
  }
  @media (prefers-color-scheme:dark){
    :root{ --bg:#14171c; --panel:#1c2027; --ink:#e8eaed; --muted:#9aa3b0; --line:#2b313a;
           --accent:#6a95ff; --good:#3fc088; --warn:#e0a53c; --bad:#f0685e; --chip:#242a33; }
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);
       font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
  .sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)}
  header{padding:20px 24px;border-bottom:1px solid var(--line);background:var(--panel)}
  h1{margin:0;font-size:20px} .sub{color:var(--muted);font-size:13px;margin-top:2px}
  .kpis{display:flex;flex-wrap:wrap;gap:12px;padding:16px 24px}
  .kpi{background:var(--panel);border:1px solid var(--line);border-radius:10px;
       padding:12px 16px;min-width:150px;flex:1}
  .kpi .v{font-size:22px;font-weight:650} .kpi .l{color:var(--muted);font-size:12px;margin-top:2px}
  .budgetbar{height:8px;border-radius:5px;background:var(--chip);margin-top:8px;overflow:hidden}
  .budgetbar>i{display:block;height:100%;background:var(--accent)}
  .wrap{display:flex;gap:16px;padding:0 24px 28px;flex-wrap:wrap}
  nav{display:flex;flex-direction:column;gap:6px;min-width:210px}
  nav button{text-align:left;background:var(--panel);border:1px solid var(--line);color:var(--ink);
       padding:10px 12px;border-radius:9px;cursor:pointer;font-size:14px}
  nav button.active{border-color:var(--accent);box-shadow:inset 3px 0 0 var(--accent)}
  nav button .c{color:var(--muted);font-size:12px}
  main{flex:1;min-width:320px}
  .panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:20px}
  .panel h2{margin:0 0 4px;font-size:17px}
  .panel .desc{color:var(--muted);font-size:13px;margin-bottom:14px}
  .steprow{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;gap:12px}
  .steprow button{background:var(--accent);color:#fff;border:0;padding:8px 16px;border-radius:8px;
       cursor:pointer;font-size:14px} .steprow button:disabled{opacity:.4;cursor:default}
  .costtrack{flex:1;font-size:13px;color:var(--muted)}
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:10px}
  .card{border:1px solid var(--line);border-radius:10px;padding:12px;background:var(--bg)}
  .card h3{margin:0 0 6px;font-size:14px;display:flex;justify-content:space-between;align-items:center}
  .card p{margin:4px 0;font-size:13px}
  .badge{font-size:11px;font-weight:650;padding:2px 8px;border-radius:20px;white-space:nowrap}
  .b-high,.b-escalate{background:rgba(209,69,59,.15);color:var(--bad)}
  .b-medium,.b-scheduled{background:rgba(196,127,22,.15);color:var(--warn)}
  .b-low,.b-immediate,.b-pass{background:rgba(26,157,99,.15);color:var(--good)}
  .b-hitl{background:rgba(59,110,245,.15);color:var(--accent)}
  .chip{display:inline-block;background:var(--chip);border-radius:6px;padding:1px 7px;margin:2px 3px 2px 0;font-size:12px}
  .chip.fail{background:rgba(209,69,59,.15);color:var(--bad)}
  .chip.ok{background:rgba(26,157,99,.15);color:var(--good)}
  ul{margin:6px 0;padding-left:18px} li{font-size:13px;margin:2px 0}
  table{width:100%;border-collapse:collapse;font-size:13px}
  th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}
  th{color:var(--muted);font-weight:600} td.num{text-align:right;font-variant-numeric:tabular-nums}
  .muted{color:var(--muted)} .mono{font-variant-numeric:tabular-nums}
  details{margin-top:6px} summary{cursor:pointer;font-size:12px;color:var(--accent)}
  .followup{border-left:3px solid var(--accent);padding-left:8px;margin-top:6px}
</style>
</head>
<body>
<h2 class="sr-only">Customer success AI operating system: an end-to-end workflow simulation with measured token costs.</h2>
<header>
  <h1>Customer Success Operating System — Simulation</h1>
  <div class="sub" id="subhead"></div>
</header>
<div class="kpis" id="kpis"></div>
<div class="wrap">
  <nav id="nav"></nav>
  <main>
    <div class="panel">
      <div class="steprow">
        <button id="prev">‹ Prev</button>
        <div class="costtrack" id="costtrack"></div>
        <button id="next">Next ›</button>
      </div>
      <div id="view"></div>
    </div>
  </main>
</div>

<script id="sim-data" type="application/json">/*DATA*/</script>
<script>
const D = JSON.parse(document.getElementById('sim-data').textContent);
const K = D.kpis, SL = D.stage_labels, ST = D.stages, STK = D.stage_tokens, SP = D.stage_projection;
const usd = (n,d=4)=>'$'+Number(n||0).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d});
const usd0 = n=>'$'+Math.round(n||0).toLocaleString('en-US');
const pct = n=>Math.round((n||0)*100)+'%';
const el = (h)=>{const t=document.createElement('template');t.innerHTML=h.trim();return t.content.firstChild;};

const STAGE_KEYS = ['stage1_monitor','stage2_prioritize','stage3_inbound','stage4_concierge','stage5_quality','stage6_intervention'];
const STEPS = ['overview',...STAGE_KEYS,'crm','approvals'];
let step = 0;

// ---- header + KPIs ----
document.getElementById('subhead').textContent =
  `Run ${D.run_id} · ${K.portfolio_demo} demo accounts (designed for ${K.portfolio_design}) · `+
  `${K.runs_measured} measured run(s) · data baked in — no server needed`;

const kpiDefs = [
  ['Measured cost / run', usd(K.avg_run_cost), `this run ${usd(K.run_cost)}`],
  ['Projected annual @750', usd0(K.projected_annual), `${pct(K.utilization)} of ${usd0(K.budget)} budget`],
  ['Accounts flagged', `${K.flagged}/${K.portfolio_demo+K.skipped>K.portfolio_demo?K.portfolio_demo:K.portfolio_demo}`, `${K.skipped} skipped by pre-filter (free)`],
  ['Cache read savings', pct(K.cache_savings), `${K.cache_read_tokens.toLocaleString()} cached tokens`],
  ['Tokens (in / out)', `${(K.input_tokens/1000).toFixed(1)}k / ${(K.output_tokens/1000).toFixed(1)}k`, 'measured from API usage'],
];
const kpiWrap = document.getElementById('kpis');
kpiDefs.forEach(([l,v,s],i)=>{
  const extra = i===1 ? `<div class="budgetbar"><i style="width:${Math.min(100,K.utilization*100)}%"></i></div>` : '';
  kpiWrap.appendChild(el(`<div class="kpi"><div class="v">${v}</div><div class="l">${l}</div><div class="l muted">${s}</div>${extra}</div>`));
});

// ---- nav ----
const navWrap = document.getElementById('nav');
const NAV_LABELS = {overview:'Overview',crm:'CRM Memory',approvals:'Approvals (HITL)'};
STEPS.forEach((s,i)=>{
  const label = NAV_LABELS[s] || SL[s];
  const cost = STK[s] ? usd(STK[s].cost) : '';
  const b = el(`<button data-i="${i}">${label}<div class="c">${cost}</div></button>`);
  b.onclick=()=>{step=i;render();};
  navWrap.appendChild(b);
});

// ---- cumulative cost through current stage ----
function cumulativeCost(){
  let c=0;
  for(let i=1;i<=step && i<=STAGE_KEYS.length;i++){const k=STEPS[i]; if(STK[k]) c+=STK[k].cost;}
  return c;
}

function tokline(key){
  const t = STK[key]; if(!t) return '';
  return `<p class="muted mono">${t.calls} call(s) · in ${t.input.toLocaleString()} · cache ${t.cache_read.toLocaleString()} · out ${t.output.toLocaleString()} · ${usd(t.cost)}`+
         (SP[key]?` · projected ${usd0(SP[key].annual_cost)}/yr (${SP[key].annual_calls.toLocaleString()} calls)`:'')+`</p>`;
}

// ---- views ----
function vOverview(){
  let rows = STAGE_KEYS.map(k=>{
    const t=STK[k]||{calls:0,input:0,cache_read:0,output:0,cost:0}; const p=SP[k]||{annual_cost:0,annual_calls:0};
    return `<tr><td>${SL[k]}</td><td class="num">${t.calls}</td><td class="num">${t.input.toLocaleString()}</td>
      <td class="num">${t.output.toLocaleString()}</td><td class="num">${usd(t.cost)}</td>
      <td class="num">${usd0(p.annual_cost)}</td></tr>`;}).join('');
  return `<h2>Overview — end-to-end run</h2>
    <div class="desc">Six workflow stages wrapped by CRM memory, context caching, and human-in-the-loop approvals. Token counts are measured from real API usage; annual figures project each stage to 750-account production volumes.</div>
    <table><thead><tr><th>Stage</th><th class="num">Calls</th><th class="num">In tok</th><th class="num">Out tok</th><th class="num">Run cost</th><th class="num">Proj/yr</th></tr></thead>
    <tbody>${rows}</tbody>
    <tfoot><tr><th>Total</th><th class="num"></th><th class="num">${K.input_tokens.toLocaleString()}</th>
      <th class="num">${K.output_tokens.toLocaleString()}</th><th class="num">${usd(K.run_cost)}</th>
      <th class="num">${usd0(K.projected_annual)}</th></tr></tfoot></table>
    <p class="desc" style="margin-top:14px">Pre-filter: <b>${K.flagged}</b> of ${K.flagged+K.skipped} accounts flagged for an LLM pass; <b>${K.skipped}</b> skipped at zero cost — the primary budget control at scale.</p>`;
}

function vStage1(){
  const d = ST.stage1_monitor||[];
  const cards = d.map(a=>`<div class="card"><h3>${a.account_id}<span class="badge b-${a.risk_level}">${a.risk_level} risk</span></h3>
    <p><b>Action:</b> ${a.recommended_action||''}</p>
    <details><summary>risk / opportunity detail</summary>
      <p class="muted">Risks: ${(a.risk_factors||[]).join('; ')||'—'}</p>
      <p class="muted">Opportunities: ${(a.opportunities||[]).join('; ')||'—'}</p>
      <p class="muted">Pre-filter: ${(a._prefilter_reasons||[]).join('; ')}</p>
      <p class="muted">confidence ${a.confidence}</p></details></div>`).join('');
  return `<h2>${SL.stage1_monitor}</h2><div class="desc">Haiku pass on each pre-filtered account, with relevant CRM history retrieved.</div>${tokline('stage1_monitor')}<div class="grid">${cards}</div>`;
}

function vStage2(){
  const d = ST.stage2_prioritize||{};
  const ranked = (d.ranked||[]).map((r,i)=>`<tr><td>${i+1}</td><td>${r.account_id}</td><td class="num">${(r.priority_score||0).toFixed(2)}</td><td>${r.reason||''}</td></tr>`).join('');
  const pats = (d.portfolio_patterns||[]).map(p=>`<li>${p}</li>`).join('');
  return `<h2>${SL.stage2_prioritize}</h2><div class="desc">Sonnet ranks where senior attention is needed and detects cross-account patterns.</div>${tokline('stage2_prioritize')}
    <table><thead><tr><th>#</th><th>Account</th><th class="num">Score</th><th>Why now</th></tr></thead><tbody>${ranked}</tbody></table>
    <h3 style="margin-top:14px">Portfolio patterns</h3><ul>${pats||'<li>—</li>'}</ul>`;
}

function vStage3(){
  const d = ST.stage3_inbound||[];
  const cards = d.map(t=>`<div class="card"><h3>${t.ticket_id} · ${t.account_id}
    <span class="badge b-${t.route}">${t.route}</span></h3>
    <p><span class="badge b-${(t.severity||'').toLowerCase()}">${t.severity}</span>
      ${t.needs_human_review?'<span class="badge b-hitl">needs review</span>':''}
      ${t.prior_resolution_used?'<span class="chip ok">CRM reuse</span>':''}</p>
    <p><b>Action:</b> ${t.drafted_action||''}</p>
    <p class="muted">${t.rationale||''}</p></div>`).join('');
  return `<h2>${SL.stage3_inbound}</h2><div class="desc">Haiku triage; Sonnet for High severity. Routes to immediate / scheduled / escalate, reuses prior CRM resolutions, gates customer-facing items.</div>${tokline('stage3_inbound')}<div class="grid">${cards}</div>`;
}

function vStage4(){
  const d = ST.stage4_concierge||[];
  const cards = d.map(c=>{const b=c.meeting_brief||{};
    return `<div class="card"><h3>${c.checkin_id} · ${c.account_id}<span class="badge b-hitl">review before send</span></h3>
    <p><b>Goals:</b> ${(b.goals||[]).join('; ')}</p>
    <p><b>Risks:</b> ${(b.risks||[]).join('; ')}</p>
    <p><b>Talking points:</b></p><ul>${(b.talking_points||[]).map(x=>`<li>${x}</li>`).join('')}</ul>
    <div class="followup"><b>Carried forward:</b> ${(b.follow_ups_carried_forward||[]).join('; ')||'—'}</div></div>`;}).join('');
  return `<h2>${SL.stage4_concierge}</h2><div class="desc">Proactively assembled before each scheduled check-in — pulls health, usage, open tickets, and prior-call commitments from CRM memory.</div>${tokline('stage4_concierge')}<div class="grid">${cards}</div>`;
}

function vStage5(){
  const d = ST.stage5_quality||[];
  const cards = d.map(o=>{const chips=(o.standards||[]).map(s=>`<span class="chip ${s.pass?'ok':'fail'}" title="${s.note||''}">${s.id} ${s.pass?'✓':'✗'}</span>`).join('');
    return `<div class="card"><h3>${o.output_id} · ${o.account_id}
      <span class="badge b-${o.overall_pass?'pass':'high'}">${o.overall_pass?'pass':'fail'}</span></h3>
      <p>${chips}</p>
      <p class="muted">Routing: ${o.correction_routing||'none'} ${o.needs_human_review?'· <span class="badge b-hitl">needs review</span>':''}</p></div>`;}).join('');
  return `<h2>${SL.stage5_quality}</h2><div class="desc">Scores each draft against its tagged quality standards; failed outputs route to correction and the human queue.</div>${tokline('stage5_quality')}<div class="grid">${cards}</div>`;
}

function vStage6(){
  const d = ST.stage6_intervention||{};
  if(!d || !d.segment) return `<h2>${SL.stage6_intervention}</h2><div class="desc">No declining segment this cycle.</div>`;
  return `<h2>${SL.stage6_intervention}</h2><div class="desc">Biweekly. Opus designs a corrective playbook for a declining segment with a measurable success metric.</div>${tokline('stage6_intervention')}
    <div class="card"><h3>${d.segment}<span class="badge b-hitl">sign-off required</span></h3>
    <p><b>Accounts:</b> ${(d.accounts||[]).join(', ')}</p>
    <p><b>Root cause:</b> ${d.root_cause||''}</p>
    <p><b>Playbook:</b></p><ul>${(d.playbook_steps||[]).map(s=>`<li>${s}</li>`).join('')}</ul>
    <p><b>Success metric:</b> ${d.success_metric||''}</p>
    <p><b>Measurement:</b> ${d.measurement_plan||''}</p></div>`;
}

function vCRM(){
  const log = D.crm_log||[];
  const reads = log.filter(x=>x.op!=='write_resolution').length;
  const writes = log.filter(x=>x.op==='write_resolution');
  const rows = log.slice().reverse().slice(0,40).map(x=>`<tr><td>${x.op}</td><td>${x.account_id||''}</td><td class="muted">${x.query||x.issue||''}</td></tr>`).join('');
  return `<h2>CRM Memory (L1)</h2><div class="desc">Simulated system-of-record. Stages retrieve relevant history and write resolutions back for continuity across runs.</div>
    <p><b>${reads}</b> reads · <b>${writes.length}</b> resolutions written back this run.</p>
    <table><thead><tr><th>Op</th><th>Account</th><th>Detail</th></tr></thead><tbody>${rows}</tbody></table>`;
}

function vApprovals(){
  const a = D.approvals||[];
  const rows = a.map(x=>`<tr><td>${x.ref_id}</td><td>${x.account_id}</td><td>${x.kind}</td><td class="muted">${x.reason}</td></tr>`).join('');
  return `<h2>Human-in-the-loop Queue (L3)</h2><div class="desc">Nothing customer-facing sends autonomously. These items are gated for human approval.</div>
    <p><b>${a.length}</b> items awaiting review.</p>
    <table><thead><tr><th>Ref</th><th>Account</th><th>Kind</th><th>Why gated</th></tr></thead><tbody>${rows}</tbody></table>`;
}

const VIEWS = {overview:vOverview,stage1_monitor:vStage1,stage2_prioritize:vStage2,
  stage3_inbound:vStage3,stage4_concierge:vStage4,stage5_quality:vStage5,
  stage6_intervention:vStage6,crm:vCRM,approvals:vApprovals};

function render(){
  const key = STEPS[step];
  document.getElementById('view').innerHTML = VIEWS[key]();
  [...navWrap.children].forEach((b,i)=>b.classList.toggle('active',i===step));
  document.getElementById('prev').disabled = step===0;
  document.getElementById('next').disabled = step===STEPS.length-1;
  const cum = cumulativeCost();
  document.getElementById('costtrack').innerHTML =
    `Cumulative measured cost through this stage: <b class="mono">${usd(cum)}</b> of ${usd(K.run_cost)} total run`;
}
document.getElementById('prev').onclick=()=>{if(step>0){step--;render();}};
document.getElementById('next').onclick=()=>{if(step<STEPS.length-1){step++;render();}};
render();
</script>
</body>
</html>
"""
