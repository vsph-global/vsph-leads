import {useEffect, useRef, useState} from 'react';
import type {Company, Evidence, SourceObservation} from '../discovery/api';
import {getCompany, ProfileError} from './profile';
import './profile.css';
import {AuditSection} from '../http-audit/AuditSection';
import {DurableRunSection} from '../durable-run/DurableRunSection';
import {ContactSection} from '../contact-research/ContactSection';
import {QualificationSection} from '../qualification/Qualification';
import {AdaptiveSection} from '../adaptive-research/AdaptiveSection';
import {ReviewSection} from '../review-collections/ReviewSection';
import {ExportPanel} from '../review-export/ExportPanel';
import {KnowledgeSection} from '../knowledge-versioning/KnowledgeSection';

export type Section = 'Overview' | 'Audit' | 'Evidence' | 'History' | 'Contacts' | 'Investigation' | 'Opportunity' | 'Review' | 'Knowledge';
type Result = {id: string; attempt: number; company: Company} | {id: string; attempt: number; error: string};
const sections: Section[] = ['Overview', 'Audit', 'Evidence', 'History', 'Contacts', 'Investigation', 'Opportunity', 'Review', 'Knowledge'];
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

function Overview({company}: {company: Company}) {
  const entries = observations(company);
  return <><h3>Stored identity</h3><dl className="profile-facts">
    <dt>Business name</dt><dd>{known(company.business_name)}</dd>
    <dt>Business ID</dt><dd>{company.id}</dd>
    <dt>Identity status</dt><dd>{identityStatus(company)}</dd>
    <dt>Stored website hint (reference only)</dt><dd>{known(company.website_url)}</dd>
    <dt>Website status</dt><dd>{siteStatus(company)}</dd>
    <dt>Industry</dt><dd>{known(company.industry)}</dd>
    <dt>City</dt><dd>{known(company.city)}</dd>
    <dt>Region</dt><dd>{known(company.region)}</dd>
    <dt>Country</dt><dd>{known(company.country)}</dd>
  </dl><h3>Source evidence</h3>
    {entries.length === 0 ? <p>No stored evidence is available.</p> : <>
      <p>{entries.length} stored {entries.length === 1 ? 'observation' : 'observations'} · Unverified</p>
      <ul className="profile-observations">{entries.map(e => <li key={e.id}>
        <strong>{e.attribution}</strong><span>Recorded at (UTC): <time dateTime={e.observed_at}>{time(e.observed_at)}</time></span>
      </li>)}</ul>
    </>}
    {company.source_details?.website_resolution === 'ambiguous' && <p className="notice">Stored website hints conflict. The original hint is not a confirmed official website; inspect Evidence for each observation.</p>}
    <p className="notice">Identity and website are not confirmed. Synthetic audit observations do not establish service fit or purchase intent.</p>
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

export function CompanyProfile({companyId, onClose, onQualificationChanged, initialSection, initialRunId, previewCompany}: {companyId: string; onClose: () => void; onQualificationChanged?: () => void; initialSection?: Section; initialRunId?: string; previewCompany?: Company | null}) {
  // Key the request UI by ID to reset section, attempt and focus when the selection changes.
  return <SelectedProfile previewCompany={previewCompany} key={JSON.stringify([companyId,initialRunId])} companyId={companyId} onClose={onClose} onQualificationChanged={onQualificationChanged} initialSection={initialSection} initialRunId={initialRunId}/>;
}
function SelectedProfile({companyId, onClose, onQualificationChanged, initialSection, initialRunId, previewCompany}: {companyId: string; onClose: () => void; onQualificationChanged?: () => void; initialSection?: Section; initialRunId?: string; previewCompany?: Company | null}) {
  const readOnly = previewCompany !== undefined;
  const available = (item:Section) => !readOnly || item==='Overview' || item==='Evidence' || item==='History';
  const [section, setSection] = useState<Section>(initialSection && available(initialSection) ? initialSection : 'Overview');
  useEffect(()=>{
    if (initialSection && (!readOnly || initialSection==='Overview' || initialSection==='Evidence' || initialSection==='History')) setSection(initialSection);
    else setSection('Overview');
  },[initialSection,readOnly]);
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
  return <div className="company-profile" aria-busy={!current}>
    <div className="profile-top"><span className="eyebrow">Company intelligence / stored record</span><button className="secondary" onClick={onClose}>Back to results</button></div>
    <h2 tabIndex={-1} ref={heading}>{company ? company.business_name ?? company.website_url ?? 'Unknown business' : error ? 'Company unavailable' : 'Loading company…'}</h2>
    {!current && <p role="status">Retrieving stored identity and provenance…</p>}
    {error && <><p className="notice" role="alert">{error}</p><button className="secondary" onClick={() => {setAttempt(n=>n+1); heading.current?.focus();}}>Retry</button></>}
    {company && <><p className="profile-status">{identityStatus(company)} · {siteStatus(company)}</p>
      <nav className="profile-sections" aria-label="Company detail sections">{sections.map(item => <button className="secondary" key={item} aria-pressed={section === item} disabled={!available(item)} title={available(item)?undefined:"Unavailable in read-only preview"} onClick={() => {
        setSection(item);
        const url = new URL(window.location.href);
        url.searchParams.set('section', item);
        if (item !== initialSection) url.searchParams.delete('run');
        window.history.replaceState(window.history.state, '', url);
      }}>{item}</button>)}</nav>
      <div className="profile-body">
        {section === 'Overview' && <Overview company={company}/>}
        {section === 'Audit' && <><AuditSection companyId={company.id}/><DurableRunSection companyId={company.id} initialRunId={initialSection === 'Audit' ? initialRunId : undefined}/></>}
        {section === 'Evidence' && <><h3>Source evidence</h3><p>Source references are displayed as text. Synthetic .test URLs are not fetched.</p>
          {company.evidence.map(e => <Source key={e.id} evidence={e}/>)}
          {company.source_details?.observations.map(o => <RecordedSource key={o.id} observation={o}/>)}
          {observations(company).length === 0 && <p>No stored evidence is available.</p>}</>}
        {section === 'History' && <History company={company}/>}
        {section === 'Contacts' && <ContactSection companyId={company.id} initialRunId={initialSection === 'Contacts' ? initialRunId : undefined}/>}
        {section === 'Opportunity' && <QualificationSection companyId={company.id} onChanged={onQualificationChanged}/>}
        {section === 'Investigation' && <AdaptiveSection companyId={company.id} initialRunId={initialSection === 'Investigation' ? initialRunId : undefined}/>}
        {section === 'Review' && <><ReviewSection companyId={company.id}/><ExportPanel companyId={company.id}/></>}
        {section === 'Knowledge' && <KnowledgeSection/>}
      </div><p className="profile-footer">{readOnly ? "Fictional read-only profile · research and review actions disabled." : "Stored profile · Synthetic audit available only on explicit confirmation; contact research is bounded synthetic replay."}</p>
    </>}
  </div>;
}
