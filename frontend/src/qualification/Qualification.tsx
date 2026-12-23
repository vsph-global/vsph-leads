import {useEffect, useId, useRef, useState} from 'react';
import {choices, evaluate, page, type Choices, type Opportunity, type Outcome, type Page, outcomes, outcomeLabel} from './api';
import {BusinessAvatar} from '../ui/BusinessAvatar';
import {Icon} from '../ui/Icon';
import {Skeleton} from '../ui/vendor/affectui/ShimmerLoader';
import {defaultFilters,filterKeys,MAX_SEARCH_OFFSET,type Filters} from '../search-compare/api';
import './qualification.css';
import {ScoreInterval} from './ScoreInterval';
import {RankedResultExport} from '../review-export/ResultExport';
import {formatObservedAt} from '../company-profile/intelligence';

const human = (value: string) => value.replaceAll('_',' ');
const score = (v: Opportunity) => v.lower === v.upper ? String(v.lower) : v.lower+'–'+v.upper;
const time = formatObservedAt;
export function OpportunitySummary({value:v}: {value:Opportunity}) {
  return <><strong>{v.business_name ?? 'Unknown business'}</strong>
    <span>{v.service_label} · {human(v.outcome)} · {human(v.priority)}</span>
    <span>Score {score(v)}/100 · {v.coverage}% weighted factor coverage</span>
    <span>Confidence: {v.confidence} · Intent: {human(v.sales_intent)} · Contact: {human(v.contact_availability)}</span>
    <span>Review: {v.review_state} · Evaluated {time(v.evaluated_at)}</span></>;
}

function Details({value:v}: {value:Opportunity}) {
  return <div className="qualification-details">
    <p className="notice">Synthetic only. Priority is an experimental score, not a sale probability. Real-world identity and commercial demand are not established.</p>
    <h4>Service rationale</h4><p>{v.service_rationale}</p><p>{v.confidence_reason}</p>
    <details><summary>Advanced assessment details</summary><p>Rubric: {v.rubric_version} · Mapping: {v.mapping_version} · Policy: {v.policy_version}</p>
    <p>{v.qualification_rules ? `Approved knowledge v${v.qualification_rules.version} · ${v.qualification_rules.digest}` : 'Built-in fixture / legacy qualification rules'}</p>
    <p>Assessment ID: {v.assessment_id}</p>
    <h4>Eligibility gates</h4><ul>{v.gates.map(g=><li key={g.gate}><strong>{human(g.gate)} — {g.status}</strong><p>{g.reason}</p><small>Evidence: {g.evidence_ids.join(', ') || 'None'}</small></li>)}</ul>
    <h4>Scoring factors</h4><ul>{v.factors.map(f=><li key={f.name}><strong>{human(f.name)} ({f.weight}%): {f.value === null ? 'Unknown (0–100)' : f.value}</strong><p>{f.rationale}</p><small>Evidence: {f.evidence_ids.join(', ') || 'None'}</small></li>)}</ul>
    <h4>Website health — recorded coverage, not an overall health score</h4>
    {v.website_health.length ? <ul>{v.website_health.map(h=><li key={h.id}>{h.kind}: {h.status} · {h.measured_checks}/{h.intended_checks} measured · {time(h.completed_at)}</li>)}</ul> : <p>No selected audit.</p>}
    <h4>Supporting research</h4><p>Adaptive run: {v.adaptive_run_id ?? 'Not selected'} · Supported adaptive findings: {v.adaptive_findings.length}</p>
    <p>Latest contact run: {v.contact_run_status ?? 'Not recorded'} · {human(v.contact_availability)}</p>
    <details><summary>Inspect {v.evidence.length} stored evidence references</summary>
      <p>Source references are text only. Use the company's Audit, Contacts and Evidence sections to inspect the original records.</p>
      {v.evidence.map(e=><article className="evidence" key={e.id}><strong>{e.kind} {e.check_id ?? ''} · {human(e.status)}</strong>
        <p>{e.observation}</p><p>{e.limitation}</p><small>{e.id} · {e.coverage ?? 'Coverage not applicable'} · {e.viewport ?? 'No viewport'} · {time(e.captured_at)}</small>
        <p>{e.source_url ?? 'No source URL'}</p>{e.artifact_id && <p>Artifact: {e.artifact_id}</p>}</article>)}
    </details>
    <h4>Limitations</h4><ul>{v.limitations.map(l=><li key={l}>{l}</li>)}</ul></details>
  </div>;
}

function OutcomeLabel({value}:{value:Opportunity}){
  return <span className="rank-outcome" data-outcome={value.outcome}><Icon name={value.outcome==='qualified'?'check':value.outcome==='rejected'?'close':'uncertain'}/>{outcomeLabel(value.outcome)}</span>;
}
function AssessmentBrief({value}:{value:Opportunity}){
  return <div className="assessment-brief">
    <div className="assessment-heading"><span>Qualification outcome</span><OutcomeLabel value={value}/></div>
    <p>{value.service_label}</p><p>{value.service_rationale}</p><ScoreInterval value={value}/>
    {value.gates.some(g=>g.status!=='pass')&&<section aria-label="Evidence gaps"><h4>Unresolved or failed conditions</h4><ul>{value.gates.filter(g=>g.status!=='pass').map(g=><li key={g.gate}>{human(g.gate)} — {g.status}</li>)}</ul></section>}
    <p className="assessment-scope">Synthetic assessment, not a verified sales opportunity.</p>
    <details><summary>Qualification rationale</summary><div className="qualification-summary"><OpportunitySummary value={value}/></div><Details value={value}/></details>
  </div>;
}
export function PreviewOpportunity({value}:{value:Opportunity}){return <section aria-label="Opportunity assessment"><AssessmentBrief value={value}/></section>;}

const RANKED_PAGE_SIZE=10;
export function RankedOpportunities({refresh,onOpen,register,compact=false,onBrowse,previewItems,previewIndustries,query='',filters=defaultFilters,outcome,selectedId}: {previewItems?:readonly Opportunity[];previewIndustries?:Record<string,string|null>;refresh:number;onOpen:(id:string)=>void;register:(id:string,button:HTMLButtonElement|null)=>void;compact?:boolean;onBrowse?:()=>void;query?:string;filters?:Filters;outcome?:Outcome|'';selectedId?:string|null}) {
  const [result,setResult]=useState<{scope:string;page:Page}|null>(null);
  const [localOutcome,setLocalOutcome]=useState<Outcome|''>('');
  const filter=outcome??localOutcome;
  const scope=JSON.stringify([query,filterKeys.map(key=>filters[key]),filter]);
  const [pagination,setPagination]=useState({scope,offset:0});
  const offset=pagination.scope===scope?pagination.offset:0;
  useEffect(()=>{setPagination({scope,offset:0});},[scope]);
  const requestKey=JSON.stringify([scope,offset,refresh]);
  const current=result?.scope===requestKey?result.page:null;
  const [error,setError]=useState('');
  const [retry,setRetry]=useState(0);
  const id=useId();
  useEffect(()=>{
    const controller=new AbortController();
    setResult(null);setError('');
    const selected=previewItems?.filter(v=>!filter||v.outcome===filter);
    const request=selected?Promise.resolve({items:selected.slice(offset,offset+RANKED_PAGE_SIZE),total:selected.length,limit:RANKED_PAGE_SIZE,offset,company_industries:previewIndustries}):page({q:query,filters,outcome:filter||undefined,offset,limit:RANKED_PAGE_SIZE},controller.signal);
    request.then(p=>{if(!controller.signal.aborted)setResult({scope:requestKey,page:p});})
      .catch(()=>{if(!controller.signal.aborted)setError('Stored opportunities could not be loaded.');});
    return ()=>controller.abort();
  },[requestKey,retry,previewItems,previewIndustries]);
  return <section className={'qualification-ranked'+(compact?' qualification-compact':'')} aria-label="Ranked opportunities" aria-busy={!current&&!error}>
    {!compact&&<><h3>Ranked recorded assessments</h3><p>Qualified opportunities are ranked by conservative lower bound.</p>
      <div className="ranked-toolbar"><label htmlFor={id}>Qualification outcome</label><select id={id} value={filter} onChange={e=>setLocalOutcome(outcomes.find(o=>o===e.target.value)??'')}><option value="">All outcomes</option>{outcomes.map(o=><option key={o} value={o}>{outcomeLabel(o)}</option>)}</select></div></>}
    {error&&<div className="discover-empty ranked-empty"><p role="alert">{error}</p><button className="secondary" onClick={()=>setRetry(n=>n+1)}>Retry opportunities</button></div>}
    {!error&&!current&&<div className="discover-skeleton" role="status" aria-label="Loading stored opportunities">{Array.from({length:3},(_,i)=><div key={i}><Skeleton width="85%" height={10}/><Skeleton width="60%" height={10}/><Skeleton width="45%" height={10}/></div>)}</div>}
    {current&&<><p className={compact?'discover-sr-only':undefined} role="status">{current.total} current opportunity assessments</p><p className="assessment-scope">Recorded test assessments only. Live leads are not scored.</p>
      {previewItems===undefined&&current.items.length>0&&<RankedResultExport opportunities={current.items} query={query}/>}
      {!current.items.length&&<div className="discover-empty ranked-empty"><h3>{filter||query||filterKeys.some(k=>filters[k]!==null)?'No matching assessments':'No opportunities assessed'}</h3>{onBrowse&&<button className="secondary" onClick={onBrowse}>Browse businesses</button>}</div>}
      <ul className="cards">{current.items.map(v=><li key={v.id} className={compact?'result-row ranked-row':undefined} data-selected={selectedId===v.company_id}>
        <button className="company-card" aria-pressed={selectedId===v.company_id} ref={b=>register(v.company_id,b)} onClick={()=>onOpen(v.company_id)}>
          {compact?<><BusinessAvatar id={v.company_id} name={v.business_name??'Unknown business'} industry={current.company_industries?.[v.company_id]??null}/><span className="discover-row-content"><strong>{v.business_name??'Unknown business'}</strong><span>{v.service_label}</span></span><span className="rank-meta"><OutcomeLabel value={v}/><span className="rank-score">Score {score(v)}/100</span></span>
            <span className="rank-evidence"><span className="rank-coverage" aria-hidden="true"><span style={{width:v.coverage+'%'}}/></span><span>{v.coverage}% factor coverage</span></span></>:<OpportunitySummary value={v}/>}
        </button>
        {!compact&&<details><summary>Qualification rationale</summary><Details value={v}/></details>}
      </li>)}</ul>
      {current.total>RANKED_PAGE_SIZE&&<div className="pagination"><button className="secondary" disabled={offset===0} onClick={()=>setPagination({scope,offset:offset-RANKED_PAGE_SIZE})}>Previous</button><span>{offset+1}–{Math.min(offset+RANKED_PAGE_SIZE,current.total)} of {current.total}</span><button className="secondary" disabled={offset+RANKED_PAGE_SIZE>=current.total||offset>=MAX_SEARCH_OFFSET} onClick={()=>setPagination({scope,offset:offset+RANKED_PAGE_SIZE})}>Next</button></div>}
    </>}
  </section>;
}

export function QualificationSection({companyId,onChanged}: {companyId:string;onChanged?:()=>void}) {
  const [options,setOptions] = useState<Choices|null>(null);
  const [current,setCurrent] = useState<Opportunity|null>(null);
  const [selection,setSelection] = useState({http:'',browser:'',adaptive:''});
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [reload,setReload] = useState(0);
  const [loaded,setLoaded] = useState(false);
  const mutation = useRef<AbortController|null>(null);
  const id = useId();
  useEffect(()=>{
    const controller=new AbortController();
    setLoaded(false);setError('');
    Promise.all([choices(companyId,controller.signal),page({company_id:companyId,limit:1},controller.signal)]).then(([o,p])=>{
      if(!controller.signal.aborted){setOptions(o);setCurrent(p.items[0]??null);setLoaded(true);}
    }).catch(()=>{if(!controller.signal.aborted)setError('Stored research or qualification is unavailable.');});
    return ()=>{controller.abort();mutation.current?.abort();};
  },[companyId,reload]);
  async function submit() {
    if(busy||!loaded)return;
    const controller=new AbortController();mutation.current=controller;setBusy(true);setError('');
    try {const result=await evaluate(companyId,selection,controller.signal);if(!controller.signal.aborted){setCurrent(result);onChanged?.();}}
    catch {if(!controller.signal.aborted)setError('Qualification failed. Confirm selected evidence still exists and retry.');}
    finally {if(!controller.signal.aborted)setBusy(false);}
  }
  return <section className="qualification-section" aria-label="Opportunity evaluation">
    <h3>Evidence-backed opportunity</h3><p>Evaluate stored synthetic research only. This does not run an audit, contact collection or model inference.</p>
    {error && <><p role="alert" className="notice">{error}</p><button className="secondary" disabled={busy} onClick={()=>{setSelection({http:'',browser:'',adaptive:''});setReload(n=>n+1);}}>Reload stored research</button></>}
    {!loaded&&!error&&<p role="status">Loading qualification scope…</p>}
    {current&&<AssessmentBrief value={current}/>}
    {options&&loaded&&<form onSubmit={e=>{e.preventDefault();void submit();}} className="qualification-form">
      <label htmlFor={id+'-http'}>Stored HTTP audit</label><select id={id+'-http'} disabled={busy} value={selection.http} onChange={e=>setSelection({http:e.target.value,browser:'',adaptive:''})}>
        <option value="">No audit selected</option>{options.http.map(o=><option key={o.id} value={o.id}>{o.label}</option>)}</select>
      <label htmlFor={id+'-browser'}>Associated browser audit (optional)</label><select id={id+'-browser'} disabled={busy||!selection.http} value={selection.browser} onChange={e=>setSelection(s=>({...s,browser:e.target.value}))}>
        <option value="">None</option>{options.browser.filter(o=>o.httpId===selection.http).map(o=><option key={o.id} value={o.id}>{o.label}</option>)}</select>
      <label htmlFor={id+'-adaptive'}>Associated adaptive investigation (optional)</label><select id={id+'-adaptive'} disabled={busy||!selection.http} value={selection.adaptive} onChange={e=>setSelection(s=>({...s,adaptive:e.target.value}))}>
        <option value="">None</option>{options.adaptive.filter(o=>o.httpId===selection.http).map(o=><option key={o.id} value={o.id}>{o.label}</option>)}</select>
      <p>Existing public contact records are read automatically. Missing contact or audit data remains unknown.</p>
      <button type="submit" disabled={busy}>{busy?'Evaluating stored evidence…':'Evaluate selected synthetic records'}</button>
    </form>}
    {!current&&loaded&&<p role="status">Never evaluated.</p>}
  </section>;
}
