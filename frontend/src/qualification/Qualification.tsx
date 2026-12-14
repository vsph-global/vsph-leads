import {useEffect, useId, useRef, useState} from 'react';
import {choices, evaluate, page, type Choices, type Opportunity, type Outcome, type Page} from './api';
import './qualification.css';
import {ScoreInterval} from './ScoreInterval';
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
    <p>Rubric: {v.rubric_version} · Mapping: {v.mapping_version} · Policy: {v.policy_version}</p>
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
    <h4>Limitations</h4><ul>{v.limitations.map(l=><li key={l}>{l}</li>)}</ul>
  </div>;
}

export function PreviewOpportunity({value}:{value:Opportunity}){return <section aria-label="Opportunity assessment"><OpportunitySummary value={value}/><ScoreInterval value={value}/><Details value={value}/></section>;}

export function RankedOpportunities({refresh,onOpen,register,compact=false,onBrowse,previewItems}: {previewItems?:readonly Opportunity[];refresh:number; onOpen:(id:string)=>void; register:(id:string,button:HTMLButtonElement|null)=>void;compact?:boolean;onBrowse?:()=>void}) {
  const [result,setResult] = useState<Page|null>(null);
  const [filter,setFilter] = useState<Outcome|''>('');
  const [offset,setOffset] = useState(0);
  const [error,setError] = useState('');
  const [retry,setRetry] = useState(0);
  const id = useId();
  useEffect(()=>{
    const controller=new AbortController();
    setResult(null);setError('');
    const selected=previewItems?.filter(v=>!filter||v.outcome===filter);
    const request=selected?Promise.resolve({items:selected.slice(offset,offset+10),total:selected.length,limit:10,offset}):page({outcome:filter || undefined,offset,limit:10},controller.signal);
    request.then(r=>{if(!controller.signal.aborted)setResult(r);})
      .catch(()=>{if(!controller.signal.aborted)setError('Stored opportunities could not be loaded.');});
    return ()=>controller.abort();
  },[refresh,filter,offset,retry,previewItems]);
  return <section className="qualification-ranked" aria-label="Ranked opportunities">
    {!compact&&<><h3>Ranked synthetic opportunities</h3><p>All stored assessments, independent of the business search. Qualified opportunities are ranked by conservative lower bound.</p></>}
    <div className="ranked-toolbar"><label className={compact?'discover-sr-only':undefined} htmlFor={id}>Qualification outcome</label>
    <select id={id} value={filter} onChange={e=>{const v=e.target.value;setFilter(v==='qualified'||v==='inconclusive'||v==='rejected'?v:'');setOffset(0);}}>
      <option value="">All outcomes</option><option value="qualified">Qualified</option><option value="inconclusive">Inconclusive</option><option value="rejected">Rejected</option>
    </select>{compact&&<button className="secondary" type="button" onClick={()=>setRetry(n=>n+1)}>Refresh</button>}</div>
    {error && <><p role="alert" className="notice">{error}</p><button className="secondary" onClick={()=>setRetry(n=>n+1)}>Retry opportunities</button></>}
    {!error && !result && <p role="status">Loading stored opportunities…</p>}
    {result && <>{(!compact||result.total>0)&&<p role="status">{result.total} current opportunity assessments</p>}
      {!result.items.length && (compact?<div className="discover-empty ranked-empty" role="status"><h3>{filter?'No matching assessments':'No opportunities assessed'}</h3>{filter?<button className="secondary" onClick={()=>{setFilter('');setOffset(0);}}>Clear outcome</button>:<><p>Evaluate a stored business.</p>{onBrowse&&<button className="secondary" onClick={onBrowse}>Browse businesses</button>}</>}</div>:<p>No stored opportunities in this view. Select a business and its Opportunity section to evaluate stored research.</p>)}
      <ul className="cards">{result.items.map(v=><li key={v.id}>
        <button className="company-card" ref={b=>register(v.company_id,b)} onClick={()=>onOpen(v.company_id)}><OpportunitySummary value={v}/></button>
        <details><summary>Qualification rationale</summary><Details value={v}/></details>
      </li>)}</ul>
      {result.total > 10 && <div className="pagination"><button className="secondary" disabled={offset===0} onClick={()=>setOffset(n=>n-10)}>Previous opportunities</button>
        <span>{offset+1}–{Math.min(offset+10,result.total)} of {result.total}</span>
        <button className="secondary" disabled={offset+10>=result.total || offset>=10000} onClick={()=>setOffset(n=>n+10)}>Next opportunities</button></div>}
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
    {current ? <><div className="company-card qualification-summary"><OpportunitySummary value={current}/></div><ScoreInterval value={current}/><Details value={current}/></>
      : loaded&&<p role="status">Never evaluated.</p>}
  </section>;
}
