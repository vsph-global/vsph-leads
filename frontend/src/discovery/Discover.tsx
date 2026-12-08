import {useEffect, useRef, useState} from 'react';
import {type Company, searchCompanies} from './api';
import {RecordedDiscovery} from './RecordedDiscovery';
import {SkillLauncher} from '../skill-draft/SkillLauncher';
import {CompanyProfile} from '../company-profile/CompanyProfile';
import {readWorkspace} from '../company-profile/profile';
import {connectWorkspace, type ReturnContext} from '../company-profile/navigation';

const name = (c: Company) => c.business_name ?? c.website_url ?? 'Unknown business';
const website = (c: Company) => c.source_details?.website_resolution === 'ambiguous' ? 'Conflicting website hints · ambiguous' : (c.source_details?.website_resolution ?? c.website_status) === 'candidate_unverified' ? 'Candidate website · unverified' : 'Website not discovered';
const identity = (c: Company) => c.source_details?.identity_resolution === 'ambiguous' ? 'Identity ambiguous' : c.source_details?.identity_resolution === 'source_linked' ? 'Source-linked aliases · identity unverified' : 'Identity unresolved';
const location = (c: Company) => [c.city, c.region, c.country].filter(Boolean).join(', ') || 'Location unknown';

type LoadedPage = {query: string; offset: number; items: Company[]; total: number};
export function Discover() {
  const [workspace, setWorkspace] = useState(() => readWorkspace(new URL(window.location.href)));
  const {query, offset, companyId} = workspace;
  const selected = companyId !== null;
  const [draft, setDraft] = useState(query);
  const [reload, setReload] = useState(0);
  const [page, setPage] = useState<LoadedPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [restore, setRestore] = useState<ReturnContext | null>(null);
  const navigation = useRef<ReturnType<typeof connectWorkspace> | null>(null);
  const searchInput = useRef<HTMLInputElement>(null);
  const cards = useRef(new Map<string, HTMLButtonElement>());
  const matches = page?.query === query && page.offset === offset;
  const items = matches ? page.items : [];
  const total = matches ? page.total : 0;
  useEffect(() => {
    const nav = connectWorkspace((next, context) => {setWorkspace(next); setRestore(context);});
    navigation.current = nav;
    return () => {nav.dispose(); navigation.current = null;};
  }, []);
  useEffect(() => {setDraft(query);}, [query]);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError('');
    searchCompanies(query, offset, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      setPage({query, offset, items: result.items, total: result.total});
    }).catch(() => { if (!controller.signal.aborted) setError('Unable to load stored records. Check the local service and retry.'); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [query, offset, reload]);
  useEffect(() => {
    if (!restore || selected || loading || (!matches && !error)) return;
    const frame = requestAnimationFrame(() => {
      const card = matches && restore.focusId ? cards.current.get(restore.focusId) : undefined;
      (card ?? searchInput.current)?.focus({preventScroll: true});
      window.scrollTo(0, restore.scrollY);
      setRestore(null);
    });
    return () => cancelAnimationFrame(frame);
  }, [restore, selected, loading, matches, error]);
  return <main>
    <header><div className="eyebrow">VSPH / LEAD INTELLIGENCE</div><h1>Discover</h1><p>Search stored businesses or explicitly replay a synthetic source.</p></header>
    <section className="search-panel" aria-label="Search stored intelligence">
      <div className="mode"><strong>Stored intelligence</strong><span>Search does not acquire new records.</span></div>
      <form onSubmit={event => {event.preventDefault(); navigation.current?.navigateResults(draft.trim(), 0); setReload(n => n + 1);}}>
        <label htmlFor="query">Search by business, website, industry or location</label>
        <div className="search-row"><input ref={searchInput} id="query" value={draft} maxLength={200} onChange={e => setDraft(e.target.value)} placeholder="Search stored businesses"/><button type="submit">Search</button></div>
      </form>
    </section>
    <SkillLauncher companyId={companyId}/>
    <RecordedDiscovery onPersisted={() => {navigation.current?.navigateResults(readWorkspace(new URL(window.location.href)).query, 0); setReload(n => n + 1);}}/>
    <div className={'workspace' + (selected ? ' has-selection' : '')}>
      <section className="results" aria-label="Business results" aria-busy={loading || (!matches && !error)}>
        <div className="section-title"><h2>Businesses</h2><button className="secondary" onClick={() => setReload(n => n + 1)}>Refresh</button></div>
        <p role="status">{error ? 'Results may be outdated.' : loading || !matches ? 'Loading stored records…' : `${total} stored ${total === 1 ? 'business' : 'businesses'}`}</p>
        {error && <p role="alert" className="notice">{error}</p>}
        {!loading && !error && matches && items.length === 0 && <div className="notice"><h3>{query ? 'No matching businesses' : 'No stored businesses yet'}</h3><p>{query ? 'Try another query or clear your search.' : 'Import a synthetic seed or run recorded discovery.'}</p>{query && <button className="secondary" onClick={() => {setDraft(''); navigation.current?.navigateResults('', 0);}}>Clear search</button>}</div>}
        <ul className="cards">{items.map(c => <li key={c.id}><button className="company-card" ref={button => {if (button) cards.current.set(c.id, button); else cards.current.delete(c.id);}} disabled={loading} aria-pressed={companyId === c.id} onClick={() => navigation.current?.openCompany(c.id)}><strong>{name(c)}</strong><span>{c.industry ?? 'Industry unknown'} · {location(c)}</span><span>{website(c)}</span><span>{c.evidence.length + (c.source_details?.observations.length ?? 0)} source observations · {identity(c)}</span>{c.source_details && <span>{[...new Set(c.source_details.observations.map(o => o.attribution))].join('; ')}</span>}</button></li>)}</ul>
        {!error && total > 25 && <div className="pagination"><button className="secondary" disabled={offset === 0 || loading} onClick={() => navigation.current?.navigateResults(query, offset - 25)}>Previous</button><span>{offset + 1}–{Math.min(offset + 25, total)} of {total}</span><button className="secondary" disabled={offset + 25 >= total || offset >= 10000 || loading} onClick={() => navigation.current?.navigateResults(query, offset + 25)}>Next</button></div>}
      </section>
      <section className="detail" aria-label="Business detail">
        {companyId !== null ? <CompanyProfile companyId={companyId} onClose={() => navigation.current?.closeCompany()}/> : <div className="notice"><h2>Business intelligence</h2><p>Select a stored business to inspect its identity and source evidence. No new research is triggered.</p></div>}
      </section>
    </div>
  </main>;
}
