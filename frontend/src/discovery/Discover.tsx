import {useEffect, useRef, useState} from 'react';
import {defaultFilters, searchStored, type CompanySummary, type Facets, type Filters} from '../search-compare/api';
import {CompareTable} from '../search-compare/CompareTable';
import {SearchControls} from '../search-compare/Controls';
import {readView, saveView, type View} from '../search-compare/session';
import {RecordedDiscovery} from './RecordedDiscovery';
import type {DraftRequest} from '../skill-draft/api';
import {SkillLauncher} from '../skill-draft/SkillLauncher';
import {ProviderSettings} from '../provider-settings/ProviderSettings';
import {RankedOpportunities} from '../qualification/Qualification';
import {CompanyProfile, type Section} from '../company-profile/CompanyProfile';
import {readWorkspace} from '../company-profile/profile';
import {connectWorkspace, type ReturnContext} from '../company-profile/navigation';

const name = (c: CompanySummary) => c.business_name ?? c.website_url ?? 'Unknown business';
const website = (c: CompanySummary) => c.website_resolution === 'ambiguous' ? 'Conflicting website hints · ambiguous' : c.website_resolution === 'candidate_unverified' ? 'Candidate website · unverified' : 'Website not discovered';
const identity = (c: CompanySummary) => c.identity_resolution === 'ambiguous' ? 'Identity ambiguous' : c.identity_resolution === 'source_linked' ? 'Source-linked aliases · identity unverified' : 'Identity unresolved';
const location = (c: CompanySummary) => [c.city, c.region, c.country].filter(Boolean).join(', ') || 'Location unknown';
const asOf = (value: string) => new Date(value).toISOString();

type LoadedPage = {key: string; items: CompanySummary[]; total: number; asOf: string; facets: Facets};

export function Discover({compareOpen, setCompareOpen, onCampaign}: {compareOpen: boolean; setCompareOpen: (open: boolean) => void; onCampaign?: (skill:DraftRequest)=>void}) {
  const [workspace, setWorkspace] = useState(() => readWorkspace(new URL(window.location.href)));
  const {query, offset, companyId} = workspace;
  const selected = companyId !== null;
  const params = new URL(window.location.href).searchParams;
  const section = (['Overview','Audit','Evidence','History','Contacts','Investigation','Opportunity','Review'] as const).find(s => s === params.get('section')) satisfies Section | undefined;
  const rawRun = params.get('run');
  const initialRunId = rawRun && /^[A-Za-z0-9_-]{1,80}$/.test(rawRun) ? rawRun : undefined;
  const [view, setView] = useState<View>(readView);
  const {filters, selected: selectedIds} = view;
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [selectionNotice, setSelectionNotice] = useState('');
  const [draft, setDraft] = useState(query);
  const [reload, setReload] = useState(0);
  const [qualificationRefresh,setQualificationRefresh] = useState(0);
  const rankCards = useRef(new Map<string,HTMLButtonElement>());
  const rankFocus = useRef<string|null>(null);
  const [page, setPage] = useState<LoadedPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [restore, setRestore] = useState<ReturnContext | null>(null);
  const navigation = useRef<ReturnType<typeof connectWorkspace> | null>(null);
  const searchInput = useRef<HTMLInputElement>(null);
  const cards = useRef(new Map<string, HTMLButtonElement>());
  const key = JSON.stringify([query, offset, filters]);
  const matches = page?.key === key;
  const items = matches ? page.items : [];
  const total = matches ? page.total : 0;
  const shownAsOf = matches ? page.asOf : '';
  const facets = page?.facets ?? null;
  useEffect(() => { saveView(view); }, [view]);
  useEffect(() => {
    const nav = connectWorkspace((next, context) => {setWorkspace(next); setRestore(context);});
    navigation.current = nav;
    return () => {nav.dispose(); navigation.current = null;};
  }, []);
  useEffect(() => {setDraft(query);}, [query]);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError('');
    searchStored(query, filters, offset, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      setPage({key, items: result.items, total: result.total, asOf: result.as_of, facets: result.facets});
    }).catch(() => { if (!controller.signal.aborted) setError('Unable to load stored records. Check the local service and retry.'); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [key, reload]);
  useEffect(() => {
    if (!restore || selected || loading || (!matches && !error)) return;
    const frame = requestAnimationFrame(() => {
      const card = matches && restore.focusId ? cards.current.get(restore.focusId) : undefined;
      const ranked = restore.focusId && rankFocus.current === restore.focusId ? rankCards.current.get(restore.focusId) : undefined;
      (ranked ?? card ?? searchInput.current)?.focus({preventScroll: true});
      rankFocus.current = null;
      window.scrollTo(0, restore.scrollY);
      setRestore(null);
    });
    return () => cancelAnimationFrame(frame);
  }, [restore, selected, loading, matches, error]);
  function navigate(nextQuery: string, nextOffset: number) {
    navigation.current?.navigateResults(nextQuery, nextOffset);
    setReload(n => n + 1);
  }
  function changeFilters(next: Filters) {
    setView(current => ({...current, filters: next}));
    setCompareOpen(false);
    navigate(query, 0);
  }
  function toggle(id: string) {
    const picked = selectedIds.includes(id);
    if (!picked && selectedIds.length >= 5) {
      setSelectionNotice('Compare up to 5 stored businesses at a time.');
      return;
    }
    setSelectionNotice('');
    setView(current => ({...current,
      selected: picked ? current.selected.filter(entry => entry !== id) : [...current.selected, id]}));
  }
  const compareReady = selectedIds.length >= 2;
  return <main>
    <header><div className="eyebrow">VSPH / LEAD INTELLIGENCE</div><h1>Discover</h1><p>Search stored businesses or explicitly replay a synthetic source.</p></header>
    <button className="secondary" aria-expanded={settingsOpen} onClick={() => setSettingsOpen(open => !open)}>Provider settings</button>
    {settingsOpen && <ProviderSettings/>}
    <section className="search-panel" aria-label="Search stored intelligence">
      <div className="mode"><strong>Stored intelligence</strong><span>Search does not acquire new records.</span></div>
      <form onSubmit={event => {event.preventDefault(); setCompareOpen(false); navigate(draft.trim(), 0);}}>
        <label htmlFor="query">Search by business, website, industry or location</label>
        <div className="search-row"><input ref={searchInput} id="query" value={draft} maxLength={200} onChange={e => setDraft(e.target.value)} placeholder="Search stored businesses"/><button type="submit">Search</button></div>
      </form>
      <SearchControls filters={filters} facets={facets} onChange={changeFilters}
                      onClear={() => changeFilters(defaultFilters)}/>
    </section>
    <SkillLauncher companyId={companyId} onCampaign={onCampaign}/>
    <RecordedDiscovery onPersisted={() => {navigate(readWorkspace(new URL(window.location.href)).query, 0);}}/>
    <div className={'workspace' + (selected || compareOpen ? ' has-selection' : '')}>
      <section className="results" aria-label="Business results" aria-busy={loading || (!matches && !error)}>
        <RankedOpportunities refresh={qualificationRefresh} register={(id,b)=>{if(b)rankCards.current.set(id,b);else rankCards.current.delete(id);}}
          onOpen={id=>{rankFocus.current=id;setCompareOpen(false);navigation.current?.openCompany(id);}}/>
        <div className="section-title"><h2>Businesses</h2><div className="result-actions">
          <button className="secondary" disabled={!compareReady} aria-pressed={compareOpen}
                  onClick={() => {setSelectionNotice(''); setCompareOpen(true); navigation.current?.closeCompany();}}>
            {`Compare selected (${selectedIds.length})`}
          </button>
          <button className="secondary" onClick={() => setReload(n => n + 1)}>Refresh</button>
        </div></div>
        <p role="status">{error ? 'Results may be outdated.' : loading || !matches ? 'Loading stored records…' : <>
          <span>{`${total} stored ${total === 1 ? 'business' : 'businesses'}`}</span>
          <span className="scope-note">{` · as of ${asOf(shownAsOf)}`}</span>
        </>}</p>
        {selectionNotice && <p className="notice" role="status">{selectionNotice}</p>}
        {error && <p role="alert" className="notice">{error}</p>}
        {!loading && !error && matches && items.length === 0 && <div className="notice"><h3>{query ? 'No matching businesses' : 'No stored businesses yet'}</h3><p>{query ? 'Try another query or clear your search.' : 'Import a synthetic seed or run recorded discovery.'}</p>{query && <button className="secondary" onClick={() => {setDraft(''); navigate('', 0);}}>Clear search</button>}</div>}
        <ul className="cards">{items.map(c => <li key={c.id} className="result-row">
          <input type="checkbox" className="compare-select" checked={selectedIds.includes(c.id)}
                 aria-label={`Select ${name(c)} for comparison`} onChange={() => toggle(c.id)}/>
          <button className="company-card" ref={button => {if (button) cards.current.set(c.id, button); else cards.current.delete(c.id);}} disabled={loading} aria-pressed={companyId === c.id} onClick={() => {rankFocus.current=null;setCompareOpen(false); navigation.current?.openCompany(c.id);}}><strong>{name(c)}</strong><span>{c.industry ?? 'Industry unknown'} · {location(c)}</span><span>{website(c)}</span><span>{`${c.evidence_count + c.source_observation_count} source observations · ${identity(c)}`}</span>{c.source_observation_count > 0 && c.source_attributions.length > 0 && <span>{c.source_attributions.join('; ')}</span>}</button>
        </li>)}</ul>
        {!error && total > 25 && <div className="pagination"><button className="secondary" disabled={offset === 0 || loading} onClick={() => navigate(query, offset - 25)}>Previous</button><span>{offset + 1}–{Math.min(offset + 25, total)} of {total}</span><button className="secondary" disabled={offset + 25 >= total || offset >= 10000 || loading} onClick={() => navigate(query, offset + 25)}>Next</button></div>}
      </section>
      <section className="detail" aria-label="Business detail">
        {compareOpen ? <CompareTable ids={selectedIds} onClose={() => setCompareOpen(false)}
            onOpen={id => {setCompareOpen(false); navigation.current?.openCompany(id);}} onRemove={toggle}/> :
         companyId !== null ? <CompanyProfile companyId={companyId} initialSection={section} initialRunId={initialRunId} onClose={() => navigation.current?.closeCompany()} onQualificationChanged={()=>setQualificationRefresh(n=>n+1)}/> :
         <div className="notice"><h2>Business intelligence</h2><p>Select a stored business to inspect its identity and source evidence. Select two or more for a stored comparison. No new research is triggered.</p></div>}
      </section>
    </div>
  </main>;
}
