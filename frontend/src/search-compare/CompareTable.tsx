import {useEffect, useRef, useState} from 'react';
import {compareStored, type CompanySummary, type Comparison} from './api';
import {previewComparison, type DiscoverPreview} from '../discovery/previewData';

const name = (company: CompanySummary) => company.business_name ?? company.website_url ?? 'Unknown business';
const known = (value: string | null) => value ?? 'Unknown';
const at = (value: string) => new Date(value).toISOString();
const identityLabels = {
  unresolved: 'Identity unresolved', source_linked: 'Source-linked aliases · identity unverified',
  ambiguous: 'Identity ambiguous',
} as const;
const websiteLabels = {
  candidate_unverified: 'Candidate website · unverified', not_discovered: 'Website not discovered',
  ambiguous: 'Conflicting website hints · ambiguous',
} as const;
const eligibilityLabels = {
  supported_fixture: 'Supported synthetic fixture target', candidate_unverified: 'Candidate website · unverified',
  conflicting_website: 'Conflicting website hints', missing_website: 'No website discovered',
  ambiguous_identity: 'Ambiguous identity', policy_denied: 'Blocked by synthetic URL policy',
} as const;

type Result = {key: string; attempt: number; comparison: Comparison} |
  {key: string; attempt: number; error: string};

export function CompareTable({ids, onClose, onOpen, onRemove, preview}: {
  preview?: DiscoverPreview; ids: string[]; onClose: () => void; onOpen: (id: string) => void; onRemove: (id: string) => void;
}) {
  const key = ids.join(',');
  const enough = ids.length >= 2;
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => {
    if (!enough) {
      setResult(null);
      return;
    }
    const controller = new AbortController();
    const request=preview ? Promise.resolve(previewComparison(preview,ids)) : compareStored(ids, controller.signal);
    request.then(comparison => {
      if (!controller.signal.aborted) setResult({key, attempt, comparison});
    }).catch(() => {
      if (!controller.signal.aborted) {
        setResult({key, attempt, error: 'Stored comparison could not be loaded. Check the local service and retry.'});
      }
    });
    return () => controller.abort();
    // ids is fully represented by key.
  }, [key, attempt, enough, preview]);
  const current = result?.key === key && result.attempt === attempt ? result : null;
  const comparison = current && 'comparison' in current ? current.comparison : null;
  const error = current && 'error' in current ? current.error : null;
  return <div className="compare" aria-busy={enough && !current}>
    <div className="profile-top"><span className="eyebrow">Compare / stored intelligence</span>
      <button className="secondary" onClick={onClose}>Back to results</button></div>
    <h2 tabIndex={-1} ref={heading}>{`Compare ${ids.length} stored ${ids.length === 1 ? 'business' : 'businesses'}`}</h2>
    {!enough && <p className="notice">Select at least two stored records to compare side by side.</p>}
    {enough && !current && <p role="status">Retrieving stored comparison…</p>}
    {error && <><p className="notice" role="alert">{error}</p>
      <button className="secondary" onClick={() => {setAttempt(n => n + 1); heading.current?.focus();}}>Retry</button></>}
    {comparison && <>
      <p className="compare-scope" role="status">
        {`${comparison.items.length} of ${ids.length} stored records · as of ${at(comparison.as_of)}`}
      </p>
      <p>Only stored evidence is compared. Missing audits or checks are unknown, never zero.</p>
      {comparison.items.length < 2 && <p className="notice">Select at least two stored records to compare side by side.</p>}
      <div className="compare-grid">{comparison.items.map(company => <article className="compare-card"
          key={company.id} aria-label={`Comparison: ${name(company)}`}>
        <h3>{name(company)}</h3>
        <dl>
          <dt>Identity</dt><dd>{identityLabels[company.identity_resolution]}</dd>
          <dt>Website</dt><dd>{websiteLabels[company.website_resolution]}</dd>
          <dt>Industry</dt><dd>{known(company.industry)}</dd>
          <dt>City</dt><dd>{known(company.city)}</dd>
          <dt>Region</dt><dd>{known(company.region)}</dd>
          <dt>Country</dt><dd>{known(company.country)}</dd>
          <dt>Source observations</dt><dd>{`${company.source_observation_count} stored`}</dd>
          <dt>Seed evidence</dt><dd>{`${company.evidence_count} stored`}</dd>
          <dt>Attribution</dt><dd>{company.attributions.length ? company.attributions.join('; ') : 'Unknown'}</dd>
          <dt>Audit eligibility</dt><dd>{eligibilityLabels[company.eligibility.status]} · {company.eligibility.reason}</dd>
          <dt>Latest stored audit</dt>
          {company.latest_audit ? <>
            <dd>{`${company.latest_audit.status} · ${company.latest_audit.measured_checks} of ${company.latest_audit.intended_checks} checks measured`}</dd>
            <dt>Audited at (UTC)</dt><dd><time dateTime={company.latest_audit.completed_at}>{at(company.latest_audit.completed_at)}</time></dd>
            <dt>Limitations</dt><dd>{company.latest_audit.limitations.join(' ') || 'None recorded'}</dd>
          </> : <dd>Not audited · unknown, not zero</dd>}
        </dl>
        <div className="compare-actions">
          <button className="secondary" onClick={() => onOpen(company.id)}>Open profile</button>
          <button className="secondary" onClick={() => onRemove(company.id)}>{`Remove ${name(company)} from comparison`}</button>
        </div>
      </article>)}</div>
      {comparison.missing.length > 0 && <p className="notice">
        {`Not found in stored records: ${comparison.missing.join(', ')}. Their data is unknown, not zero.`}
      </p>}
    </>}
  </div>;
}
