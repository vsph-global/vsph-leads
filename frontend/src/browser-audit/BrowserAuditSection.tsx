import {useEffect,useRef,useState} from 'react';
import {artifactPath,fixtures,getBrowserAudits,runBrowserAudit,type BrowserPage,type Capture,type Fixture,type ParentEvidence} from './api';
import './browser-audit.css';

function Preview({companyId,auditId,capture}: {companyId:string;auditId:string;capture:Capture}) {
  const [failed,setFailed]=useState(false);
  const {artifact:a,measurement:m}=capture;
  return <section className="evidence browser-capture">
    <h5>{m.viewport==='desktop'?'Desktop':'Mobile emulation'} · {m.width} × {m.height}</h5>
    {failed?<p role="alert">Screenshot unavailable or failed its integrity check.</p>:
      <img src={artifactPath(companyId,auditId,a.id)} alt={'Controlled fictional Aster Forge '+m.viewport+' capture'}
        width={m.width} height={m.height} loading="lazy" onError={()=>setFailed(true)}/>}
    <dl>
      <dt>Captured (UTC)</dt><dd><time dateTime={m.captured_at}>{m.captured_at}</time></dd>
      <dt>Fixture target (reference only)</dt><dd>{m.source_url}</dd>
      <dt>Document / client width</dt><dd>{m.scroll_width} / {m.client_width} px</dd>
      <dt>Visual viewport / inner width</dt><dd>{m.visual_width} / {m.inner_width} px</dd>
      <dt>Viewport metadata</dt><dd>{m.viewport_meta?'Present':'Not detected'}</dd>
      <dt>Intentional scroll containers</dt><dd>{m.scrollable_containers}</dd>
      <dt>Resource entries / session duration</dt><dd>{m.resource_entries} / {m.elapsed_ms} ms (synthetic)</dd>
      <dt>Intercepted denied requests</dt><dd>{m.denied_requests}</dd>
      <dt>Versions</dt><dd>Chromium {m.browser_version} · Playwright {m.playwright_version}</dd>
      <dt>Artifact ID</dt><dd>{a.id}</dd><dt>PNG size</dt><dd>{a.byte_size} bytes</dd>
      <dt>SHA-256</dt><dd className="browser-hash">{a.sha256}</dd>
    </dl>
    <details><summary>Sampled fixture destinations ({m.sampled_navigation.length})</summary>
      {m.sampled_navigation.map((n,i)=><p key={i}>{n.status.replaceAll('_',' ')} · {n.url} · {n.reason}</p>)}
    </details>
    <details><summary>Browser checks and evidence ({capture.observations.length})</summary>
      {capture.observations.map(o=><section className="evidence" key={o.evidence_id}>
        <h6>{o.check_id} · {o.status.replaceAll('_',' ')}</h6><p>{o.excerpt}</p>
        <dl><dt>Coverage</dt><dd>{o.coverage.replaceAll('_',' ')}</dd><dt>Evidence ID</dt><dd>{o.evidence_id}</dd>
          <dt>Limitation</dt><dd>{o.limitation}</dd></dl>
      </section>)}
    </details>
  </section>;
}

export function BrowserAuditSection({companyId,parents}: {companyId:string;parents:ParentEvidence[]}) {
  const [offset,setOffset]=useState(0);
  const [refresh,setRefresh]=useState(0);
  const [page,setPage]=useState<BrowserPage|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [parentId,setParentId]=useState('');
  const [fixture,setFixture]=useState<Fixture>('healthy');
  const [confirmed,setConfirmed]=useState(false);
  const [running,setRunning]=useState(false);
  const [message,setMessage]=useState('');
  const [runError,setRunError]=useState('');
  const mutation=useRef<AbortController|null>(null);
  const attempt=useRef<{key:string;id:string}|null>(null);
  const parent=parents.find(p=>p.auditId===parentId);
  const current=page?.offset===offset?page:null;
  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setError('');
    getBrowserAudits(companyId,offset,controller.signal).then(v=>{
      if(!controller.signal.aborted){setPage(v);setLoading(false);}
    }).catch(()=>{
      if(!controller.signal.aborted){setPage(null);setLoading(false);setError('Stored browser audits unavailable or invalid.');}
    });
    return ()=>controller.abort();
  },[companyId,offset,refresh]);
  useEffect(()=>()=>mutation.current?.abort(),[]);
  async function start(){
    if(!parent||!confirmed||running||mutation.current||current?.eligibility.status!=='supported_fixture')return;
    const controller=new AbortController();
    mutation.current=controller;
    setRunning(true);setRunError('');setMessage('');
    const key=parent.auditId+':'+parent.evidenceId+':'+fixture;
    const attemptId=attempt.current?.key===key?attempt.current.id:crypto.randomUUID();
    attempt.current={key,id:attemptId};
    try{
      const result=await runBrowserAudit(companyId,parent,fixture,attemptId,controller.signal);
      if(!controller.signal.aborted){
        attempt.current=null;setConfirmed(false);setOffset(0);setRefresh(n=>n+1);
        setMessage('Synthetic browser audit saved: '+result.status+'.');
      }
    }catch{
      if(!controller.signal.aborted)setRunError('Browser audit rejected or unavailable. Retrying the same selection reuses its request ID.');
    }finally{
      if(!controller.signal.aborted){setRunning(false);mutation.current=null;}
    }
  }
  return <section aria-label="Browser audit" aria-busy={loading||running}>
    <h3>Deeper browser audit</h3>
    <p>Controlled synthetic Chromium rendering only. Live websites are disabled. Opening history does not execute Chromium.</p>
    {loading&&<p role="status">Retrieving browser audit history…</p>}
    {error&&<><p role="alert">{error}</p><button className="secondary" onClick={()=>setRefresh(n=>n+1)}>Retry browser history</button></>}
    {current?.eligibility.status==='supported_fixture'&&<div className="evidence profile-source">
      <h4>Run synthetic browser audit</h4>
      <p>Select passing homepage evidence from the recorded HTTP stage above. Each scenario is an explicit fictional association, not the actual HTTP response body.</p>
      <label>Passing HTTP audit <select disabled={running} value={parent?.auditId??''} onChange={e=>{
        setParentId(e.target.value);setConfirmed(false);setRunError('');
      }}><option value="">Select stored HTTP evidence</option>{parents.map(p=><option key={p.auditId} value={p.auditId}>{p.label}</option>)}</select></label>
      {!parents.length&&<p>Run or locate a passing recorded HTTP audit before starting a browser audit.</p>}
      <p><label>Browser fixture <select value={fixture} disabled={running} onChange={e=>{
        const f=fixtures.find(x=>x===e.target.value);if(f){setFixture(f);setConfirmed(false);setRunError('');}
      }}>{fixtures.map(f=><option key={f} value={f}>{f}</option>)}</select></label></p>
      <p><label><input type="checkbox" checked={confirmed} disabled={running||!parent} onChange={e=>setConfirmed(e.target.checked)}/> Confirm offline synthetic browser execution</label></p>
      <button disabled={!confirmed||!parent||running||loading} onClick={start}>{running?'Capturing synthetic viewports…':'Run browser audit'}</button>
      {runError&&<p role="alert">{runError}</p>}{message&&<p role="status">{message}</p>}
    </div>}
    {current&&<>
      <h4>Browser audit history</h4>
      {!current.items.length&&<p>No stored browser audits.</p>}
      {current.items.map(a=><article className="evidence profile-source" key={a.id}>
        <h4>{a.fixture} · {a.status} · Browser stage</h4>
        <dl><dt>Audit ID</dt><dd>{a.id}</dd><dt>HTTP audit ID</dt><dd>{a.http_audit_id}</dd>
          <dt>HTTP evidence ID</dt><dd>{a.http_evidence_id}</dd>
          <dt>Completed (UTC)</dt><dd><time dateTime={a.completed_at}>{a.completed_at}</time></dd>
          <dt>Versions</dt><dd>{a.catalog_version} · {a.policy_version}</dd>
          <dt>Coverage</dt><dd>{a.captures.length} / 2 viewport captures</dd></dl>
        {a.limitations.map(l=><p key={l}>{l}</p>)}
        {a.captures.map(c=><Preview key={c.artifact.id} companyId={companyId} auditId={a.id} capture={c}/>)}
      </article>)}
      <p>{current.total} stored browser audits</p>
      <button className="secondary" disabled={loading||running||offset===0} onClick={()=>setOffset(n=>n-10)}>Previous browser audits</button>{' '}
      <button className="secondary" disabled={loading||running||offset+10>=current.total||offset>=10000} onClick={()=>setOffset(n=>n+10)}>Next browser audits</button>
    </>}
  </section>;
}
