import {validOverview, type CompanySummary, type OverviewData, type OpportunitySummary, type RunSummary} from './api';
import {makeDiscoverPreview, previewRanked} from '../discovery/previewData';
import {previewReview} from '../company-profile/PreviewDossier';

// Presentation-only fixture. The Discover records are the source of truth so
// an overview row opens the corresponding fictional dossier, not a second dataset.
export type PreviewScenario = 'normal'|'empty'|'large'|'error'|'loading'|'partial'|'stale'|'long-names';
export function previewScenario(value:string|null):PreviewScenario {
  switch(value){case 'empty':case 'large':case 'error':case 'loading':case 'partial':case 'stale':case 'long-names':return value;default:return 'normal';}
}
export function makePreviewData(scenario:PreviewScenario='normal'): OverviewData {
  const preview = makeDiscoverPreview(scenario);
  const asOf = preview.asOf;
  const dayEnd = Date.parse(asOf.slice(0,10)+'T00:00:00Z');
  const observed = new Map<string,Set<string>>();
  const attempts = new Map<string,number>();
  const http = {completed:0,partial:0,blocked:0,error:0};
  for (const profile of preview.profiles) {
    const timestamps=[...profile.evidence.map(e=>e.observed_at),...(profile.source_details?.observations.map(e=>e.observed_at)??[])];
    for (const stamp of timestamps) {
      const day=stamp.slice(0,10);
      const ids=observed.get(day)??new Set<string>();
      ids.add(profile.id);observed.set(day,ids);
    }
  }
  const companies:CompanySummary[]=preview.records.map(c=>{
    const profile=preview.profiles.find(p=>p.id===c.id);
    const audit=c.latest_audit;
    if(audit){
      http[audit.status]++;
      const day=audit.completed_at.slice(0,10);
      attempts.set(day,(attempts.get(day)??0)+1);
    }
    const evidence=Boolean(audit&&audit.measured_checks>0);
    const dates=[...(profile?.evidence.map(e=>e.observed_at)??[]),...(profile?.source_details?.observations.map(e=>e.observed_at)??[]),...(audit?[audit.completed_at]:[])];
    return {id:c.id,business_name:c.business_name,website_url:c.website_url,website_resolution:c.website_resolution,
      identity_resolution:c.identity_resolution,source_observations:c.source_observation_count||c.evidence_count,
      last_activity_at:dates.sort().at(-1)??null,has_captured_audit_evidence:evidence,
      latest_http:audit?{id:audit.id,status:audit.status,completed_at:audit.completed_at}:null,
      latest_browser:null,next_action:evidence?'review_audit':c.website_url?'inspect_evidence_gap':'review_missing_website'};
  });
  const recent_companies=companies.slice(0,12);
  const auditCount=companies.filter(c=>c.latest_http!==null).length;
  const capturedCount=companies.filter(c=>c.has_captured_audit_evidence).length;
  const ranked=previewRanked(preview).map((o):OpportunitySummary=>({
    id:o.id,company_id:o.company_id,business_name:o.business_name,
    has_captured_audit_evidence:companies.find(c=>c.id===o.company_id)?.has_captured_audit_evidence??null,
    outcome:o.outcome,review_disposition:previewReview(o.company_id,o)?.disposition??null,lower:o.lower,upper:o.upper
  })).sort((a,b)=>b.lower-a.lower||b.upper-a.upper||a.id.localeCompare(b.id));
  // The large scenario is intentionally a stress fixture for long KPI numbers;
  // the normal preview is a coherent six-business example.
  const businessCount=scenario==='large'?100000:companies.length;
  const missingExample=companies.find(c=>!c.has_captured_audit_evidence);
  const recent_terminal_runs:RunSummary[]=missingExample?[{
    id:'preview-run-failed',company_id:missingExample.id,business_name:missingExample.business_name,
    status:'failed',handler:'synthetic_browser_audit_v1',stop_reason:'fixture_unavailable',
    updated_at:asOf,last_event:null,last_sequence:0
  }]:[];
  const review={pending:ranked.filter(o=>o.review_disposition===null||o.review_disposition==='saved'||o.review_disposition==='unsaved').length,approved:ranked.filter(o=>o.review_disposition==='approved').length,rejected:ranked.filter(o=>o.review_disposition==='rejected').length,deferred:ranked.filter(o=>o.review_disposition==='deferred').length};
  const data:OverviewData={
    scope:'all_stored_workspace',as_of:asOf,details_read_at:asOf,
    metrics:{businesses:businessCount,companies_with_audit_attempts:auditCount,
      companies_with_audit_evidence:capturedCount,companies_without_audit_evidence:businessCount-capturedCount,
      http,browser:{completed:0,partial:0,blocked:0,error:0},
      runs:{queued:0,running:0,recoverable:0,cancelling:0,completed:0,partial:0,cancelled:0,failed:recent_terminal_runs.length}},
    qualification:{total:ranked.length,pending_review:review.pending,ranked:ranked.slice(0,8),read_at:asOf},
    analytics:{daily_activity:Array.from({length:30},(_,i)=>{
      const day=new Date(dayEnd-(29-i)*86400000).toISOString().slice(0,10);
      return {day,businesses_observed:observed.get(day)?.size??0,audit_attempts:attempts.get(day)??0};
    }),review},
    recent_companies,active_runs:[],recent_terminal_runs
  };
  if(scenario==='partial'){
    data.analytics=null;
    const ranked=data.qualification.ranked[0];
    if(ranked){
      ranked.has_captured_audit_evidence=null;
      data.recent_companies=data.recent_companies.filter(company=>company.id!==ranked.company_id);
    }
  }
  if(!validOverview(data)) throw new Error('Invalid dashboard preview fixture');
  return data;
}
