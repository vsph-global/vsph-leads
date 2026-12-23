import {useEffect,useRef,useState} from 'react';
import {getCompany} from '../company-profile/profile';
import type {LiveLead} from '../discovery/liveApi';
import type {CompanySummary} from '../search-compare/api';
import type {Opportunity} from '../qualification/api';
import {companyRows, liveRows, rankedRows, serializeResults, type ExportFormat, type ResultScope} from './resultData';
import './export.css';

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
  const [notice,setNotice] = useState('');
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
    setError('');setNotice('');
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
      setNotice((format==='xlsx'?'Excel workbook':format.toUpperCase())+' prepared for download.');
    } catch (e) {
      if(!controller.signal.aborted)setError(e instanceof Error&&e.message.endsWith('Export CSV instead.')?e.message:'Download could not be prepared. Try again.');
    } finally {
      if(active.current===controller){active.current=null;if(!controller.signal.aborted)setBusy(false);}
    }
  }
  const label = props.scope==='live_public_results'?(props.selection?'selected live leads':'live leads'):props.scope==='stored_businesses'?(props.selection?'selected businesses on this page':'displayed businesses'):'displayed assessments';
  return <div className="result-export" role="group" aria-label={'Export '+label}>
    <div className="result-export-actions">
      <span className="result-export-count">{props.data.length} {label}</span>
      {props.scope!=='ranked_snapshot'&&<label className="result-export-contact"><input type="checkbox" disabled={busy} checked={includeContacts} onChange={e=>{setIncludeContacts(e.target.checked);setNotice('');}}/> Include public contacts</label>}
      <button type="button" className="secondary" disabled={busy} onClick={()=>download('csv')}>Export CSV</button>
      <button type="button" className="secondary" disabled={busy} onClick={()=>download('xlsx')}>Export Excel</button>
    </div>
    {props.scope==='ranked_snapshot'&&<small>Assessment snapshot only. Current human review and contact values can be exported from the business's Review section.</small>}
    {busy&&<small role="status">Preparing download…</small>}{notice&&<small role="status">{notice}</small>}{error&&<small role="alert">{error}</small>}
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
