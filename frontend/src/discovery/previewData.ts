import type {Company} from './api';
import type {Opportunity} from '../qualification/api';
import {SEARCH_PAGE_SIZE,filterKeys,type CompanySummary,type Comparison,type FacetValue,type Filters,type SummaryPage} from '../search-compare/api';

export type DiscoverPreviewScenario = 'normal' | 'empty' | 'loading' | 'error' | 'stale' | 'partial' | 'long-names' | 'large' | 'decision-states';
export interface DiscoverPreview {
  scenario: DiscoverPreviewScenario;
  asOf: string;
  records: readonly CompanySummary[];
  profiles: readonly Company[];
}
const scenarios: DiscoverPreviewScenario[] = ['normal','empty','loading','error','stale','partial','long-names','large','decision-states'];
const examples = [
  ['Cedar & Vale Dental','Dental clinic','Sample City'],
  ['Northstar Fabrication','Manufacturing','Sample City'],
  ['Juniper Wellness Studio','Wellness','Other City'],
  ['Harborlight Software','Software','Sample City'],
  ['Meridian Cycle Works','Retail','Other City'],
  ['Blue Finch Accounting','Accounting','Sample City'],
] as const;

export function makeDiscoverPreview(value: string | null): DiscoverPreview {
  const scenario = scenarios.find(s => s === value) ?? 'normal';
  const asOf = '2026-12-14T06:00:00Z';
  const count = scenario === 'empty' ? 0 : scenario === 'large' ? 58 : examples.length;
  const records: CompanySummary[] = Array.from({length:count},(_,i):CompanySummary => {
    const example = examples[i % examples.length];
    const missing = i % 3 === 2 || (scenario === 'partial' && i % 2 === 1);
    const business_name = scenario === 'long-names' && i === 0 ? 'Cedar & Vale Dental and Community Oral Health Research Partnership with a Long Registered Business Name' : example[0] + (i >= examples.length ? ' ' + (i+1) : '');
    const website_url = missing ? null : 'https://preview-business-'+(i+1)+'.example.test/';
    const website_status = missing ? 'not_discovered' : 'candidate_unverified';
    return {id:'preview-discover-'+(i+1),business_name,website_url,website_status,website_resolution:website_status,
      identity_resolution:'unresolved',industry:scenario === 'partial' && missing ? null : example[1],
      city:missing ? null : example[2],region:null,country:missing ? null : 'Fictionland',
      source_observation_count:0,evidence_count:missing ? 0 : 2+i%4,attributions:missing ? [] : ['Directory record','Website observation'],source_attributions:[],
      eligibility:{status:missing?'missing_website':'candidate_unverified',reason:missing?'No website recorded.':'Website identity is not verified.'},latest_audit:null};
  });
  if(scenario==='decision-states'){
    // Deliberately isolated presentation fixtures; never used for production qualification.
    const conflict=records[0];
    conflict.website_resolution='ambiguous';conflict.identity_resolution='ambiguous';conflict.source_observation_count=2;
    conflict.source_attributions=['Directory record A','Directory record B'];
    conflict.eligibility={status:'conflicting_website',reason:'The recorded website hints disagree.'};
    const audited=records[1];
    audited.latest_audit={id:'preview-audit-2',status:'partial',measured_checks:2,intended_checks:6,completed_at:asOf,limitations:['Only two checks measured in this preview.']};
    const eligible=records[3];eligible.eligibility={status:'supported_fixture',reason:'Recorded fixture available for configuration only.'};
  }
  const profiles: Company[] = records.map((c):Company => ({
    id:c.id,business_name:c.business_name,website_url:c.website_url,website_status:c.website_status,
    identity_status:'unresolved',industry:c.industry,city:c.city,region:c.region,country:c.country,
    evidence:Array.from({length:c.evidence_count},(_,i)=>({id:c.id+'-evidence-'+i,company_id:c.id,source_type:'synthetic_seed',source_url:c.website_url,attribution:i===0?'Directory record':'Website observation',observed_at:asOf,verification_status:'unverified'})),
    ...(c.website_resolution==='ambiguous'?{source_details:{identity_resolution:'ambiguous' as const,website_resolution:'ambiguous' as const,observations:[0,1].map(i=>({id:c.id+'-source-'+i,candidate_id:c.id+'-candidate-'+i,company_id:c.id,source_id:'synthetic_directory_v1',external_id:c.id+'-external-'+i,source_url:'https://directory-'+i+'.example.test/',attribution:i===0?'Directory record A':'Directory record B',observed_at:asOf,business_name:c.business_name??'Unknown business',website_url:i===0?c.website_url:'https://alternate-preview.example.test/',city:c.city,region:c.region,country:c.country,industry:c.industry,alias_of:null,resolution_note:'Conflicting recorded website hints.',run_id:'preview-recording',website_hint_status:'candidate_unverified' as const,query:'dental',policy_version:'preview',verification_status:'unverified' as const}))}}:{})
  }));
  return {scenario,asOf,records,profiles};
}

export function previewMatches(c:CompanySummary,q:string,filters:Filters){
  const term=q.trim().toLowerCase();
  return (!term||[c.business_name,c.website_url,c.industry,c.city,c.region,c.country].some(v=>v?.toLowerCase().includes(term)))
    &&filterKeys.every(key=>filters[key]===null||(key==='website'?c.website_status===filters.website:c[key]?.toLowerCase()===filters[key]?.trim().toLowerCase()));
}
export function previewSearch(preview: DiscoverPreview,q:string,filters:Filters,offset:number): SummaryPage {
  const term=q.trim().toLocaleLowerCase();
  const queried=preview.records.filter(c=>!term || [c.business_name,c.website_url,c.industry,c.city,c.region,c.country].some(v=>v?.toLocaleLowerCase().includes(term)));
  const fields=['industry','city','region','country'] as const;
  const matches=(c:CompanySummary,except?:typeof fields[number])=>fields.every(f=>f===except||filters[f]===null||filters[f]===c[f])&&(filters.website===null||filters.website===c.website_status);
  const facet=(field:typeof fields[number]):FacetValue[]=>{
    const counts=new Map<string,number>();
    queried.filter(c=>matches(c,field)).forEach(c=>{const value=c[field];if(value!==null)counts.set(value,(counts.get(value)??0)+1);});
    return Array.from(counts,([value,count])=>({value,count})).sort((a,b)=>a.value.localeCompare(b.value));
  };
  const key=filters.sort==='name'?'business_name':filters.sort;
  const sorted=queried.filter(c=>matches(c)).sort((a,b)=>(a[key]??'').localeCompare(b[key]??'')||a.id.localeCompare(b.id));
  return {items:sorted.slice(offset,offset+SEARCH_PAGE_SIZE),total:sorted.length,offset,limit:SEARCH_PAGE_SIZE,as_of:preview.asOf,scope:{...filters,q},
    facets:{industries:facet('industry'),cities:facet('city'),regions:facet('region'),countries:facet('country')}};
}
export function previewComparison(preview:DiscoverPreview,ids:string[]):Comparison {
  return {as_of:preview.asOf,items:ids.flatMap(id=>preview.records.filter(c=>c.id===id)),missing:ids.filter(id=>!preview.records.some(c=>c.id===id))};
}

export function previewRanked(preview:DiscoverPreview):Opportunity[]{
  return (preview.scenario==='large'?preview.records:preview.records.slice(0,3)).map((c,i):Opportunity=>({
    schema_version:1,id:'preview-assessment-'+i,assessment_id:'preview-assessment-'+i,company_id:c.id,business_name:c.business_name,
    scope:'synthetic_only',service_id:'website-modernization',service_label:'Website modernization',rubric_version:'preview',policy_version:'preview',mapping_version:'preview',
    outcome:'inconclusive',priority:'inconclusive',lower:0,upper:100,coverage:0,
    gates:['identity','website','evidence','scope','service_fit'].map(gate=>({gate,status:'unknown',reason:'Not established by this record.',evidence_ids:[]})),
    factors:['identity','website','evidence','service_fit','contact'].map(name=>({name,weight:20,value:null,rationale:'Not assessed.',evidence_ids:[]})),
    evidence:[],website_health:[],service_rationale:'Additional evidence required.',confidence:'unknown',confidence_reason:'No measured factors.',sales_intent:'unknown',contact_availability:'unknown',review_state:'pending',adaptive_run_id:null,adaptive_findings:[],contact_run_id:null,contact_run_status:null,evidence_recency:null,evaluated_at:preview.asOf,limitations:['Preview assessment; no real qualification or purchase intent.']
  }));
}
