import type {DraftRequest} from '../skill-draft/api';
import {opportunity, type Opportunity} from '../qualification/api';

export const resources = ['source_requests','http_requests','browser_tasks','model_decisions','tool_calls','contact_requests'] as const;
export type Resource = typeof resources[number];
export type Allowance = Record<Resource,number>;
export type StageOptions = {http_requests:number;browser:boolean;adaptive:boolean;model_decisions:number;evidence_lookups:number;contact:boolean;contact_pages:number};
export type CampaignRequest = {schema_version:1;name:string;skill:DraftRequest;opportunity_target:number;
  stages:StageOptions;campaign_limit:Allowance;candidate_limit:Allowance;campaign_seconds:number;candidate_seconds:number;concurrency:1};
type Effective = {name:string;query:string;city:string|null;industry:string|null;source_id:string;source_policy:string;
  provider:'none'|'openai'|'ollama';model_id:string|null;stages:string[];opportunity_target:number;discovered_candidate_limit:number;
  source_requests:number;http_requests:number;browser:boolean;model_decisions:number;evidence_lookups:number;contact_pages:number;
  campaign_limit:Allowance;candidate_limit:Allowance;campaign_seconds:number;candidate_seconds:number;concurrency:1;rubric_version:string;qualification_rules?:{id:string;version:number;digest:string}|null};
export type Preview = {valid:boolean;effective:Effective|null;errors:Record<string,string>;blockers:string[];restrictions:string[];
  execution_eligible:false;authorized_external_requests:0;authorized_model_calls:0};
export type Draft = {id:string;revision:number;request:CampaignRequest;created_at:string;updated_at:string};
export const statuses = ['queued','running','cancelling','recoverable','completed','partial','cancelled','failed'] as const;
export type Status = typeof statuses[number];
export type Run = {id:string;draft_id:string;draft_revision:number;config:Effective;status:Status;stop_reason:string|null;
  created_at:string;updated_at:string;deadline_at:string;started_at:string|null;completed_at:string|null;source_run_id:string|null};
type Child = {id:string;company_id:string;config:{handler:string};status:Status;stop_reason:string|null;job:{id:string;attempt:number}};
type Candidate = {company_id:string;position:number;status:string;reason:string|null;assessment_id:string|null};
export type CandidateItem = {candidate:Candidate;business_name:string|null;children:Child[];assessment:Opportunity|null};
type Reservation = {stage_id:string;candidate_id:string|null;allocation:Allowance;attempted:Allowance|null;confirmed:Allowance|null;ambiguous:Allowance|null};
export type Detail = {run:Run;candidates:CandidateItem[];ranked:Opportunity[];reservations:Reservation[];remaining:Allowance;last_sequence:number;terminal:boolean};
export type CampaignEvent = {sequence:number;event_type:string;created_at:string;payload:Record<string,unknown>};
type Page<T> = {items:T[];total:number;limit:number;offset:number};
export type EventPage = {items:CampaignEvent[];terminal:boolean;last_sequence:number};
const record = (v:unknown):v is Record<string,unknown> => typeof v==='object'&&v!==null&&!Array.isArray(v);
const str = (v:unknown):v is string => typeof v==='string';
const nullable = (v:unknown):v is string|null => v===null||str(v);
const integer = (v:unknown):v is number => typeof v==='number'&&Number.isSafeInteger(v)&&v>=0;
const strings = (v:unknown):v is string[] => Array.isArray(v)&&v.every(str);
const id = (v:unknown):v is string => str(v)&&/^[A-Za-z0-9_-]{1,80}$/.test(v);
const stamp = (v:unknown):v is string => str(v)&&Number.isFinite(Date.parse(v));
const nullableStamp = (v:unknown):v is string|null => v===null||stamp(v);
const status = (v:unknown):v is Status => statuses.some(s=>s===v);
export const terminal = (v:Status) => ['completed','partial','cancelled','failed'].includes(v);
const allowance = (v:unknown):v is Allowance => record(v)&&resources.every(k=>integer(v[k]));
const provider = (v:unknown) => v==='none'||v==='openai'||v==='ollama';
const fields = ['http_requests','model_decisions','evidence_lookups','contact_pages'] as const;
function requestValue(v:unknown):v is CampaignRequest {
  return record(v)&&v.schema_version===1&&str(v.name)&&integer(v.opportunity_target)&&
    record(v.skill)&&v.skill.schema_version===1&&v.skill.skill_id==='opportunity_finder'&&v.skill.skill_version===1&&
    record(v.skill.inputs)&&Object.values(v.skill.inputs).every(x=>x===null||str(x)||integer(x))&&
    record(v.stages)&&fields.every(k=>record(v.stages)&&integer(v.stages[k]))&&
    typeof v.stages.browser==='boolean'&&typeof v.stages.adaptive==='boolean'&&typeof v.stages.contact==='boolean'&&
    allowance(v.campaign_limit)&&allowance(v.candidate_limit)&&integer(v.campaign_seconds)&&integer(v.candidate_seconds)&&v.concurrency===1;
}
function effective(v:unknown):v is Effective {
  return record(v)&&str(v.name)&&str(v.query)&&nullable(v.city)&&nullable(v.industry)&&
    v.source_id==='synthetic_directory_v1'&&v.source_policy==='recorded-only-v1'&&provider(v.provider)&&nullable(v.model_id)&&
    strings(v.stages)&&integer(v.opportunity_target)&&integer(v.discovered_candidate_limit)&&integer(v.source_requests)&&
    fields.every(k=>integer(v[k]))&&typeof v.browser==='boolean'&&allowance(v.campaign_limit)&&allowance(v.candidate_limit)&&
    integer(v.campaign_seconds)&&integer(v.candidate_seconds)&&v.concurrency===1&&str(v.rubric_version);
}
function preview(v:unknown):v is Preview {
  return record(v)&&typeof v.valid==='boolean'&&(v.valid?effective(v.effective):v.effective===null)&&
    record(v.errors)&&Object.values(v.errors).every(str)&&strings(v.blockers)&&strings(v.restrictions)&&
    v.execution_eligible===false&&v.authorized_external_requests===0&&v.authorized_model_calls===0;
}
function draft(v:unknown):v is Draft {
  return record(v)&&id(v.id)&&integer(v.revision)&&v.revision>=1&&requestValue(v.request)&&stamp(v.created_at)&&stamp(v.updated_at);
}
function run(v:unknown):v is Run {
  return record(v)&&id(v.id)&&id(v.draft_id)&&integer(v.draft_revision)&&effective(v.config)&&status(v.status)&&
    nullable(v.stop_reason)&&stamp(v.created_at)&&stamp(v.updated_at)&&stamp(v.deadline_at)&&nullableStamp(v.started_at)&&
    nullableStamp(v.completed_at)&&nullable(v.source_run_id);
}
function child(v:unknown, company:string):v is Child {
  return record(v)&&id(v.id)&&v.company_id===company&&record(v.config)&&str(v.config.handler)&&
    status(v.status)&&nullable(v.stop_reason)&&record(v.job)&&id(v.job.id)&&integer(v.job.attempt);
}
function candidateItem(v:unknown):v is CandidateItem {
  if(!record(v)||!record(v.candidate)||!id(v.candidate.company_id)||!integer(v.candidate.position)||
     !str(v.candidate.status)||!nullable(v.candidate.reason)||!nullable(v.candidate.assessment_id)||!nullable(v.business_name))return false;
  const c=v.candidate, company=c.company_id;
  return typeof company==='string'&&Array.isArray(v.children)&&v.children.every(x=>child(x,company))&&
    (v.assessment===null?c.assessment_id===null:opportunity(v.assessment)&&v.assessment.company_id===company&&v.assessment.assessment_id===c.assessment_id);
}
function reservation(v:unknown):v is Reservation {
  return record(v)&&str(v.stage_id)&&nullable(v.candidate_id)&&allowance(v.allocation)&&
    ((v.attempted===null&&v.confirmed===null&&v.ambiguous===null)||
     (allowance(v.attempted)&&allowance(v.confirmed)&&allowance(v.ambiguous)));
}
function detail(v:unknown):v is Detail {
  return record(v)&&run(v.run)&&Array.isArray(v.candidates)&&v.candidates.length<=20&&v.candidates.every(candidateItem)&&
    Array.isArray(v.ranked)&&v.ranked.every(opportunity)&&v.ranked.length<=v.candidates.length&&
    v.ranked.every(a=>Array.isArray(v.candidates)&&v.candidates.some(c=>candidateItem(c)&&c.candidate.assessment_id===a.assessment_id&&c.candidate.company_id===a.company_id))&&
    Array.isArray(v.reservations)&&v.reservations.every(reservation)&&allowance(v.remaining)&&integer(v.last_sequence)&&
    v.terminal===terminal(v.run.status);
}
export function event(v:unknown):v is CampaignEvent {
  return record(v)&&integer(v.sequence)&&v.sequence>0&&str(v.event_type)&&stamp(v.created_at)&&record(v.payload);
}
function eventPage(v:unknown):v is EventPage {
  return record(v)&&Array.isArray(v.items)&&v.items.every(event)&&typeof v.terminal==='boolean'&&integer(v.last_sequence);
}
function page<T>(v:unknown, check:(x:unknown)=>x is T):v is Page<T> {
  return record(v)&&Array.isArray(v.items)&&v.items.every(check)&&integer(v.total)&&integer(v.limit)&&integer(v.offset);
}
const base='/api/campaigns';
const path=(id:string)=>base+'/runs/'+encodeURIComponent(id);
async function send<T>(url:string,check:(v:unknown)=>v is T,signal:AbortSignal,body?:unknown,method='POST'):Promise<T> {
  let options:RequestInit={signal,redirect:'error',cache:'no-store'};
  if(body!==undefined){
    const session=await fetch('/api/session',options);
    if(!session.ok)throw new Error('Local session unavailable.');
    const token:unknown=await session.json();
    if(!record(token)||!str(token.csrf_token))throw new Error('Invalid session.');
    options={...options,method,headers:{'Content-Type':'application/json','X-CSRF-Token':token.csrf_token},body:JSON.stringify(body)};
  }
  const response=await fetch(url,options);
  if(!response.ok)throw new Error(response.status===409?'Configuration changed or launch key conflicts. Reopen the saved draft.':response.status===422?'Invalid campaign configuration. Review the inputs.':'Local campaign request failed ('+response.status+').');
  const value:unknown=await response.json();
  signal.throwIfAborted();
  if(!check(value))throw new Error('Invalid local campaign response.');
  return value;
}
export const previewCampaign=(body:CampaignRequest,s:AbortSignal)=>send(base+'/preview',preview,s,body);
export const saveDraft=(body:CampaignRequest,s:AbortSignal,existing?:Draft,knowledgeId?:string)=>existing?
  send(base+'/drafts/'+encodeURIComponent(existing.id),draft,s,{expected_revision:existing.revision,request:body},'PUT'):
  send(base+'/drafts',draft,s,body);
export const listDrafts=(s:AbortSignal,offset=0)=>send(base+'/drafts?offset='+offset,(v):v is Page<Draft>=>page(v,draft),s);
export const listRuns=(s:AbortSignal,offset=0)=>send(base+'/runs?offset='+offset,(v):v is Page<Run>=>page(v,run),s);
export const launch=(body:CampaignRequest,requestId:string,s:AbortSignal,existing?:Draft)=>existing?
  send(base+'/drafts/'+encodeURIComponent(existing.id)+'/launch',run,s,{request_id:requestId,draft_revision:existing.revision,confirmed:true,expected_knowledge_id:knowledgeId??null}):
  send(base+'/launch',run,s,{request:body,request_id:requestId,confirmed:true,expected_knowledge_id:knowledgeId??null});
export async function getDetail(runId:string,s:AbortSignal):Promise<Detail>{
  const v=await send(path(runId),detail,s);
  if(v.run.id!==runId)throw new Error('Foreign campaign response.');
  return v;
}
export const cancel=(runId:string,s:AbortSignal)=>send(path(runId)+'/cancel',run,s,{});
export const eventPageFor=(runId:string,after:number,s:AbortSignal)=>send(path(runId)+'/event-page?after='+after,eventPage,s);
export const eventsPath=(runId:string,after:number)=>path(runId)+'/events?after='+after;

export function defaults(skill?:DraftRequest):CampaignRequest {
  const inputs={query:'campaign demo',candidate_limit:5,provider:'none',...(skill?.inputs??{})};
  const selected=inputs.provider==='openai'||inputs.provider==='ollama';
  const target=typeof inputs.candidate_limit==='number'?Math.min(3,Math.max(1,inputs.candidate_limit)):3;
  return {schema_version:1,name:'Recorded opportunity campaign',
    skill:{schema_version:1,skill_id:'opportunity_finder',skill_version:1,inputs},opportunity_target:target,
    stages:{http_requests:8,browser:true,adaptive:selected,model_decisions:4,evidence_lookups:2,contact:true,contact_pages:8},
    campaign_limit:{source_requests:1,http_requests:160,browser_tasks:10,model_decisions:40,tool_calls:120,contact_requests:80},
    candidate_limit:{source_requests:0,http_requests:16,browser_tasks:1,model_decisions:4,tool_calls:6,contact_requests:8},
    campaign_seconds:3600,candidate_seconds:300,concurrency:1};
}
