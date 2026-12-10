import {useEffect, useState} from 'react';
import {activeCount, attemptCount, getOverview, terminalCount, type Action, type AuditSummary, type CompanySummary, type OverviewData, type RunSummary, type RunHandler} from './api';
import './overview.css';

export interface OverviewNavigation {
  onDiscover: () => void;
  onCompany: (id: string, section: 'Overview' | 'Audit' | 'Evidence' | 'Opportunity' | 'Review') => void;
  onRun: (companyId: string, runId: string, handler: RunHandler) => void;
}
const companyName = (c: CompanySummary) => c.business_name ?? c.website_url ?? 'Unknown business';
const human = (value: string) => value.replaceAll('_', ' ');
const handlerLabels: Record<RunHandler,string> = {synthetic_http_audit_v1:'HTTP audit', synthetic_contact_research_v1:'Contact research', synthetic_adaptive_research_v1:'Adaptive investigation', synthetic_browser_audit_v1:'Browser audit'};
const labels: Record<Action, string> = {
  resolve_website: 'Inspect conflicting website hints',
  resolve_identity: 'Inspect ambiguous identity',
  review_missing_website: 'Review missing website information',
  inspect_evidence_gap: 'Inspect missing captured audit evidence',
  review_audit: 'Review stored audit results',
};
const sections: Record<Action, 'Overview' | 'Audit' | 'Evidence'> = {
  resolve_website: 'Evidence', resolve_identity: 'Evidence', review_missing_website: 'Overview',
  inspect_evidence_gap: 'Audit', review_audit: 'Audit',
};
function Metric({label, value, note}: {label: string; value: number; note: string}) {
  return <div className="overview-metric"><dt>{label}</dt><dd>{value.toLocaleString()}</dd><dd className="overview-metric-note">{note}</dd></div>;
}
function AuditLabel({audit}: {audit: AuditSummary | null}) {
  return audit ? <><strong>{human(audit.status)}</strong><small><time dateTime={audit.completed_at}>{new Date(audit.completed_at).toISOString()}</time></small></> : <span>No recorded audit</span>;
}
function RunList({runs, onRun, empty}: {runs: RunSummary[]; onRun: OverviewNavigation['onRun']; empty: string}) {
  return runs.length ? <ul className="overview-list">{runs.map(r => <li key={r.id}>
    <div><strong>{r.business_name ?? 'Unknown business'}</strong><span className="overview-state">{human(r.status)}</span>
      <small>{handlerLabels[r.handler]}</small><small>{r.last_event ? human(r.last_event) + ' · sequence ' + r.last_sequence : 'No persisted event'}</small>
      {r.stop_reason && <small>{human(r.stop_reason)}</small>}
      <small>Updated <time dateTime={r.updated_at}>{new Date(r.updated_at).toISOString()}</time></small></div>
    <button className="secondary" onClick={() => onRun(r.company_id, r.id, r.handler)} aria-label={'Open run ' + r.id}>Inspect run</button>
  </li>)}</ul> : <p>{empty}</p>;
}
export function Overview({onDiscover, onCompany, onRun}: OverviewNavigation) {
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<{revision: number; data: OverviewData} | {revision: number; error: true} | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    getOverview(controller.signal).then(data => {
      if (!controller.signal.aborted) setResult({revision, data});
    }).catch(() => {
      if (!controller.signal.aborted) setResult({revision, error: true});
    });
    return () => controller.abort();
  }, [revision]);
  const current = result?.revision === revision ? result : null;
  const data = current && 'data' in current ? current.data : null;
  return <main className="overview-page" aria-busy={!current}>
    <header className="overview-header"><div><div className="eyebrow">VSPH / LEAD INTELLIGENCE</div>
      <h1>Overview</h1><p>Review stored intelligence and research activity before choosing your next action.</p></div>
      <div className="overview-controls"><button className="secondary" onClick={() => setRevision(n => n + 1)} disabled={!current}>Refresh</button>
        <button onClick={onDiscover}>Open Discover</button></div></header>
    {!current && <p role="status">Loading the local workspace snapshot…</p>}
    {current && 'error' in current && <section className="overview-panel"><h2>Overview unavailable</h2>
      <p role="alert">The local API could not load or validate the workspace. No placeholder metrics are displayed.</p>
      <button className="secondary" onClick={() => setRevision(n => n + 1)}>Retry</button></section>}
    {data && <><section className="overview-panel" aria-labelledby="workspace-summary">
      <div className="overview-section-title"><h2 id="workspace-summary">Workspace summary</h2><small>All stored records · synthetic scope</small></div>
      <p className="overview-timestamp">Snapshot as of <time dateTime={data.as_of}>{new Date(data.as_of).toISOString()}</time> (UTC). Refresh to load a newer snapshot.</p>
      <dl className="overview-metrics">
        <Metric label="Stored businesses" value={data.metrics.businesses} note="Distinct company IDs"/>
        <Metric label="With captured audit evidence" value={data.metrics.companies_with_audit_evidence} note="Measured HTTP or browser capture"/>
        <Metric label="Without captured audit evidence" value={data.metrics.companies_without_audit_evidence} note="Not evidence of a broken website"/>
        <Metric label="Active research runs" value={activeCount(data.metrics.runs)} note="Queued, running, recoverable, cancelling"/>
        <Metric label="Completed runs" value={data.metrics.runs.completed} note="Completed status only"/>
        <Metric label="Queued runs" value={data.metrics.runs.queued} note="Awaiting worker execution"/>
      </dl>
      {data.metrics.businesses === 0 && <div className="notice"><h3>Start with stored intelligence</h3>
        <p>No businesses are stored yet. Open Discover to replay an approved synthetic source or inspect imported records.</p><button className="secondary" onClick={onDiscover}>Go to Discover</button></div>}
      <p className="overview-timestamp">Audit evidence is recorded synthetic evidence, not verified real-world facts. No sales probability or verified real-world contact is inferred.</p>
    </section>
    <div className="overview-columns">
      <section className="overview-panel" aria-labelledby="activity-heading"><h2 id="activity-heading">Research activity</h2>
        <p>{terminalCount(data.metrics.runs)} terminal runs · {data.metrics.runs.partial} partial · {data.metrics.runs.failed} failed · {data.metrics.runs.cancelled} cancelled.</p>
        <dl className="overview-status-grid">{Object.entries(data.metrics.runs).map(([state, n]) => <div key={state}><dt>{human(state)}</dt><dd>{n}</dd></div>)}</dl>
        <h3>Active runs</h3><RunList runs={data.active_runs} onRun={onRun} empty="No active runs are stored."/>
        <h3>Recent terminal runs</h3><RunList runs={data.recent_terminal_runs} onRun={onRun} empty="No terminal runs are stored."/>
        <p className="overview-timestamp">Up to eight records per list, ordered by persisted update time.</p>
      </section>
      <div className="overview-stack">
        <section className="overview-panel"><h2>Audit activity</h2>
          <p>{data.metrics.companies_with_audit_attempts} distinct businesses have an audit attempt. Repeated audits are counted separately below.</p>
          {([['HTTP', data.metrics.http], ['Browser', data.metrics.browser]] as const).map(([stage, counts]) => <div className="overview-stage" key={stage}>
            <h3>{stage} · {attemptCount(counts)} attempts</h3><dl className="overview-status-grid">{Object.entries(counts).filter(([s]) => stage === 'HTTP' || s !== 'blocked').map(([s, n]) => <div key={s}><dt>{human(s)}</dt><dd>{n}</dd></div>)}</dl>
          </div>)}</section>
        <section className="overview-panel"><h2>Next actions</h2><p>Based on the displayed recent companies and active runs. No action starts research.</p>
          {!data.active_runs.some(r => r.status === 'queued' || r.status === 'recoverable') && !data.recent_companies.some(c => c.next_action !== null) && <p>No specific next actions are supported by these records.</p>}
          <ul className="overview-list">{data.active_runs.filter(r => r.status === 'queued' || r.status === 'recoverable').map(r => <li key={r.id}>
            <div><strong>{r.status === 'recoverable' ? 'Inspect recoverable run' : 'Inspect queued run'}</strong><small>{r.business_name ?? r.company_id}</small></div>
            <button className="secondary" onClick={() => onRun(r.company_id, r.id, r.handler)}>Inspect</button></li>)}
            {data.recent_companies.filter(c => c.next_action !== null).map(c => <li key={c.id}>
              <div><strong>{c.next_action && labels[c.next_action]}</strong><small>{companyName(c)}</small></div>
              <button className="secondary" onClick={() => onCompany(c.id, c.next_action ? sections[c.next_action] : 'Overview')} aria-label={'Inspect ' + companyName(c)}>Inspect</button></li>)}</ul>
          <button className="secondary" onClick={onDiscover}>Configure a research plan in Discover</button>
        </section>
      </div>
    </div>
    <section className="overview-panel" aria-labelledby="qualification-heading"><h2 id="qualification-heading">Opportunity review</h2>
      <p>{data.qualification.total} stored opportunities · {data.qualification.pending_review} pending review (no current approve, reject or defer decision).</p>
      <p className="overview-timestamp">Latest assessment per opportunity, ranked by the accepted qualification service; human disposition is separate. Review snapshot at <time dateTime={data.qualification.read_at}>{new Date(data.qualification.read_at).toISOString()}</time> (UTC). Score intervals are provisional synthetic rubric scores, not sale probabilities.</p>
      {data.qualification.ranked.length ? <ul className="overview-list">{data.qualification.ranked.map(o=><li key={o.id}>
        <div><strong>{o.business_name ?? 'Unknown business'}</strong><small>{human(o.outcome)} · {o.lower}–{o.upper} · {o.review_disposition ? 'Human disposition: '+human(o.review_disposition) : 'No human disposition'}</small></div>
        <button className="secondary" onClick={()=>onCompany(o.company_id,'Opportunity')}>Inspect opportunity</button><button className="secondary" onClick={()=>onCompany(o.company_id,'Review')}>Inspect review</button>
      </li>)}</ul>:<p>No stored opportunity assessments.</p>}
    </section>
    <section className="overview-panel" aria-labelledby="recent-heading"><h2 id="recent-heading">Recent intelligence</h2>
      <p className="overview-timestamp">Up to eight distinct businesses by latest recorded source or audit activity. Details read through <time dateTime={data.details_read_at}>{new Date(data.details_read_at).toISOString()}</time> (UTC); concurrent writes may make details newer than aggregate counts.</p>
      {data.recent_companies.length === 0 ? <p>No stored intelligence yet.</p> :
        <div className="overview-table-wrap" role="region" aria-label="Recent intelligence table" tabIndex={0}><table className="overview-table"><thead><tr><th scope="col">Business</th><th scope="col">Website status</th><th scope="col">Evidence</th><th scope="col">Latest HTTP</th><th scope="col">Latest browser</th><th scope="col">Last activity (UTC)</th></tr></thead>
          <tbody>{data.recent_companies.map(c => <tr key={c.id}>
            <th scope="row"><button className="secondary" onClick={() => onCompany(c.id, 'Overview')}>{companyName(c)}</button><small>{human(c.identity_resolution)} identity</small></th>
            <td>{c.website_resolution === 'ambiguous' ? 'Conflicting hints' : c.website_resolution === 'candidate_unverified' ? 'Candidate · unverified' : 'Not discovered'}</td>
            <td>{c.source_observations} source observations<small>{c.has_captured_audit_evidence ? 'Captured audit evidence' : 'No captured audit evidence'}</small></td>
            <td><AuditLabel audit={c.latest_http}/></td><td><AuditLabel audit={c.latest_browser}/></td>
            <td>{c.last_activity_at ? <time dateTime={c.last_activity_at}>{new Date(c.last_activity_at).toISOString()}</time> : 'Unknown'}</td>
          </tr>)}</tbody></table></div>}
    </section></>}
  </main>;
}
