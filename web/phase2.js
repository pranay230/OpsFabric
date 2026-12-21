/* Stateful product flows added after the original prototype UI. */
const _renderBase = render;
render = async function(){
  await _renderBase();
  if(state.route==='integrations'){
    document.querySelectorAll('#page tbody tr').forEach(row=>{
      const instance=state.integrations.find(i=>row.querySelector('[data-delete]')?.dataset.delete===i.id);
      if(instance&&['prometheus','victoriametrics'].includes(instance.kind)&&instance.endpoint){const td=row.lastElementChild;const b=document.createElement('button');b.className='row-actions';b.textContent='Test connection';b.dataset.validate=instance.id;td.prepend(b);}
    });
  }
  if(state.route==='alerts'){
    document.querySelectorAll('#page [data-alert]').forEach(base=>{
      const a=state.alerts.find(x=>x.id===base.dataset.alert);
      if(a&&a.status==='firing'){const b=document.createElement('button');b.className='row-actions';b.textContent='Acknowledge';b.dataset.alertAction=a.id;b.dataset.nextStatus='acknowledged';base.parentElement.prepend(b);}
    });
  }
};
const _renderEnhanced = render;

async function renderAutomation(){
  const d=await api('/workflows');
  const runs=d.runs.map(r=>`<tr><td class="primary-text">${esc(r.id)}</td><td>${esc(r.workflow_id)}</td><td><span class="status-chip ${r.status==='pending_approval'?'Investigating':''}">${esc(r.status)}</span></td><td>${esc(r.requested_by)}</td><td>${r.status==='pending_approval'?`<button class="link-btn" data-approve="${r.id}">Approve request</button>`:'No runner'}</td></tr>`).join('');
  return `${heading('SAFE OPERATIONS','Automation & remediation','Configure workflows, make approval explicit and inspect every request.',`<button class="btn primary" data-modal="workflow">＋ &nbsp;Create workflow</button>`)}${banner()}<div class="demo-banner"><span class="demo-mark">!</span><span><strong>No execution runner is configured.</strong> Requests and approvals are recorded, but actions cannot execute in this build.</span></div><section class="card"><div class="card-head"><span class="card-title">Configured workflows</span><span class="card-sub">${d.items.length} workflows</span></div>${d.items.length?`<table class="table"><thead><tr><th>NAME</th><th>TRIGGER</th><th>ACTION / TARGET</th><th>APPROVAL</th><th>STATE</th><th></th></tr></thead><tbody>${d.items.map(w=>`<tr><td class="primary-text">${esc(w.name)}</td><td>${esc(w.trigger)}</td><td>${esc(w.action)} · ${esc(w.target)}</td><td>Required</td><td><span class="status-chip">${w.enabled?'Enabled':'Disabled'}</span></td><td><button class="link-btn" data-enable="${w.id}" data-enabled="${w.enabled}">${w.enabled?'Disable':'Enable'}</button> ${w.enabled?`<button class="link-btn" data-run="${w.id}">Request run</button>`:''}</td></tr>`).join('')}</tbody></table>`:'<div class="empty"><strong>No workflows configured</strong>Create a workflow definition. It remains disabled until explicitly enabled.</div>'}</section><section class="card" style="margin-top:13px"><div class="card-head"><span class="card-title">Execution requests and audit trail</span></div>${runs?`<table class="table"><thead><tr><th>RUN</th><th>WORKFLOW</th><th>STATUS</th><th>REQUESTED BY</th><th>GOVERNANCE</th></tr></thead><tbody>${runs}</tbody></table>`:'<div class="empty">No workflow runs requested.</div>'}</section>`;
}
async function renderSloLive(){
  const d=await api('/slo');
  return `${heading('RELIABILITY MANAGEMENT','SLOs & error budgets','Configure objectives and inspect measurement coverage.',`<button class="btn primary" data-modal="slo">＋ &nbsp;Define SLO</button>`)}${banner()}<div class="demo-banner"><span class="demo-mark">i</span><span>Configured objectives show <strong>no measurement</strong> until a metrics source and query are wired. Sample cards remain labeled demo data.</span></div><div class="slo-grid">${d.items.map(x=>`<article class="slo-card"><div style="display:flex;justify-content:space-between"><div><h3>${esc(x.service)}</h3><small>${esc(x.name||'Availability')} · ${esc(x.window_days||30)} day window</small></div><span class="status-chip">${esc(x.state)}</span></div><div class="slo-current">${esc(x.current)}</div><div class="slo-target">Objective ${esc(x.target)}</div><div class="progress"><i style="width:0%"></i></div><div class="progress-label"><span>Error budget</span><strong>${esc(x.budget)}</strong></div></article>`).join('')}</div>`;
}
async function renderRcaLive(){
  const list=await api('/incidents');const incident=list.items.find(x=>!String(x.id).includes('247')&&!String(x.id).includes('248'))||list.items.find(x=>x.id.startsWith('INC-'));
  if(!incident)return `${heading('INCIDENT INVESTIGATION','AI root cause analysis','Evidence-backed investigation workspace.')}${banner()}<div class="empty">Create a live incident to start an investigation.</div>`;
  let d;try{d=await api('/incidents/'+incident.id+'/rca')}catch{return rca()}
  const items=d.evidence.map(x=>`<div class="evidence-item"><span class="evidence-dot">•</span><div><strong>${esc(x.name)} · ${esc(x.severity)}</strong><small>${esc(x.source)} · ${esc(x.starts_at)} · ${esc(x.summary)}</small></div></div>`).join('');
  return `${heading('INCIDENT INVESTIGATION','AI root cause analysis','Review retrieved evidence. Correlation is not proof of causality.',`<button class="btn" data-go="incidents">Open incidents</button>`)}${d.mode==='live'?`<div class="demo-banner"><span class="demo-mark">i</span><span>Evidence is from stored live alert records. The hypothesis is a correlation summary, not an AI-confirmed cause.</span></div>`:banner()}<div class="card"><div class="card-head"><span class="card-title">${esc(d.incident.id)} · ${esc(d.incident.service)}</span><span class="status-chip Investigating">${esc(d.incident.status)}</span></div><div style="padding:17px"><div class="eyebrow">POTENTIAL EXPLANATION · ${esc(d.confidence.toUpperCase())} CONFIDENCE</div><p style="font-size:12px;color:#c3ced7;line-height:1.7">${esc(d.hypothesis)}</p><div class="eyebrow" style="margin-top:19px">SUPPORTING SIGNALS · ${d.evidence.length}</div>${items||'<div class="empty">No live alert evidence for this service. Connect a source and ingest signals before drawing conclusions.</div>'}</div></div>`;
}
async function renderTopologySafe(){
  const d=await api('/topology');
  const edges=d.edges.map(([a,b])=>{const A=d.nodes.find(n=>n.id===a),B=d.nodes.find(n=>n.id===b);if(!A||!B)return '';return `<line class="topology-edge ${A.state==='critical'||B.state==='critical'?'hot':''}" x1="${Number(A.x)+120}" y1="${Number(A.y)+36}" x2="${Number(B.x)}" y2="${Number(B.y)+36}"/>`}).join('');
  const nodes=d.nodes.map(n=>`<g class="topology-node ${esc(n.state)}" transform="translate(${Number(n.x)||0},${Number(n.y)||0})"><rect width="145" height="72"/><circle class="node-dot" cx="14" cy="19" r="4"/><text x="25" y="23">${esc(n.label)}</text><text class="node-meta" x="13" y="49">${esc(n.type)} · ${esc(n.state)}</text></g>`).join('');
  return `${heading('DEPENDENCY GRAPH','Service topology','Explore relationships and understand the potential blast radius.',`<button class="btn" data-go="integrations">Connect discovery source</button>`)}${d.mode==='demo'?banner():''}<section class="card"><div class="card-head"><span class="card-title">${d.mode==='demo'?'Illustrative dependencies':'Manual service dependencies'}</span><span class="card-sub">${d.nodes.length} nodes · ${d.edges.length} edges</span></div><div class="topology"><svg viewBox="0 0 800 420" preserveAspectRatio="xMidYMid meet"><defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0 0L7 3.5L0 7" fill="none" stroke="#506372"/></marker></defs>${edges}${nodes}</svg></div></section><p style="font-size:9px;color:#788797">${d.mode==='demo'?'Sample topology; connect discovery sources for live relationships.':'Manually configured relationships. Automated discovery is not configured.'}</p>`;
}
async function renderAlertsCorrelated(){
  const [d,alertsData]=await Promise.all([api('/alerts/correlations'),api('/alerts')]);state.alerts=alertsData.items;
  const groups=d.items.filter(g=>g.alerts.length>1);
  const old=alerts().replace(/<button class="row-actions" data-alert="([^"]+)">⋯<\/button>/g,(_,id)=>{const a=state.alerts.find(x=>x.id===id);return d.mode==='live'&&a?.status==='firing'?`<button class="row-actions" data-alert-action="${id}" data-next-status="acknowledged">Acknowledge</button>`:'<span></span>'});
  return old+`<section class="card" style="margin-top:13px"><div class="card-head"><span class="card-title">Correlation groups</span><span class="card-sub">Rule-explained · ${d.mode}</span></div>${groups.length?groups.map(g=>`<div class="incident-line" style="padding:12px 15px"><span class="sev warning">⌘</span><div class="incident-copy"><strong>${esc(g.service)} · ${g.alerts.length} related alerts</strong><small>${esc(g.explanation)} Rules: ${g.rules.join(', ')}</small></div><button class="link-btn" data-create-incident="${g.alerts.map(a=>a.id).join(',')}">Create incident</button></div>`).join(''):'<div class="empty">No related live alerts meet the current correlation rules.</div>'}</section>`;
}
const _modalBase=modal;
modal=function(type,kind){
  if(type==='workflow'){$('#modal-content').innerHTML=`<h2>Create remediation workflow</h2><p>Workflow requests require approval. No execution runner is configured, so actions will not execute.</p><form id="workflow-form"><label class="form-label">Name</label><input class="field" name="name" required><label class="form-label">Trigger</label><input class="field" name="trigger" placeholder="e.g. pod CrashLoopBackOff" required><label class="form-label">Suggested action</label><input class="field" name="action" placeholder="e.g. collect pod diagnostics" required><label class="form-label">Target</label><input class="field" name="target" placeholder="service or resource" required><div class="form-actions"><button type="button" class="btn" data-close>Cancel</button><button class="btn primary">Save disabled workflow</button></div></form>`;$('#modal').classList.remove('hidden');return}
  if(type==='slo'){$('#modal-content').innerHTML=`<h2>Define service objective</h2><p>Objective configuration is saved. Measurement remains unavailable until a metrics query is mapped.</p><form id="slo-form"><label class="form-label">Service</label><input class="field" name="service" required><label class="form-label">Objective name</label><input class="field" name="name" value="Availability" required><label class="form-label">Metric</label><select class="field" name="metric"><option value="availability">Availability (%)</option><option value="latency_ms">Latency (milliseconds)</option></select><label class="form-label">Target</label><input class="field" name="target" type="number" step="0.001" min="0.001" required><label class="form-label">Window (days)</label><input class="field" name="window_days" type="number" min="1" max="90" value="30"><div class="form-actions"><button type="button" class="btn" data-close>Cancel</button><button class="btn primary">Save objective</button></div></form>`;$('#modal').classList.remove('hidden');return}
  _modalBase(type,kind);
};

render=function(){
  if(state.route==='automation'){nav();$('#page-name').textContent='Automation';$('#page').innerHTML='<div class="empty">Loading workflows…</div>';renderAutomation().then(x=>$('#page').innerHTML=x).catch(e=>$('#page').innerHTML=`<div class="empty">${esc(e.message)}</div>`);return}
  if(state.route==='slo'){nav();$('#page-name').textContent='SLO & reliability';$('#page').innerHTML='<div class="empty">Loading objectives…</div>';renderSloLive().then(x=>$('#page').innerHTML=x).catch(e=>$('#page').innerHTML=`<div class="empty">${esc(e.message)}</div>`);return}
  if(state.route==='rca'){nav();$('#page-name').textContent='AI RCA';$('#page').innerHTML='<div class="empty">Retrieving incident evidence…</div>';renderRcaLive().then(x=>$('#page').innerHTML=x).catch(e=>$('#page').innerHTML=`<div class="empty">${esc(e.message)}</div>`);return}
  if(state.route==='topology'){nav();$('#page-name').textContent='Service topology';$('#page').innerHTML='<div class="empty">Loading topology…</div>';renderTopologySafe().then(x=>$('#page').innerHTML=x).catch(e=>$('#page').innerHTML=`<div class="empty">${esc(e.message)}</div>`);return}
  if(state.route==='alerts'){nav();$('#page-name').textContent='Alerts';$('#page').innerHTML='<div class="empty">Loading alerts…</div>';renderAlertsCorrelated().then(x=>$('#page').innerHTML=x).catch(e=>$('#page').innerHTML=`<div class="empty">${esc(e.message)}</div>`);return}
  return _renderEnhanced();
};

document.addEventListener('click',async e=>{
  const ack=e.target.closest('[data-alert-action]');
  if(ack){try{await api('/alerts/'+ack.dataset.alertAction,{method:'PATCH',body:JSON.stringify({status:ack.dataset.nextStatus})});await render();toast('Alert acknowledged')}catch(err){toast(err.message,true)}return}
  const create=e.target.closest('[data-create-incident]');
  if(create){try{const d=await api('/incidents/from-alerts',{method:'POST',body:JSON.stringify({alert_ids:create.dataset.createIncident.split(',')})});await load();go('incidents');toast('Incident '+d.id+' created from related alerts')}catch(err){toast(err.message,true)}return}
  const validate=e.target.closest('[data-validate]');
  if(validate){validate.disabled=true;try{const d=await api('/integrations/'+validate.dataset.validate+'/validate',{method:'POST',body:'{}'});toast(d.message||'Connection validated');await load();render()}catch(err){toast(err.message,true);await load();render()}return}
  const enable=e.target.closest('[data-enable]');
  if(enable){try{await api('/workflows/'+enable.dataset.enable,{method:'PATCH',body:JSON.stringify({enabled:enable.dataset.enabled!=='true'})});render();toast('Workflow state updated')}catch(err){toast(err.message,true)}return}
  const run=e.target.closest('[data-run]');
  if(run){try{const d=await api('/workflows/'+run.dataset.run+'/runs',{method:'POST',body:'{}'});render();toast(d.message||'Run request recorded')}catch(err){toast(err.message,true)}return}
  const approve=e.target.closest('[data-approve]');
  if(approve){try{const d=await api('/workflow-runs/'+approve.dataset.approve+'/approve',{method:'POST',body:'{}'});render();toast(d.message)}catch(err){toast(err.message,true)}return}
},true);

document.addEventListener('submit',async e=>{
  const f=e.target;
  if(f.id==='workflow-form'||f.id==='slo-form'){
    e.preventDefault();e.stopImmediatePropagation();const kind=f.id==='workflow-form'?'workflows':'slo';
    try{const d=await api('/'+kind,{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(f)))});$('#modal').classList.add('hidden');render();toast(d.status==='configured_no_measurements'?'Objective saved; measurements are not mapped yet.':'Workflow saved disabled for safety.')}catch(err){toast(err.message,true)}
  }
},true);
