import {useCallback,useEffect,useRef,useState} from 'react';
import {ProviderSettings} from '../../provider-settings/ProviderSettings';
import {operationsHealth,operationsBackup,operationsRestore,listSchedules,createSchedule as createScheduleApi,enableSchedule,disableSchedule,runDueSchedules,type Schedule,type HealthView} from './api';

const label = (value:string) => value.replaceAll('_',' ');

export function OperationsSection() {
  const [health,setHealth]=useState<HealthView|null>(null);
  const [schedules,setSchedules]=useState<Schedule[]>([]);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [busy,setBusy]=useState(false);
  const [attempt,setAttempt]=useState(0);
  const [backupDir,setBackupDir]=useState<string>('.vsph-leads/backups');
  const [restorePath,setRestorePath]=useState<string>('');
  const [confirmRestore,setConfirmRestore]=useState(false);
  const [scheduleCampaignId,setScheduleCampaignId]=useState<string>('');
  const [scheduleRevision,setScheduleRevision]=useState<number>(1);
  const [scheduleTimezone,setScheduleTimezone]=useState<string>('UTC');
  const [scheduleRecurrence,setScheduleRecurrence]=useState<string>('daily 02:00');
  const [scheduleMissedPolicy,setScheduleMissedPolicy]=useState<'skip'|'catchup'>('skip');
  const mutation=useRef<AbortController|null>(null);

  const loadHealth=useCallback((signal:AbortSignal)=>{
    operationsHealth(signal).then(h=>{if(!signal.aborted)setHealth(h);})
      .catch(()=>{if(!signal.aborted)setError('Health check unavailable.');});
  },[]);

  const loadSchedules=useCallback((signal:AbortSignal)=>{
    listSchedules(signal).then(s=>{if(!signal.aborted)setSchedules(s);})
      .catch(()=>{if(!signal.aborted)setError('Schedules unavailable.');});
  },[]);

  useEffect(()=>{
    setLoading(true);setError('');
    const controller=new AbortController();
    loadHealth(controller.signal);
    loadSchedules(controller.signal);
    setLoading(false);
    return ()=>controller.abort();
  },[loadHealth,loadSchedules,attempt]);
  useEffect(()=>()=>mutation.current?.abort(),[]);

  async function backup(){
    if(busy||mutation.current)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      const result=await operationsBackup(backupDir,controller.signal);
      if(controller.signal.aborted)return;
      setNotice(`Backup created: ${result.database_path} (${result.artifact_manifest.length} artifacts).`);
    }catch{
      if(!controller.signal.aborted)setError('Backup failed.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }

  async function restore(){
    if(busy||mutation.current||!restorePath||!confirmRestore)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      const result=await operationsRestore(restorePath,false,controller.signal);
      if(controller.signal.aborted)return;
      setNotice(`Validated isolated workspace: ${result.restored_to}. Active workspace unchanged.`);
      setConfirmRestore(false);
    }catch{
      if(!controller.signal.aborted)setError('Restore failed.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }

  async function createSchedule(){
    if(busy||mutation.current)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      const result=await createScheduleApi({
        campaign_id:scheduleCampaignId,
        campaign_revision:scheduleRevision,
        timezone:scheduleTimezone,
        recurrence:scheduleRecurrence,
        missed_policy:scheduleMissedPolicy,
      },controller.signal);
      if(controller.signal.aborted)return;
      setSchedules([result,...schedules]);
      setNotice(`Schedule created: ${result.id}.`);
    }catch{
      if(!controller.signal.aborted)setError('Schedule could not be created.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }

  async function toggleSchedule(id:string,enable:boolean){
    if(busy||mutation.current)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      const result=await (enable?enableSchedule(id,controller.signal):disableSchedule(id,controller.signal));
      if(controller.signal.aborted)return;
      setSchedules(schedules.map(s=>s.id===id?result:s));
      setNotice(`Schedule ${enable?'enabled':'disabled'}.`);
    }catch{
      if(!controller.signal.aborted)setError('Schedule update failed.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }

  async function runSchedules(){
    if(busy||mutation.current)return;
    const controller=new AbortController();
    mutation.current=controller;setBusy(true);setError('');setNotice('');
    try{
      const result=await runDueSchedules(controller.signal);
      if(controller.signal.aborted)return;
      setNotice(`Processed ${result.processed} schedule(s).`);
      loadSchedules(controller.signal);
    }catch{
      if(!controller.signal.aborted)setError('Schedule run failed.');
    }finally{
      if(!controller.signal.aborted){setBusy(false);mutation.current=null;}
    }
  }

  return (
    <section aria-label="Local operations" aria-busy={loading||busy}>
      <ProviderSettings/>
      <h3>Local operations</h3>
      <p>Backup/restore, schedule management, and system health. Local-only; no external actions.</p>
      {loading&&<p role="status">Loading operations status…</p>}
      {error&&(<><p role="alert">{error}</p><button className="secondary" onClick={()=>setAttempt(n=>n+1)}>Retry</button></>)}
      {!loading&&health&&(
        <>
          <h4>System health</h4>
          <div style={{display:'flex',gap:'16px',flexWrap:'wrap',marginBottom:'12px'}}>
            {health.checks.map((c)=>(<div key={c.name} style={{padding:'8px 12px',border:'1px solid var(--border)',borderRadius:'6px',minWidth:'140px'}}>
              <strong>{label(c.name)}</strong>
              <span style={{marginLeft:'8px',padding:'2px 6px',borderRadius:'4px',fontSize:'11px',
                background:(c.status==='ok'?'var(--success-bg)':c.status==='warn'?'var(--warn-bg)':'var(--danger-bg)'),
                color:(c.status==='ok'?'var(--success-fg)':c.status==='warn'?'var(--warn-fg)':'var(--danger-fg)')}}>
                {label(c.status)}
              </span>
              <p style={{fontSize:'12px',marginTop:'4px',color:'var(--muted)'}}>{c.detail}</p>
            </div>))}
          </div>
          <h4>Backup / restore</h4>
          <div className="evidence profile-source">
            <label>Backup directory <input type="text" disabled={busy} value={backupDir}
              onChange={e=>setBackupDir(e.target.value)} placeholder=".vsph-leads/backups"/></label>
            <button disabled={busy} onClick={backup}>
              {busy?'Backing up…':'Backup now'}
            </button>
            <label>Restore from <input type="text" disabled={busy} value={restorePath}
              onChange={e=>setRestorePath(e.target.value)} placeholder="path/to/backup.sqlite3"/></label>
            <label><input type="checkbox" disabled={busy} checked={confirmRestore}
              onChange={e=>setConfirmRestore(e.target.checked)}/>
              I confirm creation of an isolated validated restore copy. Active replacement is disabled.</label>
            <button disabled={busy||!restorePath||!confirmRestore} onClick={restore}>
              {busy?'Restoring…':'Validate and stage restore'}
            </button>
            {notice&&<p role="status">{notice}</p>}
          </div>
          <h4>Schedules</h4>
          <div className="evidence profile-source">
            <label>Campaign ID <input type="text" disabled={busy} value={scheduleCampaignId}
              onChange={e=>setScheduleCampaignId(e.target.value)} placeholder="campaign draft ID"/></label>
            <label>Revision <input type="number" disabled={busy} value={scheduleRevision}
              onChange={e=>setScheduleRevision(Number(e.target.value)||1)} min="1"/></label>
            <label>Timezone <input type="text" disabled={busy} value={scheduleTimezone}
              onChange={e=>setScheduleTimezone(e.target.value)} placeholder="UTC"/></label>
            <label>Recurrence <input type="text" disabled={busy} value={scheduleRecurrence}
              onChange={e=>setScheduleRecurrence(e.target.value)} placeholder="daily 02:00"/></label>
            <label>Missed policy <select disabled={busy} value={scheduleMissedPolicy}
              onChange={e=>setScheduleMissedPolicy(e.target.value as 'skip'|'catchup')}>
              <option value="skip">Skip missed</option>
              <option value="catchup">Catch up missed</option>
            </select></label>
            <button disabled={busy||!scheduleCampaignId} onClick={createSchedule}>
              {busy?'Creating…':'Create schedule'}
            </button>
            {notice&&<p role="status">{notice}</p>}
            <div style={{marginTop:'8px'}}>
              <button disabled={busy||!schedules.length} onClick={runSchedules}>
                {busy?'Running…':'Run due schedules now'}
              </button>
              <span style={{marginLeft:'8px',fontSize:'12px',color:'var(--muted)'}}>
                One campaign at a time; skips overlaps
              </span>
            </div>
            {schedules.length===0?(
              <p>No schedules defined.</p>
            ):(
              <table style={{width:'100%',borderCollapse:'collapse',marginTop:'8px'}}>
                <thead>
                  <tr>
                    <th style={{textAlign:'left',padding:'4px'}}>Campaign</th>
                    <th style={{textAlign:'left',padding:'4px'}}>Status</th>
                    <th style={{textAlign:'left',padding:'4px'}}>Next due</th>
                    <th style={{textAlign:'left',padding:'4px'}}>Outcome</th>
                    <th style={{textAlign:'right',padding:'4px'}}>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {schedules.map((s)=>(<tr key={s.id}>
                    <td style={{padding:'4px'}}>{label(s.campaign_id)}</td>
                    <td style={{padding:'4px'}}>{label(s.status)}</td>
                    <td style={{padding:'4px'}}>{s.next_due??'—'}</td>
                    <td style={{padding:'4px'}}>{s.last_outcome??'—'}</td>
                    <td style={{padding:'4px'}}>
                      <button disabled={busy} onClick={()=>s.status==='enabled'?toggleSchedule(s.id,false):toggleSchedule(s.id,true)}>
                        {s.status==='enabled'?'Disable':'Enable'}
                      </button>
                    </td>
                  </tr>))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </section>
  );
}
