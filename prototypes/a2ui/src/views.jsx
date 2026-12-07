import React,{useState} from 'react';

export function ResearchPlan({plan,onConfirm}){
  const [limit,setLimit]=useState(plan.candidateLimit);
  const [confirmed,setConfirmed]=useState(false);
  const [status,setStatus]=useState('');
  const [busy,setBusy]=useState(false);
  async function submit(e){
    e.preventDefault();if(busy||!confirmed)return;setBusy(true);
    try{const result=await onConfirm(limit);setStatus(result.accepted?'Draft confirmed. No research started.':'Draft rejected or stale. Reopen the plan.');}
    catch{setStatus('Confirmation unavailable. No research started.');}
    finally{setBusy(false);}
  }
  return <form onSubmit={submit} className="panel">
    <h2>Research plan</h2>
    <dl><dt>Industry</dt><dd>{plan.industry}</dd><dt>Geography</dt><dd>{plan.geography}</dd><dt>Research skill</dt><dd>{plan.skill}</dd><dt>Approved source</dt><dd>{plan.source}</dd><dt>Provider</dt><dd>{plan.provider}</dd><dt>Request cap</dt><dd>{plan.requestLimit}</dd><dt>Effective constraints</dt><dd>{plan.constraints}</dd></dl>
    <label>Candidate limit <select value={limit} onChange={e=>{setLimit(Number(e.target.value));setConfirmed(false);}}>{[1,2,3].map(n=><option key={n}>{n}</option>)}</select></label>
    <p>Preview: up to {limit} synthetic candidates, 0 external requests.</p>
    <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> Confirm this draft only</label>
    <button disabled={!confirmed||busy||status.startsWith('Draft confirmed')}>Confirm draft</button>
    <p role="status">{status}</p>
  </form>;
}
export function LeadComparison({records}){
  return <section className="panel"><h2>Lead comparison</h2><p>Stored fictional records. Unknown is not zero; fit is not purchase probability.</p>
    <div className="comparison">{records.map(r=><article key={r.id}><h3>{r.name}</h3><dl><dt>Identity reference</dt><dd>{r.id}</dd><dt>Website health</dt><dd>{r.health}</dd><dt>Opportunity fit</dt><dd>{r.fit}</dd><dt>Evidence confidence</dt><dd>{r.confidence}</dd><dt>Public business contact</dt><dd>{r.contact}</dd><dt>Unknowns</dt><dd>{r.unknown}</dd><dt>Evidence</dt><dd>{r.evidence.id} · {r.evidence.text}</dd></dl></article>)}</div>
  </section>;
}
export function StaticView({view,onConfirm}){return view.scenario==='plan'?<ResearchPlan plan={view.plan} onConfirm={onConfirm}/>:<LeadComparison records={view.records}/>;}
