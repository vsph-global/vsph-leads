import {useEffect, useRef, useState} from 'react';
import {type Company, searchCompanies} from './api';
import {RecordedDiscovery} from './RecordedDiscovery';

const name = (c: Company) => c.business_name ?? c.website_url ?? 'Unknown business';
const website = (c: Company) => c.source_details?.website_resolution === 'ambiguous' ? 'Conflicting website hints · ambiguous' : (c.source_details?.website_resolution ?? c.website_status) === 'candidate_unverified' ? 'Candidate website · unverified' : 'Website not discovered';
const identity = (c: Company) => c.source_details?.identity_resolution === 'ambiguous' ? 'Identity ambiguous' : c.source_details?.identity_resolution === 'source_linked' ? 'Source-linked aliases · identity unverified' : 'Identity unresolved';
const location = (c: Company) => [c.city, c.region, c.country].filter(Boolean).join(', ') || 'Location unknown';

export function Discover() {
  const [draft, setDraft] = useState('');
  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);
  const [items, setItems] = useState<Company[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<Company | null>(null);
  const detail = useRef<HTMLHeadingElement>(null);
  const lastButton = useRef<HTMLButtonElement | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError('');
    searchCompanies(query, offset, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      setItems(result.items); setTotal(result.total); setSelected(null);
    }).catch(() => { if (!controller.signal.aborted) setError('Unable to load stored records. Check the local service and retry.'); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [query, offset, reload]);
  useEffect(() => { if (selected) detail.current?.focus(); }, [selected]);
  function closeDetail() { setSelected(null); requestAnimationFrame(() => lastButton.current?.focus()); }
  return <main>
    <header><div className="eyebrow">VSPH / LEAD INTELLIGENCE</div><h1>Discover</h1><p>Search stored businesses or explicitly replay a synthetic source.</p></header>
    <section className="search-panel" aria-label="Search stored intelligence">
      <div className="mode"><strong>Stored intelligence</strong><span>Search does not acquire new records.</span></div>
      <form onSubmit={event => {event.preventDefault(); setSelected(null); setOffset(0); setQuery(draft.trim()); setReload(n => n + 1);}}>
        <label htmlFor="query">Search by business, website, industry or location</label>
        <div className="search-row"><input id="query" value={draft} maxLength={200} onChange={e => setDraft(e.target.value)} placeholder="Search stored businesses"/><button type="submit">Search</button></div>
      </form>
    </section>
    <RecordedDiscovery onPersisted={() => {setOffset(0); setReload(n => n + 1);}}/>
    <div className={'workspace' + (selected ? ' has-selection' : '')}>
      <section className="results" aria-label="Business results" aria-busy={loading}>
        <div className="section-title"><h2>Businesses</h2><button className="secondary" onClick={() => setReload(n => n + 1)}>Refresh</button></div>
        <p role="status">{loading ? 'Loading stored records…' : error ? 'Results may be outdated.' : `${total} stored ${total === 1 ? 'business' : 'businesses'}`}</p>
        {error && <p role="alert" className="notice">{error}</p>}
        {!loading && !error && items.length === 0 && <div className="notice"><h3>{query ? 'No matching businesses' : 'No stored businesses yet'}</h3><p>{query ? 'Try another query or clear your search.' : 'Import a synthetic seed or run recorded discovery.'}</p>{query && <button className="secondary" onClick={() => {setDraft(''); setQuery(''); setOffset(0);}}>Clear search</button>}</div>}
        <ul className="cards">{items.map(c => <li key={c.id}><button className="company-card" aria-pressed={selected?.id === c.id} onClick={event => {lastButton.current = event.currentTarget; setSelected(c);}}><strong>{name(c)}</strong><span>{c.industry ?? 'Industry unknown'} · {location(c)}</span><span>{website(c)}</span><span>{c.evidence.length + (c.source_details?.observations.length ?? 0)} source observations · {identity(c)}</span>{c.source_details && <span>{[...new Set(c.source_details.observations.map(o => o.attribution))].join('; ')}</span>}</button></li>)}</ul>
        {!error && total > 25 && <div className="pagination"><button className="secondary" disabled={offset === 0 || loading} onClick={() => setOffset(n => n - 25)}>Previous</button><span>{offset + 1}–{Math.min(offset + 25, total)} of {total}</span><button className="secondary" disabled={offset + 25 >= total || loading} onClick={() => setOffset(n => n + 25)}>Next</button></div>}
      </section>
      <section className="detail" aria-label="Business detail">
        {selected ? <><button className="secondary" onClick={closeDetail}>Back to results</button><h2 ref={detail} tabIndex={-1}>{name(selected)}</h2><p>{identity(selected)} · {selected.source_details ? 'Recorded synthetic source' : 'Synthetic seed'}</p><dl><dt>Business ID</dt><dd>{selected.id}</dd><dt>Website</dt><dd>{selected.website_url ?? 'Unknown'}</dd><dt>Website status</dt><dd>{website(selected)}</dd><dt>Industry</dt><dd>{selected.industry ?? 'Unknown'}</dd><dt>Location</dt><dd>{location(selected)}</dd></dl><h3>Source evidence</h3>{selected.source_details && <p>{selected.source_details.observations.length} recorded observations available in the stored company contract.</p>}{selected.evidence.map(e => <article className="evidence" key={e.id}><strong>{e.attribution}</strong><dl><dt>Source URL</dt><dd>{e.source_url ?? 'Not supplied'}</dd><dt>Recorded at (UTC)</dt><dd>{new Date(e.observed_at).toISOString()}</dd><dt>Evidence ID</dt><dd>{e.id}</dd><dt>Verification</dt><dd>Unverified operator-supplied seed</dd></dl></article>)}<p className="notice">No website audit, service fit or purchase intent has been established.</p></> : <div className="notice"><h2>Business intelligence</h2><p>Select a stored business to inspect its identity and source evidence. No new research is triggered.</p></div>}
      </section>
    </div>
  </main>;
}
