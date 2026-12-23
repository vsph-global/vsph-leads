import { useEffect, useRef, useState, type FormEvent } from 'react';
import { approveVersion, kinds, listVersions, previewEffect, proposeVersion, type KnowledgeVersionRead } from './api';
import './knowledge.css';
import {EXAMPLE_KNOWLEDGE,EXAMPLE_EFFECT} from './preview';

type Kind = typeof kinds[number];
type Content = Record<string, unknown>;
const labels: Record<Kind, string> = { service_catalog: 'Service catalog', exclusion_rules: 'Exclusion rules', targeting_rules: 'Targeting rules', qualification_rules: 'Qualification rules' };
const hints: Record<Kind, string> = { service_catalog: 'Services your team offers.', exclusion_rules: 'Business patterns your team wants to avoid.', targeting_rules: 'Industry sectors your team wants to target.', qualification_rules: 'How much each factor contributes to an opportunity’s score.' };
const schemaFor = (kind: Kind) => kind.replaceAll('_', '-') + '-v1';
const weightLabels = { improvement_need: 'Improvement need', service_fit: 'Service fit', commercial_potential: 'Commercial potential', contact_availability: 'Contact availability', evidence_quality: 'Evidence quality' };
const weights = Object.entries(weightLabels);
const asRecord = (x: unknown): Content => x !== null && typeof x === 'object' && !Array.isArray(x) ? x as Content : {};
const stringValue = (x: unknown) => typeof x === 'string' ? x : '';
const rowKey = (kind: Kind) => kind === 'service_catalog' ? 'services' : 'rules';
const stamp = (value: string) => new Intl.DateTimeFormat(undefined, {dateStyle: 'medium', timeStyle: 'short'}).format(new Date(value));
type Draft = { content: Content; schema: string; ids: number[] };
function makeDraft(kind: Kind, source?: KnowledgeVersionRead): Draft {
  const content: Content = source ? {...source.content} : kind === 'qualification_rules' ? {rubric_version: '', weights: {}} : kind === 'targeting_rules' ? {sectors: ['']} : {[rowKey(kind)]: [{}]};
  const rows = content[kind === 'targeting_rules' ? 'sectors' : rowKey(kind)];
  return {content, schema: source?.content_schema ?? schemaFor(kind), ids: Array.isArray(rows) ? rows.map((_, i) => i) : []};
}

function ContentView({version}: {version: KnowledgeVersionRead}) {
  const {kind, content} = version;
  if (kind === 'qualification_rules') return <><p>Scoring rules: <strong>{stringValue(content.rubric_version)}</strong></p><dl className="kn-facts">{weights.map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{String(asRecord(content.weights)[key] ?? 'Not recorded')}</dd></div>)}</dl></>;
  const items = content[kind === 'targeting_rules' ? 'sectors' : rowKey(kind)];
  return <ul className="kn-values">{Array.isArray(items) && items.map((value,i) => {
    const item = asRecord(value);
    return <li key={i}>{kind === 'targeting_rules' ? String(value) : kind === 'service_catalog' ? <><strong>{stringValue(item.name)}</strong><small>{stringValue(item.id)}</small></> : <><strong>{stringValue(item.pattern)}</strong><small>{stringValue(item.id)} · {stringValue(item.reason)}</small></>}</li>;
  })}</ul>;
}

function ProposalForm({kind,draft,onChange,onSave,onCancel,busy}: {kind:Kind;draft:Draft;onChange:(draft:Draft)=>void;onSave:(apply:boolean)=>void;onCancel:()=>void;busy:boolean}) {
  const form = useRef<HTMLFormElement>(null);
  useEffect(()=>{ form.current?.querySelector<HTMLInputElement>('input')?.focus(); },[]);
  const {content,ids} = draft;
  const collection = kind === 'targeting_rules' ? 'sectors' : rowKey(kind);
  const rows: unknown[] = Array.isArray(content[collection]) ? content[collection] as unknown[] : [];
  const values = asRecord(content.weights);
  const total = weights.reduce((sum,[key])=>sum + Number(values[key] ?? 0),0);
  const setContent = (value:Content) => onChange({...draft,content:{...content,...value}});
  const add = () => onChange({...draft,content:{...content,[collection]:[...rows,kind === 'targeting_rules' ? '' : {}]},ids:[...ids,Math.max(-1,...ids)+1]});
  const remove = (n:number) => onChange({...draft,content:{...content,[collection]:rows.filter((_,i)=>i!==n)},ids:ids.filter((_,i)=>i!==n)});
  const setRow = (n:number, key:string, value:string) => setContent({[collection]:rows.map((old,i)=>i!==n ? old : kind === 'targeting_rules' ? value : {...asRecord(old),[key]:value})});
  const rowName = kind === 'targeting_rules' ? 'sector' : kind === 'service_catalog' ? 'service' : 'rule';
  const fields = kind === 'targeting_rules' ? [['sector','Sector']] : kind === 'service_catalog' ? [['id','Service ID'],['name','Service name']] : [['id','Rule ID'],['pattern','Pattern'],['reason','Reason']];
  const validWeightTotal = kind !== 'qualification_rules' || total === 100 && content.rubric_version !== 'qualification-fixture-v1';
  function submit(e:FormEvent<HTMLFormElement>){ e.preventDefault(); if(validWeightTotal && !busy)onSave((e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") !== "proposal"); }
  return <form ref={form} className="kn-editor" aria-label="New proposal" onSubmit={submit}>
    <h3>Edit knowledge</h3><p>Apply changes now or save a draft for later. Earlier versions are kept.</p>
    <fieldset disabled={busy}><legend className="kn-sr">Proposal content</legend>
      {kind === 'qualification_rules' ? <>
        <label>Rubric version<input required pattern="[A-Za-z0-9_\-]{1,80}" maxLength={80} value={stringValue(content.rubric_version)} onChange={e=>setContent({rubric_version:e.target.value})}/></label>
        <div className="kn-weights">{weights.map(([key,label])=><label key={key}>{label}<input type="number" required min="0" max="100" step="1" value={typeof values[key] === 'number' ? Number(values[key]) : ''} onChange={e=>setContent({weights:{...values,[key]:e.target.value === '' ? undefined : Number(e.target.value)}})}/></label>)}</div>
        <p aria-live="polite">Total weight: {total} / 100. All five weights must add up to 100. {content.rubric_version==='qualification-fixture-v1'?'Choose a different rubric identifier; the fixture identifier is reserved.':''}</p>
      </> : <>
        {rows.map((row,i)=><fieldset key={ids[i]} className="kn-entry"><legend>{rowName[0].toUpperCase()+rowName.slice(1)} {i+1}</legend>
          {fields.map(([key,label])=><label key={key}>{label}<input required pattern=".*\S.*" value={stringValue(kind === 'targeting_rules' ? row : asRecord(row)[key])} onChange={e=>setRow(i,key,e.target.value)}/></label>)}
          {rows.length>1&&<button type="button" className="secondary" aria-label={'Remove '+rowName+' '+(i+1)} onClick={()=>remove(i)}>Remove</button>}
        </fieldset>)}
        <button type="button" className="secondary" onClick={add}>Add another {rowName}</button>
      </>}
      <div className="kn-actions"><button type="submit" value="apply" disabled={!validWeightTotal}>{busy?'Saving…':'Save and apply'}</button><button type="submit" className="secondary" value="proposal" disabled={!validWeightTotal}>Save draft</button><button type="button" className="secondary" onClick={onCancel}>Cancel</button></div>
    </fieldset>
  </form>;
}

type Confirmation = Pick<KnowledgeVersionRead, 'kind'|'version'|'id'>;
function Category({kind,drafts,isBusy,preview=false}: {kind:Kind;drafts:Partial<Record<Kind,Draft>>;isBusy:(state:boolean)=>void;preview?:boolean}) {
  const [effect,setEffect] = useState<{summary:string;recompute:boolean}|null>(()=>preview?EXAMPLE_EFFECT[kind]:null);
  const [versions,setVersions] = useState<KnowledgeVersionRead[]>(()=>preview?EXAMPLE_KNOWLEDGE[kind]:[]);
  const [loadState,setLoadState] = useState<'loading'|'failed'|'ready'>(preview?'ready':'loading');
  const [attempt,setAttempt] = useState(0);
  const [draft,setDraftState] = useState<Draft|null>(()=>drafts[kind]??null);
  const [confirm,setConfirm] = useState<Confirmation|null>(null);
  const [reason,setReason] = useState('');
  const [notice,setNotice] = useState('');
  const [error,setError] = useState('');
  const [busy,setBusy] = useState(false);
  const mutation = useRef<AbortController|null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const reasonInput = useRef<HTMLInputElement>(null);
  const current = versions.find(v=>v.approval_status==='approved');
  const pending = versions.filter(v=>v.approval_status==='pending');
  const prior = versions.filter(v=>v.approval_status==='superseded');
  useEffect(()=>{
    if(preview)return;
    const controller = new AbortController();
    setLoadState('loading');
    listVersions(kind, controller.signal).then(page=>{
      if(controller.signal.aborted)return;
      if(page.items.some(v=>v.kind!==kind))throw new Error('Unexpected category');
      setVersions(page.items);setLoadState('ready');
    }).catch(()=>{if(!controller.signal.aborted)setLoadState('failed');});
    return ()=>controller.abort();
  },[kind,attempt,preview]);
  useEffect(()=>()=>mutation.current?.abort(),[]);
  useEffect(()=>{
    if(preview)return;
    const controller=new AbortController();
    previewEffect(kind,controller.signal).then(value=>{if(!controller.signal.aborted)setEffect({summary:value.impact_summary,recompute:value.recompute_required});}).catch(()=>{});
    return ()=>controller.abort();
  },[kind,preview]);
  useEffect(()=>{if(confirm)reasonInput.current?.focus();},[confirm]);
  const setDraft = (next:Draft|null) => { if(next)drafts[kind]=next;else delete drafts[kind];setDraftState(next); };
  const begin = (source?:KnowledgeVersionRead) => { if(preview)return;setDraft(makeDraft(kind,source));setConfirm(null);setNotice('');setError(''); };
  const cancel = () => {setDraft(null);setConfirm(null);setError('');heading.current?.focus();};
  async function save(request:'propose'|'approve'|'apply') {
    if(preview||mutation.current)return;
    const target = confirm && pending.find(v=>v.kind === kind && v.kind===confirm.kind && v.id===confirm.id && v.version===confirm.version);
    if((request!=='approve'&&!draft)||(request==='approve'&&!target))return;
    const controller = new AbortController();
    mutation.current=controller;setBusy(true);isBusy(true);setError('');setNotice('');
    try {
      let pendingTarget = target;
      if(request!=='approve'){
        const proposal=await proposeVersion(kind,draft!.content,draft!.schema,'operator',controller.signal);
        if(controller.signal.aborted)return;
        if(proposal.kind!==kind||proposal.approval_status!=='pending')throw new Error('Unexpected proposal');
        pendingTarget=proposal;
        setVersions(old=>[proposal,...old.filter(v=>v.id!==proposal.id)].sort((a,b)=>b.version-a.version));
        setDraft(null);
      }
      const value = request==='propose' ? pendingTarget! :
        await approveVersion(kind,pendingTarget!.version,'operator',reason.trim()||null,controller.signal);
      if(controller.signal.aborted)return;
      if(value.kind!==kind || (request!=='propose' && (value.version!==pendingTarget!.version || value.id!==pendingTarget!.id || value.approval_status!=='approved')) || (request==='propose' && value.approval_status!=='pending'))throw new Error('Unexpected revision');
      setVersions(old=>[value,...old.filter(v=>v.id!==value.id).map(v=>request!=='propose'&&v.approval_status==='approved'?{...v,approval_status:'superseded' as const}:v)].sort((a,b)=>b.version-a.version));
      setDraft(null);setConfirm(null);setReason('');
      setNotice(`${request==='propose'?'Saved draft':'Applied'} ${labels[kind]} v${value.version}.`);heading.current?.focus();
    } catch { if(!controller.signal.aborted)setError(request==='propose'?'Draft was not saved. Check your entries and try again.':request==='apply'?'Could not confirm application. Check the saved versions before retrying.':'Changes could not be applied. Try again.'); }
    finally { if(!controller.signal.aborted){setBusy(false);isBusy(false);mutation.current=null;} }
  }
  return <div className="kn-panel" aria-busy={loadState==='loading'||busy}>
    <h2 ref={heading} tabIndex={-1}>{labels[kind]}</h2><p>{hints[kind]}</p>
    {loadState==='loading'&&<p role="status">Loading knowledge versions…</p>}
    {loadState==='failed'&&<><p role="alert">Knowledge versions could not be loaded.</p><button className="secondary" onClick={()=>setAttempt(n=>n+1)}>Retry knowledge versions</button></>}
    {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
    {effect&&<p className="kn-impact">{effect.summary}</p>}
    {loadState==='ready'&&(draft ? <ProposalForm kind={kind} draft={draft} onChange={setDraft} onCancel={cancel} onSave={apply=>void save(apply?'apply':'propose')} busy={busy}/> : <>
      {!current&&!pending.length&&<div className="kn-section"><h3>No versions yet</h3><p>Create your first version and apply it when ready.</p><button disabled={busy} onClick={()=>begin()}>Create first version</button></div>}
      {pending.map(v=><div className="kn-section" key={v.id}><h3>Saved draft v{v.version}</h3><ContentView version={v}/>
        {confirm?.id===v.id&&confirm.kind===kind&&confirm.version===v.version ? <form className="kn-confirm" onSubmit={e=>{e.preventDefault();void save('approve');}}>
          <h4>Apply {labels[kind]} v{v.version}?</h4><p>{current?`This replaces current v${current.version}. Its history is kept.`:'This becomes the first active version.'}</p>
          <label>Reason (optional)<input ref={reasonInput} disabled={busy} value={reason} onChange={e=>setReason(e.target.value)}/></label>
          <div className="kn-actions"><button disabled={busy}>{busy?'Applying…':`Apply v${v.version}`}</button><button type="button" className="secondary" disabled={busy} onClick={cancel}>Cancel</button></div>
        </form> : <div className="kn-actions"><button disabled={busy||preview} onClick={()=>{setConfirm({kind:v.kind,id:v.id,version:v.version});setReason('');setError('');setNotice('');}}>Review draft v{v.version}</button><button disabled={busy||preview} className="secondary" onClick={()=>begin(v)}>Edit as new draft</button></div>}
      </div>)}
      {current&&<div className="kn-section"><h3>Current version v{current.version}</h3><ContentView version={current}/><p>Created by {current.operator} · <time dateTime={current.created_at} title={current.created_at}>{stamp(current.created_at)}</time></p><details><summary>Version details</summary><dl className="kn-facts"><div><dt>Content schema</dt><dd>{current.content_schema}</dd></div><div><dt>Digest</dt><dd>{current.digest}</dd></div></dl></details><div className="kn-actions"><button disabled={busy||preview} className="secondary" onClick={()=>begin(current)}>Edit as new version</button></div></div>}
      {prior.length>0&&<details className="kn-section"><summary>Previous versions ({prior.length})</summary>{prior.map(v=><div key={v.id}><p>v{v.version} · Superseded · <time dateTime={v.created_at}>{stamp(v.created_at)}</time></p>{preview&&<ContentView version={v}/>}</div>)}</details>}
    </>)}
  </div>;
}

export function KnowledgeSection({preview=false}:{preview?:boolean}={}) {
  const [kind,setKind] = useState<Kind>(kinds[0]);
  const [busy,setBusy] = useState(false);
  const drafts = useRef<Partial<Record<Kind,Draft>>>({});
  return <section className="kn-workspace" aria-label="Knowledge versioning">
    <div className="kn-intro"><p>Set the services you offer, the businesses you want to target and how saved leads are assessed.</p>{preview&&<p className="kn-preview-note"><strong>Read-only examples.</strong> These illustrative versions aren’t saved to your workspace.</p>}</div>
    <div className="kn-layout"><nav className="kn-categories" aria-label="Knowledge categories">{kinds.map(key=><button type="button" key={key} disabled={busy} aria-pressed={key===kind} onClick={()=>setKind(key)}>{labels[key]}</button>)}</nav>
      <label className="kn-mobile">Knowledge category<select disabled={busy} value={kind} onChange={e=>setKind(e.target.value as Kind)}>{kinds.map(key=><option key={key} value={key}>{labels[key]}</option>)}</select></label>
      <Category key={`${kind}:${preview}`} kind={kind} drafts={drafts.current} isBusy={setBusy} preview={preview}/>
    </div>
  </section>;
}
