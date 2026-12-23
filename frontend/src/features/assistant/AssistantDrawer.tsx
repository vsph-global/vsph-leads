import {useEffect,useMemo,useRef,useState} from 'react';
import {assistantTurn,companyName,type TurnResponse} from './api';
import {searchCompanies} from '../../discovery/api';
import {makeDiscoverPreview,previewRanked} from '../../discovery/previewData';
import type {ResearchSkill} from '../../company-profile/intelligence';
import './assistant.css';
import {ThinkingLoader} from '../../ui/vendor/affectui/ThinkingLoader';

export interface AskAiContext {surface:string;companyId:string|null;}
type Entry = {role:'user'|'assistant';text:string;scope:string;companyId:string|null;response?:TurnResponse};
type Intent = 'explain'|'lookup'|'compare'|'draft';
type Business={id:string;name:string};
const INTENTS:{id:Intent;label:string}[] = [
  {id:'explain',label:'Explain evidence'},
  {id:'lookup',label:'Find business'},
  {id:'compare',label:'Compare businesses'},
  {id:'draft',label:'Draft a plan'},
];
const SURFACE_HINT:Record<string,string>={overview:'Overview',discover:'Discover',knowledge:'Knowledge',operations:'Settings'};
const sections={company:'Overview',audit:'Audit',opportunity:'Opportunity',contact:'Contacts',run:'Investigation'} as const;
const labels:Partial<Record<ResearchSkill,string>>={website_audit:'Website audit',contact_research:'Contact research'};

/** A static example grounded entirely in the same fictional Discover records. */
function exampleConversation(context:AskAiContext):Entry[] {
  const fixture=makeDiscoverPreview(new URL(window.location.href).searchParams.get('scenario'));
  const assessments=previewRanked(fixture);
  const preferred=assessments.find(o=>o.outcome==='qualified')?.company_id;
  const first=fixture.records.find(c=>c.id===context.companyId)??fixture.records.find(c=>c.id===preferred)??fixture.records[0];
  if(!first)return [];
  const second=fixture.records.find(c=>c.id!==first.id&&c.latest_audit?.status==='partial')??fixture.records.find(c=>c.id!==first.id);
  const examples=second?[first,second]:[first];
  const name=first.business_name??'Example business';
  const scope='Fictional example records';
  const facts=examples.flatMap(c=>{
    const assessment=assessments.find(o=>o.company_id===c.id);
    const audit=c.latest_audit;
    const label=c.business_name??'Example business';
    return [
      label+(c.industry?' · '+c.industry:'')+(c.city?' · '+c.city:'')+'.',
      audit?'Example audit: '+audit.measured_checks+' of '+audit.intended_checks+' checks recorded ('+audit.status+').':'No captured audit is recorded for this example.',
      ...(assessment?['Example assessment: '+assessment.outcome+'; score interval '+assessment.lower+'–'+assessment.upper+'.']:[])
    ];
  });
  const primary=assessments.find(o=>o.company_id===first.id);
  const question=context.companyId?'What evidence is recorded for '+name+'?':'Which example business should I review first?';
  const response:TurnResponse={turn_id:'preview-ask-ai',status:'ok',generated:false,facts,
    inference:[primary?.outcome==='qualified'?'The example assessment makes '+name+' a candidate for review. Qualification is not proof of purchase intent.':'The sample records can guide what to inspect next; unanswered evidence gaps need more research.'],
    unknowns:['These are fictional training records, not verified real businesses, contacts or buying intent. No external model or live provider was called.'],
    citations:examples.map(c=>({kind:'company',id:c.id,label:c.business_name??'Example business'})),draft:null};
  return [{role:'user',text:question,scope,companyId:first.id},{role:'assistant',text:question,scope,companyId:first.id,response}];
}

export function AssistantDrawer({open,onClose,context,onCompany,onResearch,preview=false}:{open:boolean;onClose:()=>void;context:AskAiContext;onCompany:(id:string,section:string)=>void;onResearch:(id:string,name:string,skill:ResearchSkill)=>void;preview?:boolean}){
  const [entries,setEntries]=useState<Entry[]>([]);
  const sampleEntries=useMemo(()=>preview?exampleConversation(context):[],[preview,context.companyId,context.surface]);
  const displayEntries=preview?sampleEntries:entries;
  const [input,setInput]=useState('');
  const [intent,setIntent]=useState<Intent>('explain');
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');
  const [company,setCompany]=useState<Business|null>(null);
  const [selected,setSelected]=useState<Business[]>([]);
  const [query,setQuery]=useState('');
  const [results,setResults]=useState<Business[]>([]);
  const [finding,setFinding]=useState(false);
  const [findNotice,setFindNotice]=useState('');
  const [narrow,setNarrow]=useState(()=>window.matchMedia('(max-width: 1199px)').matches);
  const mutation=useRef<AbortController|null>(null);
  const search=useRef<AbortController|null>(null);
  const composer=useRef<HTMLTextAreaElement|null>(null);
  const drawer=useRef<HTMLElement|null>(null);
  const log=useRef<HTMLDivElement|null>(null);

  useEffect(()=>{
    const media=window.matchMedia('(max-width: 1199px)');
    const update=()=>setNarrow(media.matches);media.addEventListener('change',update);
    return ()=>media.removeEventListener('change',update);
  },[]);
  useEffect(()=>{if(open){if(preview||window.matchMedia('(max-width:1199px)').matches)drawer.current?.querySelector<HTMLButtonElement>('.ws-ai-close')?.focus();else composer.current?.focus();}},[open,preview]);
  useEffect(()=>{
    if(!open)return;
    const dismiss=(event:KeyboardEvent)=>{
      if(event.key==='Escape'){event.preventDefault();event.stopPropagation();onClose();}
    };
    document.addEventListener('keydown',dismiss,true);
    return ()=>document.removeEventListener('keydown',dismiss,true);
  },[open,onClose]);
  useEffect(()=>{
    setCompany(null);setSelected([]);setResults([]);setQuery('');setFindNotice('');
    search.current?.abort();search.current=null;setFinding(false);
    if(preview||!context.companyId)return;
    const controller=new AbortController();
    companyName(context.companyId,controller.signal).then(name=>{
      if(!controller.signal.aborted&&name)setCompany({id:context.companyId as string,name});
    }).catch(()=>{});
    return ()=>controller.abort();
  },[context.companyId,context.surface,preview]);
  useEffect(()=>()=>{mutation.current?.abort();search.current?.abort();},[]);
  useEffect(()=>{const node=log.current;if(node)node.scrollTop=preview?0:node.scrollHeight;},[displayEntries,loading,preview]);

  const activeCompany=selected[0]??(company?.id===context.companyId?company:null);
  const selectedId=activeCompany?.id??context.companyId;
  const compareIds=Array.from(new Set([...(context.companyId?[context.companyId]:[]),...selected.map(c=>c.id)]));
  const ready=intent==='compare'?compareIds.length>=2&&compareIds.length<=4:Boolean(selectedId);
  const scope=[SURFACE_HINT[context.surface]??context.surface,intent==='compare'?compareIds.length+' selected businesses':activeCompany?.name??(selectedId?'Selected business':'No business selected')].join(' · ');

  async function find(){
    if(preview)return;
    search.current?.abort();const controller=new AbortController();search.current=controller;setFinding(true);setFindNotice('');
    try{
      const page=await searchCompanies(query.trim(),0,controller.signal);
      if(controller.signal.aborted)return;
      setResults(page.items.map(c=>({id:c.id,name:c.business_name??c.website_url??'Unknown business'})));
      setFindNotice(page.total===0?'No matching stored businesses.':page.total>page.items.length?'Refine your search for other records.':'');
    }catch{if(!controller.signal.aborted)setFindNotice('Could not find stored businesses. Try again.');}
    finally{if(search.current===controller){search.current=null;setFinding(false);}}
  }
  async function send(text:string,nextIntent:Intent=intent){
    if(preview)return;
    const message=text.trim();
    const ids=nextIntent==='compare'?compareIds:[];
    if(!message||loading||mutation.current||(nextIntent==='compare'?ids.length<2||ids.length>4:!selectedId))return;
    const controller=new AbortController();const sentScope=scope;const target=selectedId;
    mutation.current=controller;setLoading(true);setError('');setInput('');setIntent(nextIntent);
    setEntries(previous=>[...previous,{role:'user',text:message,scope:sentScope,companyId:target}]);
    try{
      const response=await assistantTurn(message,nextIntent,nextIntent==='compare'?null:target,ids,controller.signal);
      if(!controller.signal.aborted)setEntries(previous=>[...previous,{role:'assistant',text:message,scope:sentScope,companyId:target,response}]);
    }catch{if(!controller.signal.aborted)setError('The assistant could not answer. Try again.');}
    finally{if(mutation.current===controller){setLoading(false);mutation.current=null;if(open)requestAnimationFrame(()=>composer.current?.focus());}}
  }
  function stop(){
    mutation.current?.abort();mutation.current=null;setLoading(false);setError('Request cancelled.');
  }
  const suggestions:{text:string;intent:Intent}[]=[
    {text:'Summarize recorded evidence',intent:'explain'}, {text:'What remains unknown?',intent:'lookup'},
    {text:'Draft a website audit',intent:'draft'}, {text:'Draft contact research',intent:'draft'},
  ];
  return <>
    <div className={'ws-ai-scrim'+(open?' is-open':'')} aria-hidden="true" onClick={onClose}/>
    <aside ref={drawer} id="workspace-ai" className={'ws-ai'+(open?' is-open':'')} role={narrow?'dialog':'complementary'} aria-modal={narrow&&open?true:undefined} aria-label="Ask AI assistant" aria-hidden={!open} inert={!open?true:undefined}
      onKeyDown={event=>{
        if(event.key==='Escape'){event.stopPropagation();onClose();return;}
        if(narrow&&event.key==='Tab'){
          const controls=Array.from(drawer.current?.querySelectorAll<HTMLElement>('button:not(:disabled),input:not(:disabled),textarea:not(:disabled),[tabindex="0"]')??[]).filter(node=>node.getClientRects().length>0);
          if(!controls.length)return;
          if(event.shiftKey&&document.activeElement===controls[0]){event.preventDefault();controls.at(-1)?.focus();}
          if(!event.shiftKey&&document.activeElement===controls.at(-1)){event.preventDefault();controls[0].focus();}
        }
      }}>
      <header className="ws-ai-head">
        <div><h2>Ask AI</h2>{preview?<p className="ws-ai-scope">Fictional example · read-only</p>:<><p className="ws-ai-scope">{scope}</p><p className="ws-ai-scope">Local records only</p></>}</div>
        <button type="button" className="ws-ai-close" aria-label="Close Ask AI" onClick={onClose}>Close</button>
      </header>
      <div className="ws-ai-body" ref={log} tabIndex={0} aria-label="Conversation" aria-live="polite">
        {displayEntries.length===0?<div className="ws-ai-intro">
          <p>{preview?'This preview contains no example businesses.':'Ask about saved businesses, compare them, or prepare a research plan. This assistant reads local records only.'}</p>
          {!preview&&selectedId&&<ul className="ws-ai-suggestions">{suggestions.map(({text,intent:next})=><li key={text}><button type="button" onClick={()=>void send(text,next)} disabled={loading}>{text}</button></li>)}</ul>}
        </div>:displayEntries.map((entry,index)=>{
          const response=entry.response;const draft=response?.draft;
          const skill=draft?.skill_id==='website_audit'||draft?.skill_id==='contact_research'?draft.skill_id:null;
          const citation=response?.citations.find(c=>c.kind==='company'&&c.id===entry.companyId);
          return entry.role==='user'?<div className="ws-ai-turn is-user" key={index}><small>{entry.scope}</small><p>{entry.text}</p></div>:
            <div className="ws-ai-turn is-assistant" key={index}>
              <small>{preview?'Example record summary':response?.generated?'Generated response':'Local record summary'}</small>
              {([[preview?'From example records':'Found in records',response?.facts],['What it may mean',response?.inference],['Still unknown',response?.unknowns]] as const).map(([label,lines])=>lines?.length?<section key={label}><h3>{label}</h3><ul>{lines.map((line,i)=><li key={i}>{line}</li>)}</ul></section>:null)}
              {response?.citations.length?<div className="ws-ai-citations"><strong>{preview?'Example records':'Stored records'}</strong><ul>{response.citations.map(c=>{
                const id=c.kind==='company'?c.id:entry.companyId;
                return <li key={c.kind+c.id}>{id?<button type="button" className="ws-ai-text-link" onClick={()=>onCompany(id,sections[c.kind])}>{c.label}</button>:c.label}</li>;
              })}</ul></div>:null}
              {draft&&skill&&citation?<div className="ws-ai-draft"><strong>{labels[skill]} draft</strong><p>{draft.note}</p><button type="button" className="secondary" onClick={()=>onResearch(citation.id,citation.label,skill)}>Open research plan</button></div>:null}
              {response&&response.status!=='ok'?<p className="ws-ai-status" role="status">Choose a business, or try another question.</p>:null}
            </div>;
        })}
        {loading&&<div className="ws-ai-pending"><ThinkingLoader phases={['Checking saved records…']} phase={0} variant="plain"/></div>}
      </div>
      {error&&<p className="ws-ai-error" role="alert">{error}</p>}
      {preview?<form className="ws-ai-composer is-preview" onSubmit={event=>event.preventDefault()}>
        <p className="ws-ai-preview-note">This is a sample conversation. Open the workspace to ask your own question.</p>
        <label className="ws-ai-input"><span className="ws-ai-sr-only">Assistant question</span><textarea rows={2} disabled placeholder="Read-only preview"/></label>
        <div className="ws-ai-actions"><small>No model calls in preview.</small><button type="submit" className="ws-ai-send" disabled>Send</button></div>
      </form>:<form className="ws-ai-composer" onSubmit={event=>{event.preventDefault();void send(input);}}>
        <div className="ws-ai-intents" role="group" aria-label="Answer intent">
          {INTENTS.map(option=><button key={option.id} type="button" aria-pressed={intent===option.id} disabled={loading} onClick={()=>{setIntent(option.id);setSelected([]);setResults([]);setFindNotice('');}}>{option.label}</button>)}
        </div>
        {(!context.companyId||intent==='compare'||selected.length>0)&&<div className="ws-ai-picker">
          <label>Find stored businesses<input value={query} maxLength={200} onChange={e=>setQuery(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();void find();}}}/></label>
          <button type="button" className="secondary" disabled={finding||loading} onClick={()=>void find()}>{finding?'Searching…':'Find'}</button>
          {findNotice&&<small role="status">{findNotice}</small>}
          {selected.length>0&&<div className="ws-ai-selected">{selected.map(c=><button type="button" key={c.id} aria-label={'Remove '+c.name} onClick={()=>setSelected(old=>old.filter(v=>v.id!==c.id))}>{c.name} ×</button>)}</div>}
          {results.length>0&&<div className="ws-ai-results">{results.map(c=><button type="button" className="secondary" key={c.id} disabled={loading||selected.some(s=>s.id===c.id)||(intent==='compare'&&(c.id===context.companyId||compareIds.length>=4))} onClick={()=>{setSelected(old=>intent==='compare'?[...old,c]:[c]);setResults([]);setFindNotice('');}}>{c.name}</button>)}</div>}
        </div>}
        <label className="ws-ai-input"><span className="ws-ai-sr-only">Assistant question</span>
          <textarea ref={composer} rows={2} value={input} maxLength={2000} disabled={loading}
            placeholder={intent==='compare'?'Compare the selected businesses…':selectedId?'Ask about recorded evidence…':'Find a business to continue'}
            onChange={event=>setInput(event.target.value)}
            onKeyDown={event=>{if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();void send(input);}}}/>
        </label>
        <div className="ws-ai-actions">
          <small>{intent==='compare'?'Select 2–4 distinct businesses.':'Research runs only after you choose to run a plan.'}</small>
          {loading?<button type="button" className="ws-ai-send" onClick={stop}>Stop</button>:<button type="submit" className="ws-ai-send" disabled={!ready||!input.trim()}>Send</button>}
        </div>
      </form>}
    </aside>
  </>;
}
