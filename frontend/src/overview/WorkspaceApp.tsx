import {useEffect, useRef, useState} from 'react';
import {Discover} from '../discovery/Discover';
import {Overview, type OverviewNavigation} from './Overview';

const view = () => new URL(window.location.href).searchParams.get('view') === 'overview' ? 'overview' : 'discover';

export function WorkspaceApp() {
  const [surface, setSurface] = useState(view);
  const [compareOpen, setCompareOpen] = useState(false);
  const nav = useRef<HTMLElement>(null);
  useEffect(() => {
    const pop = () => setSurface(view());
    window.addEventListener('popstate', pop);
    return () => window.removeEventListener('popstate', pop);
  }, []);
  function navigate(next: 'overview' | 'discover', target?: {id: string; section: string; runId?: string}) {
    const url = new URL(window.location.href);
    if (next === 'overview') url.searchParams.set('view', 'overview');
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
    onRun: (id, runId, handler) => navigate('discover', {id, runId, section:
      handler === 'synthetic_contact_research_v1' ? 'Contacts' :
      handler === 'synthetic_adaptive_research_v1' ? 'Investigation' : 'Audit'})
  };
  return <>
    <nav className="workspace-nav" aria-label="Workspace navigation" ref={nav}>
      <button data-view="overview" className="secondary" aria-label="Workspace Overview" aria-current={surface === 'overview' ? 'page' : undefined} onClick={() => navigate('overview')}>Overview</button>
      <button data-view="discover" className="secondary" aria-label="Workspace Discover" aria-current={surface === 'discover' ? 'page' : undefined} onClick={() => navigate('discover')}>Discover</button>
    </nav>
    {surface === 'overview' ? <Overview {...callbacks}/> : <Discover compareOpen={compareOpen} setCompareOpen={setCompareOpen}/>}
  </>;
}
