import {useCallback,useEffect,useRef,useState} from 'react';
import {getContacts,contactScenarios,saveContactDraft,startContactRun,cancelContactRun,contactEventsPath,
  terminalStatuses,type ContactDraft,type ContactPage,type ContactScenario,type Run,type RunEvent} from './api';

const label = (value:string) => value.replaceAll('_',' ');
const shown = (event:RunEvent) => ['status','stop_reason','reason','contact_status','contact_run_id','handler','code']
  .flatMap(key=>key in event.payload?[key+'='+String(event.payload[key])]:[]).join(' · ');
const isRunEvent = (value:unknown):value is RunEvent =>
  typeof value==='object'&&value!==null&&!Array.isArray(value)&&
  typeof (value as RunEvent).sequence==='number'&&typeof (value as RunEvent).event_type==='string';
const statusFrom = (event:RunEvent):string|null => event.event_type==='RUN_QUEUED'?'queued'
  :event.event_type==='RUN_STARTED'||event.event_type==='RECOVERY_STARTED'?'running'
  :event.event_type==='RUN_RECOVERABLE'?'recoverable':event.event_type==='RUN_CANCELLING'?'cancelling'
  :event.event_type==='RUN_TERMINATED'&&typeof event.payload.status==='string'
    ? event.payload.status:null;

export function ContactSection({companyId}:{companyId:string}) {
  const [page,setPage]=useState<ContactPage|null>(null);
  const [drafts,setDrafts]=useState<ContactDraft[]>([]);
  const [runs,setRuns]=useState<Run[]>([]);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [scenario,setScenario]=useState<ContactScenario>('positive');
  const [pageLimit,setPageLimit]=useState(8);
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
    getContacts(companyId,signal),fetch('/api/durable/companies/'+encodeURIComponent(companyId)+'/drafts?limit=100&offset=0',{signal,redirect:'error'})
      .then(async r=>{if(!r.ok)throw new Error();const v:unknown=await r.json();return v;})
      .then((v:any)=>v.items.filter((d:any)=>d.config.handler==='synthetic_contact_research_v1')),
    fetch('/api/durable/companies/'+encodeURIComponent(companyId)+'/runs?limit=100&offset=0',{signal,redirect:'error'})
      .then(async r=>{if(!r.ok)throw new Error();const v:unknown=await r.json();return v;})
      .then((v:any)=>v.items)
  ]), [companyId]);

  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setError('');
    load(controller.signal).then(([contacts,drafts,runs])=>{
      if(controller.signal.aborted)return;
      setPage(contacts);setDrafts(drafts);setRuns(runs);setLoading(false);
    }).catch(()=>{
      if(controller.signal.aborted)return;
      setError('Contacts and drafts could not be loaded.');setLoading(false);
    });
    return ()=>controller.abort();
  },[load,attempt]);
  useEffect(()=>()=>mutation.current?.abort(),[]);

  const selectedDraft=drafts.find(d=>d.id===draftId)??null;
  const selectedRun=runs.find(r=>r.id===runId)??null;
  const draftRuns=selectedDraft?runs.filter(r=>r.draft_id===selectedDraft.id):[];

  const refreshRuns=useCallback(async()=>{
    const controller=new AbortController();
    try{const r=await fetch('/api/durable/companies/'+encodeURIComponent(companyId)+'/runs?limit=100&offset=0',{signal:controller.signal,redirect:'error'});
      if(r.ok){const v:unknown=await r.json();setRuns((v as {items:unknown[]}).items as Run[]);}}
    catch{/* keep last persisted state */}
  },[companyId]);

  const eventTypes = ['RUN_QUEUED','RUN_STARTED','RUN_CANCELLING','RUN_RECOVERABLE','RECOVERY_STARTED','JOB_LEASED','CHECKPOINT_SAVED',
    'TOOL_STARTED','TOOL_COMPLETED','TOOL_FAILED','JOB_TERMINATED','RUN_TERMINATED'];
  useEffect(()=>{
    setEvents([]);setStream('idle');
    if(!runId)return;
    setStream('connecting');
    const source=new EventSource(contactEventsPath(runId,0));
    const handle=(event:MessageEvent<string>)=>{
      let value:unknown;
      try{value=JSON.parse(event.data);}catch{return;}
      if(!isRunEvent(value))return;
      setStream('live');
      setEvents(previous=>[...previous.filter(e=>e.sequence!==value.sequence),value].sort((a,b)=>a.sequence-b.sequence));
      const status=statusFrom(value);
      if(status)setRuns(previous=>previous.map(r=>r.id===runId?{...r,status:status as Run['status'],
        stop_reason:typeof value.payload.stop_reason==='string'?value.payload.stop_reason:r.stop_reason}:r));
    };
    eventTypes.forEach(type=>source.addEventListener(type,handle as EventListener));
    const end=()=>{source.close();setStream('ended');void refreshRuns();};
    source.addEventListener('end',end);
    source.onerror=()=>setStream('reconnecting');
    return ()=>{eventTypes.forEach(type=>source.removeEventListener(type,handle as EventListener));source.close();};
  },[runId,refreshRuns]);

  function chooseDraft(draft:ContactDraft){
    setDraftId(draft.id);setRunId('');setConfirmed(false);request.current=null;
    setNotice('');setError('');setEvents([]);setStream('idle');
  }
  async function save(){
    if(busy||mutation.current)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      const draft=await saveContactDraft(companyId,scenario,pageLimit,controller.signal);
      if(controller.signal.aborted)return;
      setDrafts(previous=>[draft,...previous.filter(d=>d.id!==draft.id)]);
      chooseDraft(draft);
      setNotice('Draft saved. Starting it is a separate, confirmed action.');
    }catch{
      if(!controller.signal.aborted)setError('Draft could not be saved. The stored target may not be eligible for contact research.');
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
      const run=await startContactRun(companyId,selectedDraft.id,request.current,controller.signal);
      if(controller.signal.aborted)return;
      request.current=null;setConfirmed(false);setRuns(previous=>[run,...previous.filter(r=>r.id!==run.id)]);
      setRunId(run.id);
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
      const run=await cancelContactRun(companyId,selectedRun.id,controller.signal);
      if(!controller.signal.aborted){setRuns(previous=>previous.map(r=>r.id===run.id?run:r));
        setNotice('Stop requested. Execution stops cooperatively at the next persisted checkpoint.');}
    }catch{
      if(!controller.signal.aborted)setError('Stop request failed or the run is already terminal.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }

  return <section aria-label="Contact research" aria-busy={loading||busy}>
    <h3>Public business contacts</h3>
    <p>Bounded replay of a synthetic contact fixture; supported channels/roles are shown with provenance. Unknowns are explicit, never guessed.</p>
    {loading&&<p role="status">Retrieving stored contacts…</p>}
    {error&&<><p role="alert">{error}</p>{!loading&&<button className="secondary" onClick={()=>setAttempt(n=>n+1)}>Retry contacts</button>}</>}
    {!loading&&page&&<>
      <div className="evidence profile-source">
        <h4>Research status</h4>
        <dl><dt>Eligibility</dt><dd>{page.eligibility.status}{page.eligibility.reason?' · '+page.eligibility.reason:''}</dd>
          <dt>Target</dt><dd>{page.eligibility.target??'None recorded'}</dd>
          <dt>Last researched</dt><dd>{page.as_of??'Never'}</dd>
          <dt>Latest run</dt><dd>{page.latest?`${label(page.latest.status)} · ${page.latest.supported_count} supported · ${page.latest.unknown_count} unknown · ${page.latest.pages_used} pages`:'None'}</dd></dl>
        {!page.eligibility.target&&<p className="notice">This target is not eligible for synthetic contact research.</p>}
      </div>
      <h4>Supported contacts</h4>
      {page.items.length===0?<p>No supported public business channel or role was found.</p>:<ul className="profile-observations">
        {page.items.map(item=><li key={item.id}>
          <strong>{item.kind==='channel'?'Channel':'Role'}</strong>{': '+item.value}
          <span>Source: {item.source_url} · captured <time dateTime={item.captured_at}>{item.captured_at}</time> · first <time dateTime={item.first_observed_at}>{item.first_observed_at}</time></span>
          <p>{item.excerpt}</p><p>{item.relevance_reason}</p>
          <p className="notice">{item.limitations.join(' · ')}</p>
        </li>)}</ul>}
      <h4>Unknown or unsupported</h4>
      {page.unknown_items.length===0?<p>No unsupported contact evidence was recorded.</p>:<ul className="profile-observations">
        {page.unknown_items.map(item=><li key={item.id}>
          <span>{item.excerpt}</span>
          <p>{item.reason}</p><p className="notice">{item.limitations.join(' · ')}</p>
        </li>)}</ul>}
      <h4>Saved drafts</h4>
      {!drafts.length?<p>No saved drafts for this company.</p>:<ul className="profile-observations">{drafts.map(d=><li key={d.id}>
        <button className="secondary" aria-pressed={d.id===draftId} disabled={busy} onClick={()=>chooseDraft(d)}>
          {label(d.config.scenario)} · {d.config.page_limit} requests · {d.config.website_target}
        </button>
        <span>Draft {d.id} · saved <time dateTime={d.created_at}>{d.created_at}</time></span>
      </li>)}</ul>}
      <h4>Run contact research</h4>
      <div className="evidence profile-source">
        <p>Saving does not start work. The frozen scenario, page limit and budget are reused unchanged.</p>
        <label>Scenario <select disabled={busy} value={scenario} onChange={e=>{
          const value=contactScenarios.find(s=>s===e.target.value);
          if(value){setScenario(value);request.current=null;setConfirmed(false);}}}
          >{contactScenarios.map(s=><option value={s} key={s}>{label(s)}</option>)}</select></label>
        <p><label>Page limit (1–16) <input type="number" min={1} max={16} value={pageLimit} disabled={busy}
          onChange={e=>setPageLimit(Math.max(1,Math.min(16,Number(e.target.value)||1)))}/></label></p>
        <button disabled={busy||loading||!page.eligibility.target} onClick={save}>
          {busy?'Saving…':'Save draft'}
        </button>
        {notice&&<p role="status">{notice}</p>}
      </div>
      {selectedDraft&&<div className="evidence profile-source">
        <h4>Start the selected draft</h4>
        <dl><dt>Frozen handler</dt><dd>{selectedDraft.config.handler}</dd>
          <dt>Scenario</dt><dd>{label(selectedDraft.config.scenario)}</dd>
          <dt>Website target (reference only)</dt><dd>{selectedDraft.config.website_target}</dd>
          <dt>Budget</dt><dd>{selectedDraft.config.limits.http_requests} recorded requests · 0 model decisions</dd></dl>
        <p><label><input type="checkbox" checked={confirmed} disabled={busy} onChange={e=>setConfirmed(e.target.checked)}/>
          Confirm synthetic contact run</label></p>
        <button disabled={!confirmed||busy} onClick={start}>{busy?'Working…':'Start contact run'}</button>
        {!draftRuns.length?<p>No runs started from this draft.</p>:<ul className="profile-observations">
          {draftRuns.map(r=><li key={r.id}>
            <button className="secondary" aria-pressed={r.id===runId} disabled={busy} onClick={()=>setRunId(r.id)}>
              {label(r.status)} · attempt {r.job.attempt}
            </button>
            <span>Run {r.id} · {r.stop_reason?label(r.stop_reason):'no stop reason yet'} · updated <time dateTime={r.updated_at}>{r.updated_at}</time></span>
          </li>)}</ul>}
      </div>}
      {selectedRun&&<div className="evidence profile-source">
        <h4>Monitor selected run</h4>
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
    </>}
  </section>;
}
