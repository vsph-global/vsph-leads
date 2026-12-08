import {ownedHandlerRows, runStatuses, jobStates, type RunStatus, type JobState} from '../durable-run/api';

export const providers = ['ollama','openai'] as const;
export type Provider = typeof providers[number];
const HANDLER = 'synthetic_adaptive_research_v1';
interface Evidence {company_id:string;audit_id:string;evidence_id:string;status:string;coverage:string}
interface Limits {model_decisions:number;tool_calls:number;http_requests:number}
interface Usage {attempted:number;confirmed:number;ambiguous:number;input_tokens:number;output_tokens:number}
interface Preflight {model_id:string;structured_output:{status:'supported';basis:'tested';evidence:'mocked'};tool_calling:{status:'supported';basis:'tested';evidence:'mocked'}}
interface Config {preflight:Preflight;handler:typeof HANDLER;company_id:string;audit_id:string;provider:Provider;model_id:string;
  evidence:'mocked';scope:Evidence[];limits:Limits}
export interface Draft {id:string;company_id:string;created_at:string;config:Config}
interface Comparison {rule_version:'measured-findings-v1';termination:'deterministic_complete';supported:string[];omitted_by_model:string[];additional_by_model:string[];unmeasured:string[];model_decisions:0;tool_calls:0;http_requests:0;evidence_reference_valid:true;quality_claim:false}
interface Result {comparison:Comparison;adaptive_status:'completed'|'partial'|'error';audit_id:string;provider:Provider;model_id:string;
  evidence:'mocked';reason:string;findings:string[];baseline_findings:string[];observed:string[];
  unknowns:string[];unobserved:string[];model_usage:Usage;tool_usage:Usage;requests_used:0}
export interface Run {id:string;company_id:string;draft_id:string;config:Config;status:RunStatus;stop_reason:string|null;
  budget:Limits;last_sequence:number;job:{id:string;attempt:number;state:JobState;result:Result|null}}

const rec=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const id=(v:unknown):v is string=>typeof v==='string'&&/^[A-Za-z0-9_-]{1,80}$/.test(v);
const text=(v:unknown,max=200):v is string=>typeof v==='string'&&v.length<=max;
const integer=(v:unknown,max:number):v is number=>typeof v==='number'&&Number.isInteger(v)&&v>=0&&v<=max;
const limits=(v:unknown):v is Limits=>rec(v)&&integer(v.model_decisions,8)&&integer(v.tool_calls,12)&&v.http_requests===0;
const utc=(v:unknown):v is string=>typeof v==='string'&&/(?:Z|\+00:00)$/.test(v)&&Number.isFinite(Date.parse(v));
const usage=(v:unknown,max:number):v is Usage=>rec(v)&&integer(v.attempted,max)&&integer(v.confirmed,max)&&
  integer(v.ambiguous,max)&&v.confirmed+v.ambiguous===v.attempted&&integer(v.input_tokens,8000000)&&integer(v.output_tokens,8000000);
function config(v:unknown,company:string):v is Config {
  if(!rec(v)||v.handler!==HANDLER||v.company_id!==company||v.evidence!=='mocked'||v.schema_version!==1||
     v.policy_version!=='synthetic-adaptive-v1'||v.catalog_version!=='http-v1'||v.skill_id!=='deep_investigation'||
     v.skill_version!==1||!id(v.audit_id)||!providers.some(p=>p===v.provider)||v.model_id!=='fixture-'+v.provider+'-v1'||
     !limits(v.limits)||!Array.isArray(v.scope)||v.scope.length>32)return false;
  const cap=(c:unknown)=>rec(c)&&c.status==='supported'&&c.basis==='tested'&&c.evidence==='mocked';
  if(!rec(v.preflight)||v.preflight.model_id!==v.model_id||!cap(v.preflight.structured_output)||!cap(v.preflight.tool_calling))return false;
  const audit=v.audit_id;
  const ids=new Set<string>();
  for(const e of v.scope){
    if(!rec(e)||e.company_id!==company||e.audit_id!==audit||!id(e.evidence_id)||ids.has(e.evidence_id)||
       !['pass','finding','unknown','blocked','error','not_applicable','not_run'].some(s=>s===e.status)||
       !['measured_fixture','unmeasured'].some(s=>s===e.coverage))return false;
    ids.add(e.evidence_id);
  }
  return true;
}
function draft(v:unknown,company:string):v is Draft{
  return rec(v)&&id(v.id)&&v.company_id===company&&utc(v.created_at)&&config(v.config,company);
}
function result(v:unknown,c:Config):v is Result{
  if(!rec(v)||v.audit_id!==c.audit_id||v.provider!==c.provider||v.model_id!==c.model_id||v.evidence!=='mocked'||
     !['completed','partial','error'].some(s=>s===v.adaptive_status)||!text(v.reason,80)||v.requests_used!==0||
     !usage(v.model_usage,c.limits.model_decisions)||!usage(v.tool_usage,c.limits.tool_calls))return false;
  const ids=new Set(c.scope.map(e=>e.evidence_id));
  const measured=new Set(c.scope.filter(e=>e.status==='finding'&&e.coverage==='measured_fixture').map(e=>e.evidence_id));
  const scoped=(x:unknown):x is string[]=>Array.isArray(x)&&x.length<=32&&x.every(i=>id(i)&&ids.has(i))&&new Set(x).size===x.length;
  if(!scoped(v.findings)||!scoped(v.baseline_findings)||!scoped(v.observed)||!scoped(v.unknowns)||!scoped(v.unobserved))return false;
  const observed=new Set(v.observed);
  const cmp=v.comparison;
  if(!rec(cmp)||cmp.rule_version!=='measured-findings-v1'||cmp.termination!=='deterministic_complete'||
    cmp.model_decisions!==0||cmp.tool_calls!==0||cmp.http_requests!==0||cmp.evidence_reference_valid!==true||cmp.quality_claim!==false||
    !scoped(cmp.supported)||!scoped(cmp.omitted_by_model)||!scoped(cmp.additional_by_model)||!scoped(cmp.unmeasured))return false;
  const found=new Set(v.findings);
  if(cmp.supported.length!==measured.size||!cmp.supported.every(x=>measured.has(x))||cmp.additional_by_model.length!==0||
    cmp.omitted_by_model.length!==[...measured].filter(x=>!found.has(x)).length||!cmp.omitted_by_model.every(x=>measured.has(x)&&!found.has(x)))return false;
  return v.findings.every(i=>measured.has(i)&&observed.has(i))&&v.baseline_findings.length===measured.size&&
    v.baseline_findings.every(i=>measured.has(i));
}
function run(v:unknown,company:string):v is Run{
  if(!rec(v)||!id(v.id)||!id(v.draft_id)||v.company_id!==company||!config(v.config,company)||
     !runStatuses.some(s=>s===v.status)||!(v.stop_reason===null||text(v.stop_reason,80))||
     !limits(v.budget)||v.budget.model_decisions>v.config.limits.model_decisions||v.budget.tool_calls>v.config.limits.tool_calls||
     !integer(v.last_sequence,1000000)||!rec(v.job)||!id(v.job.id)||!integer(v.job.attempt,1000)||
     !jobStates.includes(v.job.state as JobState))return false;
  return v.job.result===null||result(v.job.result,v.config);
}
async function get(path:string,signal:AbortSignal):Promise<unknown>{
  const r=await fetch(path,{signal,redirect:'error'});
  if(!r.ok)throw new Error('Stored investigation unavailable.');
  return r.json();
}
async function post(path:string,body:object,signal:AbortSignal):Promise<unknown>{
  const session=await get('/api/session',signal);
  if(!rec(session)||!text(session.csrf_token,200)||!session.csrf_token)throw new Error('Session unavailable.');
  const r=await fetch(path,{method:'POST',signal,redirect:'error',headers:{'Content-Type':'application/json',
    'X-CSRF-Token':session.csrf_token},body:JSON.stringify(body)});
  if(!r.ok)throw new Error('Investigation request rejected.');
  return r.json();
}
const companyPath=(company:string)=>'/api/durable/companies/'+encodeURIComponent(company);
export async function listDrafts(company:string,signal:AbortSignal):Promise<Draft[]>{
  const rows=ownedHandlerRows(await get(companyPath(company)+'/drafts?limit=100&offset=0',signal),company,HANDLER);
  if(!rows.every((v):v is Draft=>draft(v,company)))throw new Error('Invalid investigation drafts.');
  return rows;
}
export async function listRuns(company:string,signal:AbortSignal):Promise<Run[]>{
  const rows=ownedHandlerRows(await get(companyPath(company)+'/runs?limit=100&offset=0',signal),company,HANDLER);
  if(!rows.every((v):v is Run=>run(v,company)))throw new Error('Invalid investigation runs.');
  return rows;
}
export async function saveDraft(company:string,audit:string,provider:Provider,models:number,tools:number,signal:AbortSignal):Promise<Draft>{
  const value=await post('/api/durable/drafts',{draft:{schema_version:1,skill_id:'deep_investigation',skill_version:1,
    inputs:{company_id:company,audit_id:audit,provider,model_limit:models,tool_limit:tools}}},signal);
  if(!draft(value,company)||value.config.audit_id!==audit||value.config.provider!==provider||
     value.config.limits.model_decisions!==models||value.config.limits.tool_calls!==tools)throw new Error('Draft mismatch.');
  return value;
}
export async function startRun(company:string,draftId:string,requestId:string,signal:AbortSignal):Promise<Run>{
  const value=await post('/api/durable/drafts/'+encodeURIComponent(draftId)+'/runs',{request_id:requestId,confirmed:true},signal);
  if(!run(value,company)||value.draft_id!==draftId)throw new Error('Run mismatch.');
  return value;
}
export async function cancelRun(company:string,runId:string,signal:AbortSignal):Promise<Run>{
  const value=await post('/api/durable/runs/'+encodeURIComponent(runId)+'/cancel',{},signal);
  if(!run(value,company)||value.id!==runId)throw new Error('Run mismatch.');
  return value;
}
export async function getRun(company:string,runId:string,signal:AbortSignal):Promise<Run>{
  const value=await get('/api/durable/runs/'+encodeURIComponent(runId),signal);
  if(!run(value,company)||value.id!==runId)throw new Error('Run mismatch.');
  return value;
}
