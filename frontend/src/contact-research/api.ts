import {ownedHandlerRows, runStatuses, jobStates, eventTypes, terminalStatuses, type Run as AuditRun, type RunEvent, type RunStatus} from '../durable-run/api';

interface ContactLimits {model_decisions:number;tool_calls:number;http_requests:number}
export interface ContactConfig {
  schema_version:1;handler:'synthetic_contact_research_v1';company_id:string;business_name:string|null;
  website_target:string;scenario:'positive'|'ambiguous'|'missing'|'blocked';page_limit:number;
  skill_id:'contact_research';skill_version:1;effective:Record<string,unknown>;
  policy_version:'synthetic-contact-v1';catalog_version:'contact-v1';limits:ContactLimits;
}
export interface ContactDraft {id:string;company_id:string;created_at:string;config:ContactConfig}
type Run = Omit<AuditRun,'config'|'job'> & {config:ContactConfig;job:Omit<AuditRun['job'],'checkpoint'|'result'> & {checkpoint:unknown;result:unknown}};
const scenarios = ['positive','ambiguous','missing','blocked'] as const;
export type ContactScenario = typeof scenarios[number];
export const contactScenarios = scenarios;

const record = (v:unknown):v is Record<string,unknown> => typeof v==='object'&&v!==null&&!Array.isArray(v);
const str = (v:unknown,max=2048):v is string => typeof v==='string'&&v.length>0&&v.length<=max;
const num = (v:unknown,max:number):v is number => typeof v==='number'&&Number.isInteger(v)&&v>=0&&v<=max;
const utc = (v:unknown):v is string => typeof v==='string'&&/(?:Z|\+00:00)$/.test(v)&&Number.isFinite(Date.parse(v));
const oneOf = <T extends string>(values:readonly T[],v:unknown):v is T => values.some(x=>x===v);
const limits = (v:unknown):v is ContactLimits => record(v)&&num(v.model_decisions,8)&&num(v.tool_calls,12)&&num(v.http_requests,500);
function contactConfig(v:unknown,company:string):v is ContactConfig {
  return record(v)&&v.schema_version===1&&v.handler==='synthetic_contact_research_v1'&&v.company_id===company&&
    (v.business_name===null||str(v.business_name,200))&&str(v.website_target)&&oneOf(scenarios,v.scenario)&&
    num(v.page_limit,16)&&v.skill_id==='contact_research'&&v.skill_version===1&&record(v.effective)&&
    v.policy_version==='synthetic-contact-v1'&&v.catalog_version==='contact-v1'&&limits(v.limits)&&
    v.limits.model_decisions===0&&v.limits.tool_calls===1&&v.limits.http_requests===v.page_limit;
}
function contactDraft(v:unknown,company:string):v is ContactDraft {
  return record(v)&&str(v.id,80)&&v.company_id===company&&utc(v.created_at)&&contactConfig(v.config,company);
}
function job(v:unknown):v is Run['job'] {
  return record(v)&&str(v.id)&&oneOf(jobStates,v.state)&&num(v.attempt,1000)&&
    (v.lease_owner===null||str(v.lease_owner,80))&&(v.lease_expires_at===null||utc(v.lease_expires_at))&&
    (v.stop_reason===null||str(v.stop_reason,80));
}
function contactRun(v:unknown,company:string):v is Run {
  return record(v)&&str(v.id,80)&&str(v.draft_id,80)&&v.company_id===company&&contactConfig(v.config,company)&&
    oneOf(runStatuses,v.status)&&(v.stop_reason===null||str(v.stop_reason,80))&&limits(v.budget)&&
    utc(v.created_at)&&(v.started_at===null||utc(v.started_at))&&(v.completed_at===null||utc(v.completed_at))&&
    utc(v.updated_at)&&num(v.last_sequence,1000000)&&job(v.job);
}
const companyPath = (id:string) => '/api/durable/companies/'+encodeURIComponent(id);

export async function listContactDrafts(company:string,signal:AbortSignal):Promise<ContactDraft[]>{
  const r=await fetch(companyPath(company)+'/drafts?limit=100&offset=0',{signal,redirect:'error'});
  if(!r.ok)throw new Error('Stored drafts unavailable.');
  const value:unknown=await r.json();
  const rows=ownedHandlerRows(value,company,'synthetic_contact_research_v1');
  if(!rows.every((v):v is ContactDraft=>contactDraft(v,company)))throw new Error('Invalid contact drafts.');
  return rows;
}
export async function listContactRuns(company:string,signal:AbortSignal):Promise<Run[]>{
  const r=await fetch(companyPath(company)+'/runs?limit=100&offset=0',{signal,redirect:'error'});
  if(!r.ok)throw new Error('Stored contact runs unavailable.');
  const rows=ownedHandlerRows(await r.json(),company,'synthetic_contact_research_v1');
  if(!rows.every((v):v is Run=>contactRun(v,company)))throw new Error('Invalid contact runs.');
  return rows;
}
export async function saveContactDraft(company:string,scenario:ContactScenario,pageLimit:number,signal:AbortSignal):Promise<ContactDraft>{
  const session=await fetch('/api/session',{signal,redirect:'error'});
  if(!session.ok)throw new Error('Session unavailable.');
  const token:unknown=await session.json();
  if(!record(token)||!str(token.csrf_token,200))throw new Error('Invalid local session.');
  const r=await fetch('/api/durable/drafts',{method:'POST',signal,redirect:'error',
    headers:{'Content-Type':'application/json','X-CSRF-Token':token.csrf_token},
    body:JSON.stringify({draft:{schema_version:1,skill_id:'contact_research',skill_version:1,
      inputs:{company_id:company}},scenario,page_limit:pageLimit})});
  if(!r.ok)throw new Error('Draft not saved. The stored target may not be eligible for contact research.');
  const value:unknown=await r.json();
  if(!contactDraft(value,company))throw new Error('Invalid or foreign draft response.');
  return value;
}
export async function startContactRun(company:string,draftId:string,requestId:string,signal:AbortSignal):Promise<Run>{
  const session=await fetch('/api/session',{signal,redirect:'error'});
  if(!session.ok)throw new Error('Session unavailable.');
  const token:unknown=await session.json();
  if(!record(token)||!str(token.csrf_token,200))throw new Error('Invalid local session.');
  const r=await fetch('/api/durable/drafts/'+encodeURIComponent(draftId)+'/runs',{method:'POST',signal,redirect:'error',
    headers:{'Content-Type':'application/json','X-CSRF-Token':token.csrf_token},
    body:JSON.stringify({request_id:requestId,confirmed:true})});
  if(!r.ok)throw new Error('Run not started.');
  const value:unknown=await r.json();
  if(!contactRun(value,company))throw new Error('Invalid or foreign run response.');
  return value;
}
export async function cancelContactRun(company:string,runId:string,signal:AbortSignal):Promise<Run>{
  const session=await fetch('/api/session',{signal,redirect:'error'});
  if(!session.ok)throw new Error('Session unavailable.');
  const token:unknown=await session.json();
  if(!record(token)||!str(token.csrf_token,200))throw new Error('Invalid local session.');
  const r=await fetch('/api/durable/runs/'+encodeURIComponent(runId)+'/cancel',{method:'POST',signal,redirect:'error',
    headers:{'Content-Type':'application/json','X-CSRF-Token':token.csrf_token},body:'{}'});
  if(!r.ok)throw new Error('Stop request failed.');
  const value:unknown=await r.json();
  if(!contactRun(value,company))throw new Error('Invalid or foreign run response.');
  return value;
}
export function contactEventsPath(runId:string,after:number):string{
  return '/api/durable/runs/'+encodeURIComponent(runId)+'/events?after='+Math.max(0,after);
}
export {runStatuses,jobStates,eventTypes,terminalStatuses,type Run,type RunEvent,type RunStatus};

export interface ContactRead {id:string;company_id:string;kind:'channel'|'role';value:string;role_rank:number;
  source_url:string;attribution:string;captured_at:string;excerpt:string;relevance_reason:string;limitations:string[];
  support:'supported';freshness:'fixture_recorded';retention:'synthetic_only';
  first_observed_at:string;last_observed_at:string}
export interface ContactUnknownRead {id:string;company_id:string;source_url:string;captured_at:string;
  excerpt:string;reason:string;limitations:string[];retention:'synthetic_only'}
export interface ContactRunRead {id:string;company_id:string;job_id:string;scenario:ContactScenario;
  status:RunStatus;pages_used:number;supported_count:number;unknown_count:number;captured_at:string;limitations:string[]}
export interface ContactPage {eligibility:{status:string;target:string|null;reason:string};
  items:ContactRead[];unknown_items:ContactUnknownRead[];total:number;limit:number;offset:number;
  as_of:string|null;latest:ContactRunRead|null}
const contactRead = (v:unknown,company:string):v is ContactRead => record(v)&&str(v.id,80)&&v.company_id===company&&
  oneOf(['channel','role'],v.kind)&&str(v.value,200)&&num(v.role_rank,100)&&str(v.source_url,512)&&
  str(v.attribution,200)&&utc(v.captured_at)&&str(v.excerpt,512)&&str(v.relevance_reason,512)&&
  Array.isArray(v.limitations)&&v.limitations.every(x=>str(x,512))&&v.support==='supported'&&
  v.freshness==='fixture_recorded'&&v.retention==='synthetic_only'&&utc(v.first_observed_at)&&utc(v.last_observed_at);
const unknownRead = (v:unknown,company:string):v is ContactUnknownRead => record(v)&&str(v.id,80)&&v.company_id===company&&
  str(v.source_url,512)&&utc(v.captured_at)&&str(v.excerpt,512)&&str(v.reason,512)&&
  Array.isArray(v.limitations)&&v.limitations.every(x=>str(x,512))&&v.retention==='synthetic_only';
const contactRunRead = (v:unknown):v is ContactRunRead => record(v)&&str(v.id,80)&&str(v.company_id,80)&&str(v.job_id,80)&&
  oneOf(scenarios,v.scenario)&&oneOf(runStatuses,v.status)&&num(v.pages_used,16)&&num(v.supported_count,1000)&&
  num(v.unknown_count,1000)&&utc(v.captured_at)&&Array.isArray(v.limitations)&&v.limitations.every(x=>str(x,512));
function contactPage(v:unknown,company:string):v is ContactPage {
  return record(v)&&record(v.eligibility)&&oneOf(['supported_fixture','candidate_unverified','conflicting_website',
    'missing_website','ambiguous_identity','policy_denied'],v.eligibility.status)&&
    (v.eligibility.target===null||str(v.eligibility.target))&&str(v.eligibility.reason,512)&&
    Array.isArray(v.items)&&v.items.every(x=>contactRead(x,company))&&
    Array.isArray(v.unknown_items)&&v.unknown_items.every(x=>unknownRead(x,company))&&
    num(v.total,100000)&&num(v.limit,100)&&num(v.offset,10000)&&
    (v.as_of===null||utc(v.as_of))&&(v.latest===null||contactRunRead(v.latest));
}
export async function getContacts(company:string,signal:AbortSignal):Promise<ContactPage>{
  const r=await fetch('/api/companies/'+encodeURIComponent(company)+'/contacts?limit=100&offset=0',{signal,redirect:'error'});
  if(!r.ok)throw new Error('Stored contacts unavailable.');
  const value:unknown=await r.json();
  if(!contactPage(value,company))throw new Error('Invalid or foreign contact data.');
  return value;
}

export async function getContactRun(company:string,runId:string,signal:AbortSignal):Promise<Run>{
  const r=await fetch('/api/durable/runs/'+encodeURIComponent(runId),{signal,redirect:'error'});
  if(!r.ok)throw new Error('Stored contact run unavailable.');
  const value:unknown=await r.json();
  if(!contactRun(value,company)||value.id!==runId)throw new Error('Invalid or foreign contact run.');
  return value;
}
