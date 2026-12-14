import {useEffect, useRef, useState} from 'react';
import type {Company, Evidence, SourceObservation} from '../discovery/api';
import {getCompany, ProfileError} from './profile';
import './profile.css';
import {GlidingControl} from '../ui/GlidingControl';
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
import {KnowledgeSection} from '../knowledge-versioning/KnowledgeSection';

export type Section = 'Overview' | 'Audit' | 'Evidence' | 'History' | 'Contacts' | 'Investigation' | 'Opportunity' | 'Review' | 'Knowledge';
type Result = {id: string; attempt: number; company: Company} | {id: string; attempt: number; error: string};
const sections: Section[] = ['Overview','Evidence','Audit','Contacts','Opportunity','Investigation','Review','History','Knowledge'];
const sectionOptions=sections.map(item=>[item,item] as const);
type ProfileContext={summary?:CompanySummary;previewAssessment?:Opportunity;onResearch?:(target:{id:string;name:string})=>void};
const messages = {
  'invalid-id': 'The company link is missing or invalid.',
  'not-found': 'This company could not be found in the local workspace.',
  unavailable: 'The local company record could not be loaded. Check the local service and retry.',
  'invalid-response': 'The local API returned invalid or unsupported company data. No profile is displayed.',
};
const known = (value: string | null) => value ?? 'Unknown';
const time = (value: string) => new Date(value).toISOString();
const siteStatus = (company: Company) => company.source_details?.website_resolution === 'ambiguous'
  ? 'Conflicting website hints · ambiguous'
  : (company.source_details?.website_resolution ?? company.website_status) === 'candidate_unverified'
    ? 'Candidate website · unverified' : 'Website not discovered';
const identityStatus = (company: Company) => company.source_details?.identity_resolution === 'ambiguous'
  ? 'Identity ambiguous' : company.source_details?.identity_resolution === 'source_linked'
    ? 'Source-linked aliases · identity unverified' : 'Identity unresolved';
const observations = (company: Company) => [
  ...company.evidence.map(e => ({...e, kind: 'Seed observation recorded'})),
  ...(company.source_details?.observations ?? []).map(o => ({...o, kind: 'Source observation recorded'})),
].sort((a,b) => Date.parse(b.observed_at) - Date.parse(a.observed_at) || a.id.localeCompare(b.id));
const hintLabels = {candidate_unverified: 'Candidate website · unverified', not_discovered: 'Website not discovered', invalid_website: 'Invalid website hint · not usable'} as const;

function RecordedSource({observation: o}: {observation: SourceObservation}) {
  return <article className="evidence profile-source">
    <h4>{o.attribution}</h4><dl>
      <dt>Source type</dt><dd>Recorded synthetic source</dd>
      <dt>Source ID</dt><dd>{o.source_id}</dd>
      <dt>Source record ID</dt><dd>{o.external_id}</dd>
      <dt>Source URL (reference only)</dt><dd>{o.source_url}</dd>
      <dt>Recorded at (UTC)</dt><dd><time dateTime={o.observed_at}>{time(o.observed_at)}</time></dd>
      <dt>Observation ID</dt><dd>{o.id}</dd>
      <dt>Candidate ID</dt><dd>{o.candidate_id}</dd>
      <dt>Run ID</dt><dd>{o.run_id}</dd>
      <dt>Recorded query</dt><dd>{o.query}</dd>
      <dt>Policy version</dt><dd>{o.policy_version}</dd>
      <dt>Observed business name</dt><dd>{o.business_name}</dd>
      <dt>Observed website (reference only)</dt><dd>{known(o.website_url)}</dd>
      <dt>Website hint status</dt><dd>{hintLabels[o.website_hint_status]}</dd>
      <dt>Industry</dt><dd>{known(o.industry)}</dd>
      <dt>City</dt><dd>{known(o.city)}</dd><dt>Region</dt><dd>{known(o.region)}</dd><dt>Country</dt><dd>{known(o.country)}</dd>
      <dt>Recorded alias claim</dt><dd>{o.alias_of ?? 'Not supplied'}</dd>
      <dt>Stored resolution note</dt><dd>{o.resolution_note}</dd>
      <dt>Verification</dt><dd>Unverified recorded observation</dd>
    </dl><p>Fictional source record; no independent verification or live fetch.</p>
  </article>;
}

function Source({evidence}: {evidence: Evidence}) {
  return <article className="evidence profile-source">
    <h4>{evidence.attribution}</h4>
    <dl><dt>Source type</dt><dd>Synthetic operator seed</dd>
      <dt>Source URL (reference only)</dt><dd>{evidence.source_url ?? 'Not supplied'}</dd>
      <dt>Recorded at (UTC)</dt><dd><time dateTime={evidence.observed_at}>{time(evidence.observed_at)}</time></dd>
      <dt>Evidence ID</dt><dd>{evidence.id}</dd>
      <dt>Verification</dt><dd>Unverified operator-supplied seed</dd></dl>
    <p>Stored synthetic observation; not independently verified or fetched.</p>
  </article>;
}

type AssessmentState={kind:'loading'}|{kind:'error'}|{kind:'empty'}|{kind:'ready';opportunity:Opportunity;review:ReviewRead|null|undefined};
function AssessmentSnapshot({companyId,summary,onSection}:{companyId:string;summary?:CompanySummary;onSection:(section:Section)=>void}){
  const [state,setState]=useState<AssessmentState>({kind:'loading'});
  const [retry,setRetry]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setState({kind:'loading'});
    async function load(){
      try{
        const page=await loadOpportunities({company_id:companyId,limit:1},controller.signal);
        if(controller.signal.aborted)return;
        const opportunity=page.items[0];
        if(!opportunity){setState({kind:'empty'});return;}
        if(opportunity.company_id!==companyId)throw new Error('Foreign assessment');
        let review:ReviewRead|null|undefined;
        try{
          const result=await getReview(companyId,opportunity.id,controller.signal);
          if(result&&result.opportunity_id!==opportunity.id)throw new Error('Foreign review');
          review=result;
        }catch{review=undefined;}
        if(!controller.signal.aborted)setState({kind:'ready',opportunity,review});
      }catch{if(!controller.signal.aborted)setState({kind:'error'});}
    }
    void load();
    return ()=>controller.abort();
  },[companyId,retry]);
  return <section className="profile-decision" aria-label="Opportunity snapshot">
    <h3>Opportunity</h3>
    {state.kind==='loading'?<p role="status">Loading assessment…</p>:state.kind==='error'?<><p role="status">Assessment unavailable</p><button className="secondary" onClick={()=>setRetry(n=>n+1)}>Retry assessment</button></>:state.kind==='empty'?<>
      <p>No stored assessment</p>
      {summary?.latest_audit?<button className="secondary" onClick={()=>onSection('Opportunity')}>Evaluate stored evidence</button>:summary?.eligibility.status==='supported_fixture'?<button className="secondary" onClick={()=>onSection('Audit')}>Inspect audit options</button>:<button className="secondary" onClick={()=>onSection('Evidence')}>Review source evidence</button>}
    </>:<>
      <p className="profile-outcome" data-outcome={state.opportunity.outcome}>{state.opportunity.outcome} · {state.opportunity.service_label}</p>
      <dl className="profile-facts"><dt>Score interval</dt><dd>{state.opportunity.lower}–{state.opportunity.upper}/100</dd><dt>Factor coverage</dt><dd>{state.opportunity.coverage}%</dd><dt>Human review</dt><dd>{state.review===undefined?'Unavailable':state.review===null?'Not recorded':state.review.disposition}</dd></dl>
      <p>{state.opportunity.service_rationale}</p><p>Synthetic assessment · not a conversion probability.</p>
      <div className="profile-decision-actions"><button className="secondary" onClick={()=>onSection('Opportunity')}>View assessment</button><button className="secondary" onClick={()=>onSection('Review')}>Review opportunity</button></div>
    </>}
  </section>;
}
function Overview({company,summary,onSection,readOnly}: {company:Company;summary?:CompanySummary;onSection:(section:Section)=>void;readOnly:boolean}) {
  const entries=observations(company);
  const location=[company.city,company.region,company.country].filter(Boolean).join(', ')||'Unknown';
  return <>
    <h3>Business information</h3>
    <dl className="profile-facts"><dt>Industry</dt><dd>{known(company.industry)}</dd><dt>Location</dt><dd>{location}</dd><dt>Website hint</dt><dd>{known(company.website_url)}</dd><dt>Identity</dt><dd>{identityStatus(company)}</dd></dl>
    <div className="profile-decision"><h3>Evidence</h3><p>{entries.length} recorded {entries.length===1?'observation':'observations'} · Unverified</p>
      {entries.length>0&&<ul className="profile-observations">{entries.slice(0,3).map(e=><li key={e.id}><strong>{e.attribution}</strong><time dateTime={e.observed_at}>{time(e.observed_at)}</time></li>)}</ul>}
      <button className="secondary" onClick={()=>onSection('Evidence')}>Inspect evidence</button></div>
    {summary&&<div className="profile-decision"><h3>Website audit</h3><p>{summary.latest_audit?`${summary.latest_audit.status} · ${summary.latest_audit.measured_checks}/${summary.latest_audit.intended_checks} checks measured`:'No audit in this search snapshot'}</p>
      {summary.eligibility.status!=='supported_fixture'&&<p className="profile-uncertainty">{summary.eligibility.reason}</p>}</div>}
    {company.source_details?.website_resolution==='ambiguous'&&<p className="notice">Stored website hints conflict. Inspect Evidence before relying on a website.</p>}
    {!readOnly&&<AssessmentSnapshot key={company.id} companyId={company.id} summary={summary} onSection={onSection}/>}
    <details className="profile-technical"><summary>Record details</summary><dl className="profile-facts"><dt>Business name</dt><dd>{known(company.business_name)}</dd><dt>Business ID</dt><dd>{company.id}</dd><dt>Website status</dt><dd>{siteStatus(company)}</dd></dl><p>Identity and website are unverified. Synthetic observations do not establish service fit or purchase intent.</p></details>
  </>;
}
function History({company}: {company: Company}) {
  const ordered = observations(company);
  return <><h3>Stored observation history</h3><p>Only recorded observations are shown; no research or review activity is inferred.</p>
    {ordered.length ? <ol className="profile-observations">{ordered.map(e => <li key={e.id}>
      <time dateTime={e.observed_at}>{time(e.observed_at)}</time><strong>{e.kind}</strong><span>{e.attribution} · Unverified</span>
    </li>)}</ol> : <p>No recorded observations are available.</p>}
  </>;
}

export function CompanyProfile({companyId, onClose, onQualificationChanged, initialSection, initialRunId, previewCompany,summary,onResearch,previewAssessment}: {companyId: string; onClose: () => void; onQualificationChanged?: () => void; initialSection?: Section; initialRunId?: string; previewCompany?: Company | null}&ProfileContext) {
  // Key the request UI by ID to reset section, attempt and focus when the selection changes.
  return <SelectedProfile previewAssessment={previewAssessment} summary={summary} onResearch={onResearch} previewCompany={previewCompany} key={JSON.stringify([companyId,initialRunId])} companyId={companyId} onClose={onClose} onQualificationChanged={onQualificationChanged} initialSection={initialSection} initialRunId={initialRunId}/>;
}
function SelectedProfile({companyId, onClose, onQualificationChanged, initialSection, initialRunId, previewCompany,summary,onResearch,previewAssessment}: {companyId: string; onClose: () => void; onQualificationChanged?: () => void; initialSection?: Section; initialRunId?: string; previewCompany?: Company | null}&ProfileContext) {
  const readOnly = previewCompany !== undefined;
  const available = (item:Section) => !readOnly || item==='Overview' || item==='Evidence' || item==='History' || (item==='Opportunity'&&Boolean(previewAssessment));
  const [section, setSection] = useState<Section>(initialSection && available(initialSection) ? initialSection : 'Overview');
  useEffect(()=>{
    if (initialSection && (!readOnly || initialSection==='Overview' || initialSection==='Evidence' || initialSection==='History' || (initialSection==='Opportunity'&&Boolean(previewAssessment)))) setSection(initialSection);
    else setSection('Overview');
  },[initialSection,readOnly,previewAssessment]);
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus({preventScroll: true}); }, []);
  useEffect(() => {
    if (previewCompany !== undefined) {
      setResult(previewCompany?.id === companyId ? {id:companyId,attempt,company:previewCompany} : {id:companyId,attempt,error:messages['not-found']});
      return;
    }
    const controller = new AbortController();
    getCompany(companyId, controller.signal).then(company => {
      if (!controller.signal.aborted) setResult({id: companyId, attempt, company});
    }).catch(error => {
      if (!controller.signal.aborted) setResult({id: companyId, attempt, error: error instanceof ProfileError ? messages[error.code] : messages.unavailable});
    });
    return () => controller.abort();
  }, [companyId, attempt, previewCompany]);
  const current = result?.id === companyId && result.attempt === attempt ? result : null;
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
  return <div className="company-profile" aria-busy={!current}>
    <div className="profile-top"><button className="secondary" onClick={onClose}>Back to results</button>{company&&onResearch&&<button type="button" onClick={()=>onResearch({id:company.id,name:company.business_name??company.website_url??'Selected business'})}>Research business</button>}</div>
    <h2 tabIndex={-1} ref={heading}>{company ? company.business_name ?? company.website_url ?? 'Unknown business' : error ? 'Company unavailable' : 'Loading company…'}</h2>
    {!current && <p role="status">Retrieving stored identity and provenance…</p>}
    {error && <><p className="notice" role="alert">{error}</p><button className="secondary" onClick={() => {setAttempt(n=>n+1); heading.current?.focus();}}>Retry</button></>}
    {company && <><p className="profile-status">{identityStatus(company)} · {siteStatus(company)}</p>
      <nav aria-label="Company detail sections"><GlidingControl<Section> className="profile-sections" options={sectionOptions} value={section} onChange={chooseSection} label="Dossier section" disabledOptions={sections.filter(item=>!available(item))}/></nav>
      <div className="profile-body">
        {section === 'Overview' && <Overview company={company} summary={summary?.id===company.id?summary:undefined} onSection={chooseSection} readOnly={readOnly}/>}
        {section === 'Audit' && <><AuditSection companyId={company.id}/><DurableRunSection companyId={company.id} initialRunId={initialSection === 'Audit' ? initialRunId : undefined}/></>}
        {section === 'Evidence' && <><h3>Source evidence</h3><p>Source references are displayed as text. Synthetic .test URLs are not fetched.</p>
          {company.evidence.map(e => <Source key={e.id} evidence={e}/>)}
          {company.source_details?.observations.map(o => <RecordedSource key={o.id} observation={o}/>)}
          {observations(company).length === 0 && <p>No stored evidence is available.</p>}</>}
        {section === 'History' && <History company={company}/>}
        {section === 'Contacts' && <ContactSection companyId={company.id} initialRunId={initialSection === 'Contacts' ? initialRunId : undefined}/>}
        {section === 'Opportunity' && (readOnly?(previewAssessment&&previewAssessment.company_id===company.id?<PreviewOpportunity value={previewAssessment}/>:null):<QualificationSection companyId={company.id} onChanged={onQualificationChanged}/>)}
        {section === 'Investigation' && <AdaptiveSection companyId={company.id} initialRunId={initialSection === 'Investigation' ? initialRunId : undefined}/>}
        {section === 'Review' && <><ReviewSection companyId={company.id}/><ExportPanel companyId={company.id}/></>}
        {section === 'Knowledge' && <KnowledgeSection/>}
      </div>
    </>}
  </div>;
}
