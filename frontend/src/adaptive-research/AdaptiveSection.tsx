import {useEffect,useId,useRef,useState} from 'react';
import {getAudits,type Audit} from '../http-audit/api';
import {eventTypes,eventsPath,runEvent,terminalStatuses,type RunEvent} from '../durable-run/api';
import {providers,listDrafts,listRuns,saveDraft,startRun,cancelRun,getRun,type Draft,type Run,type Provider} from './api';

const label=(s:string)=>s.replaceAll('_',' ');
export function AdaptiveSection({companyId,initialRunId}:{companyId:string;initialRunId?:string}){
  const auditControlId=useId();
  const providerControlId=useId();
  const [audits,setAudits]=useState<Audit[]>([]);
  const [eligible,setEligible]=useState(false);
  const [drafts,setDrafts]=useState<Draft[]>([]);
  const [runs,setRuns]=useState<Run[]>([]);
  const [auditId,setAuditId]=useState('');
  const [provider,setProvider]=useState<Provider>('ollama');
  const [models,setModels]=useState(4);
  const [tools,setTools]=useState(2);
  const [draftId,setDraftId]=useState('');
  const [runId,setRunId]=useState('');
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [retry,setRetry]=useState(0);
  const [events,setEvents]=useState<RunEvent[]>([]);
  const [stream,setStream]=useState('idle');
  const request=useRef<string|null>(null);
  const mutation=useRef<AbortController|null>(null);
  const selected=drafts.find(d=>d.id===draftId);
  const run=runs.find(r=>r.id===runId);
  const selectedAudit=audits.find(a=>a.id===run?.config.audit_id);
  useEffect(()=>{
    const c=new AbortController();setLoading(true);setError('');
    Promise.all([getAudits(companyId,0,c.signal),listDrafts(companyId,c.signal),listRuns(companyId,c.signal),initialRunId?getRun(companyId,initialRunId,c.signal):Promise.resolve(null)])
      .then(([page,d,r,target])=>{if(c.signal.aborted)return;setAudits(page.items);setEligible(page.eligibility.status==='supported_fixture');
        setDrafts(d);setRuns(target?[target,...r.filter(x=>x.id!==target.id)]:r);
        if(target){setDraftId(target.draft_id);setRunId(target.id);}setLoading(false);})
      .catch(()=>{if(!c.signal.aborted){setError('Investigation history could not be validated.');setLoading(false);}});
    return ()=>c.abort();
  },[companyId,retry,initialRunId]);
  useEffect(()=>()=>mutation.current?.abort(),[]);
  useEffect(()=>{
    setEvents([]);setStream('idle');
    if(!runId)return;
    const c=new AbortController();
    let latest=0;
    setStream('connecting');
    const source=new EventSource(eventsPath(runId,0));
    const refresh=()=>{void getRun(companyId,runId,c.signal).then(r=>{
      if(!c.signal.aborted)setRuns(previous=>{const old=previous.find(x=>x.id===r.id);return old&&old.last_sequence>r.last_sequence?previous:[r,...previous.filter(x=>x.id!==r.id)];});
    }).catch(()=>{if(!c.signal.aborted)setError('Could not refresh persisted run.');});};
    const handle=(event:MessageEvent<string>)=>{
      let v:unknown;try{v=JSON.parse(event.data);}catch{return;}
      if(!runEvent(v)||v.sequence<=latest)return;
      latest=v.sequence;setEvents(previous=>[...previous,v]);setStream('live');
      if(v.event_type==='CHECKPOINT_SAVED'||v.event_type==='RUN_CANCELLING'||v.event_type==='RUN_TERMINATED')refresh();
    };
    eventTypes.forEach(t=>source.addEventListener(t,handle as EventListener));
    source.addEventListener('end',()=>{source.close();setStream('ended');refresh();});
    source.onerror=()=>setStream('reconnecting');
    return ()=>{c.abort();source.close();};
  },[companyId,runId]);
  function select(d:Draft){setDraftId(d.id);setRunId('');setConfirmed(false);request.current=null;}
  async function mutate(fn:(signal:AbortSignal)=>Promise<void>){
    if(mutation.current)return;
    const c=new AbortController();mutation.current=c;setBusy(true);setError('');setNotice('');
    try{await fn(c.signal);}catch{if(!c.signal.aborted)setError('Request rejected or unavailable. Retry safely.');}
    finally{if(!c.signal.aborted){mutation.current=null;setBusy(false);}}
  }
  const save=()=>mutate(async signal=>{
    const d=await saveDraft(companyId,auditId,provider,models,tools,signal);
    if(signal.aborted)return;
    setDrafts(previous=>[d,...previous.filter(x=>x.id!==d.id)]);select(d);
    setNotice('Draft saved. No investigation has started.');
  });
  const start=()=>{if(!selected||!confirmed)return;void mutate(async signal=>{
    request.current??=crypto.randomUUID();
    const r=await startRun(companyId,selected.id,request.current,signal);
    if(signal.aborted)return;
    request.current=null;setConfirmed(false);setRuns(previous=>[r,...previous.filter(x=>x.id!==r.id)]);
    setRunId(r.id);setNotice('Run queued for the independent local worker.');
  });};
  const cancel=()=>{if(!run)return;void mutate(async signal=>{
    const r=await cancelRun(companyId,run.id,signal);
    if(!signal.aborted){setRuns(previous=>[r,...previous.filter(x=>x.id!==r.id)]);setNotice('Stop requested.');}
  });};
  return <section aria-label="Adaptive investigation" aria-busy={busy||loading}>
    <h3>Adaptive company investigation</h3>
    <p>Restricted synthetic replay of one stored HTTP audit. Both provider options use native mock responses; no live model, paid calls, website fetch, or qualification is authorized.</p>
    {loading&&<p role="status">Loading stored evidence and runs…</p>}
    {error&&<><p role="alert">{error}</p><button className="secondary" disabled={busy} onClick={()=>setRetry(x=>x+1)}>Retry investigation history</button></>}
    {!loading&&<>
      {!eligible&&<p className="notice">Only the eligible fictional target supports investigation.</p>}
      {eligible&&<div className="evidence profile-source">
        <h4>Save an investigation draft</h4>
        {!audits.length&&<p>Run a synthetic HTTP audit in the Audit tab first.</p>}
        <p><label htmlFor={auditControlId}>Stored audit</label> <select id={auditControlId} value={auditId} disabled={busy} onChange={e=>setAuditId(e.target.value)}>
          <option value="">Select a stored audit</option>{audits.map(a=><option key={a.id} value={a.id}>{a.fixture} · {a.completed_at}</option>)}
        </select></p>
        <p><label htmlFor={providerControlId}>Mock provider</label> <select id={providerControlId} value={provider} disabled={busy} onChange={e=>{const p=providers.find(v=>v===e.target.value);if(p)setProvider(p);}}>
          {providers.map(p=><option key={p} value={p}>{p}</option>)}</select></p>
        <p><label>Model decision limit (0–8) <input type="number" min={0} max={8} value={models} disabled={busy}
          onChange={e=>setModels(Math.max(0,Math.min(8,Math.trunc(Number(e.target.value)||0))))}/></label></p>
        <p><label>Evidence lookup limit (0–12) <input type="number" min={0} max={12} value={tools} disabled={busy}
          onChange={e=>setTools(Math.max(0,Math.min(12,Math.trunc(Number(e.target.value)||0))))}/></label></p>
        <button disabled={busy||!auditId} onClick={()=>void save()}>Save investigation draft</button>
      </div>}
      {notice&&<p role="status">{notice}</p>}
      <h4>Saved investigation drafts</h4>
      {!drafts.length?<p>No stored investigation drafts.</p>:<ul className="profile-observations">{drafts.map(d=><li key={d.id}>
        <button className="secondary" aria-pressed={draftId===d.id} disabled={busy} onClick={()=>select(d)}>{d.config.model_id} · {d.config.audit_id}</button>
        <span>{d.config.limits.model_decisions} model decisions · {d.config.limits.tool_calls} lookups · 0 HTTP requests</span>
      </li>)}</ul>}
      {selected&&<div className="evidence profile-source">
        <p>Frozen model: {selected.config.model_id}. {selected.config.scope.length} scoped observations. Native mock preflight: structured output and tool calling supported in fixtures only.</p>
        <p><label><input type="checkbox" checked={confirmed} disabled={busy} onChange={e=>setConfirmed(e.target.checked)}/> Confirm mock investigation</label></p>
        <button disabled={busy||!confirmed||!eligible} onClick={start}>Start investigation</button>
        <ul className="profile-observations">{runs.filter(r=>r.draft_id===selected.id).map(r=><li key={r.id}>
          <button className="secondary" aria-pressed={runId===r.id} onClick={()=>setRunId(r.id)} disabled={busy}>{label(r.status)} · attempt {r.job.attempt}</button>
          <span>{r.id} · {r.stop_reason??'No stop reason yet'}</span>
        </li>)}</ul>
      </div>}
      {run&&<div className="evidence profile-source">
        <h4>Investigation trace</h4><p>Run {run.id}</p>
        <dl><dt>Status</dt><dd>{label(run.status)}</dd><dt>Stop reason</dt><dd>{run.stop_reason??'Not recorded'}</dd>
          <dt>Attempted budget</dt><dd>{run.budget.model_decisions}/{run.config.limits.model_decisions} model · {run.budget.tool_calls}/{run.config.limits.tool_calls} tool · 0 HTTP</dd>
          <dt>Provider</dt><dd>{run.config.model_id} (mocked)</dd></dl>
        {run.status==='queued'&&<p>Queued. Start the independent local worker to execute.</p>}
        {!terminalStatuses.has(run.status)&&run.status!=='cancelling'&&<button disabled={busy} onClick={cancel}>Stop investigation</button>}
        {run.job.result&&<><h4>Stored result</h4>
          <p>{label(run.job.result.adaptive_status)} · {label(run.job.result.reason)}. Not a verified real-world lead.</p>
          <p>Model calls: {run.job.result.model_usage.attempted} attempted · {run.job.result.model_usage.confirmed} usage-confirmed · {run.job.result.model_usage.ambiguous} ambiguous usage.</p>
          <p>Mock token counters: {run.job.result.model_usage.input_tokens} input · {run.job.result.model_usage.output_tokens} output (no real inference).</p>
          <p>Tool calls: {run.job.result.tool_usage.attempted} attempted · {run.job.result.tool_usage.confirmed} confirmed · {run.job.result.tool_usage.ambiguous} ambiguous.</p>
          <p>Adaptive findings: {run.job.result.findings.length} · Deterministic measured findings: {run.job.result.baseline_findings.length}. Mock comparison, not model quality.</p>
          <p>Baseline: {run.job.result.comparison.rule_version} · 0 model decisions · 0 tool calls · 0 HTTP requests. Omitted by adaptive run: {run.job.result.comparison.omitted_by_model.length} · additional: {run.job.result.comparison.additional_by_model.length}.</p>
          <ul className="profile-observations">{run.job.result.findings.map(id=><li key={id}>
            <strong>{selectedAudit?.observations.find(e=>e.evidence_id===id)?.check_id??'Stored finding'}</strong>
            <span>{id}</span><p>{selectedAudit?.observations.find(e=>e.evidence_id===id)?.excerpt??'Inspect the selected audit for provenance.'}</p>
            <p>{selectedAudit?.observations.find(e=>e.evidence_id===id)?.source_url??''}</p>
            <p>{selectedAudit?.observations.find(e=>e.evidence_id===id)?.limitation??''}</p>
          </li>)}</ul>
          <p>Unknown or unmeasured: {run.job.result.unknowns.length} · Unobserved: {run.job.result.unobserved.length}</p>
          {run.job.result.unknowns.length>0&&<details><summary>Unknown evidence references</summary><ul>{run.job.result.unknowns.map(id=><li key={id}>{id}</li>)}</ul></details>}
        </>}
        <p role="status">Event stream: {stream}.</p>
        <ol className="profile-observations">{events.map(e=><li key={e.event_id}><strong>{label(e.event_type)}</strong>
          <span>Sequence {e.sequence} · attempt {e.attempt??'—'}</span>
          {typeof e.payload.reason==='string'&&<span>{e.payload.reason}</span>}
          {typeof e.payload.phase==='string'&&<span>Phase: {e.payload.phase}</span>}
          {typeof e.payload.action_id==='string'&&<span>{e.payload.action_id}</span>}
        </li>)}</ol>
      </div>}
    </>}
  </section>;
}
