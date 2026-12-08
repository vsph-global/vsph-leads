import {useCallback,useEffect,useRef,useState} from 'react';
import {fixtures,getAudits,type Fixture} from '../http-audit/api';
import {cancelRun,eventsPath,eventTypes,listDrafts,listRuns,getRun,runEvent,runStatuses,saveDraft,startRun,terminalStatuses,type Draft,type Run,type RunEvent,type RunStatus} from './api';

const payloadKeys = ['status','stop_reason','reason','audit_status','audit_id','audit_request_id','handler','code'] as const;
const shown = (event:RunEvent) => payloadKeys.flatMap(key=>key in event.payload?[key+'='+String(event.payload[key])]:[]).join(' · ');
const label = (value:string) => value.replaceAll('_',' ');
const statusFrom = (event:RunEvent):RunStatus|null => event.event_type==='RUN_QUEUED'?'queued'
  :event.event_type==='RUN_STARTED'||event.event_type==='RECOVERY_STARTED'?'running'
  :event.event_type==='RUN_RECOVERABLE'?'recoverable':event.event_type==='RUN_CANCELLING'?'cancelling'
  :event.event_type==='RUN_TERMINATED'&&typeof event.payload.status==='string'
    ? runStatuses.find(s=>s===event.payload.status)??null:null;

export function DurableRunSection({companyId,initialRunId}:{companyId:string;initialRunId?:string}) {
  const [drafts,setDrafts]=useState<Draft[]>([]);
  const [runs,setRuns]=useState<Run[]>([]);
  const [eligible,setEligible]=useState(false);
  const [reason,setReason]=useState('Checking stored target eligibility…');
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [fixture,setFixture]=useState<Fixture>('healthy');
  const [requestLimit,setRequestLimit]=useState(8);
  const [draftId,setDraftId]=useState('');
  const [runId,setRunId]=useState('');
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [events,setEvents]=useState<RunEvent[]>([]);
  const [stream,setStream]=useState<'idle'|'connecting'|'live'|'reconnecting'|'ended'>('idle');
  const [attempt,setAttempt]=useState(0);
  const request=useRef<string|null>(null);
  const mutation=useRef<AbortController|null>(null);

  const load=useCallback((signal:AbortSignal)=>Promise.all([
    listDrafts(companyId,signal),listRuns(companyId,signal),getAudits(companyId,0,signal),
    initialRunId?getRun(companyId,initialRunId,signal):Promise.resolve(null)]), [companyId,initialRunId]);

  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setError('');
    load(controller.signal).then(([saved,history,page,target])=>{
      if(controller.signal.aborted)return;
      setDrafts(saved);setRuns(target?[target,...history.filter(r=>r.id!==target.id)]:history);
      if(target){setDraftId(target.draft_id);setRunId(target.id);}
      setEligible(page.eligibility.status==='supported_fixture');
      setReason(page.eligibility.reason);
      setLoading(false);
    }).catch(()=>{
      if(controller.signal.aborted)return;
      setError('Saved drafts and runs could not be loaded or validated.');setLoading(false);
    });
    return ()=>controller.abort();
  },[load,attempt]);
  useEffect(()=>()=>mutation.current?.abort(),[]);

  const selectedDraft=drafts.find(d=>d.id===draftId)??null;
  const selectedRun=runs.find(r=>r.id===runId)??null;
  const draftRuns=selectedDraft?runs.filter(r=>r.draft_id===selectedDraft.id):[];

  const replaceRun=useCallback((run:Run)=>setRuns(previous=>[run,...previous.filter(r=>r.id!==run.id)]),[]);
  const refreshRuns=useCallback(async()=>{
    const controller=new AbortController();
    try{const rows=await listRuns(companyId,controller.signal);
      const target=runId?await getRun(companyId,runId,controller.signal):null;
      setRuns(target?[target,...rows.filter(r=>r.id!==target.id)]:rows);}catch{/* keep the last persisted state */}}
  ,[companyId,runId]);

  useEffect(()=>{
    setEvents([]);setStream('idle');
    if(!runId)return;
    setStream('connecting');
    const source=new EventSource(eventsPath(runId,0));
    const handle=(event:MessageEvent<string>)=>{
      let value:unknown;
      try{value=JSON.parse(event.data);}catch{return;}
      if(!runEvent(value))return;
      setStream('live');
      setEvents(previous=>[...previous.filter(e=>e.sequence!==value.sequence),value].sort((a,b)=>a.sequence-b.sequence));
      const status=statusFrom(value);
      if(status)setRuns(previous=>previous.map(r=>r.id===runId?{...r,status,
        stop_reason:typeof value.payload.stop_reason==='string'?value.payload.stop_reason:r.stop_reason}:r));
    };
    eventTypes.forEach(type=>source.addEventListener(type,handle as EventListener));
    const end=()=>{source.close();setStream('ended');void refreshRuns();};
    source.addEventListener('end',end);
    source.onerror=()=>setStream('reconnecting');
    return ()=>{eventTypes.forEach(type=>source.removeEventListener(type,handle as EventListener));source.close();};
  },[runId,refreshRuns]);

  function chooseDraft(draft:Draft){
    setDraftId(draft.id);setRunId('');setConfirmed(false);request.current=null;
    setNotice('');setError('');setEvents([]);setStream('idle');
  }
  async function save(){
    if(busy||mutation.current)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      const draft=await saveDraft(companyId,fixture,requestLimit,controller.signal);
      if(controller.signal.aborted)return;
      setDrafts(previous=>[draft,...previous.filter(d=>d.id!==draft.id)]);
      chooseDraft(draft);
      setNotice('Draft saved. Starting it is a separate, confirmed action.');
    }catch{
      if(!controller.signal.aborted)setError('Draft could not be saved. The stored target may not be eligible for the synthetic audit.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }
  async function start(){
    if(!selectedDraft||!confirmed||busy||mutation.current)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      request.current??=crypto.randomUUID();
      const run=await startRun(companyId,selectedDraft.id,request.current,controller.signal);
      if(controller.signal.aborted)return;
      request.current=null;setConfirmed(false);replaceRun(run);setRunId(run.id);
      setNotice('Run queued. The independent worker executes it; no progress is inferred.');
    }catch{
      if(!controller.signal.aborted)setError('Run could not be started. Retry reuses the same request ID.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }
  async function stop(){
    if(!selectedRun||busy||mutation.current)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');
    try{
      const run=await cancelRun(companyId,selectedRun.id,controller.signal);
      if(!controller.signal.aborted){replaceRun(run);setNotice('Stop requested. Execution stops cooperatively at the next persisted checkpoint.');}
    }catch{
      if(!controller.signal.aborted)setError('Stop request failed or the run is already terminal.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }

  return <section aria-label="Durable audit run" aria-busy={loading||busy}>
    <h3>Durable audit run</h3>
    <p>Save a reusable draft, then confirm one durable run. An independent local worker executes it and every event below is persisted; nothing is inferred while it waits.</p>
    {loading&&<p role="status">Retrieving saved drafts and runs…</p>}
    {error&&<><p role="alert">{error}</p>{!loading&&<button className="secondary" onClick={()=>setAttempt(n=>n+1)}>Retry saved drafts and runs</button>}</>}
    {!loading&&!eligible&&<p className="notice">Durable drafts are limited to the supported synthetic target. Stored eligibility: {label(reason)}</p>}
    {!loading&&eligible&&<>
      <div className="evidence profile-source">
        <h4>Save a reusable draft</h4><p>Saving does not start work. The frozen configuration, versions and budget are reused unchanged.</p>
        <label>Draft recorded scenario <select disabled={busy} value={fixture} onChange={e=>{
          const value=fixtures.find(f=>f===e.target.value);
          if(value){setFixture(value);request.current=null;setConfirmed(false);}
        }}>{fixtures.map(f=><option value={f} key={f}>{label(f)}</option>)}</select></label>
        <p><label>Draft request limit (0–12) <input type="number" min={0} max={12} value={requestLimit} disabled={busy}
          onChange={e=>setRequestLimit(Math.max(0,Math.min(12,Number(e.target.value)||0)))}/></label></p>
        <button disabled={busy||loading} onClick={save}>{busy?'Saving…':'Save draft'}</button>
        {notice&&<p role="status">{notice}</p>}
      </div>
      <h4>Saved drafts</h4>
      {!drafts.length?<p>No saved drafts for this company.</p>:<ul className="profile-observations">{drafts.map(d=><li key={d.id}>
        <button className="secondary" aria-pressed={d.id===draftId} disabled={busy} onClick={()=>chooseDraft(d)}>
          {label(d.config.fixture)} · {d.config.request_limit} requests · {d.config.website_target}
        </button>
        <span>Draft {d.id} · saved <time dateTime={d.created_at}>{d.created_at}</time></span>
      </li>)}</ul>}
      {selectedDraft&&<div className="evidence profile-source">
        <h4>Start the selected draft</h4>
        <dl><dt>Frozen handler</dt><dd>{selectedDraft.config.handler}</dd>
          <dt>Skill</dt><dd>{selectedDraft.config.skill_id} · v{selectedDraft.config.skill_version}</dd>
          <dt>Website target (reference only)</dt><dd>{selectedDraft.config.website_target}</dd>
          <dt>Budget</dt><dd>{selectedDraft.config.limits.http_requests} recorded requests · 0 model decisions</dd></dl>
        <p><label><input type="checkbox" checked={confirmed} disabled={busy} onChange={e=>setConfirmed(e.target.checked)}/> Confirm durable synthetic run</label></p>
        <button disabled={!confirmed||busy} onClick={start}>{busy?'Working…':'Start durable run'}</button>
        {!draftRuns.length?<p>No runs started from this draft.</p>:<ul className="profile-observations">{draftRuns.map(r=><li key={r.id}>
          <button className="secondary" aria-pressed={r.id===runId} disabled={busy} onClick={()=>setRunId(r.id)}>
            {label(r.status)} · attempt {r.job.attempt}
          </button>
          <span>Run {r.id} · {r.stop_reason?label(r.stop_reason):'no stop reason yet'} · updated <time dateTime={r.updated_at}>{r.updated_at}</time></span>
        </li>)}</ul>}
      </div>}
    </>}
      {!loading&&selectedRun&&<div className="evidence profile-source">
        <h4>Monitor selected run</h4><p>Run {selectedRun.id}</p>
        <dl><dt>Status</dt><dd>{label(selectedRun.status)}</dd>
          <dt>Stop reason</dt><dd>{selectedRun.stop_reason?label(selectedRun.stop_reason):'None recorded'}</dd>
          <dt>Attempt</dt><dd>{selectedRun.job.attempt} · {label(selectedRun.job.state)}</dd>
          <dt>Lease owner</dt><dd>{selectedRun.job.lease_owner??'Not leased'}</dd>
          <dt>Budget used</dt><dd>{selectedRun.budget.http_requests} of {selectedRun.config.limits.http_requests} recorded requests · {selectedRun.budget.tool_calls} tool call</dd>
          <dt>Last persisted sequence</dt><dd>{selectedRun.last_sequence}</dd></dl>
        {selectedRun.status==='queued'&&<p className="notice">Queued wait state. Start the independent worker to execute; no progress exists yet.</p>}
        {selectedRun.status==='recoverable'&&<p className="notice">The worker lease expired. The job is recoverable and will replay from its persisted checkpoint.</p>}
        {!terminalStatuses.has(selectedRun.status)&&selectedRun.status!=='cancelling'&&
          <button className="secondary" disabled={busy} onClick={stop}>{busy?'Working…':'Stop run'}</button>}
        <p role="status">Event stream: {stream}. Persisted events replay after reconnect; terminal runs stop streaming.</p>
        {!events.length?<p>No persisted events yet.</p>:<ol className="profile-observations">{events.map(e=><li key={e.event_id}>
          <strong>{label(e.event_type)}</strong>
          <span>Sequence {e.sequence} · attempt {e.attempt??'—'} · <time dateTime={e.created_at}>{e.created_at}</time></span>
          {shown(e)&&<span>{shown(e)}</span>}
        </li>)}</ol>}
      </div>}
  </section>;
}
