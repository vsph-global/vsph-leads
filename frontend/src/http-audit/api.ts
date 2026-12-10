export const fixtures = ['healthy','broken','blocked','robots_denied','unsafe_redirect','peer_mismatch','timeout','oversize','malicious'] as const;
export type Fixture = typeof fixtures[number];
type Status = 'pass'|'finding'|'unknown'|'blocked'|'error'|'not_applicable'|'not_run';
const statuses: readonly Status[] = ['pass','finding','unknown','blocked','error','not_applicable','not_run'];
interface Observation {
  evidence_id: string; audit_id: string; company_id: string; check_id: string;
  check_version: string; status: Status; source_url: string; captured_at: string;
  excerpt: string; limitation: string; coverage: 'measured_fixture'|'unmeasured';
}
export interface Audit {
  id: string; company_id: string; website_target: string; fixture: Fixture;
  policy_version: string; catalog_version: string; started_at: string; completed_at: string;
  status: 'completed'|'partial'|'blocked'|'error'; requests_used: number; request_limit: number;
  recorded_elapsed_ms: number; recorded_bytes: number; measured_checks: number;
  intended_checks: number; limitations: string[]; observations: Observation[];
}
interface Eligibility {status: 'supported_fixture'|'candidate_unverified'|'conflicting_website'|'missing_website'|'ambiguous_identity'|'policy_denied'; target: string|null; reason: string}
export interface AuditPage {eligibility: Eligibility; items: Audit[]; total: number; limit: number; offset: number}
const record = (v: unknown): v is Record<string,unknown> => typeof v==='object' && v!==null && !Array.isArray(v);
const id = (v: unknown): v is string => typeof v==='string' && /^[A-Za-z0-9_-]{1,80}$/.test(v);
const str = (v: unknown,max=2048): v is string => typeof v==='string' && v.length<=max;
const num = (v: unknown,max: number): v is number => typeof v==='number' && Number.isInteger(v) && v>=0 && v<=max;
const utc = (v: unknown): v is string => typeof v==='string' && /(?:Z|\+00:00)$/.test(v) && Number.isFinite(Date.parse(v));
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.length<=10 && v.every(x=>str(x,512));
const source = (v: unknown): v is string => typeof v==='string' && /^https:\/\/(?:aster|lumen-tools|cedar-instruments|sable-components)\.example\.test\/(?:home|services|contact|about)?$/.test(v);
const target = (v:unknown):v is string => source(v)&&/^https:\/\/[^/]+\/$/.test(v);
function observation(v: unknown,company: string,audit: string): v is Observation {
  return record(v) && id(v.evidence_id) && v.company_id===company && v.audit_id===audit &&
    typeof v.check_id==='string' && /^A-(0[1-9]|1[0-4])$/.test(v.check_id) && v.check_version==='http-v1' &&
    statuses.some(s=>s===v.status) && source(v.source_url) && utc(v.captured_at) &&
    str(v.excerpt,512) && str(v.limitation,512) &&
    v.coverage===((v.status==='pass'||v.status==='finding')?'measured_fixture':'unmeasured');
}
function audit(v: unknown,company: string): v is Audit {
  if (!record(v)||!id(v.id)||v.company_id!==company||!target(v.website_target)||
      !fixtures.some(f=>f===v.fixture)||v.policy_version!=='synthetic-http-v1'||v.catalog_version!=='http-v1'||
      !utc(v.started_at)||!utc(v.completed_at)||Date.parse(v.completed_at)<Date.parse(v.started_at)||
      !['completed','partial','blocked','error'].some(s=>s===v.status)||
      !num(v.request_limit,12)||!num(v.requests_used,v.request_limit)||!num(v.recorded_elapsed_ms,5000)||
      !num(v.recorded_bytes,131072)||!num(v.measured_checks,14)||v.intended_checks!==14||!strings(v.limitations)||
      !Array.isArray(v.observations)||v.observations.length<14||v.observations.length>18) return false;
  const ids=new Set<string>(), measured=new Set<string>(), checkIds=new Set<string>();
  for(const o of v.observations){
    if(!observation(o,company,v.id)||!o.source_url.startsWith(v.website_target)||ids.has(o.evidence_id))return false;
    ids.add(o.evidence_id);checkIds.add(o.check_id);
    if(o.coverage==='measured_fixture')measured.add(o.check_id);
  }
  return measured.size===v.measured_checks && checkIds.size===14;
}
function eligibility(v: unknown): v is Eligibility {
  return record(v) && ['supported_fixture','candidate_unverified','conflicting_website','missing_website','ambiguous_identity','policy_denied'].some(s=>s===v.status) &&
    (v.target===null||str(v.target)) && str(v.reason,512) &&
    (v.status!=='supported_fixture'||target(v.target));
}
function page(v: unknown,company: string,offset: number): v is AuditPage {
  if(!record(v)||!eligibility(v.eligibility)||!num(v.total,Number.MAX_SAFE_INTEGER)||v.limit!==10||v.offset!==offset||
    !Array.isArray(v.items)||v.items.length>10)return false;
  const ids=new Set<string>();
  for(const a of v.items){
    if(!audit(a,company)||ids.has(a.id))return false;
    ids.add(a.id);
  }
  return true;
}
function path(company: string): string {
  if(!id(company))throw new Error('Invalid company identifier');
  return '/api/companies/'+encodeURIComponent(company)+'/audits';
}
export async function getAudits(company: string,offset: number,signal: AbortSignal): Promise<AuditPage>{
  const r=await fetch(path(company)+'?limit=10&offset='+offset,{signal,redirect:'error'});
  if(!r.ok)throw new Error('Stored audits unavailable.');
  const value: unknown=await r.json();
  if(!page(value,company,offset))throw new Error('Invalid or foreign audit evidence.');
  return value;
}
export async function runAudit(company: string,fixture: Fixture,requestId: string,signal: AbortSignal): Promise<Audit>{
  const session=await fetch('/api/session',{signal,redirect:'error'});
  if(!session.ok)throw new Error('Session unavailable.');
  const token: unknown=await session.json();
  if(!record(token)||!str(token.csrf_token,200))throw new Error('Invalid local session.');
  const r=await fetch(path(company),{method:'POST',signal,redirect:'error',headers:{'Content-Type':'application/json','X-CSRF-Token':token.csrf_token},
    body:JSON.stringify({confirmed:true,fixture,request_id:requestId})});
  if(!r.ok)throw new Error('Synthetic audit rejected or unavailable.');
  const value: unknown=await r.json();
  if(!audit(value,company))throw new Error('Invalid or foreign audit evidence.');
  return value;
}
