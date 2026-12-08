import {useEffect,useRef,useState} from 'react';
import {fixtures,getAudits,runAudit,type AuditPage,type Fixture} from './api';
import {BrowserAuditSection} from '../browser-audit/BrowserAuditSection';

export function AuditSection({companyId}: {companyId:string}) {
  const [offset,setOffset]=useState(0);
  const [refresh,setRefresh]=useState(0);
  const [page,setPage]=useState<AuditPage|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [fixture,setFixture]=useState<Fixture>('healthy');
  const [confirmed,setConfirmed]=useState(false);
  const [running,setRunning]=useState(false);
  const [runError,setRunError]=useState('');
  const [message,setMessage]=useState('');
  const attempt=useRef<string|null>(null);
  const mutation=useRef<AbortController|null>(null);
  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setError('');
    getAudits(companyId,offset,controller.signal).then(value=>{
      if(!controller.signal.aborted){setPage(value);setLoading(false);}
    }).catch(()=>{
      if(!controller.signal.aborted){setPage(null);setError('Stored audits could not be loaded or validated.');setLoading(false);}
    });
    return ()=>controller.abort();
  },[companyId,offset,refresh]);
  useEffect(()=>()=>mutation.current?.abort(),[]);
  async function start(){
    if(!confirmed||running||mutation.current||page?.eligibility.status!=='supported_fixture')return;
    const controller=new AbortController();
    mutation.current=controller;
    setRunning(true);setRunError('');setMessage('');
    try{
      attempt.current ??= crypto.randomUUID();
      const audit=await runAudit(companyId,fixture,attempt.current,controller.signal);
      if(!controller.signal.aborted){
        attempt.current=null;setConfirmed(false);setOffset(0);setRefresh(x=>x+1);
        setMessage('Synthetic audit saved: '+audit.status+'.');
      }
    }catch{
      if(!controller.signal.aborted)setRunError('Audit result unavailable. Retry uses the same request ID.');
    }finally{
      if(!controller.signal.aborted){setRunning(false);mutation.current=null;}
    }
  }
  const current=page?.offset===offset?page:null;
  const parents=(current?.items??[]).flatMap(a=>{
    const o=a.observations.find(o=>o.check_id==='A-01'&&o.status==='pass'&&o.source_url==='https://aster.example.test/');
    return o?[{auditId:a.id,evidenceId:o.evidence_id,label:a.fixture+' · '+a.completed_at}]:[];
  });
  return <section aria-label="Website audit" aria-busy={loading||running}>
    <h3>Website audit</h3>
    <p>Stored results only until explicitly confirmed. Fictional recorded HTTP responses; no live website access.</p>
    {loading&&<p role="status">Retrieving stored audits…</p>}
    {error&&<><p role="alert">{error}</p><button className="secondary" onClick={()=>setRefresh(x=>x+1)}>Retry stored audits</button></>}
    {current&&<><dl className="profile-facts"><dt>Target eligibility</dt><dd>{current.eligibility.status.replaceAll('_',' ')}</dd>
      <dt>Website target (reference only)</dt><dd>{current.eligibility.target??'Unknown'}</dd><dt>Reason</dt><dd>{current.eligibility.reason}</dd></dl>
      {current.eligibility.status==='supported_fixture'&&<div className="evidence profile-source">
        <h4>Run a new synthetic audit</h4><p>Maximum eight recorded requests; real network disabled. Results are historical fixture observations, not official website verification.</p>
        <label>Recorded scenario <select disabled={running} value={fixture} onChange={e=>{
          const value=fixtures.find(f=>f===e.target.value);
          if(value){setFixture(value);attempt.current=null;setConfirmed(false);setRunError('');}
        }}>{fixtures.map(f=><option value={f} key={f}>{f.replaceAll('_',' ')}</option>)}</select></label>
        <p><label><input type="checkbox" checked={confirmed} disabled={running} onChange={e=>setConfirmed(e.target.checked)}/> Confirm synthetic fixture replay</label></p>
        <button disabled={!confirmed||running||loading} onClick={start}>{running?'Running recorded audit…':'Run synthetic audit'}</button>
        {runError&&<p role="alert">{runError}</p>}{message&&<p role="status">{message}</p>}
      </div>}
      <h3>Audit history</h3>
      {!current.items.length?<p>No stored audits on this page.</p>:current.items.map(a=><article className="evidence profile-source" key={a.id}>
        <h4>{a.fixture.replaceAll('_',' ')} · {a.status}</h4>
        <dl><dt>Audit ID</dt><dd>{a.id}</dd><dt>Captured (UTC, replay)</dt><dd><time dateTime={a.completed_at}>{a.completed_at}</time></dd>
          <dt>Target</dt><dd>{a.website_target}</dd><dt>Coverage</dt><dd>{a.measured_checks} of {a.intended_checks} catalog checks measured in fixture</dd>
          <dt>Recorded requests</dt><dd>{a.requests_used} / {a.request_limit}</dd>
          <dt>Recorded bytes / duration</dt><dd>{a.recorded_bytes} bytes / {a.recorded_elapsed_ms} ms (simulated)</dd>
          <dt>Versions</dt><dd>{a.catalog_version} · {a.policy_version}</dd></dl>
        {a.limitations.map(l=><p key={l}>{l}</p>)}
        <details><summary>Inspect check results and evidence ({a.observations.length})</summary>
          {a.observations.map(o=><section key={o.evidence_id} className="evidence">
            <h5>{o.check_id} · {o.status.replaceAll('_',' ')}</h5><p>{o.excerpt}</p>
            <dl><dt>Coverage</dt><dd>{o.coverage.replaceAll('_',' ')}</dd><dt>Source (reference only)</dt><dd>{o.source_url}</dd>
              <dt>Evidence ID</dt><dd>{o.evidence_id}</dd><dt>Captured at (UTC)</dt><dd><time dateTime={o.captured_at}>{o.captured_at}</time></dd>
              <dt>Limitations</dt><dd>{o.limitation}</dd></dl>
          </section>)}</details>
      </article>)}
      <p>{current.total} stored audits</p>
      <button className="secondary" disabled={loading||running||offset===0} onClick={()=>setOffset(n=>n-10)}>Previous audits</button>{' '}
      <button className="secondary" disabled={loading||running||offset+10>=current.total||offset>=10000} onClick={()=>setOffset(n=>n+10)}>Next audits</button>
    </>}
    <BrowserAuditSection companyId={companyId} parents={parents}/>
  </section>;
}
