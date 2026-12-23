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
import {ToastHost} from '../ui/ToastHost';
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
  // The route, not the selected surface, determines the isolation boundary.
  // Every preview destination receives its own typed fictional dataset.
  const [isPreview] = useState(()=>window.location.pathname.replace(/\/$/,'')==='/preview');
  const [rawScenario] = useState(()=>new URL(window.location.href).searchParams.get('scenario'));
  const [scenario] = useState(()=>previewScenario(rawScenario));
  const [discoverPreview] = useState(()=>isPreview?makeDiscoverPreview(rawScenario):undefined);
  const [previewData] = useState(()=>isPreview?makePreviewData(scenario):undefined);
  // Start every page load compact; expanding remains a session-local workspace choice.
  const [sidebarCollapsed,setSidebarCollapsed] = useState(true);
  const [surface, setSurface] = useState<Surface>(view);
  const [askOpen,setAskOpen]=useState(()=>new URL(window.location.href).searchParams.get('view')==='assistant');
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
    const pop = () => {setMenuOpen(false);setSurface(view());setResearchLaunch(undefined);};
    window.addEventListener('popstate', pop);
    return () => window.removeEventListener('popstate', pop);
  }, []);
  function navigate(next: Surface, target?: {id: string; section: string; runId?: string}) {
    const onPhone=window.matchMedia('(max-width: 720px)').matches;
    setMenuOpen(false);
    if(onPhone&&nav.current?.contains(document.activeElement))menuToggle.current?.focus({preventScroll:true});
    // Preview navigation stays within the fictional workspace. A sample record
    // can be opened in the real dossier layout, but never a live record ID.
    if(isPreview){
      if(target&&!discoverPreview?.records.some(record=>record.id===target.id))return;
      if(!target&&next===surface)return;
      const url=new URL(window.location.href);
      url.search='';
      if(rawScenario)url.searchParams.set('scenario',rawScenario);
      url.searchParams.set('view',next==='operations'?'settings':next);
      if(target&&next==='discover'){
        url.searchParams.set('q','');url.searchParams.set('company',target.id);
        url.searchParams.set('section',target.section);
        if(target.runId)url.searchParams.set('run',target.runId);
      }
      setCompareOpen(false);setResearchLaunch(undefined);
      if(url.href!==window.location.href)window.history.pushState(null,'',url);
      setSurface(next);window.scrollTo(0,0);
      if(!onPhone)nav.current?.querySelector<HTMLButtonElement>(`[data-view="${next}"]`)?.focus({preventScroll:true});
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
  const askAi=<AskAiButton open={askOpen} onToggle={()=>setAskOpen(open=>!open)} buttonRef={node=>{triggerRef.current=node;}}/>;
  const previewNotice=<div className="workspace-preview-note"><span className="ov-preview-label" role="note">Fictional data · read-only · not your workspace</span><a className="ov-exit-preview" href="/?view=overview">Exit preview <Icon name="arrow"/></a></div>;
  return <div className="workspace-shell" data-sidebar={sidebarCollapsed?'collapsed':'expanded'} data-menu-open={menuOpen} data-preview={isPreview}>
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
      {isPreview&&surface!=='overview'&&previewNotice}
      {surface!=='overview'&&surface!=='discover'&&<header className="workspace-topbar">
        <h1 className="workspace-title"><strong>{destinations.find(item=>item.id===surface)?.label}</strong></h1>
        <div className="workspace-topbar-actions">
          {!isPreview&&<p className="workspace-scope"><span className="workspace-scope-dot" aria-hidden="true"/>Local workspace</p>}
          {askAi}
        </div>
      </header>}
      <div id="workspace-content" className="workspace-content" tabIndex={-1} role={surface==='knowledge'||surface==='operations'?'main':undefined}>
    {surface==='overview'?<Overview {...callbacks} previewData={previewData} previewScenario={scenario} askAi={askAi}/>:surface==='knowledge'?<KnowledgeSection key={isPreview?'sample-knowledge':'knowledge'} preview={isPreview}/>:
      surface==='operations'?<OperationsSection key={isPreview?'sample-settings':'settings'} preview={isPreview}/>:
      <Discover preview={discoverPreview} compareOpen={compareOpen} setCompareOpen={setCompareOpen}
        askAi={askAi} researchLaunch={researchLaunch} onProviderSettings={()=>navigate('operations')}/>}

      <AssistantDrawer preview={isPreview} open={askOpen} onClose={()=>{setAskOpen(false);requestAnimationFrame(()=>triggerRef.current?.focus());}} context={{surface,companyId:surface==='discover'?selectedCompanyId:null}} onCompany={(id,section)=>{setAskOpen(false);navigate('discover',{id,section});}} onResearch={(id,name,skill)=>{if(isPreview)return;setAskOpen(false);navigate('discover',{id,section:'Overview'});setResearchLaunch({mode:'skills',target:{id,name},skill});}}/>
      </div>
    </div>
    {!isPreview&&<ToastHost/>}
  </div>;
}
