import {useEffect, useRef, useState} from 'react';
import {loadSkills, previewDraft, type DraftRequest, type InputField, type Inputs, type PlanPreview, type Skill, type Value} from './api';
import './skill-draft.css';
import {defaultFilters,searchStored,type CompanySummary} from '../search-compare/api';
import {Icon,type IconName} from '../ui/Icon';
import {previewSearch,type DiscoverPreview} from '../discovery/previewData';
import {previewSkills,previewPlan} from './previewData';
import type {ResearchSkill} from '../company-profile/intelligence';

const display = (v: Value | undefined) => v === null || v === undefined || v === '' ? 'Not specified' : String(v);
const choiceLabels: Record<string, string> = {synthetic_directory_v1: 'Synthetic directory recording', none: 'No provider selected', ollama: 'Ollama (unavailable)', openai: 'OpenAI (unavailable)', website_modernization: 'Website modernization', homepage: 'Homepage only', public_business_channel: 'Public business channels'};
const choiceLabel = (v: string) => choiceLabels[v] ?? v;
const fieldValue = (field: InputField, draft: Inputs) => Object.hasOwn(draft, field.key) ? draft[field.key] : field.default;

function BusinessPicker({id,value,companyId,companyName,onChange,error,required,preview}:{preview?:DiscoverPreview;id:string;value:Value;companyId:string|null;companyName?:string;onChange:(v:Value)=>void;error?:string;required:boolean}) {
  const [query,setQuery]=useState('');
  const [open,setOpen]=useState(!value);
  const [results,setResults]=useState<CompanySummary[]>([]);
  const [status,setStatus]=useState('');
  const [busy,setBusy]=useState(false);
  const [chosen,setChosen]=useState<{id:string;name:string}|null>(null);
  const pending=useRef<AbortController|null>(null);
  useEffect(()=>()=>pending.current?.abort(),[]);
  const selectedName=chosen&&chosen.id===value?chosen.name:value===companyId?companyName:undefined;
  async function find(){
    pending.current?.abort();
    const controller=new AbortController();pending.current=controller;setBusy(true);setStatus('');
    try{
      const page=preview?previewSearch(preview,query.trim(),defaultFilters,0):await searchStored(query.trim(),defaultFilters,0,controller.signal);
      if(!controller.signal.aborted){setResults(page.items);setStatus(page.total===0?'No matching businesses':page.total>page.items.length?'Refine search to see other businesses':'');}
    }catch{if(!controller.signal.aborted)setStatus('Unable to load businesses. Retry search.');}
    finally{if(pending.current===controller){pending.current=null;setBusy(false);}}
  }
  return <div className="skill-business-picker">
    <div className="skill-business-current">
      <strong>{value?(selectedName??'Stored business selected'):'No business selected'}</strong>
      <button type="button" className="secondary" aria-expanded={open} onClick={()=>setOpen(v=>!v)}>{open?'Close picker':value?'Change business':'Choose business'}</button>
    </div>
    {open&&<div className="skill-business-search">
      <label htmlFor={id+'-search'}>Find a stored business</label>
      <div className="search-row"><input id={id+'-search'} maxLength={200} value={query} onChange={e=>{pending.current?.abort();pending.current=null;setBusy(false);setResults([]);setStatus('');setQuery(e.target.value);}} onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();void find();}}} placeholder="Name, website or location"/><button type="button" disabled={busy} onClick={()=>void find()}>{busy?'Searching…':'Find'}</button></div>
      {status&&<p role="status">{status}</p>}
      {results.length>0&&<ul className="skill-business-options">{results.map(c=><li key={c.id}><button type="button" className="secondary" onClick={()=>{setChosen({id:c.id,name:c.business_name??c.website_url??'Unknown business'});onChange(c.id);setOpen(false);}}>{c.business_name??c.website_url??'Unknown business'}<span>{[c.industry,c.city,c.country].filter(Boolean).join(' · ')}</span></button></li>)}</ul>}
      {companyId&&value!==companyId&&<button type="button" className="secondary" onClick={()=>{onChange(companyId);setOpen(false);}}>Use selected company</button>}
    </div>}
    <details className="skill-technical-id"><summary>Enter business ID</summary><label htmlFor={id}>Stored company ID{required?' (required)':''}</label><input id={id} value={value??''} aria-invalid={Boolean(error)} aria-describedby={error?id+'-error':undefined} maxLength={200} onChange={e=>{setChosen(null);onChange(e.target.value);}}/></details>
  </div>;
}
function ConfigurationField({field, value, error, companyId, companyName, onChange,preview}: {preview?:DiscoverPreview;
  field: InputField; value: Value; error?: string; companyId: string | null; companyName?:string; onChange: (v: Value) => void;
}) {
  const id = 'research-' + field.key;
  const attributes = {id, 'aria-invalid': Boolean(error), 'aria-describedby': error ? id + '-error' : undefined, required: field.required};
  return <div className="skill-field">
    {field.kind==='company'?<><span className="skill-field-label">Business{field.required?' (required)':''}</span><BusinessPicker id={id} value={value} companyId={companyId} companyName={companyName} onChange={onChange} error={error} required={field.required} preview={preview}/></>:<>
    <label htmlFor={id}>{field.label}{field.required ? ' (required)' : ''}</label>
    {field.kind === 'choice'
      ? <select {...attributes} value={value ?? ''} onChange={e => onChange(e.target.value)}>{field.choices.map(v => <option key={v} value={v}>{choiceLabel(v)}</option>)}</select>
      : <input {...attributes} type={field.kind === 'integer' ? 'number' : 'text'} value={value ?? ''}
        min={field.minimum ?? undefined} max={field.maximum ?? undefined} step={field.kind === 'integer' ? 1 : undefined}
        maxLength={field.kind === 'integer' ? undefined : 200} onChange={e => {
          const raw = e.target.value;
          onChange(field.kind === 'integer' ? raw === '' ? null : Number.isSafeInteger(Number(raw)) ? Number(raw) : raw : raw);
        }}/>}
    {field.kind === 'integer' && <small>Allowed: {field.minimum}–{field.maximum}</small>}</>}
    {error && <span className="skill-error" id={id + '-error'}>{error}</span>}
  </div>;
}
function Preview({plan, skill}: {plan: PlanPreview; skill: Skill}) {
  return <>
    <h3>{plan.valid ? skill.fields.length ? 'Valid configuration · execution unavailable' : 'Capability preview · configuration unavailable' : 'Configuration needs revision'}</h3>
    {!plan.valid && <ul className="skill-error">{Object.entries(plan.errors).map(([k,v]) => <li key={k}>{skill.fields.find(f => f.key === k)?.label ?? k}: {v}</li>)}</ul>}
    {plan.effective !== null && <div className="skill-effective"><dl>{skill.fields.map(f => <div key={f.key}><dt>{f.label}</dt>
      <dd>{f.kind==='company'&&plan.stored_target?plan.stored_target.business_name??plan.stored_target.company_id:f.kind === 'choice' && typeof plan.effective?.[f.key] === 'string' ? choiceLabel(String(plan.effective[f.key])) : display(plan.effective?.[f.key])}
      {plan.applied_defaults.includes(f.key) && <small> · default applied</small>}</dd></div>)}</dl></div>}
    {plan.stored_target && <div className="notice"><strong>{plan.stored_target.business_name ?? plan.stored_target.company_id}</strong>
      <p>Stored website: {plan.stored_target.website_url ?? 'Not discovered'}</p><p>Identity: {plan.stored_target.identity_status} · Website: {plan.stored_target.website_status}</p></div>}
    {plan.blockers.length>0&&<><h3>Execution blockers</h3><ul>{plan.blockers.map(b => <li key={b}>{b}</li>)}</ul></>}
    <details><summary>Advanced details</summary><div className="research-plan-limits"><div><span>External requests</span><strong>{plan.authorized_external_requests}</strong></div><div><span>Model calls</span><strong>{plan.authorized_model_calls}</strong></div></div><dl><dt>Intended provider</dt><dd>{plan.provider_selection ? choiceLabel(plan.provider_selection) : 'Not validated'}</dd></dl>

      <ul>{plan.restrictions.map(r=><li key={r}>{r}</li>)}</ul>
      <dl>{Object.entries(plan.requested.inputs).map(([k,v]) => <div key={k}><dt>{k}</dt><dd>{display(v)}</dd></div>)}</dl>
      <p>Draft v{plan.schema_version} · Skill v{plan.requested.skill_version}</p>
      <ul>{plan.policy_refs.map(p => <li key={p}>{p}</li>)}</ul>
      <h4>Evidence required</h4><ul>{plan.evidence_requirements.map(e => <li key={e}>{e}</li>)}</ul>
    </details>
  </>;
}
export function SkillLauncher({companyId,companyName,preview,onRecorded,onLive,intent,visible=true}: {visible?:boolean;intent?:{skill?:ResearchSkill;sequence:number};companyId: string | null;companyName?:string;preview?:DiscoverPreview;onRecorded?:()=>void;onLive?:()=>void}) {
  const seenIntent=useRef<number>(-1);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [registryError, setRegistryError] = useState('');
  const [retry, setRetry] = useState(0);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<string, Inputs>>({});
  const [plan, setPlan] = useState<PlanPreview | null>(null);
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const [advanced,setAdvanced]=useState(false);
  const request = useRef<AbortController | null>(null);
  const triggers = useRef(new Map<string, HTMLButtonElement>());
  const heading = useRef<HTMLHeadingElement>(null);
  const previewHeading = useRef<HTMLHeadingElement>(null);
  const active = skills.find(s => s.skill_id === activeId);
  const draft = active ? drafts[active.skill_id] ?? {} : {};
  useEffect(() => {
    const controller = new AbortController();
    setRegistryError('');
    (preview?Promise.resolve(previewSkills):loadSkills(controller.signal)).then(result => {if (!controller.signal.aborted) setSkills(result);})
      .catch((err: unknown) => {if (!controller.signal.aborted) setRegistryError(err instanceof Error ? err.message : 'Skills unavailable.');});
    return () => controller.abort();
  }, [retry,preview]);
  useEffect(() => () => {request.current?.abort();}, []);
  useEffect(()=>{if(!visible)invalidate();},[visible]);
  useEffect(() => {if (activeId&&active) heading.current?.focus({preventScroll:true});}, [activeId,active]);
  useEffect(()=>{
    if(!visible||!intent||!skills.length||seenIntent.current===intent.sequence)return;
    seenIntent.current=intent.sequence;
    invalidate();setAdvanced(false);
    const chosen=skills.find(s=>s.skill_id===intent.skill);
    if(!chosen){setActiveId(null);return;}
    setDrafts(old=>({...old,[chosen.skill_id]:{...old[chosen.skill_id],...(companyId&&chosen.fields.some(f=>f.kind==='company')?{company_id:companyId}:{}),...(companyName&&chosen.skill_id==='business_discovery'?{query:companyName}:{})}}));
    setActiveId(chosen.skill_id);
  },[intent,skills,companyId,companyName,visible]);
  useEffect(() => {if (plan) {if(active?.fields.some(f=>f.kind==='integer'&&plan.errors[f.key]))setAdvanced(true);previewHeading.current?.focus();}}, [plan]);
  function invalidate() {
    request.current?.abort(); request.current = null;
    setPending(false); setPlan(null); setError('');
  }
  function select(skill: Skill) {
    if (activeId === skill.skill_id) {heading.current?.focus(); return;}
    invalidate();
    setDrafts(old => Object.hasOwn(old, skill.skill_id) ? old : {...old, [skill.skill_id]:
      companyId && skill.fields.some(f => f.kind === 'company') ? {company_id: companyId} : {}});
    setAdvanced(false);setActiveId(skill.skill_id);
  }
  function dismiss(discard=false) {
    invalidate();
    if (activeId) {
      const id = activeId;
      if(discard)setDrafts(old => {const next = {...old}; delete next[id]; return next;});
      requestAnimationFrame(()=>triggers.current.get(id)?.focus());
    }
    setActiveId(null);setAdvanced(false);
  }
  function update(skill: Skill, key: string, value: Value) {
    invalidate();
    setDrafts(old => ({...old, [skill.skill_id]: {...old[skill.skill_id], [key]: value}}));
  }
  async function submit(skill: Skill) {
    invalidate();
    const controller = new AbortController();
    request.current = controller; setPending(true);
    const payload: DraftRequest = {schema_version: 1, skill_id: skill.skill_id, skill_version: skill.version, inputs: {...draft}};
    try {
      const result = preview?previewPlan(payload,preview):await previewDraft(payload, controller.signal);
      if (request.current === controller && !controller.signal.aborted) setPlan(result);
    } catch (err: unknown) {
      if (request.current === controller && !controller.signal.aborted) setError(err instanceof Error ? err.message : 'Preview unavailable.');
    } finally {
      if (request.current === controller) {request.current = null; setPending(false);}
    }
  }
  const task=(skill:Skill,icon:IconName,primary=false)=><button type="button" key={skill.skill_id} ref={el=>{if(el)triggers.current.set(skill.skill_id,el);else triggers.current.delete(skill.skill_id);}} className={'secondary research-task'+(primary?' research-task-primary':'')} onClick={()=>select(skill)}><Icon name={icon}/><span>{skill.label}</span><Icon name="chevron"/></button>;
  const discovery=skills.filter(s=>['business_discovery','opportunity_finder'].includes(s.skill_id));
  const investigation=skills.filter(s=>['website_audit','contact_research','deep_investigation'].includes(s.skill_id));
  const other=skills.filter(s=>!discovery.includes(s)&&!investigation.includes(s));
  return <section className="search-panel skill-launcher" aria-label="Research skills">

    {!active&&onLive&&<button type="button" className="secondary research-live-entry" aria-label="Live discovery" onClick={onLive}><Icon name="discover"/><span><strong>Live discovery</strong><small>Find businesses on the web with sources</small></span><Icon name="chevron"/></button>}
    {registryError ? <div role="alert" className="notice">{registryError} <button className="secondary" type="button" onClick={() => setRetry(n => n+1)}>Retry skills</button></div>
      : skills.length === 0 ? <p role="status">Loading research skills…</p> : !active&&<div className="research-task-groups">
      <h3>Research planning</h3><p>Configure a research plan without running a new search.</p><div className="research-task-grid">{discovery.map(skill=>task(skill,skill.skill_id==='business_discovery'?'discover':'overview',true))}</div>
      <h3>Investigation plans</h3><div className="research-task-list">{investigation.map(skill=>task(skill,skill.skill_id==='website_audit'?'evidence':skill.skill_id==='contact_research'?'assistant':'discover'))}</div>
      {onRecorded&&<button type="button" className="secondary research-task" onClick={onRecorded}><Icon name="refresh"/><span>Recorded discovery</span><Icon name="chevron"/></button>}
      {other.length>0&&<details className="research-other"><summary>Other research tools</summary>{other.map(skill=>task(skill,'overview'))}</details>}
    </div>}
    {active && <div className="skill-panel" onKeyDown={e => {if (e.key === 'Escape') {e.stopPropagation(); dismiss(true);}}}>
      <div className="section-title"><h2 ref={heading} tabIndex={-1}>{active.label}</h2><button className="secondary" type="button" onClick={()=>dismiss()}>All tasks</button></div>

      <div className="skill-layout">
        <form noValidate onSubmit={e => {e.preventDefault(); void submit(active);}}>
          {active.fields.length === 0 && <p>This skill has no supported configuration fields yet.</p>}
          <div className="skill-fields">{active.fields.filter(f=>f.kind!=='integer').map(f=><ConfigurationField key={active.skill_id+f.key} field={f} value={fieldValue(f,draft)} error={plan?.errors[f.key]} companyId={companyId} companyName={companyName} preview={preview} onChange={v=>update(active,f.key,v)}/>)}</div>
          <details className="skill-advanced" open={advanced} onToggle={e=>setAdvanced(e.currentTarget.open)}><summary>Advanced configuration</summary>
            <div className="skill-fields">{active.fields.filter(f=>f.kind==='integer').map(f=><ConfigurationField key={active.skill_id+f.key} field={f} value={fieldValue(f,draft)} error={plan?.errors[f.key]} companyId={companyId} companyName={companyName} preview={preview} onChange={v=>update(active,f.key,v)}/>)}</div>
            <p>{active.description} · Skill version {active.version}</p><h3>Required capabilities</h3>
            <ul className="skill-capabilities">{active.capabilities.map(c=><li key={c.id}><strong>{c.available?'Available':'Unavailable'}</strong> — {c.reason}</li>)}</ul>
            <p>Sources: {active.source_requirements.map(choiceLabel).join(', ')||'None'}<br/>Model requirements: {active.model_requirements.map(choiceLabel).join(', ')||'None'}</p>
          </details>
          <button type="submit" disabled={pending}>{pending ? 'Validating…' : 'Preview effective plan'}</button>
        </form>
        {(pending||plan||error)&&<section className="skill-preview" aria-label="Effective research plan" aria-busy={pending}>
          <h2 ref={previewHeading} tabIndex={-1}>Effective plan</h2>
          {pending&&<p role="status">Validating plan…</p>}
          {error && <p role="alert" className="skill-error">{error}</p>}
          {plan && <Preview plan={plan} skill={active}/>}
          {plan&&<p>{active.reason}</p>}
        </section>}
      </div>
    </div>}
  </section>;
}
