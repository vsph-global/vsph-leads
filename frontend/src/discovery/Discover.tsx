import {useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode} from 'react';

import {GlidingControl} from '../ui/GlidingControl';
import {Icon} from '../ui/Icon';
import {Skeleton} from '../ui/vendor/affectui/ShimmerLoader';
import '../ui/vendor/affectui/loader-static.css';
import {SearchBox} from './SearchBox';
import {facetSuggestions} from './searchHistory';
import './discover.css';
import './researchUx.css';
import {previewSearch, previewRanked, previewMatches, previewLiveResults, type DiscoverPreview} from './previewData';
import {defaultFilters, searchStored, SEARCH_PAGE_SIZE, MAX_SEARCH_OFFSET, MAX_COMPARE_SELECTION, filterKeys, type CompanySummary, type Facets, type Filters} from '../search-compare/api';
import {CompareTable} from '../search-compare/CompareTable';
import {CompactSearchControls} from '../search-compare/Controls';
import {PreviewModelControl} from '../provider-settings/ModelControl';
import {readView, saveView, readHistoryFilters, saveHistoryFilters, type View} from '../search-compare/session';
import {LiveDiscovery,hasLiveResume} from './LiveDiscovery';
import {CompanyResultExport} from '../review-export/ResultExport';
import {RecordedDiscovery} from './RecordedDiscovery';
import {SkillLauncher} from '../skill-draft/SkillLauncher';
import {RankedOpportunities} from '../qualification/Qualification';
import {outcomeLabel,type Outcome} from '../qualification/api';
import {CompanyProfile, profileSections} from '../company-profile/CompanyProfile';
import type {ResearchSkill} from '../company-profile/intelligence';
import {BusinessAvatar} from '../ui/BusinessAvatar';
import {readWorkspace,workspaceUrl} from '../company-profile/profile';
import {connectWorkspace, type ReturnContext} from '../company-profile/navigation';

const name = (c: CompanySummary) => c.business_name ?? c.website_url ?? 'Unknown business';
const website = (c: CompanySummary) => c.website_resolution === 'ambiguous' ? 'Conflicting website hints · ambiguous' : c.website_resolution === 'candidate_unverified' ? 'Candidate website · unverified' : 'Website not discovered';
const identity = (c: CompanySummary) => c.identity_resolution === 'ambiguous' ? 'Identity ambiguous' : c.identity_resolution === 'source_linked' ? 'Source-linked aliases · identity unverified' : 'Identity unresolved';
const location = (c: CompanySummary) => [c.city, c.region, c.country].filter(Boolean).join(', ') || c.latest_live_details?.location || 'Location unknown';

type SearchMode = 'live' | 'stored' | 'research';
type ResearchView = 'skills'|'recording'|'live';
export type ResearchLaunch = {mode:'live';seed?:string}|{mode:'skills';target:{id:string;name:string};skill:ResearchSkill};
type ResultView = 'businesses'|'ranked';
const resultViews = [['businesses','Businesses'],['ranked','Ranked']] as const;
export type DiscoverContext = {query: string; filters: Filters; offset: number; companyId: string | null; mode: SearchMode};

type LoadedPage = {key: string; items: CompanySummary[]; total: number; facets: Facets};

const MIN_RAIL = 300;
const MAX_RAIL = 640;
const MIN_DOSSIER = 440;
const PANEL_GUTTER = 12;
const maxRail = (width:number) => Math.max(MIN_RAIL,Math.min(MAX_RAIL,width-MIN_DOSSIER-PANEL_GUTTER));
const defaultRail = (width:number) => Math.min(440,Math.max(340,width*.36));
const clampRail = (value:number,width:number) => Math.round(Math.min(maxRail(width),Math.max(MIN_RAIL,value)));

// Keep the last committed content only while the native exit transition runs.
function DossierViewport({open,animate,children}:{open:boolean;animate:boolean;children:ReactNode}){
  const last=useRef<ReactNode>(null);
  const [retained,setRetained]=useState(open);
  useLayoutEffect(()=>{if(open)last.current=children;},[open,children]);
  useLayoutEffect(()=>{
    if(open){setRetained(true);return;}
    if(!animate||window.matchMedia('(prefers-reduced-motion: reduce)').matches){
      last.current=null;setRetained(false);return;
    }
    const timer=window.setTimeout(()=>{last.current=null;setRetained(false);},220);
    return ()=>window.clearTimeout(timer);
  },[open,animate]);
  return <div className="discover-dossier-viewport" data-open={open} inert={!open} aria-hidden={!open}>
    {!open&&animate&&retained&&last.current!==null?last.current:children}
  </div>;
}

export function Discover({compareOpen, setCompareOpen, preview, askAi, researchLaunch, onProviderSettings}: { compareOpen: boolean; setCompareOpen: (open: boolean) => void; preview?: DiscoverPreview; askAi?: ReactNode; researchLaunch?:ResearchLaunch; onProviderSettings?:()=>void}) {
  const rankedPreview=useMemo(()=>preview?previewRanked(preview):undefined,[preview]);
  const [initialPreviewLocation]=useState(()=>{
    const url=new URL(window.location.href),state=readWorkspace(url);
    if(!preview||state.submitted||state.companyId)return {state,auto:false,normalized:false};
    const auto=preview.scenario==='normal'&&!url.searchParams.has('scenario')&&window.innerWidth>=1000;
    return {state:{...state,submitted:true,companyId:auto?preview.records[0]?.id??null:null},auto,normalized:true};
  });
  const [workspace, setWorkspace] = useState(initialPreviewLocation.state);
  const [autoPreviewDossier,setAutoPreviewDossier]=useState(initialPreviewLocation.auto);
  const suppressInitialFocus=useRef(initialPreviewLocation.auto);
  useLayoutEffect(()=>{if(initialPreviewLocation.normalized){const url=workspaceUrl(new URL(window.location.href),initialPreviewLocation.state);history.replaceState(history.state,'',url);}},[]);
  const livePreview=useMemo(()=>preview?previewLiveResults(preview):undefined,[preview]);
  const {query, offset, companyId} = workspace;
  const hasSearch = Boolean(workspace.submitted);
  const selected = companyId !== null;
  const params = new URL(window.location.href).searchParams;
  const section = profileSections.find(s => s === params.get('section'));
  const rawRun = params.get('run');
  const initialRunId = rawRun && /^[A-Za-z0-9_-]{1,80}$/.test(rawRun) ? rawRun : undefined;
  const [view, setView] = useState<View>(() => {
    const initial = preview ? {filters:defaultFilters,selected:[]} : readView();
    return {...initial,filters:preview?initial.filters:readHistoryFilters() ?? initial.filters};
  });
  const {filters, selected: selectedIds} = view;
  const [outcome,setOutcome]=useState<Outcome|''>('');
  const rankIndustries=useMemo(()=>preview?Object.fromEntries(preview.records.map(c=>[c.id,c.industry])):undefined,[preview]);
  const rankedMatches=useMemo(()=>rankedPreview?.filter(v=>preview?.records.some(c=>c.id===v.company_id&&(previewMatches(c,query,filters)||previewMatches(c,'',filters)&&v.service_label.toLowerCase().includes(query.trim().toLowerCase())))),[rankedPreview,preview,query,filters]);
  const [resumeLive]=useState(()=>!preview&&hasLiveResume());
  const [mode, setMode] = useState<SearchMode>(()=>!preview&&(resumeLive||(!hasSearch&&!selected))?'live':'stored');
  const [researchOpened, setResearchOpened] = useState(false);
  const [researchIntent,setResearchIntent]=useState<{skill?:ResearchSkill;sequence:number}>({sequence:0});
  const [researchView, setResearchView] = useState<ResearchView>('skills');
  const [liveOpened, setLiveOpened] = useState(true);
  const [liveSeed,setLiveSeed] = useState<{text:string}|null>(null);
  const taskReturn = useRef<HTMLElement|null>(null);
  const [recordingOpened, setRecordingOpened] = useState(false);
  const [researchTarget, setResearchTarget] = useState<{id:string;name:string}|null>(null);
  const [resultView, setResultView] = useState<ResultView>('businesses');
  const modeArea = useRef<HTMLDivElement>(null);
  const scopeRowRef=useRef<HTMLDivElement>(null);
  const composerHeading = useRef<HTMLHeadingElement>(null);
  const compareTrigger = useRef<HTMLButtonElement>(null);
  const researchReturn = useRef<HTMLElement|null>(null);
  const researchReturnMode=useRef<'stored'|'live'>('stored');
  const rail = useRef<HTMLDivElement>(null);
  const panelLayout = useRef<HTMLDivElement>(null);
  const [layoutWidth,setLayoutWidth] = useState(0);
  const [preferredRail,setPreferredRail] = useState<number|null>(null);
  const [resizing,setResizing] = useState(false);
  const drag = useRef<{pointerId:number;x:number;width:number}|null>(null);
  useLayoutEffect(()=>{
    const node=panelLayout.current;
    if(!node)return;
    const measure=()=>setLayoutWidth(node.clientWidth);
    measure();
    const observer=new ResizeObserver(measure);
    observer.observe(node);
    return ()=>observer.disconnect();
  },[]);
  const railWidth=clampRail(preferredRail??defaultRail(layoutWidth),layoutWidth);
  function resizeRail(value:number){
    const width=panelLayout.current?.clientWidth??layoutWidth;
    if(width>850)setPreferredRail(clampRail(value,width));
  }
  function finishResize(pointerId:number){
    if(drag.current?.pointerId!==pointerId)return;
    drag.current=null;setResizing(false);
  }
  const detail = useRef<HTMLElement>(null);
  const railScroll = useRef(0);
  const [selectionNotice, setSelectionNotice] = useState('');
  const [draft, setDraft] = useState(query);
  const [reload, setReload] = useState(0);
  const [qualificationRefresh,setQualificationRefresh] = useState(0);
  const rankCards = useRef(new Map<string,HTMLButtonElement>());
  const rankFocus = useRef<string|null>(null);
  const [page, setPage] = useState<LoadedPage | null>(null);
  const [loading, setLoading] = useState(hasSearch);
  const [error, setError] = useState('');
  const [restore, setRestore] = useState<ReturnContext | null>(null);
  const navigation = useRef<ReturnType<typeof connectWorkspace> | null>(null);
  const searchInput = useRef<HTMLInputElement>(null);
  const cards = useRef(new Map<string, HTMLButtonElement>());
  const key = JSON.stringify([hasSearch, query, offset, filters]);
  const matchedPage = hasSearch && page?.key === key ? page : null;
  const matches = matchedPage !== null;
  const items = matchedPage?.items ?? [];
  const total = matchedPage?.total ?? 0;
  const selectedPage=items.filter(c=>selectedIds.includes(c.id));
  const facets = matchedPage?.facets ?? null;
  const activeFilterKeys=filterKeys.filter(key=>filters[key]!==null);
  const suggestions=useMemo(()=>facetSuggestions(facets?{...facets}:null),[facets]);
  useEffect(() => { if (!preview) saveView(view); }, [view, preview]);
  useEffect(() => {
    if (!preview&&!readHistoryFilters()) saveHistoryFilters(filters);
    const nav = connectWorkspace((next, context, restoring) => {
      setWorkspace(next); setRestore(context);
      if (restoring) {setMode('stored');setCompareOpen(false);}
      if (restoring) {
        const previousFilters = readHistoryFilters();
        if (!preview&&previousFilters) setView(current=>({...current,filters:previousFilters}));
      }
    });
    navigation.current = nav;
    return () => {nav.dispose(); navigation.current = null;};
  }, []);
  useEffect(() => {setDraft(query);}, [query]);
  useEffect(() => {
    if (!hasSearch) {setPage(null);setLoading(false);setError('');return;}
    const controller = new AbortController();
    setLoading(true); setError('');
    if (preview?.scenario === 'loading') return () => controller.abort();
    const request = preview ? preview.scenario === 'error' ? Promise.reject(new Error('Preview error')) : Promise.resolve(previewSearch(preview,query,filters,offset)) : searchStored(query, filters, offset, controller.signal);
    request.then(result => {
      if (controller.signal.aborted) return;
      setPage({key, items: result.items, total: result.total, facets: result.facets});
      if (preview?.scenario === 'stale') setError('Example refresh failed. The previous fictional snapshot is retained.');
    }).catch(() => { if (!controller.signal.aborted) setError('Unable to load stored records. Check the local service and retry.'); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [key, reload, preview]);
  useEffect(() => {
    if (!restore || selected || (hasSearch && (loading || (!matches && !error)))) return;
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
  }, [restore, selected, loading, matches, error, hasSearch]);
  useLayoutEffect(() => {if (rail.current) rail.current.scrollTop = 0; railScroll.current = 0;}, [key]);
  useLayoutEffect(() => {
    const panel = detail.current;
    if (!panel) return;
    panel.scrollTop = 0;
    if(companyId&&!compareOpen&&mode==='stored'&&!suppressInitialFocus.current)panel.querySelector<HTMLHeadingElement>('.profile-identity h2')?.focus({preventScroll:true});
    suppressInitialFocus.current=false;
    if (!(companyId || compareOpen || mode==='research') || getComputedStyle(rail.current?.closest('.discover-results') ?? panel).display !== 'none') return;
    const frame = requestAnimationFrame(()=>{
      const top=panel.getBoundingClientRect().top;
      if(top<56 || top>window.innerHeight-120) panel.scrollIntoView({block:'start',behavior:'instant'});
    });
    return ()=>cancelAnimationFrame(frame);
  }, [companyId, compareOpen, mode]);
  function openLive(seed?:string) {
    setCompareOpen(false);setLiveOpened(true);
    if(seed!==undefined)setLiveSeed({text:seed});
    setMode('live');
  }
  function openStored(){
    setMode('stored');
    if(!hasSearch&&!selected)resetSearch(true);
  }
  function openResearch(view:ResearchView='skills', target?:{id:string;name:string},skill?:ResearchSkill, seed?:string) {
    if(view==='live'){openLive(seed);return;}
    if(mode!=='research') researchReturnMode.current=mode;
    taskReturn.current=null;
    researchReturn.current=document.activeElement instanceof HTMLElement?document.activeElement:null;
    setCompareOpen(false);setResearchOpened(true);setResearchView(view);setResearchIntent(old=>({skill,sequence:old.sequence+1}));
    if(view==='recording')setRecordingOpened(true);
    setResearchTarget(target??null);
    setMode('research');
    if(!skill)requestAnimationFrame(()=>composerHeading.current?.focus({preventScroll:true}));
  }
  useEffect(()=>{
    if(!researchLaunch)return;
    if(researchLaunch.mode==='live')openResearch('live',undefined,undefined,researchLaunch.seed);
    else openResearch('skills',researchLaunch.target,researchLaunch.skill);
  },[researchLaunch]);
  function closeResearch() {
    setMode(researchReturnMode.current);
    requestAnimationFrame(()=>{const previous=researchReturn.current;researchReturn.current=null;if(previous?.isConnected&&previous.getClientRects().length)previous.focus({preventScroll:true});else (scopeRowRef.current??modeArea.current)?.querySelector<HTMLButtonElement>('.discover-new-research')?.focus({preventScroll:true});});
  }
  function changeResearchView(next:ResearchView){
    if(next==='live'){openLive();return;}
    if(next!=='skills')taskReturn.current=document.activeElement instanceof HTMLElement?document.activeElement:null;
    setResearchView(next);
    if(next==='recording'){
      setRecordingOpened(true);
      requestAnimationFrame(()=>detail.current?.querySelector<HTMLElement>('[data-recorded-heading]')?.focus());
    }
    if(next==='skills')requestAnimationFrame(()=>{
      const trigger=taskReturn.current;
      (trigger?.isConnected&&trigger.getClientRects().length?trigger:composerHeading.current)?.focus({preventScroll:true});
    });
  }
  function changeResultView(next:ResultView){if(next===resultView)return;setResultView(next);setCompareOpen(false);rankFocus.current=null;if(companyId)navigation.current?.navigateResults(query,offset);if(rail.current)rail.current.scrollTop=0;}
  function changeOutcome(next:Outcome|''){
    if(next===outcome)return;
    setOutcome(next);
    if(companyId)navigation.current?.navigateResults(query,0);
    if(rail.current)rail.current.scrollTop=0;
  }
  function closeCompare(){setCompareOpen(false);requestAnimationFrame(()=>compareTrigger.current?.focus({preventScroll:true}));}
  function openCompany(id: string, ranked = false) {
    setAutoPreviewDossier(false);
    if (rail.current) railScroll.current = rail.current.scrollTop;
    rankFocus.current = ranked ? id : null;
    setCompareOpen(false);setMode('stored');
    navigation.current?.openCompany(id, railScroll.current);
    if(ranked){const url=new URL(window.location.href);url.searchParams.set('section','Opportunity');history.replaceState(history.state,'',url);}
  }
  function navigate(nextQuery: string, nextOffset: number, nextFilters?: Filters, submitted = true) {
    navigation.current?.navigateResults(nextQuery, nextOffset, nextFilters !== undefined, submitted);
    if (nextFilters) saveHistoryFilters(nextFilters);
    setReload(n => n + 1);
  }
  function changeFilters(next: Filters) {
    if(JSON.stringify(next)===JSON.stringify(filters))return;
    setView(current => ({...current, filters: next}));
    setCompareOpen(false);
    if(hasSearch) navigate(query, 0, next);
    else saveHistoryFilters(next);
  }
  function resetSearch(submitted:boolean){
    setDraft('');setCompareOpen(false);setMode('stored');setResultView('businesses');setOutcome('');
    if(!submitted)setSelectionNotice('');
    navigate('',0,undefined,submitted);
    if(!submitted)requestAnimationFrame(()=>searchInput.current?.focus({preventScroll:true}));
  }
  function submitSearch(value:string){
    const trimmed=value.trim();
    if(!trimmed){resetSearch(false);return;}
    setCompareOpen(false);setMode('stored');navigate(trimmed,0);
  }
  function toggle(id: string) {
    const picked = selectedIds.includes(id);
    if (!picked && selectedIds.length >= MAX_COMPARE_SELECTION) {
      setSelectionNotice(`Compare up to ${MAX_COMPARE_SELECTION} stored businesses at a time.`);
      return;
    }
    setSelectionNotice('');
    setView(current => ({...current,
      selected: picked ? current.selected.filter(entry => entry !== id) : [...current.selected, id]}));
  }
  const compareReady = selectedIds.length >= 2;
  const empty = matches && total===0 && !loading && !error;
  const showContext=mode!=='live'&&(selected||compareOpen||mode==='research');
  const researching=mode==='research';
  const showResults=hasSearch&&mode==='stored';
  const split=showResults&&showContext;
  useEffect(()=>{
    if(!split||layoutWidth<=850){drag.current=null;setResizing(false);}
  },[split,layoutWidth]);
  function focusScope(){requestAnimationFrame(()=>scopeRowRef.current?.querySelector<HTMLButtonElement>('button[aria-pressed=true]')?.focus({preventScroll:true}));}
  const scopeRow=<div className="discover-scope-row" ref={scopeRowRef}>
        <div className="discover-scope-tabs" role="group" aria-label="Search scope">
          <button type="button" className="secondary" aria-pressed={mode==='live'} onClick={()=>{openLive();focusScope();}}>Web search</button>
          <button type="button" className="secondary" aria-pressed={mode==='stored'} onClick={()=>{openStored();focusScope();}}>Saved businesses</button>
        </div>
        <div className="discover-toolbar-actions">{preview&&mode==='live'&&<PreviewModelControl/>}{!researching&&askAi}{!researching&&<button type="button" className="secondary discover-new-research" aria-label="New research" aria-expanded={false} onClick={()=>openResearch()}>Research tools</button>}</div>
      </div>;
  return <main className="discover-page discover-v3 discover-v5 discover-omega discover-intent" data-detail-open={mode==='stored'&&(selected||compareOpen)} data-search-mode={mode}>
    <h1 className="discover-sr-only">Discover</h1>
    {mode!=='live'&&<div className="discover-search-area" ref={modeArea}>
      <div className="discover-compact-toolbar">
        <div className="research-stored-controls" hidden={researching}><SearchBox draft={draft} onDraft={setDraft} inputRef={searchInput} preview={Boolean(preview)} ranked={resultView==='ranked'} suggestions={suggestions} onSubmit={submitSearch} onBrowseAll={()=>resetSearch(true)}/>
        {!researching&&<CompactSearchControls key={resultView} filters={filters} facets={facets} onChange={changeFilters} ranked={resultView==='ranked'?{outcome,onOutcome:changeOutcome}:undefined}/>}
        </div>
        {researching&&<div className="research-context"><button type="button" className="secondary research-back" onClick={closeResearch}><Icon name="arrow-left"/>Close research</button>{researchView!=='skills'&&<span>{researchView==='live'?'Live search':'Recorded discovery'}</span>}</div>}
      </div>
      {scopeRow}
      {mode==='stored'&&(activeFilterKeys.length>0||resultView==='ranked'&&outcome)&&<div className="discover-active-filters" aria-label="Active filters">{activeFilterKeys.map(key=><button key={key} type="button" className="secondary" onClick={()=>changeFilters({...filters,[key]:null})} aria-label={'Remove '+key+' filter'}>{key==='website'?(filters.website==='not_discovered'?'Missing website':'Candidate website'):filters[key]} <Icon name="close"/></button>)}{resultView==='ranked'&&outcome&&<button type="button" className="secondary" aria-label="Remove outcome filter" onClick={()=>changeOutcome('')}>{outcomeLabel(outcome)} <Icon name="close"/></button>}<button type="button" className="secondary" onClick={()=>{if(resultView==='ranked')changeOutcome('');changeFilters({...defaultFilters,sort:filters.sort});}}>Clear filters</button></div>}
    </div>}
    {liveOpened&&<div className="discover-live-canvas" hidden={mode!=='live'}><LiveDiscovery unified scopeControls={mode==='live'?scopeRow:undefined} onProviderSettings={preview?undefined:onProviderSettings} seed={liveSeed} preview={Boolean(preview)} exampleResult={livePreview} previewIndustries={rankIndustries} visible={mode==='live'} onPersisted={()=>setReload(n=>n+1)} onBrowseStored={()=>resetSearch(true)} onOpenStored={id=>openCompany(id)}/></div>}
    {mode==='stored'&&!hasSearch&&!showContext&&<div className="discover-arrival-stage">
      <section className="discover-arrival" aria-label="Start discovery">
      <div className="discover-arrival-inner">
        <h2>What are you looking for?</h2>
        {!preview&&<p className="discover-arrival-description">Search businesses already saved in your workspace.</p>}
        <div className="discover-arrival-ideas" aria-label="Example searches">
          {([{label:'Dental clinics',query:'Dental clinic',icon:'health'},{label:'Software',query:'Software',icon:'software'},{label:'Accounting',query:'Accounting',icon:'accounting'}] as const).map(({label,query,icon})=>
            <button key={query} type="button" className="secondary" onClick={()=>{setDraft(query);submitSearch(query);requestAnimationFrame(()=>rail.current?.focus({preventScroll:true}));}}><Icon name={icon}/>{label}</button>)}
        </div>
      </div>
      </section>
      <p className="discover-arrival-more">
        <button type="button" className="secondary" onClick={()=>{resetSearch(true);requestAnimationFrame(()=>rail.current?.focus({preventScroll:true}));}}>Show all stored records</button>

      </p>
    </div>}
    <div ref={panelLayout} className={'workspace discover-workspace'+(showContext?' has-selection':'')+(showResults?' has-search':'')+(resizing?' is-resizing':'')} style={preferredRail===null?undefined:{'--discover-preferred-rail':preferredRail+'px'} as CSSProperties} hidden={mode==='live'||(!hasSearch&&!showContext)}>
      <section id="discover-results-panel" className="results discover-results" aria-label="Business results" hidden={!showResults} aria-busy={resultView==='businesses'&&(loading||(!matches&&!error))}>
        <div className="discover-results-head">
          <div className="section-title">
            <GlidingControl<ResultView> value={resultView} options={resultViews} onChange={changeResultView} label="Result view" className="discover-result-switch"/>
            <button type="button" className="secondary discover-clear-session" onClick={()=>resetSearch(false)} aria-label="Clear search"><Icon name="close"/><span>Clear search</span></button>
          </div>
          {resultView==='businesses'?<>
            <span className="discover-sr-only" role="status">{loading?'Loading businesses':error?'Results unavailable':matches?`${total} matching businesses`:''}</span>
            {companyId&&matches&&!items.some(c=>c.id===companyId)&&<p className="discover-scope">This business is outside the current results.</p>}
            {draft.trim()!==query&&<p className="discover-scope">Search not submitted</p>}
          </>:null}
          <div className="discover-result-caption"><span>{query?`Results for “${query}”`:'All stored records'}</span>{resultView==='businesses'&&matches&&<span>{total} {total===1?'business':'businesses'}</span>}</div>
          {preview&&resultView==='businesses'&&matches&&items.length>0&&<div className="preview-result-actions"><button className="secondary" type="button" disabled>Export</button><span>Example records · download disabled</span></div>}
          {!preview&&resultView==='businesses'&&matches&&items.length>0&&<CompanyResultExport companies={selectedPage.length?selectedPage:items} query={query} selection={selectedPage.length>0}/>}
          {resultView==='businesses'&&selectedIds.length>0&&<div className="discover-selection">
            <span role="status">{selectedIds.length} selected</span><button type="button" className="secondary" onClick={()=>{setView(current=>({...current,selected:[]}));setCompareOpen(false);}}>Clear</button>
            <button type="button" ref={compareTrigger} disabled={!compareReady} title={compareReady?'Compare stored records':'Select at least two businesses'} aria-pressed={compareOpen} aria-label={`Compare selected (${selectedIds.length})`} onClick={()=>{setSelectionNotice('');setMode('stored');setCompareOpen(true);}}>{'Compare'}</button>
          </div>}
          {selectionNotice&&<p className="notice" role="status">{selectionNotice}</p>}
          {resultView==='businesses'&&error&&<div role="alert" className="notice">{error}{matches?' Showing previous results.':''} <button type="button" className="secondary" onClick={()=>setReload(n=>n+1)}>Retry</button></div>}
        </div>
        <div className="discover-rail" ref={rail} tabIndex={0} aria-label={resultView==='ranked'?'Scrollable assessments':'Scrollable business results'}>
          <div hidden={resultView!=='businesses'}>
            {loading&&!matches&&<div className="discover-skeleton" aria-hidden="true">{Array.from({length:4},(_,i)=><div key={i}><Skeleton width="85%" height={10}/><Skeleton width="60%" height={10}/><Skeleton width="45%" height={10}/></div>)}</div>}
            {empty&&<div className="discover-empty discover-no-results"><Icon name="discover"/><h3>No matching businesses</h3><p>Try a broader search, adjust your filters, or find new leads on the web.</p>{activeFilterKeys.length>0&&<button className="secondary" onClick={()=>changeFilters(defaultFilters)}>Clear filters</button>}{!preview&&<button type="button" onClick={()=>openResearch('live',undefined,undefined,query)}>Research this query on the web</button>}</div>}
            <ul className="cards">{items.map(c=><li key={c.id} className="result-row" data-selected={companyId===c.id}>
              <label className="discover-compare-toggle"><input type="checkbox" className="compare-select" checked={selectedIds.includes(c.id)} aria-label={`Select ${name(c)} for comparison`} onChange={()=>toggle(c.id)}/><span className="discover-check-shape" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" focusable="false"><path d="M3.5 8.1l3 3 6-6" pathLength="1" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/></svg></span></label>
              <button className="company-card" ref={button=>{if(button)cards.current.set(c.id,button);else cards.current.delete(c.id);}} aria-pressed={companyId===c.id} onClick={()=>openCompany(c.id)}>
                <BusinessAvatar id={c.id} name={name(c)} industry={c.industry}/><span className="discover-row-content"><strong>{name(c)}</strong><span className="discover-row-meta"><span className="discover-industry">{c.industry??'Industry unknown'}</span><span className="discover-location">{location(c)}</span><span className="discover-resolution" data-resolution={c.website_resolution}>{c.website_resolution==='candidate_unverified'?'Unverified website':website(c)}</span><span className="discover-observation-count" title={identity(c)}>{c.latest_live_source_url?'Live source':c.evidence_count+c.source_observation_count?(c.evidence_count+c.source_observation_count)+' source records':'No source records'}</span>{c.identity_resolution!=='unresolved'&&(!preview||c.identity_resolution==='ambiguous')&&<span className="discover-identity-note">{identity(c)}</span>}</span></span>
              </button>
            </li>)}</ul>
          </div>
          {hasSearch&&resultView==='ranked'&&<div className="discover-ranked"><RankedOpportunities previewItems={rankedMatches} previewIndustries={rankIndustries} query={query} filters={filters} outcome={outcome} selectedId={companyId} compact onBrowse={()=>changeResultView('businesses')} refresh={qualificationRefresh} register={(id,b)=>{if(b)rankCards.current.set(id,b);else rankCards.current.delete(id);}} onOpen={id=>openCompany(id,true)}/></div>}
        </div>
        {resultView==='businesses'&&matches&&total>SEARCH_PAGE_SIZE&&<div className="pagination"><button className="secondary" disabled={offset===0||loading} onClick={()=>navigate(query,offset-SEARCH_PAGE_SIZE)}>Previous</button><span>{offset+1}–{Math.min(offset+SEARCH_PAGE_SIZE,total)} of {total}</span><button className="secondary" disabled={offset+SEARCH_PAGE_SIZE>=total||offset>=MAX_SEARCH_OFFSET||loading} onClick={()=>navigate(query,offset+SEARCH_PAGE_SIZE)}>Next</button></div>}
      </section>
      {showResults&&<div className="discover-splitter" role="separator" tabIndex={split?0:-1} aria-hidden={!split} data-open={split} aria-label="Resize results and business detail" aria-orientation="vertical" aria-controls="discover-results-panel discover-detail-panel"
        aria-valuemin={MIN_RAIL} aria-valuemax={maxRail(layoutWidth)} aria-valuenow={railWidth} aria-valuetext={railWidth+' pixels'} title="Drag to resize · double-click to reset"
        onPointerDown={event=>{
          if(!split||!event.isPrimary||event.button!==0)return;
          const width=rail.current?.closest('.discover-results')?.getBoundingClientRect().width??railWidth;
          drag.current={pointerId:event.pointerId,x:event.clientX,width};
          event.currentTarget.focus({preventScroll:true});
          event.currentTarget.setPointerCapture(event.pointerId);setResizing(true);event.preventDefault();
        }}
        onPointerMove={event=>{const active=drag.current;if(active?.pointerId===event.pointerId)resizeRail(active.width+event.clientX-active.x);}}
        onPointerUp={event=>finishResize(event.pointerId)} onPointerCancel={event=>finishResize(event.pointerId)} onLostPointerCapture={event=>finishResize(event.pointerId)}
        onDoubleClick={()=>setPreferredRail(null)}
        onKeyDown={event=>{
          const step=event.shiftKey?48:16;
          const next=event.key==='ArrowLeft'?railWidth-step:event.key==='ArrowRight'?railWidth+step:event.key==='Home'?MIN_RAIL:event.key==='End'?maxRail(layoutWidth):null;
          if(next!==null){event.preventDefault();resizeRail(next);}
        }}><span aria-hidden="true"/></div>}
      <DossierViewport open={showContext} animate={hasSearch&&layoutWidth>850}>
      <section id="discover-detail-panel" className={`detail discover-detail${mode!=='research'&&!compareOpen&&companyId===null?' is-unselected':''}`} aria-label="Business detail" ref={detail}>
        <div hidden={mode==='research'}>
          {compareOpen?<CompareTable preview={preview} ids={selectedIds} onClose={closeCompare} onOpen={id=>openCompany(id)} onRemove={toggle}/>:
           companyId!==null?<CompanyProfile suppressInitialFocus={autoPreviewDossier} previewAssessment={rankedPreview?.find(v=>v.company_id===companyId)} summary={preview?preview.records.find(c=>c.id===companyId):!error?items.find(c=>c.id===companyId):undefined} assessmentRevision={qualificationRefresh} onResearch={(target,skill)=>openResearch('skills',target,skill)} previewCompany={preview?preview.profiles.find(c=>c.id===companyId)??null:undefined} companyId={companyId} initialSection={section} initialRunId={initialRunId} onClose={()=>navigation.current?.closeCompany()} onQualificationChanged={()=>setQualificationRefresh(n=>n+1)}/>:
           null}
        </div>
        {researchOpened&&<div className="discover-research" hidden={mode!=='research'} onKeyDown={event=>{if(event.key==='Escape'&&!event.defaultPrevented){event.stopPropagation();closeResearch();}}}>
          <div className="section-title discover-composer-heading" hidden={researchView!=='skills'}><h2 tabIndex={-1} ref={composerHeading}>Research tools</h2></div>
          {preview&&researchView==='skills'&&<p className="discover-research-scope">Preview workspace · live discovery unavailable</p>}
          <div hidden={researchView!=='skills'}><SkillLauncher key={researchTarget?.id??'workspace'} companyId={researchTarget?.id??null} companyName={researchTarget?.name} intent={researchIntent} visible={mode==='research'&&researchView==='skills'} preview={preview} onLive={preview?()=>changeResearchView('live'):undefined} onRecorded={()=>changeResearchView('recording')}/></div>
          {recordingOpened&&<div hidden={researchView!=='recording'}><button className="secondary discover-back-research" onClick={()=>changeResearchView('skills')}>All research tasks</button><h3 tabIndex={-1} data-recorded-heading>Recorded discovery</h3><RecordedDiscovery preview={Boolean(preview)} onPersisted={()=>setReload(n=>n+1)}/></div>}

        </div>}
      </section>
      </DossierViewport>
      {hasSearch&&!showContext&&<section className="detail discover-detail discover-standby" aria-label="Selection summary">
        <Icon name="building"/>
        <h2>Select a business</h2>
        <p>{resultView==='ranked'?'View the assessment and supporting evidence.':'View its details and sources, or tick two businesses to compare.'}</p>
      </section>}
    </div>
  </main>;
}
