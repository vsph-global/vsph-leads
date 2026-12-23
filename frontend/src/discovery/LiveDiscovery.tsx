import {useEffect, useRef, useState, type RefObject, type ReactNode} from 'react';
import {BusinessAvatar} from '../ui/BusinessAvatar';
import {Icon} from '../ui/Icon';
import {ThinkingLoader} from '../ui/vendor/affectui/ThinkingLoader';
import {notify} from '../ui/ToastHost';
import {LiveResultExport} from '../review-export/ResultExport';
import {liveStatus, runFailed, LiveSearchError, LiveSearchCancelled, cancelLive, needsProviderSettings, searchLive, saveLive, saveFailed, saveExpired, webUrl, type LiveStatus, type LiveLead, type LiveSearchResult} from './liveApi';

const fields = {location:'Location', website: 'Website', email: 'Email', phone: 'Phone', person: 'Contact', role: 'Role', linkedin: 'LinkedIn', instagram: 'Instagram', size: 'Size'} as const;
type Result = {query:string}&LiveSearchResult;
const resultFilters = ['website','phone','email','linkedin'] as const;
type ResultFilter = typeof resultFilters[number];
type LeadLimit = 10|25|50;
type SearchAttempt={query:string;status:'running'|'failed'|'cancelled'};
type LiveResume = {query:string;limit:LeadLimit;inspectionKey:string|null;result:Result|null;attempt:SearchAttempt|null;sort:'search'|'readiness';filters:ResultFilter[];selected:Set<string>;saved:Set<string>;savedCompanyIds:string[]};
// Resume only after opening provider Settings from this screen. No storage, keys, or automatic requests.
let liveResume:LiveResume|null=null;
export const hasLiveResume=()=>liveResume!==null;

const preflightCheckFailed='Could not check the research service. Retry the connection.';
const providerLabel = (provider:string|null) => provider ? ({groq:'Groq',gemini:'Gemini',openai:'OpenAI',ollama:'Ollama',nvidia:'NVIDIA',openrouter:'OpenRouter'} as Record<string,string>)[provider] ?? provider : null;
function providerDescription(status:LiveStatus|null) {
  const provider=providerLabel(status?.provider??null);
  if(!status?.enabled) {
    switch(status?.reason) {
      case 'model_not_selected': return 'Choose a model in provider settings.';
      case 'credential_unavailable': return 'Add or update your API key in provider settings.';
      case 'local_model_unavailable': return 'Choose an available local model in provider settings.';
      case 'settings_unavailable': return 'Could not read provider settings. Open Settings and try again.';
      case 'local_only': return 'Web search is available only in the local workspace.';
      default: return 'Configure a provider and model to start live discovery.';
    }
  }
  return provider ? 'Provider ready · '+provider : 'Provider configured';
}

const leadKey=(lead:LiveLead)=>lead.lead_id??JSON.stringify([lead.source_url,lead.name]);
const sourceCount=(lead:LiveLead)=>new Set([lead.source_url,...Object.values(lead.field_sources??{}).flat()]).size;
const evidenceLabels = {name:'Business name',source_url:'Source',...fields};

function LeadCard({lead,active,selectable,checked,saved,locked,onToggle,onInspect,preview,industry}: {lead:LiveLead;preview:boolean;industry:string|null;active:boolean;selectable:boolean;checked:boolean;saved:boolean;locked:boolean;onToggle:()=>void;onInspect:(button:HTMLButtonElement)=>void}) {
  return <li className="result-row live-card-row" data-selected={active}>
    {selectable?<label className="discover-compare-toggle"><input className="compare-select" type="checkbox" checked={checked} disabled={saved||locked} aria-label={'Select '+lead.name+' to save'} onChange={onToggle}/><span className="discover-check-shape" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" focusable="false"><path d="M3.5 8.1l3 3 6-6" pathLength="1" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/></svg></span></label>:<span/>}
    <button type="button" className="company-card" aria-pressed={active} onClick={e=>onInspect(e.currentTarget)}>
      <BusinessAvatar id={leadKey(lead)} name={lead.name} industry={industry}/><span className="discover-row-content"><strong>{lead.name}</strong><span className="discover-row-meta"><span>{lead.location||'Location not found'}</span><span className="discover-domain" title={new URL(lead.source_url).hostname}>{preview?'Example directory':`${sourceCount(lead)} ${sourceCount(lead)===1?'source':'sources'}`}</span>{saved&&<span className="live-card-saved">Saved</span>}</span></span>
    </button>
  </li>;
}

function LeadDetails({lead,heading,onBack,preview,industry}: {lead:LiveLead;heading:RefObject<HTMLHeadingElement|null>;onBack:()=>void;preview:boolean;industry:string|null}) {
  const host=new URL(lead.source_url).hostname;
  const details=(Object.keys(fields) as (keyof typeof fields)[]).filter(key=>lead[key]);
  return <section className="live-detail-panel" aria-label="Live business detail">
    <button type="button" className="secondary live-detail-back" onClick={onBack}><Icon name="arrow-left"/>Back to results</button>
    <div className="live-detail-identity"><BusinessAvatar id={leadKey(lead)} name={lead.name} industry={industry} large/><div><h4 ref={heading} tabIndex={-1}>{lead.name}</h4>{lead.location&&<p>{lead.location}</p>}</div></div>
    {preview?<span className="live-source" aria-label={'Example source: '+host+' for '+lead.name}><Icon name="evidence"/>{host}</span>:<a className="live-source" href={lead.source_url} target="_blank" rel="noopener noreferrer" aria-label={'Source: '+host+' for '+lead.name+' (opens in new tab)'}><Icon name="evidence"/>{host}</a>}
    <section className="live-detail-fields" aria-label="Business details"><h5>Business details</h5>{details.length===0?<p>No additional business details were verified.</p>:<dl>{details.map(key=><div key={key}><dt>{fields[key]}</dt><dd>{!preview&&['website','linkedin','instagram'].includes(key)&&webUrl(lead[key])?<a href={lead[key]} target="_blank" rel="noopener noreferrer">{lead[key]}</a>:lead[key]}{!preview&&lead.field_sources?.[key]?.map((url,index)=><a key={url} className="live-field-source" href={url} target="_blank" rel="noopener noreferrer" aria-label={fields[key]+' evidence '+(index+1)+' (opens in new tab)'}>Source {lead.field_sources![key].length>1?index+1:''}</a>)}</dd></div>)}</dl>}</section>
    {!preview&&<details className="live-evidence" key={leadKey(lead)}><summary>Source evidence{lead.evidence?.length?` · ${lead.evidence.length} ${lead.evidence.length===1?'excerpt':'excerpts'}`:''}</summary>
      {lead.evidence?.length?<><p>Excerpts from this search. Saving retains the business details and source links, not these excerpts.</p><ul>{lead.evidence.map((item,index)=><li key={`${item.url}-${item.kind}-${index}`}>
        <div className="live-evidence-meta"><strong>{item.kind==='search_snippet'?'Search snippet':'Fetched page'}</strong><time dateTime={item.observed_at} title={item.observed_at}>{item.observed_at.slice(0,10)}</time></div>
        <a href={item.url} target="_blank" rel="noopener noreferrer" aria-label={`Evidence source ${index+1}: ${new URL(item.url).hostname} (opens in new tab)`}>{item.url}</a>
        <blockquote>{item.excerpt}</blockquote><p className="live-evidence-fields">Source supports: {item.fields.map(field=>evidenceLabels[field]).join(', ')}</p>
      </li>)}</ul></>:<p>No text excerpts were retained for this result. Review the source links above.</p>}
    </details>}
  </section>;
}

export function LiveDiscovery({preview,visible,seed,onPersisted,onBrowseStored,onOpenStored,onProviderSettings,unified=false,scopeControls,exampleResult,previewIndustries}: {preview:boolean;visible:boolean;unified?:boolean;scopeControls?:ReactNode;exampleResult?:Result;previewIndustries?:Record<string,string|null>;seed:{text:string}|null;onPersisted?:()=>void;onBrowseStored?:()=>void;onOpenStored?:(id:string)=>void;onProviderSettings?:()=>void}) {
  const [readiness,setReadiness]=useState<'checking'|'ready'|'error'>('checking');
  const [status,setStatus]=useState<LiveStatus|null>(null);
  const [check,setCheck]=useState(0);
  const [resume]=useState(()=>preview?null:liveResume);
  useEffect(()=>{if(resume===liveResume)liveResume=null;},[resume]);
  const [query,setQuery]=useState(seed?.text??exampleResult?.query??resume?.query??'');
  const [limit,setLimit]=useState<LeadLimit>(resume?.limit??25);
  const [inspectionKey,setInspectionKey]=useState<string|null>(resume?.inspectionKey??null);
  const [running,setRunning]=useState(false);
  const [cancelState,setCancelState]=useState<'idle'|'requesting'|'acknowledged'|'finished'>('idle');
  const [cancelError,setCancelError]=useState('');
  const [searchNotice,setSearchNotice]=useState('');
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState('');
  const [saveError,setSaveError]=useState('');
  const [result,setResult]=useState<Result|null>(preview?exampleResult??null:resume?.result??null);
  const [attempt,setAttempt]=useState<SearchAttempt|null>(resume?.attempt??null);
  const [sort,setSort]=useState<'search'|'readiness'>(resume?.sort??'search');
  const [filters,setFilters]=useState<ResultFilter[]>(resume?.filters??[]);
  const [selected,setSelected]=useState<Set<string>>(preview?new Set(exampleResult?.leads.flatMap(lead=>lead.lead_id?[lead.lead_id]:[])??[]):resume?.selected??new Set());
  const [saved,setSaved]=useState<Set<string>>(resume?.saved??new Set());
  const [savedCompanyIds,setSavedCompanyIds]=useState<string[]>(resume?.savedCompanyIds??[]);
  const pending=useRef<AbortController|null>(null);
  const activeRequest=useRef<string|null>(null);
  const cancelPending=useRef<AbortController|null>(null);
  const heading=useRef<HTMLHeadingElement>(null);
  const lastSeed=useRef(seed);
  const detailHeading=useRef<HTMLHeadingElement>(null);
  const lastCard=useRef<HTMLButtonElement|null>(null);
  const resumeSnapshot=useRef<LiveResume|null>(null);
  resumeSnapshot.current=visible&&!preview&&!running&&!saving?{query,limit,inspectionKey,result,attempt,sort,filters,selected,saved,savedCompanyIds}:null;
  useEffect(()=>()=>{
    // The normal workspace Settings navigation also preserves a completed result/draft.
    const view=new URL(window.location.href).searchParams.get('view');
    if((view==='settings'||view==='operations')&&resumeSnapshot.current)liveResume=resumeSnapshot.current;
  },[]);
  function openSettings(){
    if(!onProviderSettings)return;
    liveResume={query,limit,inspectionKey,result,attempt,sort,filters,selected,saved,savedCompanyIds};onProviderSettings();
  }

  useEffect(()=>{
    if(seed && seed!==lastSeed.current){setQuery(seed.text);setError('');}
    lastSeed.current=seed;
  },[seed]);
  useEffect(()=>{if(visible&&!unified)heading.current?.focus({preventScroll:true});},[visible,unified]);
  useEffect(()=>{
    if(!visible||preview)return;
    const controller=new AbortController();
    setReadiness('checking');
    liveStatus(controller.signal).then(next=>{
      if(!controller.signal.aborted){setStatus(next);setReadiness('ready');if(next.enabled)setError(previous=>previous===providerDescription(status)||previous===preflightCheckFailed?'':previous);}
    }).catch(()=>{if(!controller.signal.aborted){setStatus(null);setReadiness('error');}});
    return ()=>controller.abort();
  },[preview,visible,check]);
  useEffect(()=>()=>{activeRequest.current=null;pending.current?.abort();},[]);

  const term=query.trim();
  const previousResults=Boolean(result&&(attempt||term!==result.query));
  const previousReason=attempt?attempt.status==='running'?`Searching for “${attempt.query}”.`:attempt.status==='failed'?`Search for “${attempt.query}” did not finish.`:`Search for “${attempt.query}” was cancelled.`:'Your search query has changed.';
  const canSubmit=!preview&&readiness!=='checking'&&!running&&!saving&&term.length>=3&&term.length<=240;
  const providerFailed=Boolean(status?.enabled&&needsProviderSettings(error));
  const showSetup=preview||!status?.enabled||readiness==='error'||providerFailed;
  // This is available-information coverage only, not inferred demand or conversion likelihood.
  const availableDetails=(lead:LiveLead)=>Number(Boolean(lead.website))+Number(Boolean(lead.location))+Number(Boolean(lead.email||lead.phone))+Number(Boolean(lead.person||lead.role))+Number(Boolean(lead.linkedin||lead.instagram));
  const filteredLeads=(result?.leads??[]).filter(lead=>filters.every(key=>Boolean(lead[key]?.trim()&&lead.field_sources?.[key]?.length)));
  const visibleLeads=sort==='readiness'?[...filteredLeads].sort((a,b)=>availableDetails(b)-availableDetails(a)||a.name.localeCompare(b.name)):filteredLeads;
  const candidates=(result?.runId||preview)?visibleLeads.flatMap(lead=>lead.lead_id?[lead.lead_id]:[]):[];
  const unsaved=candidates.filter(id=>!saved.has(id));
  const selectedIds=unsaved.filter(id=>selected.has(id));
  const selectedForExport=visibleLeads.filter(lead=>lead.lead_id&&selected.has(lead.lead_id));
  const inspected=visibleLeads.find(lead=>leadKey(lead)===inspectionKey)??visibleLeads[0];
  const explicitlyInspected=Boolean(inspected&&leadKey(inspected)===inspectionKey);
  function inspect(lead:LiveLead,button:HTMLButtonElement){lastCard.current=button;setInspectionKey(leadKey(lead));requestAnimationFrame(()=>detailHeading.current?.focus({preventScroll:true}));}
  function closeDetail(){setInspectionKey(null);requestAnimationFrame(()=>lastCard.current?.focus({preventScroll:true}));}

  async function run() {
    if(!canSubmit||pending.current)return;
    if(readiness!=='ready'||!status?.enabled){setAttempt({query:term,status:'failed'});setError(readiness==='error'?preflightCheckFailed:providerDescription(status));return;}
    const controller=new AbortController();
    pending.current=controller;
    const requestId=crypto.randomUUID();activeRequest.current=requestId;
    setAttempt({query:term,status:'running'});setRunning(true);setError('');setSearchNotice('');setCancelError('');setCancelState('idle');
    try{
      const response=await searchLive(term,controller.signal,limit,requestId);
      if(!controller.signal.aborted){
        setResult({query:term,...response,requestedCount:response.requestedCount??limit,provider:response.provider??status?.provider??null,model:response.model??status?.model??null});
        setAttempt(null);
        setInspectionKey(null);
        setSelected(new Set(response.leads.flatMap(lead=>lead.lead_id?[lead.lead_id]:[])));
        setSaved(new Set());setSavedCompanyIds([]);setSaveError('');
      }
    }catch(reason){
      if(!controller.signal.aborted){if(reason instanceof LiveSearchCancelled){setAttempt({query:term,status:'cancelled'});setSearchNotice(result?'Search cancelled. Previous results are still available.':'Search cancelled.');}else{setAttempt({query:term,status:'failed'});setError(reason instanceof LiveSearchError?reason.message:runFailed);}}
    }finally{
      activeRequest.current=null;cancelPending.current?.abort();cancelPending.current=null;
      if(!controller.signal.aborted){setRunning(false);setCancelState('idle');setCancelError('');}
      pending.current=null;
    }
  }

  async function cancelSearch(){
    const requestId=activeRequest.current;
    if(!requestId||!running||cancelState!=='idle'||cancelPending.current)return;
    const controller=new AbortController();cancelPending.current=controller;
    setCancelState('requesting');setCancelError('');
    try{
      const response=await cancelLive(requestId,controller.signal);
      if(activeRequest.current===requestId&&!controller.signal.aborted)setCancelState(response==='finished'?'finished':'acknowledged');
    }catch{
      if(activeRequest.current===requestId&&!controller.signal.aborted){setCancelState('idle');setCancelError('Could not request cancellation. Try again.');}
    }finally{if(cancelPending.current===controller)cancelPending.current=null;}
  }

  function toggle(id:string) {
    setSelected(current=>{const next=new Set(current);if(next.has(id))next.delete(id);else next.add(id);return next;});
  }
  async function saveSelected() {
    if(!result?.runId||!selectedIds.length||running||saving||pending.current)return;
    const controller=new AbortController();pending.current=controller;
    const ids=[...selectedIds];
    setSaveError('');setSaving(true);
    try{
      const response=await saveLive(result.runId,ids,controller.signal);
      if(!controller.signal.aborted){
        setSaved(old=>new Set([...old,...ids]));
        setSavedCompanyIds(old=>[...new Set([...old,...response.companyIds])]);
        onPersisted?.();
        notify({title:response.saved===1?'Business saved':response.saved+' businesses saved',detail:'Available in stored businesses.',tone:'success'});
      }
    }catch(reason){
      if(!controller.signal.aborted)setSaveError(reason instanceof Error&&reason.message===saveExpired?saveExpired:saveFailed);
    }finally{
      if(!controller.signal.aborted)setSaving(false);
      pending.current=null;
    }
  }

  return <section className={unified?"search-panel live-discovery unified-live":"search-panel live-discovery"} aria-label="Live discovery" data-preview={preview}>
    <h2 className={unified?"discover-sr-only":undefined} tabIndex={-1} ref={heading}>Live discovery</h2>
    {!unified&&<p className="live-help">Find businesses on the web, then save or export the results.</p>}
    <div className={unified&&visible?"discover-search-area live-search-header":"live-search-header"}>
    <form className="live-search-form" onSubmit={e=>{e.preventDefault();void run();}}>
      <label className={unified?"discover-sr-only":undefined} htmlFor="live-discovery-query">Research query</label>
      <div className="search-row"><input id="live-discovery-query" autoComplete="off" name="query" placeholder="Dental clinics in Mumbai…"
        aria-describedby={showSetup?'live-connection':undefined} minLength={3} maxLength={240} value={query} disabled={running||saving} onChange={e=>{setQuery(e.target.value);setError('');}}/>
        <label className="live-count-control"><span className="discover-sr-only">Target number of leads</span><select aria-label="Target number of leads" value={limit} disabled={running||saving} onChange={event=>setLimit(Number(event.target.value) as LeadLimit)}>{([10,25,50] as const).map(count=><option key={count} value={count}>{count} leads</option>)}</select></label>
        {running?<button type="button" onClick={()=>void cancelSearch()} disabled={cancelState!=='idle'}>{cancelState==='idle'?'Cancel search':cancelState==='finished'?'Finishing…':'Cancelling…'}</button>:<button type="submit" disabled={!canSubmit}>Find leads</button>}</div>
    </form>
    {scopeControls}
      {unified&&<div className="live-filter-chips" role="group" aria-label="Filter results"><span>Show leads with</span>{resultFilters.map(key=><button key={key} type="button" className="secondary" aria-pressed={filters.includes(key)} disabled={running||saving} onClick={()=>setFilters(old=>old.includes(key)?old.filter(value=>value!==key):[...old,key])}>{fields[key]}</button>)}{filters.length>0&&<button type="button" className="secondary live-clear-filters" disabled={running||saving} onClick={()=>setFilters([])}>Clear filters</button>}</div>}
    </div>
    {showSetup&&<div className="live-provider-row">
      <p id="live-connection" className="live-connection" role="status">{preview?exampleResult?'Fictional example results. Live search is disabled.':'Live discovery is unavailable in preview.':readiness==='checking'?'Checking live discovery…':readiness==='error'?'Could not check the local research service.':providerFailed?'Check provider settings or retry the search.':providerDescription(status)}</p>
      {!preview&&onProviderSettings&&<button type="button" className="secondary live-retry" disabled={running||saving} onClick={openSettings}>Open provider settings</button>}
      {!preview&&readiness==='error'&&<button type="button" className="secondary live-retry" onClick={()=>setCheck(v=>v+1)}>Retry connection</button>}
      {!preview&&readiness==='ready'&&!status?.enabled&&<button type="button" className="secondary live-retry" onClick={()=>setCheck(v=>v+1)}>Retry connection</button>}
    </div>}
    {running&&<div className="live-progress"><ThinkingLoader phases={[cancelState==='acknowledged'?'Stopping after the current request…':cancelState==='finished'?'Finishing search…':'Searching public sources…']} phase={0} variant="plain"/>{result&&<p>Previous results remain available.</p>}</div>}
    {cancelError&&<p role="alert" className="live-error">{cancelError}</p>}
    {searchNotice&&<p role="status" className="live-target-note">{searchNotice}</p>}
    {error&&<p role="alert" className="live-error">{error}</p>}
    {unified&&!result&&!running&&!error&&<div className="live-empty-state"><Icon name="discover"/><h3>Find businesses on the web</h3><p>Describe which businesses, hiring needs, or other leads you’re looking for. Add a location if relevant, then review the sources.</p></div>}
    {result&&<div className="live-results">
      {previousResults&&<div role="status" aria-label="Previous results" className="live-prior-banner"><strong>Previous results</strong><p>{previousReason} Showing the earlier search for “{result.query}”. Save and export apply only to these earlier results.</p></div>}
      <div className="live-results-heading"><h3>Results for “{result.query}”</h3>{result.provider&&<small title={result.model??undefined}>Via {providerLabel(result.provider)}</small>}</div>
      <p role="status">{preview?`${result.leads.length} fictional example ${result.leads.length===1?'business':'businesses'}${filters.length?' · '+visibleLeads.length+' match your filters':''}.`:result.leads.length===0?'No matching leads were verified in this run. Try different keywords or more specific requirements.':<>
        {result.requestedCount!==null&&result.leads.length<result.requestedCount
          ?result.leads.length+' of '+result.requestedCount+' requested leads verified.'
          :result.leads.length+(result.leads.length===1?' verified lead.':' verified leads.')}
        {filters.length>0&&' '+visibleLeads.length+' match your filters.'}
      </>}</p>
      {!preview&&result.requestedCount!==null&&result.leads.length<result.requestedCount&&result.metrics&&<details className="live-partial-info"><summary>Why fewer leads?</summary><p>{[
        result.metrics.proposedCount!==null?result.metrics.proposedCount+' proposed by the model':null,
        result.metrics.verifiedCount!==null?result.metrics.verifiedCount+' supported by sources':null,
        result.metrics.rejectedCount!==null?result.metrics.rejectedCount+' excluded':null,
        result.metrics.searchCalls!==null?result.metrics.searchCalls+' public '+(result.metrics.searchCalls===1?'search':'searches'):null,
      ].filter(Boolean).join(' · ')}</p>{result.metrics.stopReason==='model_finished'&&<p>The model finished this run before reaching the requested count. More businesses may exist.</p>}<p>Website and contact details are optional. A business still needs source evidence for its identity.</p></details>}

      {result.leads.length>0&&!visibleLeads.length&&<p className="live-sort-help">No leads match these filters. Remove a filter to see more results.</p>}
        {saved.size>0&&<div className="live-saved-notice"><span>{saved.size} {saved.size===1?'lead saved':'leads saved'} to stored businesses.</span>{savedCompanyIds.length===1&&onOpenStored&&<button type="button" className="secondary" onClick={()=>onOpenStored(savedCompanyIds[0])}>Open saved business</button>}{onBrowseStored&&<button type="button" className="secondary" onClick={onBrowseStored}>Browse stored businesses</button>}</div>}
      {visibleLeads.length>0&&<>
        <div className="live-result-actions">
          <label className="live-sort">Order by <select value={sort} onChange={e=>setSort(e.target.value==='readiness'?'readiness':'search')}><option value="search">Search order</option><option value="readiness">Most details first</option></select></label>
          {unsaved.length>0&&<><label className="live-select-all"><input type="checkbox" aria-label="Select all visible unsaved leads" checked={selectedIds.length===unsaved.length} disabled={saving||running} onChange={e=>{const checked=e.target.checked;setSelected(old=>{const next=new Set(old);for(const id of unsaved)checked?next.add(id):next.delete(id);return next;});}}/>Select all</label><button type="button" disabled={preview||saving||running||!selectedIds.length} onClick={()=>void saveSelected()}>{saving?'Saving…':'Save selected ('+selectedIds.length+')'}</button></>}
          {preview?<div className="preview-result-actions"><button type="button" className="secondary" disabled>Export</button><span>Example results · saving and download disabled</span></div>:<LiveResultExport leads={selectedForExport.length?selectedForExport:visibleLeads} query={result.query} selection={selectedForExport.length>0}/>}
        </div>
        {saveError&&<p role="alert" className="live-error">{saveError}</p>}
        <div className="live-results-layout" data-inspected={explicitlyInspected}>
          <section className="live-card-panel" aria-label="Web search results"><div className="live-card-panel-head"><strong>Businesses</strong></div><div className="discover-rail live-card-rail" tabIndex={0} aria-label="Scrollable web results"><ul className="cards live-result-cards">{visibleLeads.map(lead=><LeadCard key={leadKey(lead)} lead={lead} preview={preview} industry={previewIndustries?.[leadKey(lead)]??null} active={inspected===lead} selectable={Boolean((preview||result.runId)&&lead.lead_id)} checked={Boolean(lead.lead_id&&(selected.has(lead.lead_id)||saved.has(lead.lead_id)))} saved={Boolean(lead.lead_id&&saved.has(lead.lead_id))} locked={saving||running} onToggle={()=>{if(lead.lead_id&&!saving&&!running)toggle(lead.lead_id);}} onInspect={button=>inspect(lead,button)}/>)}</ul></div></section>
          {inspected&&<LeadDetails lead={inspected} heading={detailHeading} onBack={closeDetail} preview={preview} industry={previewIndustries?.[leadKey(inspected)]??null}/>}
        </div>
      </>}

    </div>}
  </section>;
}
