import {useCallback,useEffect,useRef,useState} from 'react';
import {ProviderSettings} from '../../provider-settings/ProviderSettings';
import {operationsHealth,operationsBackup,operationsRestore,type HealthView} from './api';
import './operations.css';

const label = (value:string) => value.charAt(0).toUpperCase()+value.slice(1).replaceAll('_',' ');

export function OperationsSection({compact=false}:{compact?:boolean}={}) {
  const [health,setHealth]=useState<HealthView|null>(null);
  const [healthState,setHealthState]=useState<'loading'|'ready'|'failed'>('loading');
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [action,setAction]=useState<null|'backup'|'restore'>(null);
  const busy=action!==null;
  const [healthAttempt,setHealthAttempt]=useState(0);
  const [backupDir,setBackupDir]=useState<string>('.vsph-leads/backups');
  const [restorePath,setRestorePath]=useState<string>('');
  const [confirmRestore,setConfirmRestore]=useState(false);
  const mutation=useRef<AbortController|null>(null);

  const loadHealth=useCallback((signal:AbortSignal)=>{
    setHealthState('loading');
    operationsHealth(signal).then(h=>{if(!signal.aborted){setHealth(h);setHealthState('ready');}})
      .catch(()=>{if(!signal.aborted)setHealthState('failed');});
  },[]);

  useEffect(()=>{
    const controller=new AbortController();
    loadHealth(controller.signal);
    return ()=>controller.abort();
  },[loadHealth,healthAttempt]);
  useEffect(()=>()=>mutation.current?.abort(),[]);

  async function backup(){
    if(busy||mutation.current)return;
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
    if(busy||mutation.current||!restorePath||!confirmRestore)return;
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
  const refreshAll=()=>setHealthAttempt(n=>n+1);

  return <div className={'operations-page'+(compact?' is-compact':'')} aria-busy={loading||busy}>
    <section className="ops-provider" aria-label="Provider configuration">
      <ProviderSettings/>
    </section>

    <section className="ops-card" aria-labelledby="ops-health-heading">
      <div className="ops-health-title"><div className="ops-card-head"><h2 id="ops-health-heading">System health</h2><p>Local database and provider status</p></div><button type="button" className="ops-secondary" disabled={loading} onClick={refreshAll}>Recheck status</button></div>
      {healthState==='loading'&&<p role="status">Checking system health…</p>}
      {healthState==='failed'&&<p role="alert">Health check unavailable. <button type="button" className="ops-secondary" disabled={busy} onClick={()=>setHealthAttempt(n=>n+1)}>Retry status</button></p>}
      {health?<ul className="ops-checks">{health.checks.map(check=>{
        const optionalWorker=check.name==='worker'&&['no worker heartbeat; readiness unverified','workers stopped'].includes(check.detail);
        const noProvider=check.name==='provider'&&check.detail==='no provider configured';
        return <li key={check.name} data-state={optionalWorker||noProvider?'neutral':check.status}>
          <div className="ops-check-head"><strong>{check.name==='worker'?'Recorded research worker':label(check.name)}</strong><span className="ops-chip" data-state={optionalWorker||noProvider?'neutral':check.status}>{optionalWorker?'Not running':noProvider?'Not configured':check.status==='ok'?'Ready':check.status==='warn'?'Review':'Unavailable'}</span></div>
          <p>{optionalWorker?'Optional for recorded research. Live discovery does not need this worker.':check.detail}</p>
        </li>;
      })}</ul>:null}
    </section>

    <section className="ops-card" aria-labelledby="ops-backup-heading">
        <div className="ops-card-head"><h2 id="ops-backup-heading">Backup and restore</h2>
          <p>Save a copy of local records, or validate a backup without replacing the active workspace.</p></div>
        {error&&<p className="ops-notice is-error" role="alert">{error}</p>}
        {notice&&<p className="ops-notice" role="status">{notice}</p>}
        <div className="ops-backup-grid"><div className="ops-form">
          <label className="ops-field">Backup directory
            <input type="text" disabled={busy} value={backupDir} onChange={e=>setBackupDir(e.target.value)} placeholder=".vsph-leads/backups"/></label>
          <div className="ops-actions"><button type="button" className="ops-primary" disabled={busy} onClick={()=>void backup()}>{action==='backup'?'Backing up…':'Backup now'}</button></div>
        </div>
        <div className="ops-form">
          <label className="ops-field">Restore from
            <input type="text" disabled={busy} value={restorePath} onChange={e=>setRestorePath(e.target.value)} placeholder="path/to/backup.sqlite3"/></label>
          <label className="ops-check"><input type="checkbox" disabled={busy} checked={confirmRestore} onChange={e=>setConfirmRestore(e.target.checked)}/>
            <span>Create an isolated restore copy; keep the current workspace unchanged.</span></label>
          <div className="ops-actions"><button type="button" className="ops-secondary" disabled={busy||!restorePath||!confirmRestore} onClick={()=>void restore()}>{action==='restore'?'Validating…':'Validate and stage restore'}</button></div>
        </div></div>
      </section>
  </div>;
}
