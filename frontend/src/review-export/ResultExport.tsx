import {useEffect,useId,useRef,useState} from 'react';
import {getCompany} from '../company-profile/profile';
import type {LiveLead} from '../discovery/liveApi';
import type {CompanySummary} from '../search-compare/api';
import type {Opportunity} from '../qualification/api';
import {companyRows, liveRows, rankedRows, serializeResults, type ExportFormat, type ResultScope} from './resultData';
import './export.css';
import {notify} from '../ui/ToastHost';

type Props = {scope: 'live_public_results'; data: readonly LiveLead[]; query?: string;selection?:boolean}
  | {scope: 'stored_businesses'; data: readonly CompanySummary[]; query?: string;selection?:boolean}
  | {scope: 'ranked_snapshot'; data: readonly Opportunity[]; query?: string};

const names: Record<ResultScope, string> = {
  live_public_results: 'live-leads',
  stored_businesses: 'stored-businesses',
  ranked_snapshot: 'ranked-assessments',
};

function ResultExport(props: Props) {
  const [includeContacts,setIncludeContacts] = useState(false);
  const [expanded,setExpanded]=useState(false);
  const panelId=useId();
  const trigger=useRef<HTMLButtonElement>(null);
  const [error,setError] = useState('');
  const [busy,setBusy] = useState(false);
  const active=useRef<AbortController|null>(null);
  useEffect(()=>()=>active.current?.abort(),[]);
  if (!props.data.length) return null;
  const contacts = props.scope !== 'ranked_snapshot' && includeContacts;
  async function download(format: ExportFormat) {
    if(active.current)return;
    const controller=new AbortController();
    active.current=controller;setBusy(true);
    setError('');
    try {
      const rows = props.scope === 'live_public_results' ? liveRows(props.data,contacts)
        : props.scope === 'stored_businesses' ? companyRows(props.data,
          await Promise.all(props.data.map(company=>getCompany(company.id,controller.signal))),contacts) : rankedRows(props.data);
      controller.signal.throwIfAborted();
      const output = serializeResults({scope:props.scope,rows,format,query:props.query,includeContacts:contacts});
      const blob = new Blob([typeof output==='string'?output:output.buffer as ArrayBuffer],{type:format==='csv'?'text/csv;charset=utf-8':format==='xlsx'?'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet':'application/json;charset=utf-8'});
      const url = URL.createObjectURL(blob);
      try {
        const link = document.createElement('a');
        link.href=url;link.download='vsph-'+names[props.scope]+'.'+format;
        document.body.appendChild(link);
        try {link.click();} finally {link.remove();}
      } finally {window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
      notify({title:(format==='xlsx'?'Excel workbook':format.toUpperCase())+' prepared',detail:'Your browser was asked to download the file.',tone:'success'});
    } catch (e) {
      if(!controller.signal.aborted)setError(e instanceof Error&&e.message.endsWith('Export CSV instead.')?e.message:'Download could not be prepared. Try again.');
    } finally {
      if(active.current===controller){active.current=null;if(!controller.signal.aborted)setBusy(false);}
    }
  }
  const label = props.scope==='live_public_results'?(props.selection?'selected live leads':'live leads'):props.scope==='stored_businesses'?(props.selection?'selected businesses on this page':'displayed businesses'):'displayed assessments';
  const buttons=<><button type="button" className="secondary" disabled={busy} onClick={()=>download('csv')}>Export CSV</button>
    <button type="button" className="secondary" disabled={busy} onClick={()=>download('xlsx')}>Export Excel</button></>;
  const feedback=<>{busy&&<small role="status">Preparing download…</small>}{error&&<small role="alert">{error}</small>}</>;
  if(props.scope==='ranked_snapshot')return <div className="result-export" role="group" aria-label={'Export '+label}>
    <div className="result-export-actions"><span className="result-export-count">{props.data.length} {label}</span>{buttons}</div>
    <small>Assessment snapshot only. Current human review and contact values can be exported from the business's Review section.</small>{feedback}
  </div>;
  function close(){setExpanded(false);setIncludeContacts(false);setError('');}
  return <div className="result-export result-export-disclosure" role="group" aria-label={'Export '+label} data-expanded={expanded}
    onKeyDown={e=>{if(e.key==='Escape'&&expanded){e.stopPropagation();close();trigger.current?.focus();}}}>
    <div className="result-export-trigger"><button type="button" className="secondary" ref={trigger} aria-expanded={expanded} aria-controls={panelId} onClick={()=>expanded?close():setExpanded(true)}>Export</button>{!expanded&&<span className="result-export-scope">{props.data.length} {props.selection?'selected':'shown'}</span>}</div>
    <div id={panelId} hidden={!expanded} className="result-export-options">
      <strong className="result-export-count">{props.data.length} {label}</strong>
      <label className="result-export-contact"><input type="checkbox" checked={includeContacts} disabled={busy} onChange={e=>setIncludeContacts(e.target.checked)} aria-describedby={panelId+'-help'}/> Include contact details</label>
      <small id={panelId+'-help'}>Adds available names, roles, emails, phone numbers and social profiles to the file.</small>
      <div className="result-export-actions">{buttons}</div>{feedback}
    </div>
  </div>;
}

export function LiveResultExport({leads,query,selection}:{leads:readonly LiveLead[];query?:string;selection?:boolean}) {
  return <ResultExport scope="live_public_results" data={leads} query={query} selection={selection}/>;
}
export function CompanyResultExport({companies,query,selection}:{companies:readonly CompanySummary[];query?:string;selection?:boolean}) {
  return <ResultExport scope="stored_businesses" data={companies} query={query} selection={selection}/>;
}
export function RankedResultExport({opportunities,query}:{opportunities:readonly Opportunity[];query?:string}) {
  return <ResultExport scope="ranked_snapshot" data={opportunities} query={query}/>;
}
