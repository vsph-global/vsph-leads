import {useEffect,useLayoutEffect,useId,useRef,useState,type ReactNode} from 'react';
import {Icon,type IconName} from './Icon';

export function ToolbarPopover({label,icon,title,className='',onOpen,iconOnly=false,badge,leading,chevron=false,align='start',panelWidth=320,initialFocus,children}:{label:string;icon?:IconName;title?:string;className?:string;onOpen?:()=>void;iconOnly?:boolean;badge?:number;leading?:ReactNode;chevron?:boolean;align?:'start'|'end';panelWidth?:number;initialFocus?:string;children:(close:(restoreFocus?:boolean)=>void)=>ReactNode}){
  const [open,setOpen]=useState(false);
  const root=useRef<HTMLDivElement>(null);
  const trigger=useRef<HTMLButtonElement>(null);
  const panel=useRef<HTMLDivElement>(null);
  const id=useId();
  function close(restoreFocus=true){setOpen(false);if(restoreFocus)requestAnimationFrame(()=>trigger.current?.focus());}
  useLayoutEffect(()=>{
    if(!open)return;
    const place=()=>{
      const el=panel.current,button=trigger.current,container=root.current;
      if(!el||!button||!container)return;
      const rect=button.getBoundingClientRect(), anchor=container.getBoundingClientRect();
      // clientWidth excludes a classic vertical scrollbar; innerWidth does not.
      const viewport=document.documentElement, margin=12, gap=6;
      const width=Math.min(panelWidth,Math.max(1,viewport.clientWidth-2*margin));
      const preferred=align==='end'?rect.right-width:rect.left;
      const left=Math.max(margin,Math.min(preferred,viewport.clientWidth-margin-width));
      const below=Math.max(0,viewport.clientHeight-rect.bottom-margin-gap);
      const above=Math.max(0,rect.top-margin-gap);
      const upwards=below<240&&above>below;
      // Absolute coordinates are relative to the popover root's padding edge, not the button.
      const originX=anchor.left+container.clientLeft,originY=anchor.top+container.clientTop;
      const originBottom=originY+container.clientHeight;
      el.style.width=width+'px';
      el.style.left=(left-originX)+'px';
      el.style.right='auto';
      el.style.top=upwards?'auto':(rect.bottom+gap-originY)+'px';
      el.style.bottom=upwards?(originBottom-rect.top+gap)+'px':'auto';
      el.style.maxHeight=Math.min(480,upwards?above:below)+'px';
    };
    place();
    window.addEventListener('resize',place);
    window.addEventListener('scroll',place,true);
    const observer=new ResizeObserver(place);
    if(root.current)observer.observe(root.current);
    observer.observe(document.documentElement);
    return ()=>{observer.disconnect();window.removeEventListener('resize',place);window.removeEventListener('scroll',place,true);};
  },[open,align,panelWidth]);
  useEffect(()=>{
    if(!open)return;
    const target=initialFocus?panel.current?.querySelector<HTMLElement>(initialFocus):null;
    (target??panel.current)?.focus({preventScroll:true});
    const outside=(e:PointerEvent)=>{if(e.target instanceof Node&&!root.current?.contains(e.target))setOpen(false);};
    // Native controls can leave focus on the body (for example when Reset disables itself).
    // Escape must still dismiss the open popover and restore its trigger.
    const escape=(e:KeyboardEvent)=>{if(e.key==='Escape'&&!e.isComposing){e.preventDefault();e.stopPropagation();close();}};
    document.addEventListener('pointerdown',outside);
    document.addEventListener('keydown',escape,true);
    return ()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape,true);};
  },[open,initialFocus]);
  return <div ref={root} className={'toolbar-popover '+className} onBlur={e=>{if(e.relatedTarget&&!e.currentTarget.contains(e.relatedTarget))setOpen(false);}}>
    <button ref={trigger} type="button" className="secondary toolbar-popover-trigger" aria-expanded={open} aria-controls={open?id:undefined} aria-label={label} title={title??label} onClick={()=>{if(open)close();else{onOpen?.();setOpen(true);}}}>{leading??(icon&&<Icon name={icon}/>)}<span className={iconOnly?'discover-sr-only':undefined}>{label}</span>{badge!==undefined&&badge>0&&<span className="toolbar-count" aria-hidden="true">{badge}</span>}{chevron&&<Icon name="chevron-down"/>}</button>
    {open&&<div id={id} ref={panel} tabIndex={-1} className="toolbar-popover-panel" role="group" aria-label={label}>{children(close)}</div>}
  </div>;
}
