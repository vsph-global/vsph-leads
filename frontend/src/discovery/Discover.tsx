import {useEffect, useLayoutEffect, useMemo, useRef, useState} from 'react';
import {GlidingControl} from '../ui/GlidingControl';
import {Icon} from '../ui/Icon';
import './discover.css';
import {previewSearch, previewRanked, type DiscoverPreview} from './previewData';
import {defaultFilters, searchStored, type CompanySummary, type Facets, type Filters} from '../search-compare/api';
import {CompareTable} from '../search-compare/CompareTable';
import {CompactSearchControls} from '../search-compare/Controls';
import {ModelControl} from '../provider-settings/ModelControl';
import {ToolbarPopover} from '../ui/ToolbarPopover';
import {readView, saveView, readHistoryFilters, saveHistoryFilters, type View} from '../search-compare/session';
import {RecordedDiscovery} from './RecordedDiscovery';
import type {DraftRequest} from '../skill-draft/api';
import {SkillLauncher} from '../skill-draft/SkillLauncher';
import {RankedOpportunities} from '../qualification/Qualification';
import {CompanyProfile, type Section} from '../company-profile/CompanyProfile';
import {initials, type ResearchSkill} from '../company-profile/intelligence';
import {readWorkspace} from '../company-profile/profile';
import {connectWorkspace, type ReturnContext} from '../company-profile/navigation';

const name = (c: CompanySummary) => c.business_name ?? c.website_url ?? 'Unknown business';
const website = (c: CompanySummary) => c.website_resolution === 'ambiguous' ? 'Conflicting website hints · ambiguous' : c.website_resolution === 'candidate_unverified' ? 'Candidate website · unverified' : 'Website not discovered';
const identity = (c: CompanySummary) => c.identity_resolution === 'ambiguous' ? 'Identity ambiguous' : c.identity_resolution === 'source_linked' ? 'Source-linked aliases · identity unverified' : 'Identity unresolved';
const location = (c: CompanySummary) => [c.city, c.region, c.country].filter(Boolean).join(', ') || 'Location unknown';
const asOf = (value: string) => new Date(value).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'});

type SearchMode = 'stored' | 'research';
const templates = ['Startup', 'Software', 'Dental', 'Small business'] as const;
type ResearchView = 'skills'|'recording';
type ResultView = 'businesses'|'ranked';
const resultViews = [['businesses','Businesses'],['ranked','Ranked']] as const;
// Templates fill the existing stored-search text field, not unsupported source or stage filters.
export type DiscoverContext = {query: string; filters: Filters; offset: number; companyId: string | null; mode: SearchMode};

type LoadedPage = {key: string; items: CompanySummary[]; total: number; asOf: string; facets: Facets};

export function Discover({compareOpen, setCompareOpen, onCampaign, preview}: { compareOpen: boolean; setCompareOpen: (open: boolean) => void; onCampaign?: (skill:DraftRequest)=>void; preview?: DiscoverPreview}) {
  const rankedPreview=useMemo(()=>preview?previewRanked(preview):undefined,[preview]);
  const [workspace, setWorkspace] = useState(() => readWorkspace(new URL(window.location.href)));
  const {query, offset, companyId} = workspace;
  const selected = companyId !== null;
  const params = new URL(window.location.href).searchParams;
  const section = (['Overview','Audit','Evidence','History','Contacts','Investigation','Opportunity','Review','Knowledge'] as const).find(s => s === params.get('section')) satisfies Section | undefined;
  const rawRun = params.get('run');
  const initialRunId = rawRun && /^[A-Za-z0-9_-]{1,80}$/.test(rawRun) ? rawRun : undefined;
  const [view, setView] = useState<View>(() => {
    const initial = preview ? {filters:defaultFilters,selected:[]} : readView();
    return {...initial,filters:readHistoryFilters() ?? initial.filters};
  });
  const {filters, selected: selectedIds} = view;
  const [mode, setMode] = useState<SearchMode>('stored');
  const [researchOpened, setResearchOpened] = useState(false);
  const [researchIntent,setResearchIntent]=useState<{skill?:ResearchSkill;sequence:number}>({sequence:0});
  const [researchView, setResearchView] = useState<ResearchView>('skills');
  const [recordingOpened, setRecordingOpened] = useState(false);
  const [researchTarget, setResearchTarget] = useState<{id:string;name:string}|null>(null);
  const [resultView, setResultView] = useState<ResultView>('businesses');
  const [rankedOpened,setRankedOpened] = useState(false);
  const modeArea = useRef<HTMLDivElement>(null);
  const composerHeading = useRef<HTMLHeadingElement>(null);
  const compareTrigger = useRef<HTMLButtonElement>(null);
  const researchReturn = useRef<HTMLElement|null>(null);
  const rail = useRef<HTMLDivElement>(null);
  const detail = useRef<HTMLElement>(null);
  const railScroll = useRef(0);
  const [selectionNotice, setSelectionNotice] = useState('');
  const [draft, setDraft] = useState(query);
  const [suggestions,setSuggestions]=useState(false);
  const [searchDismissed,setSearchDismissed]=useState(false);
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
  const facets = matches ? page.facets : null;
  const scope = [query && 'Query: '+query, filters.industry, filters.city, filters.region, filters.country, filters.website && filters.website.replaceAll('_',' ')].filter(Boolean).join(' · ') || 'All stored businesses';
  const refreshing = loading && matches;
  useEffect(() => { if (!preview) saveView(view); }, [view, preview]);
  useEffect(() => {
    if (!readHistoryFilters()) saveHistoryFilters(filters);
    const nav = connectWorkspace((next, context, restoring) => {
      setWorkspace(next); setRestore(context);
      if (restoring) {setMode('stored');setCompareOpen(false);}
      if (restoring) {
        const previousFilters = readHistoryFilters();
        if (previousFilters) setView(current=>({...current,filters:previousFilters}));
      }
    });
    navigation.current = nav;
    return () => {nav.dispose(); navigation.current = null;};
  }, []);
  useEffect(() => {setDraft(query);}, [query]);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError('');
    if (preview?.scenario === 'loading') return () => controller.abort();
    const request = preview ? preview.scenario === 'error' ? Promise.reject(new Error('Preview error')) : Promise.resolve(previewSearch(preview,query,filters,offset)) : searchStored(query, filters, offset, controller.signal);
    request.then(result => {
      if (controller.signal.aborted) return;
      setPage({key, items: result.items, total: result.total, asOf: result.as_of, facets: result.facets});
      if (preview?.scenario === 'stale') setError('Example refresh failed. The previous fictional snapshot is retained.');
    }).catch(() => { if (!controller.signal.aborted) setError('Unable to load stored records. Check the local service and retry.'); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [key, reload, preview]);
  useEffect(() => {
    if (!restore || selected || loading || (!matches && !error)) return;
    const frame = requestAnimationFrame(() => {
      const card = matches && restore.focusId ? cards.current.get(restore.focusId) : undefined;
      const ranked = restore.focusId && rankFocus.current === restore.focusId ? rankCards.current.get(restore.focusId) : undefined;
      (ranked ?? card ?? searchInput.current)?.focus({preventScroll: true});
      rankFocus.current = null;
      window.scrollTo(0, restore.scrollY);
      if (rail.current) rail.current.scrollTop = restore.railScrollY ?? railScroll.current;
      setRestore(null);
    });
    return () => cancelAnimationFrame(frame);
  }, [restore, selected, loading, matches, error]);
  useLayoutEffect(() => {if (rail.current) rail.current.scrollTop = 0; railScroll.current = 0;}, [key]);
  useLayoutEffect(() => {
    const panel = detail.current;
    if (!panel) return;
    panel.scrollTop = 0;
    if (!(companyId || compareOpen || mode==='research') || getComputedStyle(rail.current?.closest('.discover-results') ?? panel).display !== 'none') return;
    const frame = requestAnimationFrame(()=>{
      const top=panel.getBoundingClientRect().top;
      if(top<56 || top>window.innerHeight-120) panel.scrollIntoView({block:'start',behavior:'instant'});
    });
    return ()=>cancelAnimationFrame(frame);
  }, [companyId, compareOpen, mode]);
  function openResearch(view:ResearchView='skills', target?:{id:string;name:string},skill?:ResearchSkill) {
    researchReturn.current=document.activeElement instanceof HTMLElement?document.activeElement:null;
    setCompareOpen(false);setResearchOpened(true);setResearchView(view);setResearchIntent(old=>({skill,sequence:old.sequence+1}));
    if(view==='recording')setRecordingOpened(true);
    setResearchTarget(target??null);
    setMode('research');
    if(!skill)requestAnimationFrame(()=>composerHeading.current?.focus({preventScroll:true}));
  }
  function changeMode(next: SearchMode) {
    if(next==='research'){openResearch();return;}
    setMode('stored');
    requestAnimationFrame(()=>{const previous=researchReturn.current;researchReturn.current=null;if(previous?.isConnected&&previous.getClientRects().length)previous.focus({preventScroll:true});else modeArea.current?.querySelector<HTMLButtonElement>('.discover-new-research')?.focus({preventScroll:true});});
  }
  function changeResearchView(next:ResearchView){setResearchView(next);if(next==='recording')setRecordingOpened(true);}
  function changeResultView(next:ResultView){setResultView(next);setCompareOpen(false);if(next==='ranked')setRankedOpened(true);if(rail.current)rail.current.scrollTop=0;}
  function closeCompare(){setCompareOpen(false);requestAnimationFrame(()=>compareTrigger.current?.focus({preventScroll:true}));}
  function openCompany(id: string, ranked = false) {
    if (rail.current) railScroll.current = rail.current.scrollTop;
    rankFocus.current = ranked ? id : null;
    setCompareOpen(false);setMode('stored');
    navigation.current?.openCompany(id, railScroll.current);
    if (ranked) requestAnimationFrame(() => detail.current?.scrollIntoView({block:'nearest',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'}));
  }
  function navigate(nextQuery: string, nextOffset: number, nextFilters?: Filters) {
    navigation.current?.navigateResults(nextQuery, nextOffset, nextFilters !== undefined);
    if (nextFilters) saveHistoryFilters(nextFilters);
    setReload(n => n + 1);
  }
  function changeFilters(next: Filters) {
    if(JSON.stringify(next)===JSON.stringify(filters))return;
    setView(current => ({...current, filters: next}));
    setCompareOpen(false);setResultView('businesses');
    navigate(query, 0, next);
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
  const empty = matches && total===0 && !loading && !error;
  const pristine = empty && scope==='All stored businesses';
  const showContext=selected||compareOpen||mode==='research';
  return <main className="discover-page discover-v3 discover-v5 discover-omega">
    <h1 className="discover-sr-only">Discover</h1>
    <div className="discover-search-area">
      <div className="discover-compact-toolbar" ref={modeArea}>
        {resultView==='businesses'?<>
          <form className="discover-compact-search" onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))setSuggestions(false);}} onKeyDown={e=>{if(e.key==='Escape'){setSuggestions(false);setSearchDismissed(true);}}} onSubmit={event=>{event.preventDefault();setSuggestions(false);setSearchDismissed(true);setCompareOpen(false);navigate(draft.trim(),0);}}>
            <label htmlFor="query" className="discover-sr-only">Search by business, website, industry or location</label>
            <div className="discover-query"><Icon name="discover"/><input ref={searchInput} id="query" value={draft} maxLength={200} onFocus={()=>{setSuggestions(true);setSearchDismissed(false);}} onChange={e=>{setDraft(e.target.value);setSuggestions(true);setSearchDismissed(false);}} placeholder="Search stored businesses"/>{draft&&<button type="button" className="secondary discover-icon-action" aria-label="Clear search input" title="Clear search input" onClick={()=>{setDraft('');setSuggestions(true);setSearchDismissed(false);searchInput.current?.focus();}}><Icon name="close"/></button>}<button type="submit" className="secondary discover-icon-action" aria-label="Search" title="Search"><Icon name="arrow"/></button></div>
            {suggestions&&!searchDismissed&&templates.some(t=>t.toLowerCase().includes(draft.trim().toLowerCase()))&&<div className="discover-suggestions" role="group" aria-label="Search ideas"><span>Search ideas</span>{templates.filter(t=>t.toLowerCase().includes(draft.trim().toLowerCase())).map(t=><button key={t} type="button" className="secondary" onClick={()=>{setDraft(t);setSuggestions(false);setSearchDismissed(true);navigate(t,0);}}><Icon name="discover"/>{t}</button>)}</div>}
          </form>
          <CompactSearchControls filters={filters} facets={facets} onChange={changeFilters}/>
        </>:<span className="discover-ranked-scope">Workspace-wide assessments</span>}
        <div className="discover-toolbar-actions">
          {preview&&<span className="discover-preview-label" aria-label="Preview environment">Preview</span>}<ModelControl preview={Boolean(preview)}/>
          <button type="button" className="discover-new-research" aria-label="New research" aria-expanded={mode==='research'} onClick={()=>{if(mode!=='research')openResearch();else composerHeading.current?.focus({preventScroll:true});}}>+ Research</button>
        </div>
      </div>
      {resultView==='businesses'&&(['industry','city','region','country','website'] as const).some(key=>filters[key]!==null)&&<div className="discover-active-filters" aria-label="Active filters">{(['industry','city','region','country','website'] as const).filter(key=>filters[key]!==null).map(key=><button key={key} type="button" className="secondary" onClick={()=>changeFilters({...filters,[key]:null})} aria-label={'Remove '+key+' filter'}>{key==='website'?(filters.website==='not_discovered'?'Missing website':'Candidate website'):filters[key]} <Icon name="close"/></button>)}<button type="button" className="secondary" onClick={()=>changeFilters({...defaultFilters,sort:filters.sort})}>Clear filters</button></div>}
    </div>
    <div className={'workspace discover-workspace'+(showContext?' has-selection':'')+(pristine&&!showContext&&resultView==='businesses'?' is-first-use':'')}>
      <section className="results discover-results" aria-label="Business results" aria-busy={resultView==='businesses'&&(loading||(!matches&&!error))}>
        <div className="discover-results-head">
          <div className="section-title">
            <GlidingControl<ResultView> value={resultView} options={resultViews} onChange={changeResultView} label="Result view" className="discover-result-switch"/>{resultView==='ranked'&&<ToolbarPopover label="Ranking method" icon="info" iconOnly className="discover-rank-info">{()=><p className="ranking-copy">Qualified synthetic assessments are ranked by conservative lower bound. Scores are not conversion probabilities.</p>}</ToolbarPopover>}
            {resultView==='businesses'&&<button type="button" className="secondary discover-refresh" aria-busy={refreshing} disabled={loading} onClick={()=>setReload(n=>n+1)} aria-label="Refresh" title="Refresh"><Icon name="refresh"/></button>}
          </div>
          {resultView==='businesses'?<>
            <div className="discover-result-meta"><p role="status" className="discover-count">{matches?<>{total} stored {total===1?'business':'businesses'}{refreshing?' · Refreshing…':error?' · Stale':''}</>:error?'Results unavailable':'Loading businesses…'}</p>
            {matches&&<ToolbarPopover label="Last updated" icon="info" iconOnly className="discover-freshness">{()=><time dateTime={shownAsOf}>{asOf(shownAsOf)}</time>}</ToolbarPopover>}</div>
            {companyId&&matches&&!items.some(c=>c.id===companyId)&&<p className="discover-scope">Selected business is outside this result page.</p>}
            {query&&<p className="discover-scope">Results for “{query}”</p>}{draft.trim()!==query&&<p className="discover-scope">Search not submitted</p>}
          </>:null}
          {resultView==='businesses'&&selectedIds.length>0&&<div className="discover-selection">
            <span role="status">{selectedIds.length} selected</span><button type="button" className="secondary" onClick={()=>{setView(current=>({...current,selected:[]}));setCompareOpen(false);}}>Clear</button>
            <button type="button" ref={compareTrigger} disabled={!compareReady} title={compareReady?'Compare stored records':'Select at least two businesses'} aria-pressed={compareOpen} aria-label={`Compare selected (${selectedIds.length})`} onClick={()=>{setSelectionNotice('');setMode('stored');setCompareOpen(true);}}>{'Compare'}</button>
          </div>}
          {selectionNotice&&<p className="notice" role="status">{selectionNotice}</p>}
          {resultView==='businesses'&&error&&<div role="alert" className="notice">{error}{matches?' Showing previous results.':''} <button type="button" className="secondary" onClick={()=>setReload(n=>n+1)}>Retry</button></div>}
        </div>
        <div className="discover-rail" ref={rail} tabIndex={0} aria-label="Scrollable business results">
          <div hidden={resultView!=='businesses'}>
            {loading&&!matches&&<div className="discover-skeleton" aria-hidden="true">{Array.from({length:4},(_,i)=><div key={i}><span/><span/><span/></div>)}</div>}
            {empty&&<div className="discover-empty"><h3>{pristine?'No stored businesses yet':'No matching businesses'}</h3>{pristine&&<p>Recorded synthetic sources only.</p>}{query?<button className="secondary" onClick={()=>{setDraft('');navigate('',0);}}>Clear search</button>:!pristine?<button className="secondary" onClick={()=>changeFilters(defaultFilters)}>Clear filters</button>:mode!=='research'&&<button onClick={()=>openResearch('recording')}>Start discovery</button>}</div>}
            <ul className="cards">{items.map(c=><li key={c.id} className="result-row" data-selected={companyId===c.id}>
              <label className="discover-compare-toggle"><input type="checkbox" className="compare-select" checked={selectedIds.includes(c.id)} aria-label={`Select ${name(c)} for comparison`} onChange={()=>toggle(c.id)}/><span className="discover-check-shape" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" focusable="false"><path d="M3.5 8.1l3 3 6-6" pathLength="1" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/></svg></span></label>
              <button className="company-card" ref={button=>{if(button)cards.current.set(c.id,button);else cards.current.delete(c.id);}} aria-pressed={companyId===c.id} onClick={()=>openCompany(c.id)}>
                <span className="discover-initials" aria-hidden="true">{initials(name(c))}</span><span className="discover-row-content"><strong>{name(c)}</strong><span className="discover-row-meta"><span className="discover-industry">{c.industry??'Industry unknown'}</span><span className="discover-location">{location(c)}</span><span className="discover-resolution" data-resolution={c.website_resolution}>{c.website_resolution==='candidate_unverified'?'Unverified website':website(c)}</span><span className="discover-observation-count" title={identity(c)}>{c.evidence_count+c.source_observation_count} observations</span>{c.identity_resolution!=='unresolved'&&<span className="discover-identity-note">{identity(c)}</span>}</span></span>
              </button>
            </li>)}</ul>
          </div>
          {rankedOpened&&<div hidden={resultView!=='ranked'} className="discover-ranked"><RankedOpportunities previewItems={rankedPreview} compact onBrowse={()=>changeResultView('businesses')} refresh={qualificationRefresh} register={(id,b)=>{if(b)rankCards.current.set(id,b);else rankCards.current.delete(id);}} onOpen={id=>openCompany(id,true)}/></div>}
        </div>
        {resultView==='businesses'&&matches&&total>25&&<div className="pagination"><button className="secondary" disabled={offset===0||loading} onClick={()=>navigate(query,offset-25)}>Previous</button><span>{offset+1}–{Math.min(offset+25,total)} of {total}</span><button className="secondary" disabled={offset+25>=total||offset>=10000||loading} onClick={()=>navigate(query,offset+25)}>Next</button></div>}
      </section>
      <section className="detail discover-detail" aria-label="Business detail" ref={detail}>
        <div hidden={mode==='research'}>
          {compareOpen?<CompareTable preview={preview} ids={selectedIds} onClose={closeCompare} onOpen={id=>openCompany(id)} onRemove={toggle}/>:
           companyId!==null?<CompanyProfile previewAssessment={rankedPreview?.find(v=>v.company_id===companyId)} summary={preview?preview.records.find(c=>c.id===companyId):!error?items.find(c=>c.id===companyId):undefined} assessmentRevision={qualificationRefresh} onResearch={(target,skill)=>openResearch('skills',target,skill)} previewCompany={preview?preview.profiles.find(c=>c.id===companyId)??null:undefined} companyId={companyId} initialSection={section} initialRunId={initialRunId} onClose={()=>navigation.current?.closeCompany()} onQualificationChanged={()=>setQualificationRefresh(n=>n+1)}/>:
           <div className="discover-summary">
             {resultView==='ranked'?<h2>Select an assessment</h2>:items.length>0?<><Icon name="evidence"/><h2>Select a business</h2>
              <dl className="discover-page-facts"><div><dt>With recorded evidence on this page</dt><dd>{items.filter(c=>c.evidence_count+c.source_observation_count>0).length}</dd></div><div><dt>Missing website on this page</dt><dd>{items.filter(c=>c.website_resolution==='not_discovered').length}</dd></div></dl></>:<h2>{error?'Results unavailable':loading?'Loading businesses…':'Select a business'}</h2>}
           </div>}
        </div>
        {researchOpened&&<div className="discover-research" hidden={mode!=='research'} onKeyDown={event=>{if(event.key==='Escape'&&!event.defaultPrevented){event.stopPropagation();changeMode('stored');}}}>
          <div className="section-title discover-composer-heading"><h2 tabIndex={-1} ref={composerHeading}>Research</h2><button type="button" className="secondary discover-icon-action" aria-label="Close research" title="Close research" onClick={()=>changeMode('stored')}><Icon name="close"/></button></div>
          <p className="discover-research-scope">Recorded sources only · live discovery unavailable</p>
          <div hidden={researchView!=='skills'}><SkillLauncher key={researchTarget?.id??'workspace'} companyId={researchTarget?.id??null} companyName={researchTarget?.name} intent={researchIntent} visible={mode==='research'&&researchView==='skills'} preview={preview} onCampaign={preview?undefined:onCampaign} onRecorded={()=>changeResearchView('recording')}/></div>
          {recordingOpened&&<div hidden={researchView!=='recording'}><button className="secondary discover-back-research" onClick={()=>changeResearchView('skills')}>All research tasks</button><RecordedDiscovery preview={Boolean(preview)} onPersisted={()=>setReload(n=>n+1)}/></div>}

        </div>}
      </section>
    </div>
  </main>;
}
