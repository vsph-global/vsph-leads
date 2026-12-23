import {useCallback,useEffect,useRef,useState} from 'react';
import {ProviderSettings} from '../../provider-settings/ProviderSettings';
import {operationsHealth,operationsBackup,operationsRestore,type HealthView,type HealthComponent} from './api';
import './operations.css';

const exampleHealth:HealthView={status:'warn',checked_at:'2026-12-16T10:30:00Z',checks:[
  {name:'database',status:'ok',detail:'Illustrative example: local records available'},
  {name:'worker',status:'warn',detail:'workers stopped'},
  {name:'provider',status:'warn',detail:'provider configured; illustrative connection status; no test run'},
]};

const label = (value:string) => value.charAt(0).toUpperCase()+value.slice(1).replaceAll('_',' ');

function presentHealth(check:HealthComponent){
  if(check.name==='database'){
    return check.status==='ok'
      ? {label:'Database',status:'Ready',tone:'ok',description:'Your local records are available.'}
      : {label:'Database',status:'Needs attention',tone:check.status,description:'Check local storage before saving or running research.'};
  }
  if(check.name==='worker'){
    const stopped=['no worker heartbeat; readiness unverified','workers stopped'].includes(check.detail);
    if(stopped)return {label:'Recorded research worker',status:'Not running',tone:'neutral',description:'Optional. Live lead discovery does not need this worker.'};
    return check.status==='ok'
      ? {label:'Recorded research worker',status:'Ready',tone:'ok',description:'Available for recorded research.'}
      : {label:'Recorded research worker',status:'Needs attention',tone:check.status,description:'Recorded research may need a restart. Live discovery can still run.'};
  }
  if(check.name==='provider'){
    if(check.detail.includes('no provider configured')||check.detail.includes('credential missing')||check.detail.includes('selected model absent')){
      return {label:'AI provider',status:'Needs setup',tone:'neutral',description:'Choose a provider, add a key if required, and select a model above.'};
    }
    if(check.detail.startsWith('provider configured;')){
      return {label:'AI provider',status:'Configured',tone:'ok',description:'A connection test is optional. Live connectivity has not been verified by this check.'};
    }
    return {label:'AI provider',status:'Needs attention',tone:check.status,description:'Review your provider settings above.'};
  }
  return {label:label(check.name),status:check.status==='ok'?'Ready':'Needs attention',tone:check.status,description:check.status==='ok'?'Available.':'Review the technical diagnostics if the issue persists.'};
}

export function OperationsSection({compact=false,preview=false}:{compact?:boolean;preview?:boolean}={}) {
  const [health,setHealth]=useState<HealthView|null>(preview?exampleHealth:null);
  const [healthState,setHealthState]=useState<'loading'|'ready'|'failed'>(preview?'ready':'loading');
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [action,setAction]=useState<null|'backup'|'restore'>(null);
  const busy=action!==null;
  const [healthAttempt,setHealthAttempt]=useState(0);
  const [backupDir,setBackupDir]=useState<string>(preview?'example/backups':'.vsph-leads/backups');
  const [restorePath,setRestorePath]=useState<string>(preview?'example/backups/leads-example.sqlite3':'');
  const [confirmRestore,setConfirmRestore]=useState(false);
  const mutation=useRef<AbortController|null>(null);

  const loadHealth=useCallback((signal:AbortSignal)=>{
    if(preview)return;
    setHealthState('loading');
    operationsHealth(signal).then(h=>{if(!signal.aborted){setHealth(h);setHealthState('ready');}})
      .catch(()=>{if(!signal.aborted)setHealthState('failed');});
  },[preview]);

  useEffect(()=>{
    if(preview)return;
    const controller=new AbortController();
    loadHealth(controller.signal);
    return ()=>controller.abort();
  },[loadHealth,healthAttempt,preview]);
  useEffect(()=>()=>mutation.current?.abort(),[]);

  async function backup(){
    if(preview||busy||mutation.current)return;
    const controller=new AbortController();
    mutation.current=controller;setAction('backup');setError('');setNotice('');
    try{
      const result=await operationsBackup(backupDir,controller.signal);
      if(controller.signal.aborted)return;
      setNotice(`Backup created at ${result.database_path} with ${result.artifact_manifest.length} stored artifacts.`);
    }catch{
      if(!controller.signal.aborted)setError('Backup failed.');
    }finally{
      if(!controller.signal.aborted){setAction(null);mutation.current=null;}
    }
  }

  async function restore(){
    if(preview||busy||mutation.current||!restorePath||!confirmRestore)return;
    const controller=new AbortController();
    mutation.current=controller;setAction('restore');setError('');setNotice('');
    try{
      const result=await operationsRestore(restorePath,false,controller.signal);
      if(controller.signal.aborted)return;
      setNotice(`Validated an isolated copy at ${result.restored_to}. The active workspace was not changed.`);
      setConfirmRestore(false);
    }catch{
      if(!controller.signal.aborted)setError('Restore failed.');
    }finally{
      if(!controller.signal.aborted){setAction(null);mutation.current=null;}
    }
  }

  const loading=healthState==='loading';
  const refreshAll=useCallback(()=>{if(!preview)setHealthAttempt(n=>n+1);},[preview]);

  return <div className={'operations-page'+(compact?' is-compact':'')} aria-busy={loading||busy}>
    <section className="ops-provider" aria-label="Provider configuration">
      <ProviderSettings preview={preview} onChanged={refreshAll}/>
    </section>

    <section className="ops-card" aria-labelledby="ops-health-heading">
      <div className="ops-health-title"><div className="ops-card-head"><h2 id="ops-health-heading">System health</h2>{preview&&<p>Illustrative system health, not your local status.</p>}</div><button type="button" className="ops-secondary" disabled={loading||preview} onClick={refreshAll}>Recheck status</button></div>
      {healthState==='loading'&&<p role="status">Checking system health…</p>}
      {healthState==='failed'&&<p role="alert">Health check unavailable.{health?' Showing the last known status.':''} <button type="button" className="ops-secondary" disabled={busy||preview} onClick={()=>setHealthAttempt(n=>n+1)}>Retry status</button></p>}
      {health&&<><ul className="ops-checks">{health.checks.filter(check=>check.name!=='worker').map(check=>{
        const item=presentHealth(check);
        return <li key={check.name} data-state={item.tone}>
          <div className="ops-check-head"><strong>{item.label}</strong><span className="ops-chip" data-state={item.tone}>{item.status}</span></div>
          {item.tone!=='ok'&&<p>{item.description}</p>}
        </li>;
      })}</ul>
      <details className="ops-diagnostics"><summary>Workspace details and diagnostics</summary>
        <ul className="ops-checks ops-worker-check">{health.checks.filter(check=>check.name==='worker').map(check=>{
          const item=presentHealth(check);return <li key={check.name} data-state={item.tone}><div className="ops-check-head"><strong>{item.label}</strong><span className="ops-chip" data-state={item.tone}>{item.status}</span></div><p>{item.description}</p></li>;
        })}</ul>
        <dl>{health.checks.map(check=><div key={check.name}><dt>{presentHealth(check).label}</dt><dd>{check.detail}</dd></div>)}</dl>
      </details></>}
    </section>

    <section className="ops-card" aria-labelledby="ops-backup-heading">
        {error&&<p className="ops-notice is-error" role="alert">{error}</p>}
        {notice&&<p className="ops-notice" role="status">{notice}</p>}
        <details className="ops-backup-disclosure"><summary id="ops-backup-heading">Backup and restore</summary>
          <p>{preview?'Example paths only. No backup or restore is performed in this preview.':'Save a copy of local records, or validate a backup without replacing the active workspace.'}</p>
        <div className="ops-backup-grid"><div className="ops-form">
          <label className="ops-field">Backup directory
            <input type="text" disabled={busy||preview} value={backupDir} onChange={e=>setBackupDir(e.target.value)} placeholder=".vsph-leads/backups"/></label>
          <div className="ops-actions"><button type="button" className="ops-primary" disabled={busy||preview} onClick={()=>void backup()}>{action==='backup'?'Backing up…':'Backup now'}</button></div>
        </div>
        <div className="ops-form">
          <label className="ops-field">Restore from
            <input type="text" disabled={busy||preview} value={restorePath} onChange={e=>setRestorePath(e.target.value)} placeholder="path/to/backup.sqlite3"/></label>
          <label className="ops-check"><input type="checkbox" disabled={busy||preview} checked={confirmRestore} onChange={e=>setConfirmRestore(e.target.checked)}/>
            <span>Create an isolated restore copy; keep the current workspace unchanged.</span></label>
          <div className="ops-actions"><button type="button" className="ops-secondary" disabled={busy||preview||!restorePath||!confirmRestore} onClick={()=>void restore()}>{action==='restore'?'Validating…':'Validate and stage restore'}</button></div>
        </div></div></details>
      </section>
  </div>;
}
