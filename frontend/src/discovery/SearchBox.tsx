import {useEffect,useLayoutEffect,useRef,useState,type KeyboardEvent,type RefObject} from 'react';
import {Icon} from '../ui/Icon';
import {MAX_QUERY,buildSuggestions,normalizeQuery,readHistory,rememberSearch,saveHistory} from './searchHistory';

type Props={draft:string;onDraft:(value:string)=>void;onSubmit:(value:string)=>void;onBrowseAll:()=>void;inputRef:RefObject<HTMLInputElement|null>;preview:boolean;ranked?:boolean;suggestions:readonly string[]};
export function SearchBox({draft,onDraft,onSubmit,onBrowseAll,inputRef,preview,ranked=false,suggestions}:Props){
  const [open,setOpen]=useState(false);
  const [recent,setRecent]=useState(()=>readHistory(preview));
  const form=useRef<HTMLFormElement>(null),panel=useRef<HTMLDivElement>(null);
  const composing=useRef(false);
  const {history,ideas,custom}=buildSuggestions(draft,recent,suggestions);
  const canBrowse=!normalizeQuery(draft);
  const visible=open&&Boolean(history.length||ideas.length||custom||canBrowse);

  function updateRecent(values:string[]){
    setRecent(values);saveHistory(preview,values);
  }
  function submit(value:string){
    const query=normalizeQuery(value);
    if(query)updateRecent(rememberSearch(recent,query));
    onDraft(query);
    inputRef.current?.focus({preventScroll:true});
    setOpen(false);
    onSubmit(query);
  }
  function browseAll(){
    onDraft('');inputRef.current?.focus({preventScroll:true});setOpen(false);onBrowseAll();
  }
  function remove(value?:string){
    // Restore focus before removing the currently focused control.
    inputRef.current?.focus({preventScroll:true});
    updateRecent(value===undefined?[]:recent.filter(r=>r!==value));
  }

  useEffect(()=>{
    if(!visible)return;
    const outside=(event:PointerEvent)=>{if(event.target instanceof Node&&!form.current?.contains(event.target))setOpen(false);};
    const close=()=>setOpen(false);
    document.addEventListener('pointerdown',outside,true);window.addEventListener('blur',close);
    return ()=>{document.removeEventListener('pointerdown',outside,true);window.removeEventListener('blur',close);};
  },[visible]);
  useLayoutEffect(()=>{
    if(!visible)return;
    function place(){
      const anchor=form.current?.getBoundingClientRect(),menu=panel.current;
      if(!anchor||!menu)return;
      const viewport=document.documentElement,margin=12,gap=6;
      const below=viewport.clientHeight-anchor.bottom-margin-gap,above=anchor.top-margin-gap;
      const upwards=below<220&&above>below;
      menu.dataset.side=upwards?'top':'bottom';
      menu.style.maxHeight=Math.max(0,Math.min(360,upwards?above:below))+'px';
    }
    place();
    window.addEventListener('resize',place);
    window.addEventListener('scroll',place,true);
    const observer=new ResizeObserver(place);
    if(form.current)observer.observe(form.current);
    return ()=>{observer.disconnect();window.removeEventListener('resize',place);window.removeEventListener('scroll',place,true);};
  },[visible]);

  function keyDown(event:KeyboardEvent<HTMLFormElement>){
    if(composing.current||event.nativeEvent.isComposing||event.keyCode===229)return;
    if(event.key==='Escape'&&visible){
      event.preventDefault();event.stopPropagation();
      inputRef.current?.focus({preventScroll:true});setOpen(false);return;
    }
    if(event.key!=='ArrowDown'&&event.key!=='ArrowUp')return;
    if(!visible&&event.target!==inputRef.current)return;
    event.preventDefault();setOpen(true);
    const direction=event.key==='ArrowDown'?1:-1;
    const move=()=>{
      const choices=Array.from(panel.current?.querySelectorAll<HTMLButtonElement>('[data-search-choice]')??[]);
      if(!choices.length)return;
      const index=choices.findIndex(b=>b===document.activeElement);
      if(index===0&&direction<0){inputRef.current?.focus();return;}
      const next=index<0?(direction>0?0:choices.length-1):Math.min(choices.length-1,index+direction);
      choices[next]?.focus();
    };
    if(visible)move();else requestAnimationFrame(move);
  }

  const choice=(value:string,isRecent=false,label=value)=><button type="button" className="secondary search-choice" data-search-choice onClick={()=>submit(value)}><Icon name={isRecent?'history':'discover'}/><span>{label}</span></button>;
  return <form className="discover-compact-search" role="search" aria-label={ranked?"Assessment search":"Stored business search"} ref={form} autoComplete="off"
    onBlur={event=>{if(event.relatedTarget&&!event.currentTarget.contains(event.relatedTarget))setOpen(false);}}
    onKeyDown={keyDown} onSubmit={event=>{event.preventDefault();if(!composing.current)submit(draft);}}>
    <label htmlFor="query" className="discover-sr-only">Search by business, website, industry or location</label>
    <span id="discover-search-help" className="discover-sr-only">Use arrow keys to navigate searches, Enter to submit and Escape to dismiss.</span>
    <div className="discover-query">
      <Icon name="discover"/>
      <input ref={inputRef} id="query" value={draft} maxLength={MAX_QUERY} autoComplete="off" spellCheck={false}
        role="combobox" aria-haspopup="dialog" aria-expanded={visible} aria-controls={visible?'discover-search-suggestions':undefined} aria-describedby="discover-search-help"
        onFocus={()=>setOpen(true)} onClick={()=>setOpen(true)} onChange={event=>{onDraft(event.target.value);setOpen(true);}}
        onCompositionStart={()=>{composing.current=true;}} onCompositionEnd={()=>{composing.current=false;}}
        placeholder={ranked?"Search assessments":"Search stored businesses"}/>
      {draft&&<button type="button" className="secondary discover-icon-action" aria-label="Clear search input" title="Clear search input" onClick={()=>{onDraft('');inputRef.current?.focus({preventScroll:true});setOpen(true);}}><Icon name="close"/></button>}
      <button type="submit" className="secondary discover-icon-action" aria-label="Search" title="Search"><Icon name="arrow"/></button>
    </div>
    {visible&&<div ref={panel} id="discover-search-suggestions" className="discover-suggestions" role="dialog" aria-label="Search suggestions">
      {history.length>0&&<section aria-label="Recent searches">
        <div className="search-group-heading"><span>Recent searches</span><button type="button" className="secondary search-clear-history" onClick={()=>remove()}>Clear all</button></div>
        {history.map(value=><div className="search-recent-row" key={value}>{choice(value,true)}<button type="button" className="secondary search-remove-history" aria-label={'Remove recent search '+value} title="Remove recent search" onClick={()=>remove(value)}><Icon name="close"/></button></div>)}
      </section>}
      {ideas.length>0&&<section aria-label="Suggested searches"><div className="search-group-heading"><span>Suggested searches</span></div>{ideas.map(value=><div key={value}>{choice(value)}</div>)}</section>}
      {custom&&<section aria-label="Search query">{choice(custom,false,'Search for “'+custom+'”')}</section>}
      {canBrowse&&<section aria-label="Stored records"><button type="button" className="secondary search-choice" data-search-choice onClick={browseAll}><Icon name="layers"/><span>Browse all stored businesses</span></button><p className="discover-search-scope">Stored search does not perform live discovery.</p></section>}
    </div>}
  </form>;
}
