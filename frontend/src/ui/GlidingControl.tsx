import {useLayoutEffect, useRef} from 'react';

export function GlidingControl<T extends string|number|boolean>({value,options,onChange,label,className='ov-filter',disabledOptions=[]}: {value:T;options:readonly (readonly [T,string])[];onChange:(value:T)=>void;label:string;className?:string;disabledOptions?:readonly T[]}) {
  const groupRef=useRef<HTMLDivElement>(null);
  const indicatorRef=useRef<HTMLSpanElement>(null);
  useLayoutEffect(()=>{
    const group=groupRef.current,indicator=indicatorRef.current;
    if(!group||!indicator)return;
    const place=()=>{
      const active=group.querySelector<HTMLButtonElement>('button[aria-pressed="true"]');
      if(!active)return;
      const parent=group.getBoundingClientRect(),button=active.getBoundingClientRect();
      indicator.style.transform='translate3d('+(button.left-parent.left-group.clientLeft+group.scrollLeft)+'px,'+(button.top-parent.top-group.clientTop+group.scrollTop)+'px,0)';
      indicator.style.width=button.width+'px';
      indicator.style.height=button.height+'px';
      group.dataset.indicatorReady='true';
    };
    place();
    // The label widths and wrapped rows may change after resizing or collapsing the sidebar.
    if(typeof ResizeObserver==='undefined')return;
    const observer=new ResizeObserver(place);
    observer.observe(group);
    group.querySelectorAll('button').forEach(button=>observer.observe(button));
    return ()=>observer.disconnect();
  },[value,options]);
  return <div className={className+' ov-gliding-filter'} ref={groupRef} role="group" aria-label={label}>
    <span className="ov-filter-indicator" ref={indicatorRef} aria-hidden="true"/>
    {options.map(([option,text])=><button type="button" key={String(option)} aria-pressed={value===option} disabled={disabledOptions.includes(option)} title={disabledOptions.includes(option)?'Unavailable in this context':undefined} onClick={()=>{if(value!==option)onChange(option);}}>{text}</button>)}
  </div>;
}

