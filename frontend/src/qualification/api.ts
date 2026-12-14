import {filterKeys,type Filters} from '../search-compare/api';
export const outcomes=['qualified','inconclusive','rejected'] as const;
export type Outcome=typeof outcomes[number];
export const outcomeLabel=(outcome:Outcome)=>outcome[0].toUpperCase()+outcome.slice(1);
export interface Gate {gate: string; status: 'pass' | 'fail' | 'unknown'; reason: string; evidence_ids: string[]}
export interface Factor {name: string; weight: number; value: number | null; rationale: string; evidence_ids: string[]}
export interface Evidence {id: string; company_id: string; kind: 'identity' | 'http' | 'browser' | 'contact';
  parent_id: string | null; source_url: string | null; captured_at: string; status: string; coverage: string | null;
  observation: string; limitation: string; check_id: string | null; version: string | null; viewport: string | null; artifact_id: string | null}
export interface Health {id: string; kind: 'http' | 'browser'; status: string; measured_checks: number; intended_checks: number; completed_at: string}
export interface Opportunity {
  schema_version: 1; id: string; assessment_id: string; company_id: string; business_name: string | null;
  scope: 'synthetic_only'; service_id: 'website-modernization'; service_label: string; rubric_version: string; qualification_rules?: {id:string;version:number;digest:string}|null;
  policy_version: string; mapping_version: string; outcome: Outcome; priority: 'high' | 'review' | 'low' | 'rejected' | 'inconclusive';
  lower: number; upper: number; coverage: number; gates: Gate[]; factors: Factor[]; evidence: Evidence[];
  website_health: Health[]; service_rationale: string; confidence: 'high' | 'medium' | 'low' | 'unknown';
  confidence_reason: string; sales_intent: 'inferred_need' | 'unknown' | 'contradictory';
  contact_availability: 'supported_channel' | 'unknown'; review_state: 'pending';
  adaptive_run_id: string | null; adaptive_findings: string[]; contact_run_id: string | null;
  contact_run_status: string | null; evidence_recency: string | null; evaluated_at: string; limitations: string[];
}
export interface Page {items: Opportunity[]; total: number; limit: number; offset: number; company_industries?:Record<string,string|null>}
const record = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === 'string');
const str = (v: unknown): v is string => typeof v === 'string';
const nullable = (v: unknown): v is string | null => v === null || str(v);
const date = (v: unknown): v is string => str(v) && Number.isFinite(Date.parse(v));
const num = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v) && v >= 0 && v <= 100;
const count = (v: unknown): v is number => typeof v === 'number' && Number.isInteger(v) && v >= 0;
const one = (v: unknown, options: string[]) => str(v) && options.includes(v);
function gate(v: unknown): v is Gate {return record(v) && str(v.gate) && one(v.status,['pass','fail','unknown']) && str(v.reason) && strings(v.evidence_ids);}
function factor(v: unknown): v is Factor {return record(v) && str(v.name) && num(v.weight) && (v.value === null || num(v.value)) && str(v.rationale) && strings(v.evidence_ids);}
function evidence(v: unknown): v is Evidence {return record(v) && str(v.id) && str(v.company_id) &&
  one(v.kind,['identity','http','browser','contact']) && date(v.captured_at) && str(v.status) &&
  ['parent_id','source_url','coverage','check_id','version','viewport','artifact_id'].every(k => nullable(v[k])) &&
  str(v.observation) && str(v.limitation);}
function health(v: unknown): v is Health {return record(v) && str(v.id) && one(v.kind,['http','browser']) &&
  str(v.status) && count(v.measured_checks) && count(v.intended_checks) && v.measured_checks <= v.intended_checks && date(v.completed_at);}
export function opportunity(v: unknown): v is Opportunity {
  return record(v) && v.schema_version === 1 && v.scope === 'synthetic_only' && v.service_id === 'website-modernization' &&
    ['id','assessment_id','company_id','service_label','rubric_version','policy_version','mapping_version','service_rationale','confidence_reason'].every(k => str(v[k])) &&
    nullable(v.business_name) && one(v.outcome,['qualified','rejected','inconclusive']) &&
    one(v.priority,['high','review','low','rejected','inconclusive']) && num(v.lower) && num(v.upper) && v.lower <= v.upper && num(v.coverage) &&
    Array.isArray(v.gates) && v.gates.length === 5 && v.gates.every(gate) && Array.isArray(v.factors) && v.factors.length === 5 && v.factors.every(factor) &&
    Array.isArray(v.evidence) && v.evidence.every(x => evidence(x) && x.company_id === v.company_id) &&
    Array.isArray(v.website_health) && v.website_health.every(health) &&
    one(v.confidence,['high','medium','low','unknown']) && one(v.sales_intent,['inferred_need','unknown','contradictory']) &&
    one(v.contact_availability,['supported_channel','unknown']) && v.review_state === 'pending' &&
    nullable(v.adaptive_run_id) && strings(v.adaptive_findings) && nullable(v.contact_run_id) && nullable(v.contact_run_status) &&
    (v.evidence_recency === null || date(v.evidence_recency)) && date(v.evaluated_at) && strings(v.limitations);
}
async function read(url: string, signal: AbortSignal): Promise<unknown> {
  const r = await fetch(url, {signal});
  if (!r.ok) throw new Error('Local opportunity data unavailable.');
  return r.json();
}
export async function page(params: {company_id?: string; outcome?: Outcome; offset?: number; limit?: number; q?:string; filters?:Filters}, signal: AbortSignal): Promise<Page> {
  const q = new URLSearchParams({limit: String(params.limit ?? 10), offset: String(params.offset ?? 0)});
  if (params.company_id) q.set('company_id',params.company_id);
  if (params.outcome) q.set('outcome',params.outcome);
  if(params.q)q.set('q',params.q);
  for(const key of filterKeys){const value=params.filters?.[key];if(value!=null)q.set(key,value);}
  const v = await read('/api/opportunities?'+q,signal);
  if (!record(v) || !Array.isArray(v.items) || !v.items.every(opportunity) || !count(v.total) || !count(v.limit) || !count(v.offset) ||
      (params.company_id && v.items.some(x => x.company_id !== params.company_id))) throw new Error('Invalid opportunity contract.');
  const industries=v.company_industries;
  if(industries!==undefined&&(!record(industries)||!Object.values(industries).every(nullable)))throw new Error('Invalid industry metadata.');
  return {items:v.items,total:v.total,limit:v.limit,offset:v.offset,company_industries:industries as Record<string,string|null>|undefined};
}
export interface Choice {id: string; label: string; httpId: string | null}
export interface Choices {http: Choice[]; browser: Choice[]; adaptive: Choice[]}
function rows(value: unknown): Record<string, unknown>[] {
  if (!record(value) || !Array.isArray(value.items) || !value.items.every(record)) throw new Error('Invalid research history.');
  return value.items;
}
export async function choices(company: string, signal: AbortSignal): Promise<Choices> {
  const id = encodeURIComponent(company);
  const [http,browser,runs] = await Promise.all([
    read('/api/companies/'+id+'/audits?limit=20',signal),
    read('/api/companies/'+id+'/browser-audits?limit=20',signal),
    read('/api/durable/companies/'+id+'/runs?limit=20',signal)
  ]);
  function audits(value: unknown, isBrowser: boolean): Choice[] {
    return rows(value).map(v => {
      if (v.company_id !== company || !str(v.id) || !str(v.status) || !date(v.completed_at) || (isBrowser && !str(v.http_audit_id))) throw new Error('Invalid scoped audit.');
      return {id:v.id,label:v.status+' · '+v.completed_at+' · '+v.id,httpId:isBrowser && str(v.http_audit_id) ? v.http_audit_id : null};
    });
  }
  const adaptive: Choice[] = [];
  for (const v of rows(runs)) {
    if (v.company_id !== company || !record(v.config) || !str(v.id) || !str(v.status)) throw new Error('Invalid scoped run.');
    if (v.config.handler === 'synthetic_adaptive_research_v1' && str(v.config.audit_id)) adaptive.push({id:v.id,label:v.status+' · '+v.id,httpId:v.config.audit_id});
  }
  return {http:audits(http,false),browser:audits(browser,true),adaptive};
}
export async function evaluate(company: string, selection: {http: string; browser: string; adaptive: string}, signal: AbortSignal): Promise<Opportunity> {
  const token = await read('/api/session',signal);
  if (!record(token) || !str(token.csrf_token)) throw new Error('Invalid local session.');
  const response = await fetch('/api/companies/'+encodeURIComponent(company)+'/opportunities', {
    method:'POST',signal,headers:{'Content-Type':'application/json','X-CSRF-Token':token.csrf_token},
    body:JSON.stringify({confirmed:true,http_audit_id:selection.http || null,browser_audit_id:selection.browser || null,adaptive_run_id:selection.adaptive || null})});
  if (!response.ok) throw new Error('Evaluation failed. Check selected stored evidence and retry.');
  const v: unknown = await response.json();
  if (!opportunity(v) || v.company_id !== company) throw new Error('Invalid scoped opportunity.');
  return v;
}
