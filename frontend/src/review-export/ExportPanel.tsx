import {useEffect, useRef, useState} from 'react';
import {page, type Opportunity, type Outcome} from '../qualification/api';
import './export.css';
import {notify} from '../ui/ToastHost';

type Disposition = 'pending' | 'approved' | 'rejected' | 'deferred';
type Format = 'csv' | 'xlsx' | 'json';
type Filters = {company_id: string | null; outcome: Outcome | null; human_review: Disposition | null; saved: boolean | null};
type Selection = {schema_version: 1; selection_mode: 'selected' | 'filtered'; opportunity_ids: string[];
  filters: Filters | null; format: Format; include_contacts: boolean};
type PreviewRecord = {opportunity_id: string; assessment_id: string;
  company: {id: string; business_name: string | null}; outcome: Outcome; lower: number; upper: number;
  review: {disposition: Disposition; saved: boolean}; evidence: unknown[]; contacts: unknown[] | null; limitations: string[]};
type Preview = {schema_version: 1; selection: Selection & {count: number; contact_count: number; order: string};
  records: PreviewRecord[]; preview_digest: string; previewed_at: string; csv_columns: string[] | null};
const record = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === 'string');
const dispositions: Disposition[] = ['pending','approved','rejected','deferred'];
const outcomes: Outcome[] = ['qualified','inconclusive','rejected'];
function isRow(v: unknown): v is PreviewRecord {
  if (!record(v) || !record(v.review) || !record(v.company)) return false;
  const review = v.review;
  return typeof v.opportunity_id === 'string' && typeof v.assessment_id === 'string' &&
    record(v.company) && typeof v.company.id === 'string' && (v.company.business_name === null || typeof v.company.business_name === 'string') &&
    outcomes.some(o => o === v.outcome) && typeof v.lower === 'number' && typeof v.upper === 'number' &&
    Number.isFinite(v.lower) && Number.isFinite(v.upper) && v.lower >= 0 && v.lower <= v.upper && v.upper <= 100 &&
    dispositions.some(d => d === review.disposition) && typeof review.saved === 'boolean' &&
    Array.isArray(v.evidence) && (v.contacts === null || Array.isArray(v.contacts)) && strings(v.limitations);
}
function validate(v: unknown, selection: Selection): Preview {
  if (!record(v) || v.schema_version !== 1 || !record(v.selection) || v.selection.schema_version !== 1 ||
      v.selection.selection_mode !== selection.selection_mode || v.selection.format !== selection.format ||
      v.selection.include_contacts !== selection.include_contacts || !strings(v.selection.opportunity_ids) ||
      v.selection.opportunity_ids.join(',') !== selection.opportunity_ids.join(',') ||
      typeof v.selection.order !== 'string' || typeof v.selection.contact_count !== 'number' ||
      !Array.isArray(v.records) || !v.records.every(isRow) || v.records.length < 1 || v.records.length > 50 ||
      v.selection.count !== v.records.length || typeof v.preview_digest !== 'string' || !/^[0-9a-f]{64}$/.test(v.preview_digest) ||
      typeof v.previewed_at !== 'string' || !(v.csv_columns === null || strings(v.csv_columns))) throw new Error('Invalid export preview.');
  if (!selection.include_contacts && (v.selection.contact_count !== 0 || v.records.some(r => r.contacts !== null))) throw new Error('Unexpected contact data.');
  if (selection.selection_mode === 'selected' && v.records.map(r => r.opportunity_id).join(',') !== selection.opportunity_ids.join(',')) throw new Error('Preview selection mismatch.');
  if (selection.filters === null && v.selection.filters !== null) throw new Error('Unexpected export filters.');
  if (selection.filters !== null) {
    const f = selection.filters;
    if (!record(v.selection.filters) || v.selection.filters.company_id !== f.company_id || v.selection.filters.outcome !== f.outcome ||
        v.selection.filters.human_review !== f.human_review || v.selection.filters.saved !== f.saved ||
        v.records.some(r => (f.company_id !== null && r.company.id !== f.company_id) || (f.outcome !== null && r.outcome !== f.outcome) ||
          (f.human_review !== null && r.review.disposition !== f.human_review) || (f.saved !== null && r.review.saved !== f.saved))) throw new Error('Preview filter mismatch.');
  }
  return {schema_version: 1, selection: {...selection, count: v.records.length, contact_count: v.selection.contact_count, order: v.selection.order},
    records: v.records, preview_digest: v.preview_digest, previewed_at: v.previewed_at, csv_columns: v.csv_columns};
}
async function exportFailure(response:Response,fallback:string):Promise<Error> {
  const value:unknown=await response.json().catch(()=>null);
  const detail=record(value)&&record(value.detail)?value.detail:null;
  if(detail?.code==='excel_cell_limit')return new Error('Some evidence exceeds Excel’s cell limit. Export CSV instead.');
  if(detail?.code==='stale_preview')return new Error('Stored records changed while preparing the export. Try downloading again.');
  return new Error(fallback);
}
async function post(path: string, body: unknown, signal: AbortSignal): Promise<Response> {
  const token = await fetch('/api/session', {signal, redirect:'error', cache:'no-store'});
  if (!token.ok) throw new Error('Local session unavailable.');
  const value: unknown = await token.json();
  if (!record(value) || typeof value.csrf_token !== 'string') throw new Error('Invalid local session.');
  return fetch('/api/exports/'+path, {method:'POST', signal, redirect:'error', cache:'no-store',
    headers:{'Content-Type':'application/json', 'X-CSRF-Token':value.csrf_token}, body:JSON.stringify(body)});
}

/** Contextual export, not a second discovery browser. Optional explicit IDs come from a stored selection. */
export function ExportPanel({companyId, selectedOpportunityIds = []}: {companyId: string; selectedOpportunityIds?: readonly string[]}) {
  return <ExportPanelScope key={companyId+':'+selectedOpportunityIds.join(',')} companyId={companyId} selectedOpportunityIds={selectedOpportunityIds}/>;
}
function ExportPanelScope({companyId, selectedOpportunityIds}: {companyId: string; selectedOpportunityIds: readonly string[]}) {
  const [open,setOpen] = useState(false);
  const [mode,setMode] = useState<'selected'|'filtered'>('selected');
  const [options,setOptions] = useState<Opportunity[]>([]);
  const [selected,setSelected] = useState<string[]>([...selectedOpportunityIds]);
  const [loading,setLoading] = useState(false);
  const [allCompanies,setAllCompanies] = useState(false);
  const [outcome,setOutcome] = useState<Outcome|null>(null);
  const [review,setReview] = useState<Disposition|null>(null);
  const [saved,setSaved] = useState<boolean|null>(null);
  const [format,setFormat] = useState<Format>('csv');
  const [contacts,setContacts] = useState(false);
  const [preview,setPreview] = useState<Preview|null>(null);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const trigger = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const previewHeading = useRef<HTMLHeadingElement>(null);
  const active = useRef<AbortController|null>(null);
  const loaded = useRef(false);
  const idsRef = useRef(selectedOpportunityIds);
  useEffect(()=>{
    if (!open) return;
    heading.current?.focus();
    if (loaded.current) return;
    const controller = new AbortController();
    setLoading(true);
    page({company_id:companyId,limit:50},controller.signal).then(p=>{
      if (controller.signal.aborted) return;
      setOptions(p.items);
      if (p.total > p.items.length) {setError('Too many current opportunities for explicit selection. Use filters.');setOptions([]);}
      else if (!idsRef.current.length) setSelected(p.items.map(o=>o.id));
      loaded.current=true;
    }).catch(()=>{if(!controller.signal.aborted)setError('Stored opportunities could not be loaded.');})
      .finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    return ()=>controller.abort();
  },[open,companyId]);
  useEffect(()=>()=>active.current?.abort(),[]);
  useEffect(()=>{if(preview)previewHeading.current?.focus();},[preview]);
  function invalidate(){setPreview(null);setError('');}
  function close(){active.current?.abort();active.current=null;setBusy(false);setLoading(false);invalidate();setOpen(false);trigger.current?.focus();}
  function selection():Selection {return {schema_version:1,selection_mode:mode,opportunity_ids:mode==='selected'?selected:[],
    filters:mode==='filtered'?{company_id:allCompanies?null:companyId,outcome,human_review:review,saved}:null,format,include_contacts:contacts};}
  async function requestPreview(){
    if(active.current)return;
    invalidate();const controller=new AbortController();active.current=controller;setBusy(true);
    const spec=selection();
    try {const r=await post('preview',spec,controller.signal);
      if(!r.ok)throw await exportFailure(r,r.status===404?'No matching opportunities.':'Preview unavailable. Check the selected results.');
      const p=validate(await r.json(),spec);if(!controller.signal.aborted)setPreview(p);
    }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:'Preview failed.');}
    finally{if(active.current===controller){active.current=null;setBusy(false);}}
  }
  async function generate(){
    if(active.current)return;
    const controller=new AbortController();active.current=controller;setBusy(true);setError('');
    const spec=selection();
    try {
      // Honor an explicit preview as shown. Direct downloads need just one
      // automatic preview followed by a server-side digest check.
      let snapshot=preview;
      if(!snapshot){
        const prepared=await post('preview',spec,controller.signal);
        if(!prepared.ok)throw await exportFailure(prepared,prepared.status===404?'No matching opportunities.':'Download unavailable. Check the selected results.');
        snapshot=validate(await prepared.json(),spec);
      }
      const r=await post('generate',{request:spec,preview_digest:snapshot.preview_digest,confirmed:true,contacts_confirmed:spec.include_contacts},controller.signal);
      if(!r.ok){setPreview(null);throw await exportFailure(r,'Export could not be generated. Try again.');}
      const expected=spec.format==='csv'?'text/csv':spec.format==='xlsx'?'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet':'application/json';
      if(!r.headers.get('content-type')?.startsWith(expected))throw new Error('Unexpected export content type.');
      const blob=await r.blob();if(controller.signal.aborted)return;
      if(blob.size===0||blob.size>4*1024*1024)throw new Error('Unexpected export size.');
      const url=URL.createObjectURL(blob);
      try{const a=document.createElement('a');a.href=url;a.download='vsph-opportunities.'+spec.format;document.body.appendChild(a);try{a.click();}finally{a.remove();}}
      finally{window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
      notify({title:(spec.format==='xlsx'?'Excel workbook':spec.format.toUpperCase())+' prepared',detail:'Your browser was asked to download the file.',tone:'success'});
    }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:'Export failed.');}
    finally{if(active.current===controller){active.current=null;setBusy(false);}}
  }
  const available = Array.from(new Set([...selectedOpportunityIds,...options.map(o=>o.id)]));
  return <section className="review-export" aria-label="Export stored opportunities">
    <button type="button" className="secondary" ref={trigger} aria-expanded={open} onClick={()=>open?close():setOpen(true)}>{open?'Close export':'Export opportunities'}</button>
    {open&&<div className="review-export-panel" aria-busy={loading||busy}>
      <h3 ref={heading} tabIndex={-1}>Export stored opportunities</h3>
      <p className="export-help">Select the records and file type. Download directly or preview first.</p>
      <fieldset className="export-group" disabled={busy}>
        <legend>Selection</legend>
        <div className="export-selection-modes">
        <label><input type="radio" name="export-selection" checked={mode==='selected'} onChange={()=>{invalidate();setMode('selected');}}/> Selected opportunities</label>
        <label><input type="radio" name="export-selection" checked={mode==='filtered'} onChange={()=>{invalidate();setMode('filtered');}}/> Filter stored opportunities</label></div>
        {mode==='selected'?<>
          {loading&&<p role="status">Loading current opportunities…</p>}
          {!loading&&!available.length&&<p>No stored opportunity is available for this company.</p>}
          {available.map(id=><label key={id}><input type="checkbox" checked={selected.includes(id)} onChange={e=>{invalidate();setSelected(old=>e.target.checked?[...old,id]:old.filter(x=>x!==id));}}/>{options.find(o=>o.id===id)?.service_label??id}</label>)}
          <p className="export-selection-count">{selected.length} selected (limit 50)</p>
        </>:<div className="export-fields">
          <label className="export-wide"><input type="checkbox" checked={allCompanies} onChange={e=>{invalidate();setAllCompanies(e.target.checked);}}/> Include all companies, not just this profile</label>
          <label className="export-field">Qualification<select value={outcome??''} onChange={e=>{invalidate();setOutcome(outcomes.find(o=>o===e.target.value)??null);}}><option value="">All outcomes</option>{outcomes.map(o=><option key={o}>{o}</option>)}</select></label>
          <label className="export-field">Human review<select value={review??''} onChange={e=>{invalidate();setReview(dispositions.find(d=>d===e.target.value)??null);}}><option value="">All dispositions</option>{dispositions.map(d=><option key={d}>{d}</option>)}</select></label>
          <label className="export-field">Saved membership<select value={saved===null?'':saved?'yes':'no'} onChange={e=>{invalidate();setSaved(e.target.value===''?null:e.target.value==='yes');}}><option value="">Any</option><option value="yes">Saved</option><option value="no">Unsaved</option></select></label>
        </div>}
      </fieldset>
      <fieldset className="export-group" disabled={busy}><legend>File and disclosure</legend>
        <label className="export-field">Format<select value={format} onChange={e=>{invalidate();setFormat(e.target.value==='json'?'json':e.target.value==='xlsx'?'xlsx':'csv');}}><option value="csv">CSV</option><option value="xlsx">Excel workbook (.xlsx)</option><option value="json">JSON</option></select></label>
        <label><input type="checkbox" checked={contacts} onChange={e=>{invalidate();setContacts(e.target.checked);}}/> Include assessment-linked public business contacts</label>
        <p className="export-help">Contacts are excluded unless selected. Recorded assessments do not establish buying intent.</p>
      </fieldset>
      <div className="result-export-actions">
        <button type="button" disabled={busy||(mode==='selected'&&(loading||selected.length===0||selected.length>50))} onClick={generate}>{busy?'Preparing…':'Download '+format.toUpperCase()}</button>
        <button type="button" className="secondary" disabled={busy||(mode==='selected'&&(loading||selected.length===0||selected.length>50))} onClick={requestPreview}>Preview export</button>
      </div>
      {error&&<p role="alert">{error}</p>}
      {preview&&<div className="export-preview">
        <h4 ref={previewHeading} tabIndex={-1}>Export preview — {preview.selection.count} opportunities</h4>
        <dl className="export-preview-facts"><div><dt>File</dt><dd>{format.toUpperCase()}</dd></div><div><dt>Order</dt><dd>{preview.selection.order==='selected_order'?'Selected order':'Qualification rank'}</dd></div><div><dt>Contacts</dt><dd>{contacts?`${preview.selection.contact_count} supported values`:'Contact values excluded'}</dd></div></dl>
        <p className="export-help">Includes business identity, assessment, review and source evidence, with versions and limitations.</p>
        {preview.records.map(r=><details key={r.opportunity_id}><summary><strong>{r.company.business_name??'Unknown business'}</strong><span>{r.outcome}, score {r.lower}–{r.upper}; review {r.review.disposition}; {r.review.saved?'saved':'unsaved'}</span></summary>
          <dl><dt>Evidence references</dt><dd>{r.evidence.length}</dd><dt>Contact records</dt><dd>{r.contacts===null?'Excluded':r.contacts.length}</dd></dl>
        </details>)}
        {preview.csv_columns&&<details><summary>Spreadsheet columns</summary><p>{preview.csv_columns.join(', ')}</p></details>}
      </div>}
      <button type="button" className="secondary" onClick={close}>Close export panel</button>
    </div>}
  </section>;
}
