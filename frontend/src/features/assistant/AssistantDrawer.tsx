import {useEffect,useRef,useState} from 'react';
import {assistantTurn,companyName,type TurnResponse} from './api';
import {searchCompanies} from '../../discovery/api';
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

export function AssistantDrawer({open,onClose,context,onCompany,onResearch}:{open:boolean;onClose:()=>void;context:AskAiContext;onCompany:(id:string,section:string)=>void;onResearch:(id:string,name:string,skill:ResearchSkill)=>void}){
  const [entries,setEntries]=useState<Entry[]>([]);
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
  useEffect(()=>{if(open)composer.current?.focus();},[open]);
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
    if(!context.companyId)return;
    const controller=new AbortController();
    companyName(context.companyId,controller.signal).then(name=>{
      if(!controller.signal.aborted&&name)setCompany({id:context.companyId as string,name});
    }).catch(()=>{});
    return ()=>controller.abort();
  },[context.companyId,context.surface]);
  useEffect(()=>()=>{mutation.current?.abort();search.current?.abort();},[]);
  useEffect(()=>{const node=log.current;if(node)node.scrollTop=node.scrollHeight;},[entries,loading]);

  const activeCompany=selected[0]??(company?.id===context.companyId?company:null);
  const selectedId=activeCompany?.id??context.companyId;
  const compareIds=Array.from(new Set([...(context.companyId?[context.companyId]:[]),...selected.map(c=>c.id)]));
  const ready=intent==='compare'?compareIds.length>=2&&compareIds.length<=4:Boolean(selectedId);
  const scope=[SURFACE_HINT[context.surface]??context.surface,intent==='compare'?compareIds.length+' selected businesses':activeCompany?.name??(selectedId?'Selected business':'No business selected')].join(' · ');

  async function find(){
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
        <div><h2>Ask AI</h2><p className="ws-ai-scope">{scope}</p><p className="ws-ai-scope">Local records only</p></div>
        <button type="button" className="ws-ai-close" aria-label="Close Ask AI" onClick={onClose}>Close</button>
      </header>
      <div className="ws-ai-body" ref={log} tabIndex={0} aria-label="Conversation" aria-live="polite">
        {entries.length===0?<div className="ws-ai-intro">
          <p>Ask about saved businesses, compare them, or prepare a research plan. This assistant reads local records only.</p>
          {selectedId&&<ul className="ws-ai-suggestions">{suggestions.map(({text,intent:next})=><li key={text}><button type="button" onClick={()=>void send(text,next)} disabled={loading}>{text}</button></li>)}</ul>}
        </div>:entries.map((entry,index)=>{
          const response=entry.response;const draft=response?.draft;
          const skill=draft?.skill_id==='website_audit'||draft?.skill_id==='contact_research'?draft.skill_id:null;
          const citation=response?.citations.find(c=>c.kind==='company'&&c.id===entry.companyId);
          return entry.role==='user'?<div className="ws-ai-turn is-user" key={index}><small>{entry.scope}</small><p>{entry.text}</p></div>:
            <div className="ws-ai-turn is-assistant" key={index}>
              <small>{response?.generated?'Generated response':'Local record summary'}</small>
              {([['Found in records',response?.facts],['What it may mean',response?.inference],['Still unknown',response?.unknowns]] as const).map(([label,lines])=>lines?.length?<section key={label}><h3>{label}</h3><ul>{lines.map((line,i)=><li key={i}>{line}</li>)}</ul></section>:null)}
              {response?.citations.length?<div className="ws-ai-citations"><strong>Stored records</strong><ul>{response.citations.map(c=>{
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
      <form className="ws-ai-composer" onSubmit={event=>{event.preventDefault();void send(input);}}>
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
      </form>
    </aside>
  </>;
}
