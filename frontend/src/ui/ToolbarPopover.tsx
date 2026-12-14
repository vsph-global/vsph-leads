import {useEffect,useLayoutEffect,useId,useRef,useState,type ReactNode} from 'react';
import {Icon,type IconName} from './Icon';

export function ToolbarPopover({label,icon,title,className='',onOpen,iconOnly=false,badge,leading,children}:{label:string;icon?:IconName;title?:string;className?:string;onOpen?:()=>void;iconOnly?:boolean;badge?:number;leading?:ReactNode;children:(close:(restoreFocus?:boolean)=>void)=>ReactNode}){
  const [open,setOpen]=useState(false);
  const root=useRef<HTMLDivElement>(null);
  const trigger=useRef<HTMLButtonElement>(null);
  const panel=useRef<HTMLDivElement>(null);
  const id=useId();
  function close(restoreFocus=true){setOpen(false);if(restoreFocus)requestAnimationFrame(()=>trigger.current?.focus());}
  useLayoutEffect(()=>{
    if(!open)return;
    const place=()=>{
      const el=panel.current,button=trigger.current;
      if(!el||!button)return;
      const rect=button.getBoundingClientRect(), margin=12;
      const width=Math.min(320,Math.max(1,window.innerWidth-2*margin));
      const left=Math.max(margin,Math.min(rect.left,window.innerWidth-margin-width));
      const below=window.innerHeight-rect.bottom-margin-6,above=rect.top-margin-6;
      const upwards=below<240&&above>below;
      el.style.width=width+'px';
      el.style.left=(left-rect.left)+'px';
      el.style.right='auto';
      el.style.top=upwards?'auto':'calc(100% + 6px)';
      el.style.bottom=upwards?'calc(100% + 6px)':'auto';
      el.style.maxHeight=Math.min(480,Math.max(48,upwards?above:below))+'px';
    };
    place();
    window.addEventListener('resize',place);
    window.addEventListener('scroll',place,true);
    return ()=>{window.removeEventListener('resize',place);window.removeEventListener('scroll',place,true);};
  },[open]);
  useEffect(()=>{
    if(!open)return;
    panel.current?.focus({preventScroll:true});
    const outside=(e:PointerEvent)=>{if(e.target instanceof Node&&!root.current?.contains(e.target))setOpen(false);};
    document.addEventListener('pointerdown',outside);
    return ()=>document.removeEventListener('pointerdown',outside);
  },[open]);
  return <div ref={root} className={'toolbar-popover '+className} onKeyDown={e=>{if(e.key==='Escape'&&open){e.preventDefault();e.stopPropagation();close();}}} onBlur={e=>{if(e.relatedTarget&&!e.currentTarget.contains(e.relatedTarget))setOpen(false);}}>
    <button ref={trigger} type="button" className="secondary toolbar-popover-trigger" aria-expanded={open} aria-controls={open?id:undefined} aria-label={label} title={title??label} onClick={()=>{if(open)close();else{onOpen?.();setOpen(true);}}}>{leading??(icon&&<Icon name={icon}/>)}<span className={iconOnly?'discover-sr-only':undefined}>{label}</span>{badge!==undefined&&badge>0&&<span className="toolbar-count" aria-hidden="true">{badge}</span>}</button>
    {open&&<div id={id} ref={panel} tabIndex={-1} className="toolbar-popover-panel" role="group" aria-label={label}>{children(close)}</div>}
  </div>;
}
