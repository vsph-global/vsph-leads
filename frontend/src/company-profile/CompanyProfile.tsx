import {useEffect, useRef, useState} from 'react';
import type {Company, Evidence, SourceObservation} from '../discovery/api';
import {getCompany, ProfileError} from './profile';
import './profile.css';
import {GlidingControl} from '../ui/GlidingControl';
import {Icon} from '../ui/Icon';
import {formatObservedAt,websiteLabel,nextAction,type ResearchSkill} from './intelligence';
import {BusinessAvatar} from '../ui/BusinessAvatar';
import {ScoreInterval} from '../qualification/ScoreInterval';
import type {CompanySummary} from '../search-compare/api';
import {page as loadOpportunities,type Opportunity} from '../qualification/api';
import {getReview,type ReviewRead} from '../review-collections/api';
import {AuditSection} from '../http-audit/AuditSection';
import {DurableRunSection} from '../durable-run/DurableRunSection';
import {ContactSection} from '../contact-research/ContactSection';
import {QualificationSection,PreviewOpportunity} from '../qualification/Qualification';
import {AdaptiveSection} from '../adaptive-research/AdaptiveSection';
import {ReviewSection} from '../review-collections/ReviewSection';
import {ExportPanel} from '../review-export/ExportPanel';
import {LiveWebsiteCheck} from './LiveWebsiteCheck';
import {PreviewAudit,PreviewContacts,PreviewInvestigation,PreviewReview,previewReview} from './PreviewDossier';
import {webUrl} from '../discovery/liveApi';

const domainSections={Intelligence:['Overview','Knowledge'],Evidence:['Evidence','History'],Research:['Audit','Contacts','Investigation'],Opportunity:['Opportunity','Review'],Operations:['Operations']} as const;
export type Section=typeof domainSections[keyof typeof domainSections][number];
export const profileSections:readonly Section[]=Object.values(domainSections).flat();
type Result = {id: string; attempt: number; company: Company} | {id: string; attempt: number; error: string};
type Domain=keyof typeof domainSections;
const domains:readonly (readonly [Domain,string])[]=[['Intelligence','Overview'],['Evidence','Evidence'],['Research','Research'],['Opportunity','Opportunity']];
const domainFor=(s:Section):Domain=>domains.find(([d])=>(domainSections[d] as readonly Section[]).includes(s))?.[0]??'Intelligence';
type ProfileContext={summary?:CompanySummary;previewAssessment?:Opportunity;onResearch?:(target:{id:string;name:string},skill?:ResearchSkill)=>void;assessmentRevision?:number};
const messages = {
  'invalid-id': 'The company link is missing or invalid.',
  'not-found': 'This company could not be found in the local workspace.',
  unavailable: 'The local company record could not be loaded. Check the local service and retry.',
  'invalid-response': 'The local API returned invalid or unsupported company data. No profile is displayed.',
};
const known = (value: string | null) => value ?? 'Unknown';
const time = formatObservedAt;
const siteStatus = (company: Company) => company.source_details?.website_resolution === 'ambiguous'
  ? 'Conflicting website hints · ambiguous'
  : (company.source_details?.website_resolution ?? company.website_status) === 'candidate_unverified'
    ? 'Candidate website · unverified' : 'Website not discovered';
const identityStatus = (company: Company) => company.source_details?.identity_resolution === 'ambiguous'
  ? 'Identity ambiguous' : company.source_details?.identity_resolution === 'source_linked'
    ? 'Source-linked aliases · identity unverified' : 'Identity unresolved';
const observations = (company: Company) => [
  ...company.evidence.map(e => ({...e, kind: 'Seed observation recorded'})),
  ...(company.source_details?.observations ?? []).map(o => ({...o, kind: o.source_id==='live_public_web_v1'?'Public web observation recorded':'Source observation recorded'})),
].sort((a,b) => Date.parse(b.observed_at) - Date.parse(a.observed_at) || a.id.localeCompare(b.id));
const hintLabels = {candidate_unverified: 'Candidate website · unverified', not_discovered: 'Website not discovered', invalid_website: 'Invalid website hint · not usable'} as const;

const liveObservations=(company:Company)=>(company.source_details?.observations??[]).filter(o=>o.source_id==='live_public_web_v1');
const observedLocation=(company:Company)=>[...liveObservations(company)].sort((a,b)=>Date.parse(b.observed_at)-Date.parse(a.observed_at)).find(o=>o.live_details?.location)?.live_details?.location;
const sourceLink=(url:string,label:string)=>webUrl(url)?<a href={url} target="_blank" rel="noopener noreferrer" className="profile-public-link" title={url}>{label}</a>:url;
const liveFields = {location:'Location',phone:'Business phone',email:'Business email',person:'Public contact name',role:'Public contact role',linkedin:'LinkedIn',instagram:'Instagram',size:'Business size'} as const;
function LiveDetails({company,contactsOnly=false,readOnly=false}:{company:Company;contactsOnly?:boolean;readOnly?:boolean}){
  const rows=liveObservations(company).filter(o=>o.live_details);
  if(!rows.length)return null;
  const keys=(Object.keys(liveFields) as (keyof typeof liveFields)[]).filter(k=>!contactsOnly||!['location','size'].includes(k));
  return <section className="profile-live-details" aria-label={contactsOnly?'Public web contacts':'Public web information'}>
    <h3>{contactsOnly?'Public web contacts':'Public web information'}</h3>
    <p>Details found in public sources. Confirm important information before contacting the business.</p>
    {rows.map((o,index)=><details key={o.id} open={index===0}><summary>Saved {time(o.observed_at)}</summary>
      {!keys.some(k=>o.live_details?.[k])&&<p>{contactsOnly?'No public contact details found.':'No additional business details found.'}</p>}<dl className="profile-facts">{keys.filter(k=>o.live_details?.[k]).map(k=>{
        const value=o.live_details?.[k];const sources=o.live_details?.field_sources[k]??[];
        return <div className="profile-live-field" key={k}><dt>{liveFields[k]}</dt><dd>{value||'Unknown'}{value&&sources.length>0&&<small>{sources.map((url,i)=><span key={url}>{readOnly?url:sourceLink(url,liveFields[k]+' source'+(sources.length>1?' '+(i+1):''))}</span>)}</small>}</dd></div>;
      })}</dl>
    </details>)}
  </section>;
}
function RecordedSource({observation: o,readOnly=false}: {observation: SourceObservation;readOnly?:boolean}) {
  const publicSource=o.source_id==='live_public_web_v1';
  return <details className="profile-source"><summary><Icon name="evidence"/><span><strong>{o.attribution}</strong><time dateTime={o.observed_at} title={o.observed_at}>{time(o.observed_at)}</time></span><span className="profile-source-state">Unverified</span><Icon name="chevron-down"/></summary><div className="profile-source-body">
    <dl className="profile-facts profile-evidence-facts">
      <dt>Source</dt><dd>{publicSource&&!readOnly?sourceLink(o.source_url,'Open public source'):o.source_url}</dd>
      <dt>Observed business name</dt><dd>{o.business_name}</dd>
      <dt>Observed website (reference only)</dt><dd>{known(o.website_url)}</dd>
      <dt>Website hint status</dt><dd>{hintLabels[o.website_hint_status]}</dd>
      <dt>Industry</dt><dd>{known(o.industry)}</dd>
      <dt>City</dt><dd>{known(o.city)}</dd><dt>Region</dt><dd>{known(o.region)}</dd><dt>Country</dt><dd>{known(o.country)}</dd>
      <dt>Stored resolution note</dt><dd>{o.resolution_note}</dd>
      <dt>Recorded at (UTC)</dt><dd><time dateTime={o.observed_at}>{o.observed_at}</time></dd>
      <dt>Verification</dt><dd>Unverified recorded observation</dd>
    </dl>
    <p>{publicSource?'Saved public-source observation; identity and contact claims remain unverified.':'Recorded example; not a verified business or a live search.'}</p>
    <details className="profile-source-provenance"><summary>Technical provenance</summary><dl className="profile-facts profile-evidence-facts">
      <dt>Source type</dt><dd>{publicSource?'Public web observation':'Recorded synthetic source'}</dd>
      <dt>Source ID</dt><dd>{o.source_id}</dd>
      <dt>Source record ID</dt><dd>{o.external_id}</dd>
      <dt>Observation ID</dt><dd>{o.id}</dd>
      <dt>Candidate ID</dt><dd>{o.candidate_id}</dd>
      <dt>Run ID</dt><dd>{o.run_id}</dd>
      <dt>Recorded query</dt><dd>{o.query}</dd>
      <dt>Policy version</dt><dd>{o.policy_version}</dd>
      <dt>Recorded alias claim</dt><dd>{o.alias_of ?? 'Not supplied'}</dd>
    </dl></details></div>
  </details>;
}

function Source({evidence}: {evidence: Evidence}) {
  return <details className="profile-source"><summary><Icon name="evidence"/><span><strong>{evidence.attribution}</strong><time dateTime={evidence.observed_at} title={evidence.observed_at}>{time(evidence.observed_at)}</time></span><span className="profile-source-state">Unverified</span><Icon name="chevron-down"/></summary><div className="profile-source-body">
    <dl className="profile-facts profile-evidence-facts"><dt>Source URL (reference only)</dt><dd>{evidence.source_url ?? 'Not supplied'}</dd>
      <dt>Source type</dt><dd>Synthetic operator seed</dd>
      <dt>Recorded at (UTC)</dt><dd><time dateTime={evidence.observed_at}>{evidence.observed_at}</time></dd>
      <dt>Evidence ID</dt><dd>{evidence.id}</dd>
      <dt>Verification</dt><dd>Unverified operator-supplied seed</dd></dl>
    <p>Stored synthetic observation; not independently verified or fetched.</p></div>
  </details>;
}

type AssessmentState={kind:'loading'}|{kind:'error'}|{kind:'empty'}|{kind:'ready';opportunity:Opportunity;review:ReviewRead|null|undefined};
function useAssessment(companyId:string,readOnly:boolean,previewAssessment:Opportunity|undefined,revision:number,retry:number):AssessmentState {
  const [state,setState]=useState<AssessmentState>({kind:'loading'});
  useEffect(()=>{
    if(readOnly)return;
    const controller=new AbortController();
    setState({kind:'loading'});
    async function load(){
      try{
        const result=await loadOpportunities({company_id:companyId,limit:1},controller.signal);
        if(controller.signal.aborted)return;
        const opportunity=result.items[0];
        if(!opportunity){setState({kind:'empty'});return;}
        if(opportunity.company_id!==companyId)throw new Error('Foreign assessment');
        let review:ReviewRead|null|undefined;
        try{
          const found=await getReview(companyId,opportunity.id,controller.signal);
          if(found&&found.opportunity_id!==opportunity.id)throw new Error('Foreign review');
          review=found;
        }catch{review=undefined;}
        if(!controller.signal.aborted)setState({kind:'ready',opportunity,review});
      }catch{if(!controller.signal.aborted)setState({kind:'error'});}
    }
    void load();
    return ()=>controller.abort();
  },[companyId,readOnly,revision,retry]);
  return readOnly?(previewAssessment?.company_id===companyId?{kind:'ready',opportunity:previewAssessment,review:previewReview(companyId,previewAssessment)}:{kind:'empty'}):state;
}
function Overview({company,summary,onSection,readOnly,previewAssessment,onResearch,revision}: {company:Company;summary?:CompanySummary;onSection:(section:Section)=>void;readOnly:boolean;previewAssessment?:Opportunity;onResearch?:ProfileContext['onResearch'];revision:number}) {
  const entries=observations(company);
  const isLive=liveObservations(company).length>0;
  const [retry,setRetry]=useState(0);
  const state=useAssessment(company.id,readOnly,previewAssessment,revision,retry);
  const assessment=state.kind==='ready'?state.opportunity:undefined;
  const location=[company.city,company.region,company.country].filter(Boolean).join(', ')||observedLocation(company)||'Unknown';
  const site=company.source_details?.website_resolution??company.website_status;
  const identity=company.source_details?.identity_resolution??company.identity_status;
  const action=nextAction({site,identity,audit:summary?.latest_audit,eligibility:summary?.eligibility.status,outcome:assessment?.outcome});
  const target={id:company.id,name:company.business_name??company.website_url??'Selected business'};
  const relevance=assessment?assessment.outcome==='qualified'?'Qualified':assessment.outcome==='rejected'?'Rejected':'Inconclusive':state.kind==='loading'?'Loading…':state.kind==='error'?'Unavailable':'Not assessed';
  const gaps=[identity==='ambiguous'?'Conflicting business identity':'Business identity unverified',site==='ambiguous'?'Conflicting website hints':site==='not_discovered'?'Website not discovered':'Website identity unverified',summary?.latest_audit&&summary.latest_audit.measured_checks>0?null:'Website condition not established',!assessment?'Service relevance not assessed':assessment.outcome==='inconclusive'?'Service relevance unresolved':null].filter((x):x is string=>x!==null);
  function perform(){if(action.skill&&onResearch)onResearch(target,action.skill);else onSection(action.section);}
  return <div className="intelligence-brief">
    <section className="intelligence-snapshot" aria-label="Intelligence snapshot">
      <div><span>Service relevance</span><strong data-outcome={assessment?.outcome}>{relevance}</strong>{assessment&&<small>Recorded assessment</small>}</div>
      <div><span>Saved sources</span><strong>{entries.length}</strong></div>
      <div><span>Website</span><strong className="profile-source-state">{websiteLabel(site)}</strong></div>
    </section>
    {state.kind==='error'&&<p role="status">Assessment unavailable. <button className="secondary" onClick={()=>setRetry(n=>n+1)}>Retry assessment</button></p>}
    <section className="intelligence-next" aria-label="Recommended next action">
      <div><h3>{isLive?'Inspect public evidence':action.title}</h3><p>{isLive?'Check the public sources before deciding whether to contact this business.':action.description}</p></div>
      <button type="button" onClick={isLive?()=>onSection('Evidence'):perform}>{isLive?'View sources':action.skill&&!onResearch?(action.section==='Audit'?'Inspect audit options':'Inspect evidence'):action.label}<Icon name="arrow"/></button>
    </section>
    <div className="intelligence-columns">
      <section><h3>Business information</h3><dl className="profile-facts"><dt>Industry</dt><dd>{known(company.industry)}</dd><dt>Location</dt><dd>{location}</dd><dt>Website</dt><dd>{known(company.website_url)}</dd><dt>Identity</dt><dd>{identityStatus(company)}</dd></dl></section>
      <section><h3>Unresolved questions</h3><ul className="intelligence-gaps">{gaps.map(g=><li key={g}>{g}</li>)}</ul>{!isLive&&summary?.eligibility.status!=='supported_fixture'&&summary?.eligibility.reason&&<p className="profile-uncertainty">{summary.eligibility.reason}</p>}</section>
    </div>
    {isLive&&<LiveDetails company={company} readOnly={readOnly}/>}
    {isLive&&!readOnly&&company.website_url&&<LiveWebsiteCheck companyId={company.id}/>}
    <section className="profile-decision" aria-label="Recent evidence"><div className="section-title"><h3>Recent evidence</h3><button className="secondary" onClick={()=>onSection('Evidence')}>All evidence</button></div>
      {entries.length?<ul className="profile-observations compact-observations">{entries.slice(0,3).map(e=><li key={e.id}><Icon name="evidence"/><span><strong>{e.attribution}</strong><time dateTime={e.observed_at} title={e.observed_at}>{time(e.observed_at)}</time></span><small>Unverified</small></li>)}</ul>:<p>No recorded observations.</p>}
    </section>
    {summary?.latest_audit&&<section className="profile-decision"><h3>Website audit</h3><p>{summary.latest_audit.status} · {summary.latest_audit.measured_checks}/{summary.latest_audit.intended_checks} checks measured</p><button className="secondary" onClick={()=>onSection('Audit')}>Review audit</button></section>}
    {assessment&&<section className="profile-decision" aria-label="Opportunity snapshot"><h3>Opportunity</h3><p className="profile-outcome" data-outcome={assessment.outcome}>{assessment.outcome} · {assessment.service_label}</p><ScoreInterval value={assessment}/><p>{assessment.service_rationale}</p><p>Human review: {state.kind==='ready'?(state.review===undefined?'Unavailable':state.review===null?(readOnly?'Pending':'Not recorded'):state.review.disposition):'Unknown'}</p><p>Synthetic assessment · not a conversion probability.</p><div className="profile-decision-actions"><button className="secondary" onClick={()=>onSection('Opportunity')}>View assessment</button><button className="secondary" onClick={()=>onSection('Review')}>Review opportunity</button></div></section>}
    <div className="profile-decision-actions"><button className="secondary" onClick={()=>onSection('History')}>Record history</button></div>
    <details className="profile-technical"><summary>Record details</summary><dl className="profile-facts"><dt>Business name</dt><dd>{known(company.business_name)}</dd><dt>Business ID</dt><dd>{company.id}</dd><dt>Website status</dt><dd>{siteStatus(company)}</dd></dl><p>Identity and website are unverified. Synthetic observations do not establish service fit or purchase intent.</p></details>
  </div>;
}
function History({company}: {company: Company}) {
  const ordered = observations(company);
  return <><h3>Stored observation history</h3><p>Only recorded observations are shown; no research or review activity is inferred.</p>
    {ordered.length ? <ol className="profile-observations">{ordered.map(e => <li key={e.id}>
      <time dateTime={e.observed_at} title={e.observed_at}>{time(e.observed_at)}</time><strong>{e.kind}</strong><span>{e.attribution} · Unverified</span>
    </li>)}</ol> : <p>No recorded observations are available.</p>}
  </>;
}

type ProfileProps={companyId: string; onClose: () => void; onQualificationChanged?: () => void; initialSection?: Section; initialRunId?: string; previewCompany?: Company | null; suppressInitialFocus?:boolean}&ProfileContext;
export function CompanyProfile(props:ProfileProps) {
  // Reset request and section state when a different record or run is opened.
  return <SelectedProfile key={JSON.stringify([props.companyId,props.initialRunId])} {...props}/>;
}
function SelectedProfile({companyId, onClose, onQualificationChanged, initialSection, initialRunId, previewCompany,summary,onResearch,previewAssessment,assessmentRevision=0,suppressInitialFocus=false}:ProfileProps) {
  const readOnly = previewCompany !== undefined;
  const available = (item:Section) => !readOnly || item==='Overview' || item==='Evidence' || item==='History' || item==='Audit' || item==='Contacts' || item==='Investigation' || item==='Opportunity' || item==='Review';
  const [section, setSection] = useState<Section>(initialSection && available(initialSection) ? initialSection : 'Overview');
  useEffect(()=>{
    if (initialSection && available(initialSection)) setSection(initialSection);
    else setSection('Overview');
  },[initialSection,readOnly]);
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { if(!suppressInitialFocus)heading.current?.focus({preventScroll: true}); }, [suppressInitialFocus]);
  useEffect(() => {
    if (previewCompany !== undefined) return;
    const controller = new AbortController();
    getCompany(companyId, controller.signal).then(company => {
      if (!controller.signal.aborted) setResult({id: companyId, attempt, company});
    }).catch(error => {
      if (!controller.signal.aborted) setResult({id: companyId, attempt, error: error instanceof ProfileError ? messages[error.code] : messages.unavailable});
    });
    return () => controller.abort();
  }, [companyId, attempt, previewCompany]);
  const current:Result|null = previewCompany!==undefined
    ? previewCompany?.id===companyId?{id:companyId,attempt,company:previewCompany}:{id:companyId,attempt,error:messages['not-found']}
    : result?.id===companyId&&result.attempt===attempt?result:null;
  const company = current && 'company' in current ? current.company : null;
  const error = current && 'error' in current ? current.error : null;
  function chooseSection(item:Section){
    if(!available(item))return;
    setSection(item);
    const url=new URL(window.location.href);
    url.searchParams.set('section',item);
    if(item!==initialSection)url.searchParams.delete('run');
    window.history.replaceState(window.history.state,'',url);
  }
  const domain=domainFor(section);
  const target=company?{id:company.id,name:company.business_name??company.website_url??'Selected business'}:null;
  // The search summary is already available; it is not a verified full profile.
  const headerRecord=company??(!current&&summary?.id===companyId?summary:null);
  const headerName=headerRecord?(headerRecord.business_name??headerRecord.website_url??'Selected business'):(error?'Company unavailable':'Loading company…');
  const openDomain=(next:Domain)=>{const first=domainSections[next].find(available);if(first)chooseSection(first);};
  return <div className="company-profile omega-profile" aria-busy={!current}>
    <div className="profile-top"><button className="secondary profile-back" onClick={onClose} aria-label="Back to results"><Icon name="arrow-left"/><span>Back to results</span></button></div>
    <div className="profile-identity">{headerRecord&&<BusinessAvatar id={companyId} name={headerName} industry={headerRecord.industry} large/>}<div className="profile-identity-copy"><h2 tabIndex={-1} ref={heading}>{headerName}</h2>{headerRecord&&<p className="profile-identity-meta">{headerRecord.industry&&<span>{headerRecord.industry}</span>}<span className="profile-location"><Icon name="map-pin"/><span>{[headerRecord.city,headerRecord.region,headerRecord.country].filter(Boolean).join(', ')||(company?observedLocation(company):summary?.latest_live_details?.location)||'Location unknown'}</span></span></p>}</div>{target&&onResearch&&<button type="button" className="secondary" onClick={()=>onResearch(target)}>{readOnly?'Inspect research plan':'Research business'}</button>}</div>
    {!current && <p role="status">Loading business details…</p>}
    {error && <><p className="notice" role="alert">{error}</p><button className="secondary" onClick={() => {setAttempt(n=>n+1); heading.current?.focus();}}>Retry</button></>}
    {company && <>{readOnly&&<p className="preview-dossier-banner"><Icon name="info"/> Fictional preview. Live research, saving and exports are disabled.</p>}<p className="profile-status"><span>{identityStatus(company)}</span><span>{siteStatus(company)}</span></p>
      <nav aria-label="Company detail sections"><GlidingControl<Domain> className="profile-sections" options={domains} value={domain} onChange={openDomain} label="Dossier section" disabledOptions={domains.filter(([d])=>!domainSections[d].some(available)).map(([d])=>d)}/>
      {domain!=='Operations'&&(domain!=='Intelligence'||section==='Knowledge')&&<div className="profile-subnav" aria-label={domain+' sections'}>{domainSections[domain].filter(s=>s!==domain&&s!=='Knowledge').map(s=><button key={s} type="button" className="secondary" aria-pressed={section===s} disabled={!available(s)} onClick={()=>chooseSection(s)}>{s==='Overview'?'Intelligence brief':s}</button>)}{domain==='Evidence'&&section==='History'&&<button className="secondary" onClick={()=>chooseSection('Evidence')}>Source evidence</button>}{domain==='Opportunity'&&section==='Review'&&<button className="secondary" onClick={()=>chooseSection('Opportunity')}>Assessment</button>}</div>}</nav>
      <div className="profile-body">
        {section === 'Overview' && <Overview company={company} summary={summary?.id===company.id?summary:undefined} onSection={chooseSection} readOnly={readOnly} previewAssessment={previewAssessment} onResearch={onResearch} revision={assessmentRevision}/>}
        {domain==='Research'&&target&&onResearch&&<details className="profile-research-plans"><summary>Research planning (does not run live research)</summary><div className="profile-context-tools"><button className="secondary" onClick={()=>onResearch(target,'website_audit')}>Configure website audit</button><button className="secondary" onClick={()=>onResearch(target,'contact_research')}>Configure contact research</button><button className="secondary" onClick={()=>onResearch(target,'deep_investigation')}>Configure investigation</button></div></details>}
        {section === 'Audit' && !readOnly && liveObservations(company).length>0 && <LiveWebsiteCheck companyId={company.id}/>}
        {section === 'Audit' && (readOnly?<PreviewAudit company={company} summary={summary}/>:<><AuditSection companyId={company.id}/><DurableRunSection companyId={company.id} initialRunId={initialSection === 'Audit' ? initialRunId : undefined}/></>)}
        {section === 'Evidence' && <><h3>Source evidence</h3><p>Open public sources to check the details. Recorded example links are shown as references only.</p>
          {liveObservations(company).length>0&&<LiveDetails company={company} readOnly={readOnly}/>}
          {company.evidence.map(e => <Source key={e.id} evidence={e}/>)}
          {company.source_details?.observations.map(o => <RecordedSource key={o.id} observation={o} readOnly={readOnly}/>)}
          {observations(company).length === 0 && <p>No stored evidence is available.</p>}</>}
        {section === 'History' && <History company={company}/>}
        {section === 'Contacts' && liveObservations(company).length>0&&<LiveDetails company={company} contactsOnly readOnly={readOnly}/>}
        {section === 'Contacts' && (readOnly?<PreviewContacts company={company} summary={summary} assessment={previewAssessment}/>:<ContactSection companyId={company.id} initialRunId={initialSection === 'Contacts' ? initialRunId : undefined}/>)}
        {section === 'Opportunity' && (readOnly?(previewAssessment&&previewAssessment.company_id===company.id?<PreviewOpportunity value={previewAssessment}/>:<p>No stored assessment.</p>):<QualificationSection companyId={company.id} onChanged={onQualificationChanged}/>)}
        {section === 'Investigation' && (readOnly?<PreviewInvestigation company={company} summary={summary}/>:<AdaptiveSection companyId={company.id} initialRunId={initialSection === 'Investigation' ? initialRunId : undefined}/>)}
        {section === 'Review' && (readOnly?<PreviewReview company={company} assessment={previewAssessment}/>:<><ReviewSection companyId={company.id}/><ExportPanel companyId={company.id}/></>)}
        {(section==='Knowledge'||section==='Operations')&&!readOnly&&<section>
          <h3>Workspace {section==='Operations'?'settings':section.toLowerCase()}</h3>
          <p>{section==='Knowledge'?'Knowledge versions apply across the workspace, not just to this business.':'Provider configuration, backups and system health are managed for the entire workspace.'}</p>
          <a href={'/?view='+(section==='Operations'?'settings':section.toLowerCase())}>Open workspace {section==='Operations'?'settings':section.toLowerCase()}</a>
        </section>}
      </div>
    </>}
  </div>;
}
