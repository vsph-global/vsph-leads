import {type Fixture, fixtures} from '../http-audit/api';

export const runStatuses = ['queued','running','cancelling','recoverable','completed','partial','cancelled','failed'] as const;
export type RunStatus = typeof runStatuses[number];
export const jobStates = ['queued','leased','running','succeeded','failed','cancelled','recoverable'] as const;
export type JobState = typeof jobStates[number];
export const eventTypes = ['RUN_QUEUED','RUN_STARTED','RUN_CANCELLING','RUN_RECOVERABLE','RECOVERY_STARTED','JOB_LEASED','CHECKPOINT_SAVED','TOOL_STARTED','TOOL_COMPLETED','TOOL_FAILED','MODEL_REQUESTED','MODEL_COMPLETED','MODEL_FAILED','ACTION_DENIED','JOB_TERMINATED','RUN_TERMINATED'] as const;
export type EventType = typeof eventTypes[number];

interface Limits {model_decisions:number;tool_calls:number;http_requests:number}
interface RunConfig {
  schema_version:1;handler:'synthetic_http_audit_v1';company_id:string;business_name:string|null;
  website_target:string;fixture:Fixture;request_limit:number;skill_id:string;skill_version:number;
  effective:Record<string,unknown>;policy_version:'synthetic-http-v1';catalog_version:'http-v1';limits:Limits;
}
export interface Draft {id:string;company_id:string;created_at:string;config:RunConfig}
interface Checkpoint {phase:'intent'|'result';audit_request_id:string;audit_id:string|null;audit_status:'completed'|'partial'|'blocked'|'error'|null}
interface JobResult {audit_id:string;audit_status:'completed'|'partial'|'blocked'|'error';requests_used:number;measured_checks:number;intended_checks:number}
interface Job {id:string;state:JobState;attempt:number;lease_owner:string|null;lease_expires_at:string|null;checkpoint:Checkpoint|null;result:JobResult|null;stop_reason:string|null}
export interface Run {id:string;draft_id:string;company_id:string;config:RunConfig;status:RunStatus;stop_reason:string|null;budget:Limits;created_at:string;started_at:string|null;completed_at:string|null;updated_at:string;last_sequence:number;job:Job}
export interface RunEvent {event_id:string;sequence:number;event_type:EventType;job_id:string|null;attempt:number|null;created_at:string;payload:Record<string,unknown>}
export interface EventBatch {items:RunEvent[];status:RunStatus;terminal:boolean}
export const terminalStatuses = new Set<RunStatus>(['completed','partial','cancelled','failed']);

const record = (v:unknown):v is Record<string,unknown> => typeof v==='object'&&v!==null&&!Array.isArray(v);
const str = (v:unknown,max=2048):v is string => typeof v==='string'&&v.length>0&&v.length<=max;
const text = (v:unknown,max=2048):v is string => typeof v==='string'&&v.length<=max;
const num = (v:unknown,max:number):v is number => typeof v==='number'&&Number.isInteger(v)&&v>=0&&v<=max;
const utc = (v:unknown):v is string => typeof v==='string'&&/(?:Z|\+00:00)$/.test(v)&&Number.isFinite(Date.parse(v));
const oneOf = <T extends string>(values:readonly T[],v:unknown):v is T => values.some(x=>x===v);
const limits = (v:unknown):v is Limits => record(v)&&num(v.model_decisions,8)&&num(v.tool_calls,12)&&num(v.http_requests,500);
function config(v:unknown,company:string):v is RunConfig {
  return record(v)&&v.schema_version===1&&v.handler==='synthetic_http_audit_v1'&&v.company_id===company&&
    (v.business_name===null||text(v.business_name,200))&&str(v.website_target)&&oneOf(fixtures,v.fixture)&&
    num(v.request_limit,12)&&v.skill_id==='website_audit'&&v.skill_version===1&&record(v.effective)&&
    v.policy_version==='synthetic-http-v1'&&v.catalog_version==='http-v1'&&
    limits(v.limits)&&v.limits.model_decisions===0&&v.limits.tool_calls===1&&v.limits.http_requests===v.request_limit;
}
function checkpoint(v:unknown):v is Checkpoint {
  return record(v)&&(v.phase==='intent'||v.phase==='result')&&str(v.audit_request_id)&&
    (v.audit_id===null||str(v.audit_id))&&(v.audit_status===null||['completed','partial','blocked','error'].some(s=>s===v.audit_status));
}
function result(v:unknown):v is JobResult {
  return record(v)&&str(v.audit_id)&&['completed','partial','blocked','error'].some(s=>s===v.audit_status)&&
    num(v.requests_used,12)&&num(v.measured_checks,14)&&num(v.intended_checks,14);
}
function job(v:unknown):v is Job {
  return record(v)&&str(v.id)&&oneOf(jobStates,v.state)&&num(v.attempt,1000)&&
    (v.lease_owner===null||text(v.lease_owner,80))&&(v.lease_expires_at===null||utc(v.lease_expires_at))&&
    (v.checkpoint===null||checkpoint(v.checkpoint))&&(v.result===null||result(v.result))&&
    (v.stop_reason===null||text(v.stop_reason,80));
}
function draft(v:unknown,company:string):v is Draft {
  return record(v)&&str(v.id,80)&&v.company_id===company&&utc(v.created_at)&&config(v.config,company);
}
function run(v:unknown,company:string):v is Run {
  return record(v)&&str(v.id,80)&&str(v.draft_id,80)&&v.company_id===company&&config(v.config,company)&&
    oneOf(runStatuses,v.status)&&(v.stop_reason===null||text(v.stop_reason,80))&&limits(v.budget)&&
    utc(v.created_at)&&(v.started_at===null||utc(v.started_at))&&(v.completed_at===null||utc(v.completed_at))&&
    utc(v.updated_at)&&num(v.last_sequence,1000000)&&job(v.job);
}
export function runEvent(v:unknown):v is RunEvent {
  return record(v)&&str(v.event_id,80)&&num(v.sequence,1000000)&&oneOf(eventTypes,v.event_type)&&
    (v.job_id===null||str(v.job_id,80))&&(v.attempt===null||num(v.attempt,1000))&&utc(v.created_at)&&record(v.payload);
}

async function session(signal:AbortSignal):Promise<string>{
  const r=await fetch('/api/session',{signal,redirect:'error'});
  if(!r.ok)throw new Error('Session unavailable.');
  const value:unknown=await r.json();
  if(!record(value)||!str(value.csrf_token,200))throw new Error('Invalid local session.');
  return value.csrf_token;
}
async function post(url:string,signal:AbortSignal):Promise<unknown>{
  const token=await session(signal);
  const r=await fetch(url,{method:'POST',signal,redirect:'error',headers:{'Content-Type':'application/json','X-CSRF-Token':token},body:'{}'});
  if(!r.ok)throw new Error('Request rejected or unavailable.');
  return r.json();
}
const companyPath = (id:string) => '/api/durable/companies/'+encodeURIComponent(id);
export function ownedHandlerRows(value:unknown,company:string,handler:string):unknown[]{
  if(!record(value)||!Array.isArray(value.items)||!num(value.total,100000)||value.items.length>100||
     !value.items.every(v=>record(v)&&v.company_id===company&&record(v.config)&&v.config.company_id===company&&
       typeof v.config.handler==='string'&&['synthetic_http_audit_v1','synthetic_contact_research_v1','synthetic_adaptive_research_v1','synthetic_browser_audit_v1'].includes(v.config.handler)))
    throw new Error('Invalid or foreign history.');
  return value.items.filter(v=>record(v)&&record(v.config)&&v.config.handler===handler);
}

export async function listDrafts(company:string,signal:AbortSignal):Promise<Draft[]>{
  const r=await fetch(companyPath(company)+'/drafts?limit=100&offset=0',{signal,redirect:'error'});
  if(!r.ok)throw new Error('Stored drafts unavailable.');
  const value:unknown=await r.json();
  const rows=ownedHandlerRows(value,company,'synthetic_http_audit_v1');
  if(!rows.every((v):v is Draft=>draft(v,company)))throw new Error('Invalid or foreign draft data.');
  return rows;
}
export async function listRuns(company:string,signal:AbortSignal):Promise<Run[]>{
  const r=await fetch(companyPath(company)+'/runs?limit=100&offset=0',{signal,redirect:'error'});
  if(!r.ok)throw new Error('Stored runs unavailable.');
  const value:unknown=await r.json();
  const rows=ownedHandlerRows(value,company,'synthetic_http_audit_v1');
  if(!rows.every((v):v is Run=>run(v,company)))throw new Error('Invalid or foreign run data.');
  return rows;
}
export async function saveDraft(company:string,fixture:Fixture,requestLimit:number,signal:AbortSignal):Promise<Draft>{
  const token=await session(signal);
  const r=await fetch('/api/durable/drafts',{method:'POST',signal,redirect:'error',headers:{'Content-Type':'application/json','X-CSRF-Token':token},
    body:JSON.stringify({draft:{schema_version:1,skill_id:'website_audit',skill_version:1,inputs:{company_id:company}},fixture,request_limit:requestLimit})});
  if(!r.ok)throw new Error('Draft not saved. The stored target may not be eligible for the synthetic audit.');
  const value:unknown=await r.json();
  if(!draft(value,company))throw new Error('Invalid or foreign draft response.');
  return value;
}
export async function startRun(company:string,draftId:string,requestId:string,signal:AbortSignal):Promise<Run>{
  const token=await session(signal);
  const r=await fetch('/api/durable/drafts/'+encodeURIComponent(draftId)+'/runs',{method:'POST',signal,redirect:'error',
    headers:{'Content-Type':'application/json','X-CSRF-Token':token},body:JSON.stringify({request_id:requestId,confirmed:true})});
  if(!r.ok)throw new Error('Run not started. The saved draft may no longer be eligible.');
  const value:unknown=await r.json();
  if(!run(value,company))throw new Error('Invalid or foreign run response.');
  return value;
}
export async function cancelRun(company:string,runId:string,signal:AbortSignal):Promise<Run>{
  const value=await post('/api/durable/runs/'+encodeURIComponent(runId)+'/cancel',signal);
  if(!run(value,company))throw new Error('Invalid or foreign run response.');
  return value;
}
export function eventsPath(runId:string,after:number):string{
  return '/api/durable/runs/'+encodeURIComponent(runId)+'/events?after='+Math.max(0,after);
}

export async function getRun(company:string,runId:string,signal:AbortSignal):Promise<Run>{
  const r=await fetch('/api/durable/runs/'+encodeURIComponent(runId),{signal,redirect:'error'});
  if(!r.ok)throw new Error('Stored audit run unavailable.');
  const value:unknown=await r.json();
  if(!run(value,company)||value.id!==runId)throw new Error('Invalid or foreign audit run.');
  return value;
}
