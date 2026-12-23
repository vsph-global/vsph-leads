import {useEffect,useRef,useState} from 'react';

type Finding={label:string;status:'pass'|'finding'|'unknown';detail:string};
type Check={status:'completed'|'partial'|'unavailable'|'blocked';observed_at:string;source_url:string;findings:Finding[]};
const record=(v:unknown):v is Record<string,unknown>=>v!==null&&typeof v==='object'&&!Array.isArray(v);
function isCheck(v:unknown):v is Check {
  return record(v)&&['completed','partial','unavailable','blocked'].includes(String(v.status))&&
    typeof v.observed_at==='string'&&Number.isFinite(Date.parse(v.observed_at))&&typeof v.source_url==='string'&&
    Array.isArray(v.findings)&&v.findings.every(f=>record(f)&&typeof f.label==='string'&&typeof f.detail==='string'&&
      ['pass','finding','unknown'].includes(String(f.status)));
}
const statusLabels={completed:'Check completed',partial:'Partial observations',unavailable:'Website unavailable',blocked:'Website blocked'} as const;
const findingLabels={pass:'Observed',finding:'Review',unknown:'Unknown'} as const;
export function LiveWebsiteCheck({companyId}:{companyId:string}){
  const [result,setResult]=useState<Check|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const active=useRef<AbortController|null>(null);
  useEffect(()=>()=>active.current?.abort(),[]);
  async function run(){
    if(active.current)return;
    const req=new AbortController();active.current=req;setBusy(true);setError('');setResult(null);
    try{
      const session=await fetch('/api/session',{signal:req.signal,redirect:'error'});
      const token:unknown=await session.json();
      if(!session.ok||!record(token)||typeof token.csrf_token!=='string')throw new Error('Local session unavailable.');
      const response=await fetch('/api/companies/'+encodeURIComponent(companyId)+'/live-website-check',{
        method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':token.csrf_token},body:'{}',signal:req.signal,redirect:'error'});
      if(!response.ok)throw new Error(response.status===409?'No eligible public website is stored for this lead.':'The website check is unavailable. Try again.');
      const value:unknown=await response.json();if(!isCheck(value))throw new Error('Unexpected website check response.');
      if(!req.signal.aborted)setResult(value);
    }catch(e){if(!req.signal.aborted)setError(e instanceof Error?e.message:'Website check failed.');}
    finally{if(active.current===req&&!req.signal.aborted){active.current=null;setBusy(false);}}
  }
  return <section className="profile-decision live-website-check" aria-label="Homepage check">
    <div className="section-title"><h3>Homepage check</h3><button type="button" className="secondary" disabled={busy} onClick={()=>void run()}>{busy?'Checking…':result?'Check again':'Check website'}</button></div>
    <p>Fetches the stored public homepage when you ask. Observations are not a full audit, not saved, and do not generate a qualification score.</p>
    {busy&&<p role="status">Checking the public homepage…</p>}
    {error&&<p role="alert">{error}</p>}
    {result&&<div aria-live="polite"><strong>{statusLabels[result.status]}</strong><p className="profile-live-source">{result.source_url} · {new Date(result.observed_at).toLocaleString()}</p>
      <dl className="profile-facts">{result.findings.map((finding,i)=><div key={i} className="profile-live-field"><dt>{finding.label} <small>{findingLabels[finding.status]}</small></dt><dd>{finding.detail}</dd></div>)}</dl></div>}
  </section>;
}
