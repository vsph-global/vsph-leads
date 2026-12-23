import {useEffect, useId, useRef, useState, type CSSProperties, type ReactNode} from 'react';
import './compare.css';
import {compareStored, type CompanySummary, type Comparison} from './api';
import {webUrl} from '../discovery/liveApi';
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

// One attribute per row; unknown evidence is never substituted with a score or count.
type Attribute={label:string;value:(company:CompanySummary)=>ReactNode};
const websiteLink=(c:CompanySummary)=>c.website_resolution==='candidate_unverified'&&webUrl(c.website_url)
  ? <><a className="compare-link" href={c.website_url} target="_blank" rel="noopener noreferrer">{new URL(c.website_url).hostname}</a><small>Unverified website</small></>
  : websiteLabels[c.website_resolution];
const attributes:Attribute[]=[
  {label:'Industry',value:c=>known(c.industry)},
  {label:'Location',value:c=>[c.city,c.region,c.country].filter(Boolean).join(', ')||c.latest_live_details?.location||'Unknown'},
  {label:'Website',value:websiteLink},
  {label:'Public contact',value:c=>[c.latest_live_details?.email,c.latest_live_details?.phone].filter(Boolean).join(' · ')||'Not available here'},
  {label:'Source',value:c=>webUrl(c.latest_live_source_url)?<a className="compare-link" href={c.latest_live_source_url} target="_blank" rel="noopener noreferrer">{new URL(c.latest_live_source_url).hostname}</a>:c.evidence_count+c.source_observation_count?'Stored evidence (see profile)':'No source records'},
  {label:'Latest stored audit',value:({latest_audit:a})=>a?`${a.status} · ${a.measured_checks} of ${a.intended_checks} checks measured`:'Not audited · unknown, not zero'},
];
const advancedAttributes:Attribute[]=[
  {label:'City',value:c=>known(c.city)},
  {label:'Region',value:c=>known(c.region)},
  {label:'Country',value:c=>known(c.country)},
  {label: 'Identity', value: c => identityLabels[c.identity_resolution]},
  {label: 'Source observations', value: c => c.source_observation_count + ' stored'},
  {label: 'Seed evidence', value: c => c.evidence_count + ' stored'},
  {label: 'Attribution', value: c => c.attributions.join('; ') || 'Unknown'},
  {label: 'Audit eligibility', value: c => eligibilityLabels[c.eligibility.status] + ' · ' + c.eligibility.reason},
  {label: 'Audited at (UTC)', value: ({latest_audit: a}) => a
    ? <time dateTime={a.completed_at}>{at(a.completed_at)}</time> : 'Not audited'},
  {label: 'Audit limitations', value: ({latest_audit: a}) => a ? a.limitations.join(' ') || 'None recorded' : 'Not audited'},
];

type Result = {key: string; attempt: number; comparison: Comparison} |
  {key: string; attempt: number; error: string};

export function CompareTable({ids, onClose, onOpen, onRemove, preview}: {
  preview?: DiscoverPreview; ids: string[]; onClose: () => void; onOpen: (id: string) => void; onRemove: (id: string) => void;
}) {
  const matrixId = useId();
  const key = ids.join(',');
  const enough = ids.length >= 2;
  const [attempt, setAttempt] = useState(0);
  const [advanced,setAdvanced]=useState(false);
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
    <div className="profile-top compare-top">
      <button className="secondary" onClick={onClose}>Back to results</button></div>
    <h2 tabIndex={-1} ref={heading}>{`Compare ${ids.length} stored ${ids.length === 1 ? 'business' : 'businesses'}`}</h2>
    {!enough && <p className="notice">Select at least two stored records to compare side by side.</p>}
    {enough && !current && <p role="status">Retrieving stored comparison…</p>}
    {error && <><p className="notice" role="alert">{error}</p>
      <button className="secondary" onClick={() => {setAttempt(n => n + 1); heading.current?.focus();}}>Retry</button></>}
    {comparison && <>
      <p className="compare-scope" role="status">
        {`${comparison.items.length} of ${ids.length} stored records`}
      </p>
      <p className="compare-note">Compare what is known. Missing details remain unknown.</p>
      {comparison.items.length < 2 && <p className="notice">Select at least two stored records to compare side by side.</p>}
      {comparison.items.length > 0 && <div className="compare-viewport">
        <button type="button" className="secondary compare-advanced" aria-expanded={advanced} aria-controls={matrixId+'-table'} onClick={()=>setAdvanced(v=>!v)}>{advanced?'Hide evidence details':'More evidence details'}</button>
        {advanced&&<p className="compare-note">Snapshot: <time dateTime={comparison.as_of}>{at(comparison.as_of)}</time></p>}
        <div className="compare-scroll" tabIndex={0} role="region" aria-label="Compare business attributes">
          <table id={matrixId+"-table"} className="compare-matrix" role="table" aria-label="Stored business comparison"
              style={{'--business-count': comparison.items.length} as CSSProperties}>
            <thead role="rowgroup"><tr role="row"><th scope="col" role="columnheader">Attribute</th>
              {comparison.items.map((c,i) => <th scope="col" role="columnheader" id={matrixId+'-company-'+i} key={c.id}>{name(c)}</th>)}
            </tr></thead>
            <tbody role="rowgroup">{[...attributes, {label:'Actions', value:(c:CompanySummary) =>
              <span className="compare-actions">
                <button className="secondary" aria-label={'Open profile for '+name(c)} onClick={() => onOpen(c.id)}>Open profile</button>
                <button className="secondary" aria-label={'Remove '+name(c)+' from comparison'} onClick={() => {
                  onRemove(c.id); heading.current?.focus({preventScroll:true});
                }}>Remove</button>
              </span>},...(advanced?advancedAttributes:[])].map(({label,value},i) => <tr role="row" key={label}>
                <th scope="row" role="rowheader" id={matrixId+'-field-'+i}>{label}</th>
                {comparison.items.map((c,j) => <td role="cell" key={c.id}
                    headers={matrixId+'-field-'+i+' '+matrixId+'-company-'+j}>
                  <span className="compare-business-key" aria-hidden="true">{name(c)}</span>
                  <span className="compare-value">{value(c)}</span>
                </td>)}
              </tr>)}</tbody>
          </table>
        </div>
      </div>}
      {comparison.missing.length > 0 && <p className="notice">
        {`Not found in stored records: ${comparison.missing.join(', ')}. Their data is unknown, not zero.`}
      </p>}
    </>}
  </div>;
}
