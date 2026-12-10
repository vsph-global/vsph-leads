import {useEffect, useRef, useState} from 'react';
import {Discover} from '../discovery/Discover';
import {Overview, type OverviewNavigation} from './Overview';
import {Campaigns} from '../campaign-journey/Campaigns';
import type {DraftRequest} from '../skill-draft/api';

type Surface='overview'|'discover'|'campaigns';
const view = ():Surface => {
  const value=new URL(window.location.href).searchParams.get('view');
  return value==='overview'||value==='campaigns'?value:'discover';
};
const selectedCampaign=()=>{
  const id=new URL(window.location.href).searchParams.get('campaign');
  return id&&/^[A-Za-z0-9_-]{1,80}$/.test(id)?id:undefined;
};

export function WorkspaceApp() {
  const [surface, setSurface] = useState(view);
  const [compareOpen, setCompareOpen] = useState(false);
  const [campaignSkill,setCampaignSkill]=useState<DraftRequest|undefined>();
  const [campaignKey,setCampaignKey]=useState(0);
  const nav = useRef<HTMLElement>(null);
  useEffect(() => {
    const pop = () => {setSurface(view());setCampaignSkill(undefined);setCampaignKey(n=>n+1);};
    window.addEventListener('popstate', pop);
    return () => window.removeEventListener('popstate', pop);
  }, []);
  function navigate(next: Surface, target?: {id: string; section: string; runId?: string}) {
    const url = new URL(window.location.href);
    if (next !== 'discover') url.searchParams.set('view',next);
    else url.searchParams.delete('view');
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
    nav.current?.querySelector<HTMLButtonElement>(`[data-view="${next}"]`)?.focus({preventScroll: true});
  }
  const callbacks: OverviewNavigation = {
    onDiscover: () => navigate('discover'),
    onCompany: (id, section) => navigate('discover', {id, section}),
    onRun: (id, runId, handler) => navigate('discover', {id, runId:handler==='synthetic_browser_audit_v1'?undefined:runId, section:
      handler === 'synthetic_contact_research_v1' ? 'Contacts' :
      handler === 'synthetic_adaptive_research_v1' ? 'Investigation' : 'Audit'})
  };
  return <>
    <nav className="workspace-nav" aria-label="Workspace navigation" ref={nav}>
      <button data-view="overview" className="secondary" aria-label="Workspace Overview" aria-current={surface === 'overview' ? 'page' : undefined} onClick={() => navigate('overview')}>Overview</button>
      <button data-view="discover" className="secondary" aria-label="Workspace Discover" aria-current={surface === 'discover' ? 'page' : undefined} onClick={() => navigate('discover')}>Discover</button>
      <button data-view="campaigns" className="secondary" aria-label="Workspace Campaigns" aria-current={surface==='campaigns'?'page':undefined} onClick={()=>{setCampaignSkill(undefined);navigate('campaigns');}}>Campaigns</button>
    </nav>
    {surface==='overview'?<Overview {...callbacks}/>:surface==='campaigns'?
      <Campaigns key={campaignKey} initialSkill={campaignSkill} initialRunId={campaignSkill?undefined:selectedCampaign()}
        onCompany={id=>navigate('discover',{id,section:'Opportunity'})}/>:
      <Discover compareOpen={compareOpen} setCompareOpen={setCompareOpen} onCampaign={skill=>{
        setCampaignSkill(skill);setCampaignKey(n=>n+1);navigate('campaigns');
      }}/>}

  </>;
}
