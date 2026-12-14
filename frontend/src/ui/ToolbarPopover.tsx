import {useEffect,useId,useRef,useState,type ReactNode} from 'react';
import {Icon,type IconName} from './Icon';

export function ToolbarPopover({label,icon,title,className='',onOpen,children}:{label:string;icon:IconName;title?:string;className?:string;onOpen?:()=>void;children:(close:(restoreFocus?:boolean)=>void)=>ReactNode}){
  const [open,setOpen]=useState(false);
  const root=useRef<HTMLDivElement>(null);
  const trigger=useRef<HTMLButtonElement>(null);
  const panel=useRef<HTMLDivElement>(null);
  const id=useId();
  function close(restoreFocus=true){setOpen(false);if(restoreFocus)requestAnimationFrame(()=>trigger.current?.focus());}
  useEffect(()=>{
    if(!open)return;
    panel.current?.focus({preventScroll:true});
    const outside=(e:PointerEvent)=>{if(e.target instanceof Node&&!root.current?.contains(e.target))setOpen(false);};
    document.addEventListener('pointerdown',outside);
    return ()=>document.removeEventListener('pointerdown',outside);
  },[open]);
  return <div ref={root} className={'toolbar-popover '+className} onKeyDown={e=>{if(e.key==='Escape'&&open){e.preventDefault();e.stopPropagation();close();}}} onBlur={e=>{if(e.relatedTarget&&!e.currentTarget.contains(e.relatedTarget))setOpen(false);}}>
    <button ref={trigger} type="button" className="secondary toolbar-popover-trigger" aria-expanded={open} aria-controls={open?id:undefined} title={title??label} onClick={()=>{if(open)close();else{onOpen?.();setOpen(true);}}}><Icon name={icon}/><span>{label}</span></button>
    {open&&<div id={id} ref={panel} tabIndex={-1} className="toolbar-popover-panel" role="group" aria-label={label}>{children(close)}</div>}
  </div>;
}
