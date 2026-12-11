const record = (v:unknown):v is Record<string,unknown> => typeof v==='object'&&v!==null&&!Array.isArray(v);
const str = (v:unknown,max=2048):v is string => typeof v==='string'&&v.length>0&&v.length<=max;
const num = (v:unknown,max:number):v is number => typeof v==='number'&&Number.isInteger(v)&&v>=0&&v<=max;

export interface Schedule {id:string;campaign_id:string;campaign_revision:number;timezone:string;recurrence:string;status:'enabled'|'disabled';last_due:string|null;next_due:string|null;missed_policy:'skip'|'catchup';last_outcome:string|null;created_at:string;}
export interface ScheduleCreate {campaign_id:string;campaign_revision:number;timezone?:string;recurrence:string;missed_policy?:'skip'|'catchup';}
export interface BackupResult {backup_id:string;database_path:string;database_hash:string;artifact_manifest:Record<string,unknown>[];schema_version:string;captured_at:string;size_bytes:number;}
export interface RestoreResult {restored_from:string;restored_to:string;database_hash:string;schema_version:string;validated:boolean;recovered_jobs:number;restored_at:string;}
export interface HealthComponent {name:string;status:'ok'|'warn'|'fail';detail:string;}
export interface HealthView {status:'ok'|'warn'|'fail';checks:HealthComponent[];checked_at:string;}

async function mutate(url:string,signal:AbortSignal,body:unknown={}):Promise<Response>{
  const session=await fetch('/api/session',{signal,redirect:'error'});
  if(!session.ok)throw new Error('Local session unavailable.');
  const token:unknown=await session.json();
  if(!record(token)||!str(token.csrf_token))throw new Error('Invalid local session.');
  return fetch(url,{method:'POST',signal,redirect:'error',
    headers:{'Content-Type':'application/json','X-CSRF-Token':token.csrf_token},
    body:JSON.stringify(body)});
}

export async function operationsHealth(signal:AbortSignal):Promise<HealthView>{
  const r=await fetch('/api/operations/health',{signal,redirect:'error'});
  if(!r.ok)throw new Error('Operations health unavailable.');
  const value:unknown=await r.json();
  if(!record(value)||!['ok','warn','fail'].some(s=>s===value.status)
    ||!Array.isArray(value.checks))throw new Error('Invalid health response.');
  return value as unknown as HealthView;
}

export async function operationsBackup(dir:string,signal:AbortSignal):Promise<BackupResult>{
  const r=await mutate('/api/operations/backup?backup_dir='+encodeURIComponent(dir),signal);
  if(!r.ok)throw new Error('Backup unavailable.');
  const value:unknown=await r.json();
  if(!record(value)||!str(value.backup_id,80)||!str(value.database_path,512)
    ||!str(value.database_hash,128)||!str(value.schema_version,40)
    ||!str(value.captured_at,512)||!num(value.size_bytes,1000000000))throw new Error('Invalid backup response.');
  return value as unknown as BackupResult;
}

export async function operationsRestore(path:string,confirm:boolean,signal:AbortSignal):Promise<RestoreResult>{
  const r=await mutate('/api/operations/restore?path='+encodeURIComponent(path)+'&confirm='+confirm,signal);
  if(!r.ok)throw new Error('Restore unavailable.');
  const value:unknown=await r.json();
  if(!record(value)||!str(value.restored_from,512)||!str(value.restored_to,512)
    ||!str(value.database_hash,128)||!str(value.schema_version,40)
    ||typeof value.validated!=='boolean'||!num(value.recovered_jobs,1000000)
    ||!str(value.restored_at,512))throw new Error('Invalid restore response.');
  return value as unknown as RestoreResult;
}

export async function listSchedules(signal:AbortSignal):Promise<Schedule[]>{
  const r=await fetch('/api/operations/schedules',{signal,redirect:'error'});
  if(!r.ok)throw new Error('Schedules unavailable.');
  const value:unknown=await r.json();
  if(!Array.isArray(value)||!value.every((s:any)=>record(s)&&str(s.id,80)
    &&str(s.campaign_id,80)&&num(s.campaign_revision,1000000)&&str(s.timezone,64)
    &&str(s.recurrence,64)&&['enabled','disabled'].some(x=>x===s.status)
    &&(s.last_due===null||str(s.last_due,512))&&(s.next_due===null||str(s.next_due,512))
    &&['skip','catchup'].some(x=>x===s.missed_policy)
    &&(s.last_outcome===null||str(s.last_outcome,512))&&str(s.created_at,512)))throw new Error('Invalid schedule data.');
  return value as Schedule[];
}

export async function createSchedule(spec:ScheduleCreate,signal:AbortSignal):Promise<Schedule>{
  const r=await mutate('/api/operations/schedules',signal,spec);
  if(!r.ok)throw new Error('Schedule could not be created.');
  const value:unknown=await r.json();
  if(!schedule(value))throw new Error('Invalid schedule response.');
  return value as Schedule;
}

function schedule(v:unknown):v is Schedule{
  return record(v)&&str(v.id,80)&&str(v.campaign_id,80)&&num(v.campaign_revision,1000000)
    &&str(v.timezone,64)&&str(v.recurrence,64)&&['enabled','disabled'].some(x=>x===v.status)
    &&(v.last_due===null||str(v.last_due,512))&&(v.next_due===null||str(v.next_due,512))
    &&['skip','catchup'].some(x=>x===v.missed_policy)
    &&(v.last_outcome===null||str(v.last_outcome,512))&&str(v.created_at,512);
}

export async function enableSchedule(id:string,signal:AbortSignal):Promise<Schedule>{
  return scheduleMutation('/api/operations/schedules/'+encodeURIComponent(id)+'/enable',signal);
}

export async function disableSchedule(id:string,signal:AbortSignal):Promise<Schedule>{
  return scheduleMutation('/api/operations/schedules/'+encodeURIComponent(id)+'/disable',signal);
}

async function scheduleMutation(url:string,signal:AbortSignal):Promise<Schedule>{
  const r=await mutate(url,signal);
  if(!r.ok)throw new Error('Schedule update unavailable.');
  const value:unknown=await r.json();
  if(!schedule(value))throw new Error('Invalid schedule response.');
  return value as Schedule;
}

export async function runDueSchedules(signal:AbortSignal):Promise<{processed:number}>{
  const r=await mutate('/api/operations/schedules/run-due',signal);
  if(!r.ok)throw new Error('Run schedules unavailable.');
  const value:unknown=await r.json();
  if(!record(value)||!num(value.processed,1000000))throw new Error('Invalid run schedules response.');
  return value as {processed:number};
}
