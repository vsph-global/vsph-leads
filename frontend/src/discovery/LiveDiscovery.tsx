import {useEffect, useRef, useState} from 'react';
import {Icon} from '../ui/Icon';
import {ThinkingLoader} from '../ui/vendor/affectui/ThinkingLoader';
import {notify} from '../ui/ToastHost';
import {LiveResultExport} from '../review-export/ResultExport';
import {busy, liveStatus, rateLimited, runFailed, searchUnavailable, searchLive, setupRequired, saveLive, saveFailed, saveExpired, webUrl, type LiveStatus, type LiveLead, type LiveSearchResult} from './liveApi';

const fields = {location:'Location', website: 'Website', email: 'Email', phone: 'Phone', person: 'Contact', role: 'Role', linkedin: 'LinkedIn', instagram: 'Instagram', size: 'Size'} as const;
type Result = {query:string}&LiveSearchResult;
const resultFilters = ['website','phone','email','linkedin'] as const;
type ResultFilter = typeof resultFilters[number];
type LiveResume = {query:string;result:Result|null;sort:'search'|'readiness';filters:ResultFilter[];selected:Set<string>;saved:Set<string>;savedCompanyIds:string[]};
// Resume only after opening provider Settings from this screen. No storage, keys, or automatic requests.
let liveResume:LiveResume|null=null;
export const hasLiveResume=()=>liveResume!==null;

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

function LeadRow({lead,selectable,checked,saved,locked,onToggle}: {lead:LiveLead;selectable:boolean;checked:boolean;saved:boolean;locked:boolean;onToggle:()=>void}) {
  const host = new URL(lead.source_url).hostname;
  const details = (Object.keys(fields) as (keyof typeof fields)[]).filter(key => lead[key]);
  return <li className={selectable?'live-selectable':''}>
    {!!selectable && <input className="live-lead-select" type="checkbox" checked={checked} disabled={saved||locked} aria-label={'Select '+lead.name+' to save'} onChange={onToggle}/>}
    <div className="live-lead-identity"><h4><span>{lead.name}</span>{saved&&<small className="live-saved-label">Saved</small>}</h4>{lead.location && <p>{lead.location}</p>}</div>
    <a className="live-source" href={lead.source_url} target="_blank" rel="noopener noreferrer" aria-label={'Source: '+host+' for '+lead.name+' (opens in new tab)'}><Icon name="evidence"/>{host}</a>
    {details.length>0 && <details className="live-lead-more"><summary>Business details</summary><dl>{details.map(key=><div key={key}><dt>{fields[key]}</dt><dd>{['website','linkedin','instagram'].includes(key)&&webUrl(lead[key])?<a href={lead[key]} target="_blank" rel="noopener noreferrer">{lead[key]}</a>:lead[key]}{lead.field_sources?.[key]?.map((url,index)=><a key={url} className="live-field-source" href={url} target="_blank" rel="noopener noreferrer" aria-label={fields[key]+' evidence '+(index+1)+' (opens in new tab)'}>Source {lead.field_sources![key].length>1?index+1:''}</a>)}</dd></div>)}</dl></details>}
  </li>;
}

export function LiveDiscovery({preview,visible,seed,onPersisted,onBrowseStored,onOpenStored,onProviderSettings,unified=false}: {preview:boolean;visible:boolean;unified?:boolean;seed:{text:string}|null;onPersisted?:()=>void;onBrowseStored?:()=>void;onOpenStored?:(id:string)=>void;onProviderSettings?:()=>void}) {
  const [readiness,setReadiness]=useState<'checking'|'ready'|'error'>('checking');
  const [status,setStatus]=useState<LiveStatus|null>(null);
  const [check,setCheck]=useState(0);
  const [resume]=useState(()=>preview?null:liveResume);
  useEffect(()=>{if(resume===liveResume)liveResume=null;},[resume]);
  const [query,setQuery]=useState(seed?.text??resume?.query??'');
  const [running,setRunning]=useState(false);
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState('');
  const [saveError,setSaveError]=useState('');
  const [result,setResult]=useState<Result|null>(resume?.result??null);
  const [sort,setSort]=useState<'search'|'readiness'>(resume?.sort??'search');
  const [filters,setFilters]=useState<ResultFilter[]>(resume?.filters??[]);
  const [selected,setSelected]=useState<Set<string>>(resume?.selected??new Set());
  const [saved,setSaved]=useState<Set<string>>(resume?.saved??new Set());
  const [savedCompanyIds,setSavedCompanyIds]=useState<string[]>(resume?.savedCompanyIds??[]);
  const pending=useRef<AbortController|null>(null);
  const heading=useRef<HTMLHeadingElement>(null);
  const lastSeed=useRef(seed);
  const resumeSnapshot=useRef<LiveResume|null>(null);
  resumeSnapshot.current=visible&&!preview&&!running&&!saving?{query,result,sort,filters,selected,saved,savedCompanyIds}:null;
  useEffect(()=>()=>{
    // The normal workspace Settings navigation also preserves a completed result/draft.
    const view=new URL(window.location.href).searchParams.get('view');
    if((view==='settings'||view==='operations')&&resumeSnapshot.current)liveResume=resumeSnapshot.current;
  },[]);
  function openSettings(){
    if(!onProviderSettings)return;
    liveResume={query,result,sort,filters,selected,saved,savedCompanyIds};onProviderSettings();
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
      if(!controller.signal.aborted){setStatus(next);setReadiness('ready');}
    }).catch(()=>{if(!controller.signal.aborted){setStatus(null);setReadiness('error');}});
    return ()=>controller.abort();
  },[preview,visible,check]);
  useEffect(()=>()=>pending.current?.abort(),[]);

  const term=query.trim();
  const canSubmit=!preview&&readiness!=='checking'&&!running&&!saving&&term.length>=3&&term.length<=240;
  const showSetup=preview||!status?.enabled||readiness==='error'||error===setupRequired||error===runFailed;
  const providerFailed=Boolean(status?.enabled&&(error===setupRequired||error===runFailed));
  // This is available-information coverage only, not inferred demand or conversion likelihood.
  const availableDetails=(lead:LiveLead)=>Number(Boolean(lead.website))+Number(Boolean(lead.location))+Number(Boolean(lead.email||lead.phone))+Number(Boolean(lead.person||lead.role))+Number(Boolean(lead.linkedin||lead.instagram));
  const filteredLeads=(result?.leads??[]).filter(lead=>filters.every(key=>Boolean(lead[key]?.trim()&&lead.field_sources?.[key]?.length)));
  const visibleLeads=sort==='readiness'?[...filteredLeads].sort((a,b)=>availableDetails(b)-availableDetails(a)||a.name.localeCompare(b.name)):filteredLeads;
  const candidates=result?.runId?visibleLeads.flatMap(lead=>lead.lead_id?[lead.lead_id]:[]):[];
  const unsaved=candidates.filter(id=>!saved.has(id));
  const selectedIds=unsaved.filter(id=>selected.has(id));
  const selectedForExport=visibleLeads.filter(lead=>lead.lead_id&&selected.has(lead.lead_id));

  async function run() {
    if(!canSubmit||pending.current)return;
    if(readiness!=='ready'||!status?.enabled){setError(readiness==='error'?'Could not check the research service. Retry the connection.':providerDescription(status));return;}
    const controller=new AbortController();
    pending.current=controller;
    setRunning(true);setError('');
    try{
      const response=await searchLive(term,controller.signal);
      if(!controller.signal.aborted){
        setResult({query:term,...response,provider:response.provider??status?.provider??null,model:response.model??status?.model??null});
        setSelected(new Set(response.leads.flatMap(lead=>lead.lead_id?[lead.lead_id]:[])));
        setSaved(new Set());setSavedCompanyIds([]);setSaveError('');
      }
    }catch(reason){
      if(!controller.signal.aborted)setError(reason instanceof Error&&[rateLimited,busy,setupRequired,searchUnavailable].includes(reason.message)?reason.message:runFailed);
    }finally{
      if(!controller.signal.aborted)setRunning(false);
      pending.current=null;
    }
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

  return <section className={unified?"search-panel live-discovery unified-live":"search-panel live-discovery"} aria-label="Live discovery">
    <h2 className={unified?"discover-sr-only":undefined} tabIndex={-1} ref={heading}>Live discovery</h2>
    {!unified&&<p className="live-help">Find businesses on the web, then save or export the results.</p>}
    <form className="live-search-form" onSubmit={e=>{e.preventDefault();void run();}}>
      <label className={unified?"discover-sr-only":undefined} htmlFor="live-discovery-query">Research query</label>
      <div className="search-row"><input id="live-discovery-query" autoComplete="off" name="query" placeholder="Dental clinics in Mumbai…"
        aria-describedby={showSetup?'live-connection':undefined} minLength={3} maxLength={240} value={query} disabled={running||saving} onChange={e=>{setQuery(e.target.value);setError('');}}/>
        <button type="submit" disabled={!canSubmit}>{running?'Searching…':'Find leads'}</button></div>
      {unified&&<div className="live-filter-chips" role="group" aria-label="Filter results"><span>Show leads with</span>{resultFilters.map(key=><button key={key} type="button" className="secondary" aria-pressed={filters.includes(key)} disabled={running||saving} onClick={()=>setFilters(old=>old.includes(key)?old.filter(value=>value!==key):[...old,key])}>{fields[key]}</button>)}{filters.length>0&&<button type="button" className="secondary live-clear-filters" disabled={running||saving} onClick={()=>setFilters([])}>Clear filters</button>}</div>}
    </form>
    {showSetup&&<div className="live-provider-row">
      <p id="live-connection" className="live-connection" role="status">{preview?'Live discovery is unavailable in preview.':readiness==='checking'?'Checking live discovery…':readiness==='error'?'Could not check the local research service.':providerFailed?'Check provider settings or retry the search.':providerDescription(status)}</p>
      {!preview&&onProviderSettings&&<button type="button" className="secondary live-retry" disabled={running||saving} onClick={openSettings}>Open provider settings</button>}
      {!preview&&readiness==='error'&&<button type="button" className="secondary live-retry" onClick={()=>setCheck(v=>v+1)}>Retry connection</button>}
      {!preview&&readiness==='ready'&&!status?.enabled&&<button type="button" className="secondary live-retry" onClick={()=>setCheck(v=>v+1)}>Retry connection</button>}
    </div>}
    {running&&<div className="live-progress"><ThinkingLoader phases={['Searching public sources…']} phase={0} variant="plain"/>{result&&<p>Previous results remain available.</p>}</div>}
    {error&&<p role="alert" className="live-error">{error}</p>}
    {unified&&!result&&!running&&!error&&<div className="live-empty-state"><Icon name="discover"/><h3>Find businesses on the web</h3><p>Enter an industry or business type and a location. Review sources, then save or export the leads you need.</p></div>}
    {result&&<div className="live-results">
      <div className="live-results-heading"><h3>Results for “{result.query}”</h3>{result.provider&&<small title={result.model??undefined}>Via {providerLabel(result.provider)}</small>}</div>
      <p role="status">{result.leads.length?filters.length?visibleLeads.length+' of '+result.leads.length+' leads shown':result.leads.length+(result.leads.length===1?' lead with source evidence':' leads with source evidence'):'No leads with source evidence found. Try a broader location or industry.'}</p>
      {result.leads.length>0&&!visibleLeads.length&&<p className="live-sort-help">No leads match these filters. Remove a filter to see more results.</p>}
      {visibleLeads.length>0&&<>
        <div className="live-result-actions">
          <label className="live-sort" title="Research readiness orders by available website, location, contact, role and social details; not estimated sales potential.">Order by <select value={sort} onChange={e=>setSort(e.target.value==='readiness'?'readiness':'search')}><option value="search">Search order</option><option value="readiness">Research readiness</option></select></label>
          {unsaved.length>0&&<><label className="live-select-all"><input type="checkbox" checked={selectedIds.length===unsaved.length} disabled={saving||running} onChange={e=>{const checked=e.target.checked;setSelected(old=>{const next=new Set(old);for(const id of unsaved)checked?next.add(id):next.delete(id);return next;});}}/>Select all visible unsaved</label><button type="button" disabled={saving||running||!selectedIds.length} onClick={()=>void saveSelected()}>{saving?'Saving…':'Save selected ('+selectedIds.length+')'}</button></>}
          <LiveResultExport leads={selectedForExport.length?selectedForExport:visibleLeads} query={result.query} selection={selectedForExport.length>0}/>
        </div>
        {saveError&&<p role="alert" className="live-error">{saveError}</p>}
        {sort==='readiness'&&<p className="live-sort-help">More available business details first; not a sales score.</p>}
        <ul className="live-lead-list">{visibleLeads.map((lead,index)=><LeadRow key={lead.lead_id??lead.source_url+'/'+index} lead={lead} selectable={Boolean(result.runId&&lead.lead_id)} checked={Boolean(lead.lead_id&&(selected.has(lead.lead_id)||saved.has(lead.lead_id)))} saved={Boolean(lead.lead_id&&saved.has(lead.lead_id))} locked={saving||running} onToggle={()=>{if(lead.lead_id&&!saving&&!running)toggle(lead.lead_id);}}/>)}</ul>
      </>}
        {saved.size>0&&<div className="live-saved-notice"><span>{saved.size} {saved.size===1?'lead saved':'leads saved'} to stored businesses.</span>{savedCompanyIds.length===1&&onOpenStored&&<button type="button" className="secondary" onClick={()=>onOpenStored(savedCompanyIds[0])}>Open saved business</button>}{onBrowseStored&&<button type="button" className="secondary" onClick={onBrowseStored}>Browse stored businesses</button>}</div>}
    </div>}
  </section>;
}
