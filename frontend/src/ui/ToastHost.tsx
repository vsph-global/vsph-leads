import {useEffect,useRef,useState,useSyncExternalStore} from 'react';
import {Icon} from './Icon';
import './toast.css';

export type ToastTone='pending'|'success'|'info'|'error';
export type ToastInput={
  title:string;
  detail?:string;
  tone?:ToastTone;
  durationMs?:number;
  action?:{label:string;run:()=>void};
};
type ToastItem=ToastInput&{id:string;revision:number;returnFocus:HTMLElement|null};
type Snapshot={items:readonly ToastItem[];announcement:{text:string;revision:number}};
let snapshot:Snapshot={items:[],announcement:{text:'',revision:0}};
let sequence=0;
const subscribers=new Set<()=>void>();
const subscribe=(listener:()=>void)=>{subscribers.add(listener);return ()=>subscribers.delete(listener);};
const getSnapshot=()=>snapshot;
function publish(items:readonly ToastItem[], message?:string){
  snapshot={items,announcement:message===undefined?snapshot.announcement:{text:message,revision:snapshot.announcement.revision+1}};
  subscribers.forEach(listener=>listener());
}
function announcement(input:ToastInput){return [input.title,input.detail].filter(Boolean).join('. ');}
export function notify(input:ToastInput):string {
  const id='notice-'+(++sequence);
  const returnFocus=typeof document!=='undefined'&&document.activeElement instanceof HTMLElement?document.activeElement:null;
  const item:ToastItem={...input,id,revision:0,returnFocus};
  publish([...snapshot.items,item].slice(-5),announcement(input));
  return id;
}
export function updateToast(id:string,input:ToastInput){
  if(!snapshot.items.some(item=>item.id===id))return;
  publish(snapshot.items.map(item=>item.id===id?{...input,id,revision:item.revision+1,returnFocus:item.returnFocus}:item),announcement(input));
}
export function dismissToast(id:string){
  if(!snapshot.items.some(item=>item.id===id))return;
  publish(snapshot.items.filter(item=>item.id!==id));
}

// One independent deadline per notice. Hovering or keyboard focus pauses it;
// a pending operation remains visible until its caller resolves or cancels it.
function ToastCard({item}:{item:ToastItem}){
  const tone=item.tone??'info';
  const duration=item.durationMs??(tone==='pending'?0:item.action?8000:tone==='error'?6500:4500);
  const remaining=useRef(duration);
  const [hovered,setHovered]=useState(false);
  const [focused,setFocused]=useState(false);
  const card=useRef<HTMLElement|null>(null);
  const dismiss=()=>{
    const wasFocused=card.current?.contains(document.activeElement);
    dismissToast(item.id);
    if(wasFocused)requestAnimationFrame(()=>{
      const next=item.returnFocus?.isConnected&&!item.returnFocus.matches(':disabled')?item.returnFocus:document.getElementById('workspace-content');
      next?.focus({preventScroll:true});
    });
  };
  useEffect(()=>{remaining.current=duration;},[duration,item.revision]);
  useEffect(()=>{
    if(duration<=0||!Number.isFinite(duration)||hovered||focused)return;
    const started=performance.now();
    const timer=window.setTimeout(()=>dismissToast(item.id),Math.max(0,remaining.current));
    return ()=>{window.clearTimeout(timer);remaining.current=Math.max(0,remaining.current-(performance.now()-started));};
  },[duration,hovered,focused,item.id,item.revision]);

  return <article ref={card} className="app-toast" data-tone={tone} aria-label={item.title}
    onMouseEnter={()=>setHovered(true)} onMouseLeave={()=>setHovered(false)}
    onFocusCapture={()=>setFocused(true)} onBlurCapture={e=>{if(!e.currentTarget.contains(e.relatedTarget))setFocused(false);}}>
    <span className="app-toast-mark" aria-hidden="true"><Icon name={tone==='success'?'check':tone==='error'?'uncertain':tone==='pending'?'refresh':'info'}/></span>
    <div className="app-toast-content">
      <strong>{item.title}</strong>{item.detail&&<p>{item.detail}</p>}
      {item.action&&<button type="button" className="app-toast-action" onClick={()=>{item.action?.run();dismiss();}}>{item.action.label}</button>}
    </div>
    <button type="button" className="app-toast-dismiss" aria-label={'Dismiss notification: '+item.title} onClick={dismiss}><Icon name="close"/></button>
  </article>;
}
export function ToastHost(){
  const {items,announcement:live}=useSyncExternalStore(subscribe,getSnapshot,getSnapshot);
  return <>
    <div className="app-toast-sr" role="status" aria-live="polite" aria-atomic="true"><span key={live.revision}>{live.text}</span></div>
    {items.length>0&&<section className="app-toast-region" aria-label="Notifications">
      {items.map(item=><ToastCard key={item.id} item={item}/>)}
    </section>}
  </>;
}
