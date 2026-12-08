import {useEffect, useRef, useState} from 'react';
import {discoverRecorded, type SourceResult, type SourceStatus} from './api';

const labels: Record<SourceStatus, string> = {
  ok: 'Recorded discovery completed', empty: 'No candidates in this recording', partial: 'Partial recorded results',
  blocked: 'Source access blocked', quota_exhausted: 'Source quota exhausted', policy_denied: 'Source policy denied',
  error: 'Recorded source error', unknown: 'Source coverage unknown',
};

export function RecordedDiscovery({onPersisted}: {onPersisted: () => void}) {
  const [query, setQuery] = useState('forge');
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<SourceResult | null>(null);
  const [error, setError] = useState('');
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);
  async function start(cursor = 0) {
    if (pending.current || !query.trim()) return;
    const controller = new AbortController();
    pending.current = controller;
    setRunning(true); setError(''); setResult(null);
    try {
      const next = await discoverRecorded(query.trim(), cursor, controller.signal);
      if (!controller.signal.aborted) {
        setResult(next);
        if (next.company_ids.length > 0) onPersisted();
      }
    } catch {
      if (!controller.signal.aborted) setError('Unable to confirm recorded source outcome. Refresh stored records before retrying.');
    } finally {
      if (!controller.signal.aborted) setRunning(false);
      pending.current = null;
    }
  }
  return <section className="search-panel" aria-label="Recorded source discovery">
    <h2>New discovery · recorded source only</h2>
    <p>Replay fictional directory records. No live requests, inference or real businesses. Limit: 20 candidates and one recorded request per execution.</p>
    <form onSubmit={event => {event.preventDefault(); void start();}}>
      <label htmlFor="recorded-query">Recorded query</label>
      <div className="search-row"><input id="recorded-query" maxLength={200} value={query} disabled={running} onChange={e => {setQuery(e.target.value); setResult(null); setError('');}}/><button type="submit" disabled={running || !query.trim()}>Replay synthetic source</button></div>
      <p>Available recordings: forge, forge refresh, missing website, invalid website, alias conflict, partial, empty, blocked, quota, error, unknown.</p>
    </form>
    {running && <p role="status">Replaying recorded source…</p>}
    {error && <p role="alert" className="notice">{error}</p>}
    {result && <div className="notice" role="status"><strong>{labels[result.status]}</strong>
      <p>{result.candidate_count} candidates · {result.company_ids.length} distinct stored companies in this response · {result.requests_used} recorded requests · 0 live requests.</p>
      {result.limitations.map((message, index) => <p key={index}>{message}</p>)}
      {result.rejections.map((message, index) => <p key={index}>{message}</p>)}
      {result.next_cursor !== null && <button className="secondary" onClick={() => void start(result.next_cursor ?? 0)}>Replay next page</button>}
    </div>}
  </section>;
}
