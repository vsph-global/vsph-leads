import {useEffect, useRef, useState} from 'react';
import type {Company, Evidence} from '../discovery/api';
import {getCompany, ProfileError} from './profile';
import './profile.css';

type Section = 'Overview' | 'Evidence' | 'History';
type Result = {id: string; attempt: number; company: Company} | {id: string; attempt: number; error: string};
const sections: Section[] = ['Overview', 'Evidence', 'History'];
const messages = {
  'invalid-id': 'The company link is missing or invalid.',
  'not-found': 'This company could not be found in the local workspace.',
  unavailable: 'The local company record could not be loaded. Check the local service and retry.',
  'invalid-response': 'The local API returned invalid or unsupported company data. No profile is displayed.',
};
const known = (value: string | null) => value ?? 'Unknown';
const time = (value: string) => new Date(value).toISOString();
const siteStatus = (company: Company) => company.website_status === 'candidate_unverified'
  ? 'Candidate website · unverified' : 'Website not discovered';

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
  return <><h3>Stored identity</h3><dl className="profile-facts">
    <dt>Business name</dt><dd>{known(company.business_name)}</dd>
    <dt>Business ID</dt><dd>{company.id}</dd>
    <dt>Identity status</dt><dd>Unresolved</dd>
    <dt>Website (reference only)</dt><dd>{known(company.website_url)}</dd>
    <dt>Website status</dt><dd>{siteStatus(company)}</dd>
    <dt>Industry</dt><dd>{known(company.industry)}</dd>
    <dt>City</dt><dd>{known(company.city)}</dd>
    <dt>Region</dt><dd>{known(company.region)}</dd>
    <dt>Country</dt><dd>{known(company.country)}</dd>
  </dl><h3>Source evidence</h3>
    {company.evidence.length === 0 ? <p>No stored evidence is available.</p> : <>
      <p>{company.evidence.length} stored {company.evidence.length === 1 ? 'observation' : 'observations'} · Unverified</p>
      <ul className="profile-observations">{company.evidence.map(e => <li key={e.id}>
        <strong>{e.attribution}</strong><span>Recorded at (UTC): <time dateTime={e.observed_at}>{time(e.observed_at)}</time></span>
      </li>)}</ul>
    </>}
    <p className="notice">Identity and website are not confirmed. No website audit, service fit or purchase intent has been established.</p>
  </>;
}
function History({evidence}: {evidence: Evidence[]}) {
  const ordered = [...evidence].sort((a,b) => Date.parse(b.observed_at) - Date.parse(a.observed_at) || a.id.localeCompare(b.id));
  return <><h3>Stored observation history</h3><p>Only recorded observations are shown; no research or review activity is inferred.</p>
    {ordered.length ? <ol className="profile-observations">{ordered.map(e => <li key={e.id}>
      <time dateTime={e.observed_at}>{time(e.observed_at)}</time><strong>Seed observation recorded</strong><span>{e.attribution} · Unverified</span>
    </li>)}</ol> : <p>No recorded observations are available.</p>}
  </>;
}

export function CompanyProfile({companyId, onClose}: {companyId: string; onClose: () => void}) {
  // Key the request UI by ID to reset section, attempt and focus when the selection changes.
  return <SelectedProfile key={companyId} companyId={companyId} onClose={onClose}/>;
}
function SelectedProfile({companyId, onClose}: {companyId: string; onClose: () => void}) {
  const [section, setSection] = useState<Section>('Overview');
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => {
    const controller = new AbortController();
    getCompany(companyId, controller.signal).then(company => {
      if (!controller.signal.aborted) setResult({id: companyId, attempt, company});
    }).catch(error => {
      if (!controller.signal.aborted) setResult({id: companyId, attempt, error: error instanceof ProfileError ? messages[error.code] : messages.unavailable});
    });
    return () => controller.abort();
  }, [companyId, attempt]);
  const current = result?.id === companyId && result.attempt === attempt ? result : null;
  const company = current && 'company' in current ? current.company : null;
  const error = current && 'error' in current ? current.error : null;
  return <div className="company-profile" aria-busy={!current}>
    <div className="profile-top"><span className="eyebrow">Company intelligence / stored record</span><button className="secondary" onClick={onClose}>Back to results</button></div>
    <h2 tabIndex={-1} ref={heading}>{company ? company.business_name ?? 'Unknown business' : error ? 'Company unavailable' : 'Loading company…'}</h2>
    {!current && <p role="status">Retrieving stored identity and provenance…</p>}
    {error && <><p className="notice" role="alert">{error}</p><button className="secondary" onClick={() => {setAttempt(n=>n+1); heading.current?.focus();}}>Retry</button></>}
    {company && <><p className="profile-status">Identity unresolved · {siteStatus(company)}</p>
      <nav className="profile-sections" aria-label="Company detail sections">{sections.map(item => <button className="secondary" key={item} aria-pressed={section === item} onClick={() => setSection(item)}>{item}</button>)}</nav>
      <div className="profile-body">
        {section === 'Overview' && <Overview company={company}/>}
        {section === 'Evidence' && <><h3>Source evidence</h3><p>Source references are displayed as text. Synthetic .test URLs are not fetched.</p>
          {company.evidence.length ? company.evidence.map(e => <Source key={e.id} evidence={e}/>) : <p>No stored evidence is available.</p>}</>}
        {section === 'History' && <History evidence={company.evidence}/>}
      </div><p className="profile-footer">Read-only · Audit and Contacts are not available in this slice.</p>
    </>}
  </div>;
}
