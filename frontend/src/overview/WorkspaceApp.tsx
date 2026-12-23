import {useEffect, useRef, useState} from 'react';
import {Discover} from '../discovery/Discover';
import {Overview, type OverviewNavigation} from './Overview';
import {KnowledgeSection} from '../knowledge-versioning/KnowledgeSection';
import {AssistantDrawer} from '../features/assistant/AssistantDrawer';
import {AskAiButton} from '../features/assistant/AskAiButton';
import {OperationsSection} from '../features/operations/OperationsSection';
import type {ResearchSkill} from '../company-profile/intelligence';
import './overview.css';
import {makePreviewData, previewScenario} from './previewData';
import {Icon} from '../ui/Icon';
import {makeDiscoverPreview} from '../discovery/previewData';
import {readWorkspace,workspaceUrl} from '../company-profile/profile';
import {installHistoryEvents,subscribeNavigation} from './historyEvents';

type Surface='overview'|'discover'|'knowledge'|'operations';
const destinations: {id: Surface; label: string}[] = [
  {id:'overview',label:'Overview'},
  {id:'discover',label:'Discover'},
  {id:'knowledge',label:'Knowledge'},
  {id:'operations',label:'Settings'},
];
const view = ():Surface => {
  const params=new URL(window.location.href).searchParams;
  const value=params.get('view');
  if(value==='settings')return 'operations';
  if(value==='overview'||value==='discover'||value==='knowledge'||value==='operations')return value;
  // The assistant is a global drawer now; an old bookmarked view falls back to Overview.
  if(value==='assistant'||value==='campaigns')return 'overview';
  // Preserve bookmarked legacy Discover URLs while making a fresh visit Overview.
  return ['q','offset','company','section','run'].some(key=>params.has(key))?'discover':'overview';
};
export function WorkspaceApp() {
  const [scenario] = useState(()=>previewScenario(new URL(window.location.href).searchParams.get('scenario')));
  const [discoverPreview] = useState(()=>window.location.pathname.replace(/\/$/,'')==='/preview' && new URL(window.location.href).searchParams.get('view')==='discover' ? makeDiscoverPreview(new URL(window.location.href).searchParams.get('scenario')) : undefined);
  const [previewData] = useState(()=>window.location.pathname.replace(/\/$/,'')==='/preview'&&!discoverPreview?makePreviewData(scenario):undefined);
  const [previewSelection,setPreviewSelection] = useState<string|null>(null);
  const [sidebarCollapsed,setSidebarCollapsed] = useState(()=>{
    try {return window.localStorage.getItem('vsph.sidebar.collapsed')==='true';}
    catch {return false;}
  });
  useEffect(()=>{
    try {window.localStorage.setItem('vsph.sidebar.collapsed',String(sidebarCollapsed));}
    catch { /* Navigation still works if storage is unavailable. */ }
  },[sidebarCollapsed]);
  const [surface, setSurface] = useState<Surface>(()=>discoverPreview?'discover':previewData?'overview':view());
  const [askOpen,setAskOpen]=useState(()=>!previewData&&!discoverPreview&&new URL(window.location.href).searchParams.get('view')==='assistant');
  const triggerRef=useRef<HTMLButtonElement|null>(null);
  const [selectedCompanyId,setSelectedCompanyId]=useState<string|null>(()=>{
    const value=new URL(window.location.href).searchParams.get('company');
    return value&&/^[A-Za-z0-9_-]{1,80}$/.test(value)?value:null;
  });
  useEffect(()=>{
    installHistoryEvents();
    const read=()=>{
      const value=new URL(window.location.href).searchParams.get('company');
      setSelectedCompanyId(value&&/^[A-Za-z0-9_-]{1,80}$/.test(value)?value:null);
    };
    read();
    return subscribeNavigation(read);
  },[]);
  const [compareOpen, setCompareOpen] = useState(false);
  const [researchLaunch,setResearchLaunch]=useState<{mode:'skills';target:{id:string;name:string};skill:ResearchSkill}>();
  const nav = useRef<HTMLElement>(null);
  const menuToggle = useRef<HTMLButtonElement>(null);
  const [menuOpen,setMenuOpen]=useState(false);
  const currentLabel=destinations.find(item=>item.id===surface)?.label;
  useEffect(()=>{
    const query=window.matchMedia('(max-width: 720px)');
    const reset=()=>setMenuOpen(false);
    query.addEventListener('change',reset);
    return ()=>query.removeEventListener('change',reset);
  },[]);
  useEffect(() => {
    const pop = () => {setMenuOpen(false);if(previewData||discoverPreview)return;setSurface(view());setResearchLaunch(undefined);};
    window.addEventListener('popstate', pop);
    return () => window.removeEventListener('popstate', pop);
  }, [previewData,discoverPreview]);
  function navigate(next: Surface, target?: {id: string; section: string; runId?: string}) {
    const onPhone=window.matchMedia('(max-width: 720px)').matches;
    setMenuOpen(false);
    if(onPhone&&nav.current?.contains(document.activeElement))menuToggle.current?.focus({preventScroll:true});
    // Preview record inspection must stay in its own fictional dataset.
    if(!target&&(previewData||discoverPreview)&&(next==='discover'||next==='overview')&&surface!==next){
      const url=new URL(window.location.href);url.search='';url.searchParams.set('view',next);
      window.location.assign(url.href);return;
    }
    if(discoverPreview){setPreviewSelection(next==='discover'?null:'This destination is outside the read-only preview.');return;}
    if(previewData){
      const company=target&&(previewData.recent_companies.find(c=>c.id===target.id)??previewData.qualification.ranked.find(c=>c.company_id===target.id));
      setPreviewSelection(company&&target?company.business_name+' · '+target.section+(target.runId?' · '+target.runId:''):next==='overview'?null:'This destination is outside the read-only preview.');
      return;
    }
    let url = new URL(window.location.href);
    if(next==='discover'&&!target&&surface!==next)url=workspaceUrl(url,{...readWorkspace(url),companyId:null});
    url.searchParams.set('view',next==='operations'?'settings':next);url.searchParams.delete('campaign');
    if (target) {
      setCompareOpen(false);
      url.searchParams.set('company', target.id);
      url.searchParams.set('section', target.section);
      if (target.runId) url.searchParams.set('run', target.runId);
      else url.searchParams.delete('run');
    }
    if (url.href !== window.location.href) window.history.pushState(null, '', url);
    setSurface(next);
    window.scrollTo(0, 0);
    if(!onPhone)nav.current?.querySelector<HTMLButtonElement>(`[data-view="${next}"]`)?.focus({preventScroll: true});
  }
  const callbacks: OverviewNavigation = {
    onDiscover: () => navigate('discover'),
    onOperations: () => navigate('operations'),
    onCompany: (id, section) => navigate('discover', {id, section}),
    onRun: (id, runId, handler) => navigate('discover', {id, runId:handler==='synthetic_browser_audit_v1'?undefined:runId, section:
      handler === 'synthetic_contact_research_v1' ? 'Contacts' :
      handler === 'synthetic_adaptive_research_v1' ? 'Investigation' : 'Audit'})
  };
  return <div className="workspace-shell" data-sidebar={sidebarCollapsed?'collapsed':'expanded'} data-menu-open={menuOpen}>
    <a className="workspace-skip" href="#workspace-content">Skip to content</a>
    <aside className="workspace-sidebar" onKeyDown={e=>{
      if(menuOpen&&e.key==='Escape'){e.preventDefault();setMenuOpen(false);menuToggle.current?.focus();}
    }} onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))setMenuOpen(false);}}>
      <div className="workspace-brand">
        <div className="workspace-brand-copy">
          <img className="workspace-brand-full" src="/branding/vsph-logo.svg" alt="VSPH" width="116" height="44" />
          <img className="workspace-brand-mark" src="/branding/vsph-mark.svg" alt="VSPH" width="28" height="30" />
        </div>
        <span className="workspace-phone-location">{currentLabel}</span>
        <button type="button" ref={menuToggle} className="workspace-menu-toggle secondary" aria-label={menuOpen?'Close workspace menu':'Open workspace menu'} aria-expanded={menuOpen} aria-controls="workspace-navigation" onClick={()=>setMenuOpen(open=>!open)}>
          Menu <Icon name="chevron"/>
        </button>
        <button type="button" className="workspace-toggle secondary" aria-label={sidebarCollapsed?'Expand sidebar':'Collapse sidebar'} title={sidebarCollapsed?'Expand sidebar':'Collapse sidebar'} aria-expanded={!sidebarCollapsed} aria-controls="workspace-navigation" onClick={()=>setSidebarCollapsed(value=>!value)}>
          <Icon name={sidebarCollapsed?'expand':'collapse'}/>
        </button>
      </div>
      <nav id="workspace-navigation" className="workspace-nav" aria-label="Workspace navigation" ref={nav}>
        {destinations.map(({id,label}) => <button key={id} data-view={id} className="secondary"
          aria-label={'Workspace '+label} title={sidebarCollapsed?label:undefined} aria-current={surface === id ? 'page' : undefined}
          onClick={() => {setResearchLaunch(undefined);navigate(id);}}>
          <Icon name={id}/>
          <span className="workspace-nav-label">{label}</span>
        </button>)}
      </nav>
    </aside>
    <div className="workspace-body">
      {surface!=='overview'&&surface!=='discover'&&<header className="workspace-topbar">
        <h1 className="workspace-title"><strong>{destinations.find(item=>item.id===surface)?.label}</strong></h1>
        <div className="workspace-topbar-actions">
          <p className="workspace-scope"><span className="workspace-scope-dot" aria-hidden="true"/>Local workspace</p>
          <AskAiButton open={askOpen} onToggle={()=>setAskOpen(open=>!open)} disabled={Boolean(previewData||discoverPreview)}
            reason="Ask AI is unavailable in the read-only example workspace" buttonRef={node=>{triggerRef.current=node;}}/>
        </div>
      </header>}
      <div id="workspace-content" className="workspace-content" tabIndex={-1} role={surface==='knowledge'||surface==='operations'?'main':undefined}>
    {surface==='overview'?<Overview {...callbacks} previewData={previewData} previewScenario={scenario}
        askAi={previewData?undefined:<AskAiButton open={askOpen} onToggle={()=>setAskOpen(open=>!open)} buttonRef={node=>{triggerRef.current=node;}}/>}/>:surface==='knowledge'?<KnowledgeSection/>:
      surface==='operations'?<OperationsSection/>:
      <Discover preview={discoverPreview} compareOpen={compareOpen} setCompareOpen={setCompareOpen}
        askAi={discoverPreview?undefined:<AskAiButton open={askOpen} onToggle={()=>setAskOpen(open=>!open)} buttonRef={node=>{triggerRef.current=node;}}/>} researchLaunch={researchLaunch} onProviderSettings={()=>navigate('operations')}/>}

      {!previewData&&!discoverPreview&&<AssistantDrawer open={askOpen} onClose={()=>{setAskOpen(false);requestAnimationFrame(()=>triggerRef.current?.focus());}} context={{surface,companyId:surface==='discover'?selectedCompanyId:null}} onCompany={(id,section)=>{setAskOpen(false);navigate('discover',{id,section});}} onResearch={(id,name,skill)=>{setAskOpen(false);navigate('discover',{id,section:'Overview'});setResearchLaunch({mode:'skills',target:{id,name},skill});}}/>}
      {(previewData||discoverPreview)&&previewSelection&&<aside className="ov-preview-inspector" role="status"><div><strong>Preview selection</strong><p>{previewSelection}</p><small>Example only. No live record was opened.</small></div><button className="secondary" onClick={()=>setPreviewSelection(null)}>Close</button></aside>}
      </div>
    </div>
  </div>;
}
