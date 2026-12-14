import {createRoot} from 'react-dom/client';
import {WorkspaceApp} from './overview/WorkspaceApp';
import './styles.css';
import {readWorkspace,workspaceUrl} from './company-profile/profile';

// Start Discover without a selected record on preview entry or reload.
// Fresh production deep links still intentionally open their requested record.
const url=new URL(window.location.href);
const view=url.searchParams.get('view');
const reload=performance.getEntriesByType('navigation').some(entry=>(entry as PerformanceNavigationTiming).type==='reload');
if((!view||view==='discover')&&url.searchParams.has('company')&&(url.pathname.replace(/\/$/,'')==='/preview'||reload)){
  history.replaceState(history.state,'',workspaceUrl(url,{...readWorkspace(url),companyId:null}));
}

const root = document.getElementById('root');
if (!root) throw new Error('Missing application root');
createRoot(root).render(<WorkspaceApp />);
