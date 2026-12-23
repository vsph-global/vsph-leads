import type {Company,SourceObservation} from './api';
import type {LiveSearchResult,LiveLead} from './liveApi';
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
  const normal=scenario==='normal';
  const dateFor=(index:number,days=0)=>new Date(Date.parse(asOf)-((index%6)*2+days)*86400000).toISOString();
  const records: CompanySummary[] = Array.from({length:count},(_,i):CompanySummary => {
    const example = examples[i % examples.length];
    const missing = i % 3 === 2 || (scenario === 'partial' && i % 2 === 1);
    const business_name = scenario === 'long-names' && i === 0 ? 'Cedar & Vale Dental and Community Oral Health Research Partnership with a Long Registered Business Name' : example[0] + (i >= examples.length ? ' ' + (i+1) : '');
    const domain=example[0].toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
    const website_url = missing ? null : normal?'https://'+domain+'.example.test/':'https://preview-business-'+(i+1)+'.example.test/';
    const website_status = missing ? 'not_discovered' : 'candidate_unverified';
    return {id:'preview-discover-'+(i+1),business_name,website_url,website_status,website_resolution:website_status,
      identity_resolution:normal&&!missing?'source_linked':'unresolved',industry:scenario === 'partial' && missing ? null : example[1],
      city:!normal&&missing ? null : example[2],region:null,country:!normal&&missing ? null : 'Fictionland',
      source_observation_count:normal?missing?1:2:0,evidence_count:normal?1:missing?0:2+i%4,
      attributions:normal?['Recorded example']:missing?[]:['Directory record','Website observation'],source_attributions:normal?(missing?['Example directory']:['Example directory','Example website observation']):[],
      eligibility:{status:missing?'missing_website':normal&&(i===3||i===4)?'supported_fixture':'candidate_unverified',reason:missing?'No website recorded.':normal&&(i===3||i===4)?'Fictional audit fixture available.':'Website identity is not verified.'},
      latest_audit:normal&&[0,1,3,4].includes(i)?{id:'preview-audit-'+(i+1),status:i<2?'partial':'completed',measured_checks:i<2?2:6,intended_checks:6,completed_at:dateFor(i),limitations:i<2?['Only two checks measured in this fictional preview.']:['Fictional recorded findings; no live audit was performed.']}:null};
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
  const profiles: Company[] = records.map((c,index):Company => ({
    id:c.id,business_name:c.business_name,website_url:c.website_url,website_status:c.website_status,
    identity_status:'unresolved',industry:c.industry,city:c.city,region:c.region,country:c.country,
    evidence:Array.from({length:c.evidence_count},(_,i)=>({id:c.id+'-evidence-'+i,company_id:c.id,source_type:'synthetic_seed',source_url:normal?'https://records.example.test/business/'+c.id:c.website_url,attribution:normal?'Recorded example':i===0?'Directory record':'Website observation',observed_at:normal?dateFor(index,1):asOf,verification_status:'unverified'})),
    ...(normal?{source_details:{identity_resolution:c.identity_resolution,website_resolution:c.website_resolution,observations:Array.from({length:c.source_observation_count},(_,i):SourceObservation=>({id:c.id+'-source-'+i,candidate_id:c.id+'-candidate-'+i,company_id:c.id,source_id:'synthetic_directory_v1',external_id:c.id+'-external-'+i,source_url:i===0?'https://directory.example.test/business/'+c.id:c.website_url!,attribution:i===0?'Example directory':'Example website observation',observed_at:dateFor(index,i),business_name:c.business_name??'Unknown business',website_url:c.website_url,city:c.city,region:c.region,country:c.country,industry:c.industry,alias_of:null,resolution_note:c.website_url?'Fictional matching name and location; website identity remains unverified.':'Fictional directory entry; no website recorded.',run_id:'preview-recording',website_hint_status:c.website_status,query:'Businesses in Fictionland',policy_version:'preview',verification_status:'unverified'}))}}:c.website_resolution==='ambiguous'?{source_details:{identity_resolution:'ambiguous' as const,website_resolution:'ambiguous' as const,observations:[0,1].map(i=>({id:c.id+'-source-'+i,candidate_id:c.id+'-candidate-'+i,company_id:c.id,source_id:'synthetic_directory_v1',external_id:c.id+'-external-'+i,source_url:'https://directory-'+i+'.example.test/',attribution:i===0?'Directory record A':'Directory record B',observed_at:asOf,business_name:c.business_name??'Unknown business',website_url:i===0?c.website_url:'https://alternate-preview.example.test/',city:c.city,region:c.region,country:c.country,industry:c.industry,alias_of:null,resolution_note:'Conflicting recorded website hints.',run_id:'preview-recording',website_hint_status:'candidate_unverified' as const,query:'dental',policy_version:'preview',verification_status:'unverified' as const}))}}:{})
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
  const normal=preview.scenario==='normal';
  return (normal||preview.scenario==='large'?preview.records:preview.records.slice(0,3)).map((c,i):Opportunity=>{
    const qualified=normal&&i===3,rejected=normal&&i===4,website=Boolean(c.website_url);
    const values=normal?(qualified?[90,90,85,80,85]:rejected?[90,90,80,0,80]:website?[60,50,40,null,60]:[40,null,40,null,null]):[null,null,null,null,null];
    const coverage=values.filter(v=>v!==null).length*20;
    const lower=values.reduce<number>((sum,v)=>sum+(v??0)*.2,0);
    const profile=preview.profiles.find(p=>p.id===c.id);
    const observed=profile?.evidence[0]?.observed_at??preview.asOf;
    const evidence:Opportunity['evidence']=normal?[...(profile?.evidence??[]).map(e=>({id:e.id,company_id:c.id,kind:'identity' as const,parent_id:null,source_url:e.source_url,captured_at:e.observed_at,status:'example',coverage:'Recorded example',observation:'Fictional recorded business identity.',limitation:'Example only; not verified on the public web.',check_id:null,version:'preview',viewport:null,artifact_id:null})),...(c.latest_audit?[{id:c.latest_audit.id,company_id:c.id,kind:'http' as const,parent_id:null,source_url:c.website_url,captured_at:c.latest_audit.completed_at,status:c.latest_audit.status,coverage:c.latest_audit.measured_checks+' of '+c.latest_audit.intended_checks+' measured',observation:qualified?'Fictional audit illustrates a website modernization opportunity.':rejected?'Fictional audit illustrates an adequate website.':'Fictional partial website audit.',limitation:'No live HTTP request was made.',check_id:null,version:'preview',viewport:null,artifact_id:null}]:[]),...(website?[{id:c.id+'-contact-example',company_id:c.id,kind:'contact' as const,parent_id:null,source_url:c.website_url+'contact',captured_at:observed,status:'example',coverage:'General enquiries',observation:'Fictional general enquiry channel.',limitation:'Sample only; not a real contact.',check_id:null,version:'preview',viewport:null,artifact_id:null}]:[])]:[];
    return {schema_version:1,id:'preview-assessment-'+i,assessment_id:'preview-assessment-'+i,company_id:c.id,business_name:c.business_name,
      scope:'synthetic_only',service_id:'website-modernization',service_label:'Website modernization',rubric_version:'preview',policy_version:'preview',mapping_version:'preview',
      outcome:qualified?'qualified':rejected?'rejected':'inconclusive',priority:qualified?'high':rejected?'rejected':'inconclusive',lower:Math.round(lower),upper:Math.round(lower+100-coverage),coverage,
      gates:['identity','website','evidence','scope','service_fit'].map(gate=>({gate,status:qualified?'pass':rejected?(gate==='service_fit'?'fail':'pass'):'unknown',reason:normal?(qualified?'Illustrative criterion passed.':rejected&&gate==='service_fit'?'Illustrative audit shows no modernization need.':rejected?'Illustrative criterion passed.':'More fictional evidence required.'):'Not established by this record.',evidence_ids:normal?evidence.map(e=>e.id):[]})),
      factors:['identity','website','evidence','service_fit','contact'].map((name,index)=>({name,weight:20,value:values[index],rationale:values[index]===null?'Not assessed.':'Illustrative evidence-based value, not a conversion probability.',evidence_ids:values[index]===null?[]:evidence.map(e=>e.id)})),
      evidence,website_health:normal&&c.latest_audit?[{id:c.latest_audit.id,kind:'http',status:c.latest_audit.status,measured_checks:c.latest_audit.measured_checks,intended_checks:c.latest_audit.intended_checks,completed_at:c.latest_audit.completed_at}]:[],service_rationale:qualified?'Example: recorded website findings suggest modernization.':rejected?'Example: recorded website findings do not suggest modernization.':'Additional evidence required.',confidence:qualified||rejected?'medium':'unknown',confidence_reason:normal?'Illustrative recorded evidence coverage only.':'No measured factors.',sales_intent:'unknown',contact_availability:normal&&website?'supported_channel':'unknown',review_state:'pending',adaptive_run_id:null,adaptive_findings:[],contact_run_id:null,contact_run_status:null,evidence_recency:normal?observed:null,evaluated_at:normal?c.latest_audit?.completed_at??observed:preview.asOf,limitations:['Preview assessment; no real qualification or purchase intent.']};
  });
}

export function previewLiveResults(preview:DiscoverPreview):({query:string}&LiveSearchResult)|undefined {
  if(preview.scenario==='loading'||preview.scenario==='error')return undefined;
  const leads:LiveLead[]=preview.records.slice(0,6).map(c=>{
    const source=preview.profiles.find(p=>p.id===c.id)?.source_details?.observations[0]?.source_url??'https://directory.example.test/business/'+c.id;
    const website=c.website_url??undefined;
    const location=[c.city,c.country].filter(Boolean).join(', ')||undefined;
    const email=website?'enquiries@'+new URL(website).hostname:undefined;
    return {name:c.business_name??'Unknown business',lead_id:c.id,source_url:source,website,location,email,field_sources:{name:[source],source_url:[source],...(website?{website:[source]}:{}),...(location?{location:[source]}:{}),...(email&&website?{email:[website+'contact']}:{} )}};
  });
  return {query:'Businesses in Fictionland',leads,runId:null,provider:null,model:null,requestedCount:leads.length||6,metrics:null};
}
