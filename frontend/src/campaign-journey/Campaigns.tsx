import {useEffect,useRef,useState} from 'react';
import type {DraftRequest} from '../skill-draft/api';
import {OpportunitySummary} from '../qualification/Qualification';
import {cancel,defaults,event,eventPageFor,eventsPath,getDetail,launch,listDrafts,listRuns,previewCampaign,resources,saveDraft,
  type Allowance,type CampaignEvent,type CampaignRequest,type Detail,type Draft,type Preview,type Run,type StageOptions} from './api';
import './campaigns.css';

const human=(v:string)=>v.replaceAll('_',' ');
const message=(e:unknown)=>e instanceof Error?e.message:'Local campaign operation failed.';
const labels:Record<keyof Allowance,string>={source_requests:'Source requests',http_requests:'HTTP requests',browser_tasks:'Browser tasks',
  model_decisions:'Mock model decisions',tool_calls:'Tool calls',contact_requests:'Contact pages'};
const requestKey=()=>crypto.randomUUID();
const equal=(a:CampaignRequest,b:CampaignRequest)=>JSON.stringify(a)===JSON.stringify(b);

function NumberField({label,value,min=0,max,onChange,disabled=false}:{label:string;value:number;min?:number;max:number;onChange:(n:number)=>void;disabled?:boolean}){
  return <label>{label}<input type="number" value={value} min={min} max={max} step={1} required disabled={disabled}
    onChange={e=>onChange(e.target.valueAsNumber)}/></label>;
}
function BudgetFields({label,value,onChange,disabled,candidate=false}:{label:string;value:Allowance;onChange:(a:Allowance)=>void;disabled:boolean;candidate?:boolean}){
  const caps:Allowance=candidate?{source_requests:0,http_requests:28,browser_tasks:1,model_decisions:8,tool_calls:14,contact_requests:16}:
    {source_requests:1,http_requests:500,browser_tasks:20,model_decisions:160,tool_calls:280,contact_requests:320};
  return <fieldset><legend>{label}</legend><div className="campaign-fields">{resources.map(k=>
    <NumberField key={k} label={labels[k]} value={value[k]} max={caps[k]} disabled={disabled||(candidate&&k==='source_requests')}
      onChange={n=>onChange({...value,[k]:n})}/>)}</div></fieldset>;
}
function RunMonitor({runId,onCompany}:{runId:string;onCompany:(id:string)=>void}){
  const [detail,setDetail]=useState<Detail|null>(null);
  const [events,setEvents]=useState<CampaignEvent[]>([]);
  const [error,setError]=useState('');
  const [connection,setConnection]=useState('Loading stored run…');
  const [retry,setRetry]=useState(0);
  const [cancelling,setCancelling]=useState(false);
  const [confirmCancel,setConfirmCancel]=useState(false);
  const mutation=useRef<AbortController|null>(null);
  useEffect(()=>()=>mutation.current?.abort(),[]);
  useEffect(()=>{
    const controller=new AbortController(), signal=controller.signal;
    let stream:EventSource|null=null, timer:number|undefined, cursor=0, busy=false, dirty=false, closed=false, terminalSeen=false;
    setDetail(null);setEvents([]);setError('');setConnection('Loading stored run…');setConfirmCancel(false);
    function add(items:CampaignEvent[]){
      const next=items.filter(e=>e.sequence>cursor).sort((a,b)=>a.sequence-b.sequence);
      if(!next.length)return;
      cursor=next[next.length-1].sequence;
      setEvents(old=>[...old,...next].slice(-500));
    }
    async function refresh(){
      if(closed)return;
      if(busy){dirty=true;return;}
      busy=true;
      try{
        const result=await getDetail(runId,signal);
        if(closed)return;
        setDetail(result);setError('');
        if(result.terminal)setConnection('Terminal state persisted; reconciling events');
      }catch(e:unknown){if(!closed)setError(message(e));}
      finally{busy=false;if(dirty&&!closed){dirty=false;void refresh();}}
    }
    async function replay(){
      try{
        for(let n=0;n<20&&!closed;n++){
          const batch=await eventPageFor(runId,cursor,signal);
          if(closed)return;
          add(batch.items);
          if(cursor>=batch.last_sequence||batch.items.length===0){if(batch.terminal)terminalSeen=true;break;}
        }
        await refresh();
        if(closed||terminalSeen)return;
        stream=new EventSource(eventsPath(runId,cursor));
        stream.onopen=()=>{if(!closed)setConnection('Connected to persisted event stream');};
        stream.addEventListener('campaign',e=>{
          if(closed)return;
          try{
            const value:unknown=JSON.parse(e.data);
            if(!event(value))throw new Error('Invalid event');
            if(value.sequence>cursor+1){stream?.close();setConnection('Replaying missing events…');void replay();return;}
            add([value]);void refresh();
          }catch{setError('Invalid campaign event. Refresh to replay stored events.');}
        });
        stream.addEventListener('end',()=>{stream?.close();terminalSeen=true;setConnection('Terminal state persisted');void refresh();});
        stream.onerror=()=>{if(!closed&&!terminalSeen)setConnection('Event stream reconnecting; stored status remains available.');};
      }catch(e:unknown){if(!closed){setError(message(e));setConnection('Event stream unavailable');}}
    }
    void replay();
    timer=window.setInterval(()=>{if(!terminalSeen)void refresh();},3000);
    return()=>{closed=true;controller.abort();stream?.close();if(timer!==undefined)window.clearInterval(timer);};
  },[runId,retry]);
  async function stop(){
    const controller=new AbortController();mutation.current?.abort();mutation.current=controller;
    setCancelling(true);setError('');
    try{
      const result=await cancel(runId,controller.signal);
      if(result.id!==runId)throw new Error('Foreign cancellation response.');
      const next=await getDetail(runId,controller.signal);
      setDetail(next);setConfirmCancel(false);
    }catch(e:unknown){if(!controller.signal.aborted)setError(message(e));}
    finally{if(mutation.current===controller)setCancelling(false);}
  }
  return <section className="detail campaign-monitor" aria-label="Campaign monitor">
    <div className="section-title"><h2>Campaign progress</h2><button type="button" className="secondary" onClick={()=>setRetry(n=>n+1)}>Refresh / replay</button></div>
    <p role="status">{connection}</p>
    {error&&<p role="alert" className="notice">{error}</p>}
    {!detail?<p>Reading persisted campaign {runId}.</p>:<>
      <h3>{detail.run.config.name} · {human(detail.run.status)}</h3>
      <p>Run {detail.run.id} · Draft revision {detail.run.draft_revision} · {detail.run.stop_reason?human(detail.run.stop_reason):'No terminal reason'}</p>
      <p>Deadline {new Date(detail.run.deadline_at).toLocaleString()} · Frozen source {detail.run.config.source_id} · Provider {detail.run.config.model_id??'None'}</p>
      <div className="campaign-counts" aria-label="Stored candidate counts">
        {['qualified','rejected','inconclusive','pending','running','skipped','failed','cancelled'].map(status=>
          <span key={status}><strong>{detail.candidates.filter(c=>c.candidate.status===status).length}</strong> {status}</span>)}
      </div>
      <p>Qualified target: {detail.candidates.filter(c=>c.candidate.status==='qualified').length} / {detail.run.config.opportunity_target}. Unique candidates: {detail.candidates.length}.</p>
      {!detail.terminal&&<div className="campaign-actions">
        <label><input type="checkbox" checked={confirmCancel} onChange={e=>setConfirmCancel(e.target.checked)}/> Confirm cancellation of this campaign only</label>
        <button type="button" className="secondary" disabled={!confirmCancel||cancelling||detail.run.status==='cancelling'} onClick={()=>void stop()}>Cancel campaign</button>
      </div>}
      <details open><summary>Resource accounting</summary>
        <div className="campaign-table"><table><thead><tr><th>Resource</th><th>Cap</th><th>Remaining</th><th>Confirmed</th><th>Ambiguous</th><th>Pending</th></tr></thead><tbody>
          {resources.map(k=><tr key={k}><th>{labels[k]}</th><td>{detail.run.config.campaign_limit[k]}</td><td>{detail.remaining[k]}</td>
            <td>{detail.reservations.reduce((n,r)=>n+(r.confirmed?.[k]??0),0)}</td>
            <td>{detail.reservations.reduce((n,r)=>n+(r.ambiguous?.[k]??0),0)}</td>
            <td>{detail.reservations.reduce((n,r)=>n+(r.attempted===null?r.allocation[k]:0),0)}</td></tr>)}
        </tbody></table></div>
      </details>
      <h3>Ranked campaign assessments</h3>
      {detail.ranked.length===0?<p>No immutable assessments published yet.</p>:<ol className="cards">{detail.ranked.map(a=>
        <li key={a.assessment_id} className="campaign-candidate"><div className="campaign-rank"><OpportunitySummary value={a}/></div>
          <button className="secondary" onClick={()=>onCompany(a.company_id)}>Inspect ranked company</button></li>)}</ol>}
      <h3>Campaign candidates</h3>
      {detail.candidates.length===0?<p>No stored candidates yet. A local worker must run to advance queued research.</p>:
        <ul className="cards">{detail.candidates.map(({candidate:c,business_name:name,children,assessment:a})=>
          <li key={c.company_id} className="campaign-candidate"><div className="section-title"><strong>{name??c.company_id}</strong><span>{human(c.status)}</span></div>
            <p>{c.reason?human(c.reason):'Awaiting research'}</p>
            {a&&<><div className="campaign-rank"><OpportunitySummary value={a}/></div><p>{a.service_rationale} · {a.confidence_reason}</p>
              <details><summary>Immutable assessment evidence ({a.evidence.length})</summary>
                <p>Assessment {a.assessment_id} · Rubric {a.rubric_version} · {a.scope}</p>
                {a.evidence.map(e=><div className="evidence" key={e.id}><strong>{e.kind} · {e.check_id??e.status}</strong>
                  <p>{e.observation}</p><small>{e.source_url??'Stored identity'} · {e.captured_at} · {e.limitation}</small>
                  {e.artifact_id&&e.parent_id&&<p><a href={'/api/companies/'+encodeURIComponent(c.company_id)+'/browser-audits/'+encodeURIComponent(e.parent_id)+'/artifacts/'+encodeURIComponent(e.artifact_id)} target="_blank" rel="noreferrer">Inspect captured artifact</a></p>}</div>)}
                <ul>{a.limitations.map(l=><li key={l}>{l}</li>)}</ul>
              </details></>}
            {children.length>0&&<details><summary>Owned research jobs ({children.length})</summary><ul>{children.map(job=>
              <li key={job.id}>{human(job.config.handler)} · {job.status} · attempt {job.job.attempt}{job.stop_reason?' · '+human(job.stop_reason):''}</li>)}</ul></details>}
            <button type="button" className="secondary" onClick={()=>onCompany(c.company_id)}>Inspect company / review</button>
          </li>)}</ul>}
      <details open><summary>Persisted events · {detail.last_sequence}</summary>
        {events.length===0?<p>No events loaded.</p>:<ol className="campaign-events">{events.map(e=><li key={e.sequence}>
          <strong>{e.sequence} · {human(e.event_type)}</strong> <small>{new Date(e.created_at).toLocaleTimeString()}</small>
          <pre>{JSON.stringify(e.payload,null,2)}</pre></li>)}</ol>}
        <small>Showing up to 500 most recent replayed events. Event sequence comes from local storage.</small>
      </details>
    </>}
  </section>;
}

export function Campaigns({initialSkill,onCompany,initialRunId}:{initialSkill?:DraftRequest;onCompany:(id:string)=>void;initialRunId?:string}){
  const [body,setBody]=useState(()=>defaults(initialSkill));
  const [saved,setSaved]=useState<Draft|undefined>();
  const [plan,setPlan]=useState<Preview|null>(null);
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [drafts,setDrafts]=useState<Draft[]>([]);
  const [runs,setRuns]=useState<Run[]>([]);
  const [draftOffset,setDraftOffset]=useState(0),[runOffset,setRunOffset]=useState(0);
  const [draftTotal,setDraftTotal]=useState(0),[runTotal,setRunTotal]=useState(0);
  const [refresh,setRefresh]=useState(0);
  const [runId,setRunId]=useState(initialRunId??'');
  useEffect(()=>{const url=new URL(window.location.href);if(runId)url.searchParams.set('campaign',runId);else url.searchParams.delete('campaign');window.history.replaceState(null,'',url);},[runId]);
  const [key,setKey]=useState(requestKey);
  const request=useRef<AbortController|null>(null);
  useEffect(()=>()=>request.current?.abort(),[]);
  useEffect(()=>{
    const controller=new AbortController();
    Promise.all([listDrafts(controller.signal,draftOffset),listRuns(controller.signal,runOffset)])
      .then(([d,r])=>{if(!controller.signal.aborted){setDrafts(d.items);setDraftTotal(d.total);setRuns(r.items);setRunTotal(r.total);}})
      .catch(e=>{if(!controller.signal.aborted)setError(message(e));});
    return()=>controller.abort();
  },[refresh,draftOffset,runOffset]);
  const dirty=saved!==undefined&&!equal(body,saved.request);
  function change(next:CampaignRequest){setBody(next);setPlan(null);setConfirmed(false);setKey(requestKey());}
  function input(key:string,value:string|number|null){change({...body,skill:{...body.skill,inputs:{...body.skill.inputs,[key]:value}}});}
  function stage<K extends keyof StageOptions>(k:K,v:StageOptions[K]){change({...body,stages:{...body.stages,[k]:v}});}
  function reopen(d:Draft){setSaved(d);change(d.request);setError('');}
  async function perform(action:'preview'|'save'|'launch'){
    const controller=new AbortController();request.current?.abort();request.current=controller;setBusy(true);setError('');
    try{
      if(action==='preview'){setPlan(await previewCampaign(body,controller.signal));setConfirmed(false);}
      else if(action==='save'){
        const result=await saveDraft(body,controller.signal,saved);
        setSaved(result);setBody(result.request);setPlan(null);setConfirmed(false);setKey(requestKey());setRefresh(n=>n+1);
      }else{
        if(!plan?.valid||!plan.effective||!confirmed||dirty||plan.effective.source_requests!==1)throw new Error('Review and confirm the effective plan first.');
        const result=await launch(body,key,controller.signal,saved,plan.effective.qualification_rules?.id);
        setRunId(result.id);setConfirmed(false);setKey(requestKey());setRefresh(n=>n+1);
      }
    }catch(e:unknown){if(!controller.signal.aborted)setError(message(e));}
    finally{if(request.current===controller)setBusy(false);}
  }
  return <main className="campaign-workspace">
    <header><div className="eyebrow">VSPH INTELLIGENCE · SYNTHETIC ONLY</div><h1>Campaigns</h1>
      <p>Configure a recorded opportunity-finder campaign, confirm the frozen plan, and monitor actual local-worker progress. No live discovery, provider spend or outreach.</p></header>
    {error&&<p role="alert" className="notice">{error}</p>}
    <div className="campaign-layout">
      <div className="campaign-left">
        <section className="search-panel" aria-label="Campaign configuration">
          <div className="section-title"><h2>{saved?'Edit saved draft · revision '+saved.revision:'New campaign draft'}</h2>
            <button type="button" className="secondary" disabled={busy} onClick={()=>{setSaved(undefined);change(defaults());}}>New draft</button></div>
          <form onSubmit={e=>{e.preventDefault();void perform('preview');}}>
            <fieldset disabled={busy}><legend>Target and source</legend><div className="campaign-fields">
              <label>Name<input required maxLength={120} value={body.name} onChange={e=>change({...body,name:e.target.value})}/></label>
              <label>Recorded query<input required maxLength={200} value={String(body.skill.inputs.query??'')} onChange={e=>input('query',e.target.value)}/></label>
              <label>City filter<input maxLength={200} value={String(body.skill.inputs.city??'')} onChange={e=>input('city',e.target.value||null)}/></label>
              <label>Industry filter<input maxLength={200} value={String(body.skill.inputs.industry??'')} onChange={e=>input('industry',e.target.value||null)}/></label>
              <NumberField label="Candidate limit" value={Number(body.skill.inputs.candidate_limit??20)} min={1} max={20} onChange={n=>input('candidate_limit',n)}/>
              <NumberField label="Qualified target" value={body.opportunity_target} min={1} max={20} onChange={n=>change({...body,opportunity_target:n})}/>
              <NumberField label="Source request cap" value={Number(body.skill.inputs.request_limit??1)} max={1} onChange={n=>input('request_limit',n)}/>
              <label>Source<input readOnly value="synthetic_directory_v1"/></label>
            </div></fieldset>
            <fieldset disabled={busy}><legend>Research stages</legend><div className="campaign-fields">
              <NumberField label="HTTP requests per audit" value={body.stages.http_requests} min={1} max={12} onChange={n=>stage('http_requests',n)}/>
              <label><input type="checkbox" checked={body.stages.browser} onChange={e=>stage('browser',e.target.checked)}/> Browser captures</label>
              <label>Adaptive provider (mock only)<select value={String(body.skill.inputs.provider??'none')} onChange={e=>{
                const provider=e.target.value;change({...body,skill:{...body.skill,inputs:{...body.skill.inputs,provider}},stages:{...body.stages,adaptive:provider!=='none'}});}}>
                <option value="none">None</option><option value="ollama">Ollama fixture</option><option value="openai">OpenAI fixture</option></select></label>
              <NumberField label="Model decisions" value={body.stages.model_decisions} max={8} disabled={!body.stages.adaptive} onChange={n=>stage('model_decisions',n)}/>
              <NumberField label="Evidence lookups" value={body.stages.evidence_lookups} max={12} disabled={!body.stages.adaptive} onChange={n=>stage('evidence_lookups',n)}/>
              <label><input type="checkbox" checked={body.stages.contact} onChange={e=>stage('contact',e.target.checked)}/> Contact research</label>
              <NumberField label="Contact page limit" value={body.stages.contact_pages} min={1} max={16} disabled={!body.stages.contact} onChange={n=>stage('contact_pages',n)}/>
            </div></fieldset>
            <BudgetFields label="Campaign allowance" value={body.campaign_limit} onChange={a=>change({...body,campaign_limit:a})} disabled={busy}/>
            <BudgetFields label="Per-candidate allowance" value={body.candidate_limit} onChange={a=>change({...body,candidate_limit:a})} disabled={busy} candidate/>
            <fieldset disabled={busy}><legend>Deadlines (seconds)</legend><div className="campaign-fields">
              <NumberField label="Campaign deadline" value={body.campaign_seconds} min={1} max={3600} onChange={n=>change({...body,campaign_seconds:n})}/>
              <NumberField label="Candidate deadline" value={body.candidate_seconds} min={1} max={300} onChange={n=>change({...body,candidate_seconds:n})}/>
            </div><small>One heavy task per campaign; local worker required.</small></fieldset>
            <div className="campaign-actions"><button disabled={busy} type="submit">Preview campaign</button>
              <button type="button" className="secondary" disabled={busy||!plan?.valid} onClick={()=>void perform('save')}>{saved?'Save revision':'Save draft'}</button></div>
          </form>
          {plan&&<section className="notice" aria-label="Effective campaign plan">
            <h3>{plan.valid?'Effective frozen plan preview':'Configuration needs revision'}</h3>
            {Object.entries(plan.errors).map(([k,v])=><p key={k} role="alert">{k}: {v}</p>)}
            {plan.effective&&<>
              <dl><dt>Query / filters</dt><dd>{plan.effective.query} · {plan.effective.city??'Any city'} · {plan.effective.industry??'Any industry'}</dd>
                <dt>Source policy</dt><dd>{plan.effective.source_id} · {plan.effective.source_policy}</dd>
                <dt>Provider / model</dt><dd>{plan.effective.provider} · {plan.effective.model_id??'None'}</dd>
                <dt>Stage order</dt><dd>{plan.effective.stages.join(' → ')}</dd>
                <dt>Candidate / opportunity target</dt><dd>{plan.effective.discovered_candidate_limit} / {plan.effective.opportunity_target}</dd>
                <dt>Deadlines / rubric</dt><dd>{plan.effective.campaign_seconds}s / {plan.effective.candidate_seconds}s · {plan.effective.rubric_version}</dd>
                <dt>Qualification knowledge</dt><dd>{plan.effective.qualification_rules ? `Approved v${plan.effective.qualification_rules.version} · ${plan.effective.qualification_rules.digest}` : 'Built-in fixture rules'}</dd></dl>
              <div className="campaign-table"><table><thead><tr><th>Resource</th><th>Campaign cap</th><th>Candidate cap</th></tr></thead><tbody>
                {resources.map(k=><tr key={k}><th>{labels[k]}</th><td>{plan.effective?.campaign_limit[k]}</td><td>{plan.effective?.candidate_limit[k]}</td></tr>)}
              </tbody></table></div>
            </>}
            <ul>{[...plan.blockers,...plan.restrictions].map(x=><li key={x}>{x}</li>)}</ul>
            {dirty&&<p>Save the edited revision before launching this saved draft, then preview again.</p>}
            <label><input type="checkbox" checked={confirmed} disabled={busy||!plan.valid||dirty||plan.effective?.source_requests!==1}
              onChange={e=>setConfirmed(e.target.checked)}/> I confirm the effective synthetic source, stages, provider and limits.</label>
            <button type="button" disabled={busy||!confirmed||!plan.valid||dirty||plan.effective?.source_requests!==1} onClick={()=>void perform('launch')}>Launch campaign</button>
          </section>}
        </section>
        <section className="results" aria-label="Saved campaign drafts"><h2>Saved drafts ({draftTotal})</h2>
          {drafts.length===0?<p>No drafts saved.</p>:<ul className="cards">{drafts.map(d=><li key={d.id}>
            <button className="company-card" disabled={busy} onClick={()=>reopen(d)}><strong>{d.request.name}</strong><span>Revision {d.revision} · {String(d.request.skill.inputs.query??'')}</span></button>
          </li>)}</ul>}
          <div className="pagination"><button className="secondary" disabled={draftOffset===0} onClick={()=>setDraftOffset(n=>Math.max(0,n-20))}>Previous</button>
            <button className="secondary" disabled={draftOffset+20>=draftTotal} onClick={()=>setDraftOffset(n=>n+20)}>Next</button></div>
        </section>
        <section className="results" aria-label="Campaign run history"><div className="section-title"><h2>Campaign runs ({runTotal})</h2><button className="secondary" onClick={()=>setRefresh(n=>n+1)}>Refresh</button></div>
          {runs.length===0?<p>No campaigns launched.</p>:<ul className="cards">{runs.map(r=><li key={r.id}>
            <button className="company-card" aria-pressed={runId===r.id} onClick={()=>setRunId(r.id)}><strong>{r.config.name}</strong><span>{r.status} · {new Date(r.created_at).toLocaleString()}</span></button>
          </li>)}</ul>}
          <div className="pagination"><button className="secondary" disabled={runOffset===0} onClick={()=>setRunOffset(n=>Math.max(0,n-20))}>Previous</button>
            <button className="secondary" disabled={runOffset+20>=runTotal} onClick={()=>setRunOffset(n=>n+20)}>Next</button></div>
        </section>
      </div>
      {runId?<RunMonitor key={runId} runId={runId} onCompany={onCompany}/>:<section className="detail"><h2>Campaign progress</h2><p>Launch a confirmed campaign or select a stored run. The monitor displays persisted evidence, not simulated progress.</p></section>}
    </div>
  </main>;
}
