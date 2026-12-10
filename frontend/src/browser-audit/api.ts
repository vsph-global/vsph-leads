export const fixtures=['healthy','overflow','scrollable','dynamic','broken','blocked','malicious'] as const;
export type Fixture=typeof fixtures[number];
type Status='pass'|'finding'|'unknown'|'blocked'|'error'|'not_applicable'|'not_run';
type Viewport='desktop'|'mobile';
interface Navigation {url:string;status:Status;reason:string}
interface Measurement {
  viewport:Viewport;width:number;height:number;mobile_emulation:boolean;browser_version:string;
  playwright_version:string;captured_at:string;source_url:string;elapsed_ms:number;denied_requests:number;
  client_width:number;scroll_width:number;inner_width:number;visual_width:number;viewport_meta:boolean;
  scrollable_containers:number;resource_entries:number;enquiry_visible:boolean;hostile_script_executed:false;
  sampled_navigation:Navigation[];
}
interface Artifact {id:string;audit_id:string;company_id:string;viewport:Viewport;captured_at:string;
  content_type:'image/png';byte_size:number;sha256:string}
interface Observation {evidence_id:string;audit_id:string;company_id:string;artifact_id:string;check_id:string;
  check_version:'browser-v1';viewport:Viewport;status:Status;source_url:string;captured_at:string;
  excerpt:string;limitation:string;coverage:'measured_fixture'|'unmeasured'}
export interface Capture {measurement:Measurement;artifact:Artifact;observations:Observation[]}
export interface BrowserAudit {
  id:string;company_id:string;http_audit_id:string;http_evidence_id:string;website_target:string;fixture:Fixture;
  stage:'browser';catalog_version:'browser-v1';policy_version:'offline-fixture-v1';started_at:string;
  completed_at:string;status:'completed'|'partial'|'error';limitations:string[];captures:Capture[];
}
export interface BrowserPage {eligibility:{status:string;reason:string;target:string|null};items:BrowserAudit[];total:number;limit:number;offset:number}
export interface ParentEvidence {auditId:string;evidenceId:string;label:string}

const record=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const str=(v:unknown,max=2048):v is string=>typeof v==='string'&&v.length<=max;
const id=(v:unknown):v is string=>typeof v==='string'&&/^[A-Za-z0-9_-]{1,80}$/.test(v);
const integer=(v:unknown,max:number,min=0):v is number=>typeof v==='number'&&Number.isInteger(v)&&v>=min&&v<=max;
const utc=(v:unknown):v is string=>typeof v==='string'&&/(?:Z|\+00:00)$/.test(v)&&Number.isFinite(Date.parse(v));
const status=(v:unknown):v is Status=>['pass','finding','unknown','blocked','error','not_applicable','not_run'].some(x=>x===v);
const allowedTarget=(v:unknown):v is string=>['https://aster.example.test/','https://lumen-tools.example.test/','https://cedar-instruments.example.test/'].some(x=>x===v);

function capture(v:unknown,company:string,audit:string,target:string):v is Capture {
  if(!record(v)||!record(v.measurement)||!record(v.artifact)||!Array.isArray(v.observations)||v.observations.length!==5)return false;
  const m=v.measurement,a=v.artifact;
  if(!['desktop','mobile'].some(x=>x===m.viewport)||
    m.width!==(m.viewport==='desktop'?1366:390)||m.height!==(m.viewport==='desktop'?768:844)||
    m.mobile_emulation!==(m.viewport==='mobile')||!utc(m.captured_at)||m.source_url!==target||
    !str(m.browser_version,100)||!str(m.playwright_version,100)||!integer(m.elapsed_ms,60000)||
    !integer(m.denied_requests,16)||!integer(m.client_width,10000,1)||!integer(m.scroll_width,10000,1)||
    !integer(m.inner_width,10000,1)||!integer(m.visual_width,10000,1)||typeof m.viewport_meta!=='boolean'||
    !integer(m.scrollable_containers,100)||!integer(m.resource_entries,100)||
    typeof m.enquiry_visible!=='boolean'||m.hostile_script_executed!==false||
    !Array.isArray(m.sampled_navigation)||m.sampled_navigation.length>12||
    !m.sampled_navigation.every(n=>record(n)&&str(n.url)&&status(n.status)&&str(n.reason,256)))return false;
  if(!id(a.id)||a.company_id!==company||a.audit_id!==audit||a.viewport!==m.viewport||
    a.captured_at!==m.captured_at||a.content_type!=='image/png'||!integer(a.byte_size,2097152,1)||
    typeof a.sha256!=='string'||!/^[0-9a-f]{64}$/.test(a.sha256))return false;
  const ids=new Set<string>(),checks=new Set<string>();
  for(const o of v.observations){
    if(!record(o)||!id(o.evidence_id)||ids.has(o.evidence_id)||o.company_id!==company||o.audit_id!==audit||
      o.artifact_id!==a.id||o.viewport!==m.viewport||o.captured_at!==m.captured_at||o.source_url!==target||
      typeof o.check_id!=='string'||!['A-06','A-07','A-08','A-09','A-10'].includes(o.check_id)||
      o.check_version!=='browser-v1'||!status(o.status)||!str(o.excerpt,512)||!str(o.limitation,512)||
      o.coverage!==((o.status==='pass'||o.status==='finding')?'measured_fixture':'unmeasured'))return false;
    ids.add(o.evidence_id);checks.add(o.check_id);
  }
  return checks.size===5;
}
function audit(v:unknown,company:string):v is BrowserAudit {
  if(!record(v)||!id(v.id)||v.company_id!==company||!id(v.http_audit_id)||!id(v.http_evidence_id)||
    !allowedTarget(v.website_target)||!fixtures.some(f=>f===v.fixture)||v.stage!=='browser'||
    v.catalog_version!=='browser-v1'||v.policy_version!=='offline-fixture-v1'||!utc(v.started_at)||
    !utc(v.completed_at)||Date.parse(v.completed_at)<Date.parse(v.started_at)||
    !['completed','partial','error'].some(s=>s===v.status)||!Array.isArray(v.limitations)||
    v.limitations.length>10||!v.limitations.every(x=>str(x,512))||!Array.isArray(v.captures))return false;
  if(v.status==='error')return v.captures.length===0;
  if(v.captures.length!==2)return false;
  const auditId=v.id, target=v.website_target;
  const cs=v.captures.filter(c=>capture(c,company,auditId,target));
  return cs.length===2&&new Set(cs.map(c=>c.measurement.viewport)).size===2&&
    new Set(cs.map(c=>c.artifact.id)).size===2;
}
function page(v:unknown,company:string,offset:number):v is BrowserPage {
  if(!record(v)||!record(v.eligibility))return false;
  const e=v.eligibility;
  if(!str(e.reason,512)||
    !['supported_fixture','candidate_unverified','conflicting_website','missing_website','ambiguous_identity','policy_denied'].some(s=>s===e.status)||
    !(e.target===null||str(e.target))||
    (e.status==='supported_fixture'&&!allowedTarget(e.target))||
    !integer(v.total,Number.MAX_SAFE_INTEGER)||v.limit!==10||v.offset!==offset||
    !Array.isArray(v.items)||v.items.length>10)return false;
  const ids=new Set<string>();
  for(const a of v.items){if(!audit(a,company)||ids.has(a.id))return false;ids.add(a.id);}
  return true;
}
function path(company:string):string {
  if(!id(company))throw new Error('Invalid company ID');
  return '/api/companies/'+encodeURIComponent(company)+'/browser-audits';
}
export function artifactPath(company:string,auditId:string,artifactId:string):string {
  if(!id(auditId)||!id(artifactId))throw new Error('Invalid artifact scope');
  return path(company)+'/'+encodeURIComponent(auditId)+'/artifacts/'+encodeURIComponent(artifactId);
}
export async function getBrowserAudits(company:string,offset:number,signal:AbortSignal):Promise<BrowserPage>{
  const r=await fetch(path(company)+'?limit=10&offset='+offset,{signal,redirect:'error'});
  if(!r.ok)throw new Error('Browser history unavailable');
  const value:unknown=await r.json();
  if(!page(value,company,offset))throw new Error('Invalid browser evidence');
  return value;
}
export async function runBrowserAudit(company:string,parent:ParentEvidence,fixture:Fixture,requestId:string,signal:AbortSignal):Promise<BrowserAudit>{
  const session=await fetch('/api/session',{signal,redirect:'error'});
  if(!session.ok)throw new Error('Session unavailable');
  const token:unknown=await session.json();
  if(!record(token)||!str(token.csrf_token,200))throw new Error('Invalid session');
  const r=await fetch(path(company),{method:'POST',signal,redirect:'error',
    headers:{'Content-Type':'application/json','X-CSRF-Token':token.csrf_token},
    body:JSON.stringify({confirmed:true,fixture,request_id:requestId,http_audit_id:parent.auditId,http_evidence_id:parent.evidenceId})});
  if(!r.ok)throw new Error('Browser audit rejected or unavailable');
  const value:unknown=await r.json();
  if(!audit(value,company)||value.http_audit_id!==parent.auditId||value.http_evidence_id!==parent.evidenceId)
    throw new Error('Invalid or foreign browser audit');
  return value;
}
