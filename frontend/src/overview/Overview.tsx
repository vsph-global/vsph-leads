import {Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode} from 'react';
import {activeCount, attemptCount, getOverview, terminalCount, type Action, type CompanySummary, type DailyActivity, type OverviewData, type OpportunitySummary, type RunHandler, type RunSummary} from './api';
import './overview.css';
import {Icon, IconPaths} from '../ui/Icon';
import {GlidingControl} from '../ui/GlidingControl';
import type {PreviewScenario} from './previewData';

export interface OverviewNavigation {
  onDiscover: () => void;
  onOperations: () => void;
  onCompany: (id: string, section: 'Overview' | 'Audit' | 'Evidence' | 'Opportunity' | 'Review') => void;
  onRun: (companyId: string, runId: string, handler: RunHandler) => void;
}

const formatNumber = (value: number) => value.toLocaleString();
const human = (value: string) => value.replaceAll('_', ' ');
const companyName = (c: CompanySummary) => c.business_name ?? c.website_url ?? 'Unknown business';
const dateTime = new Intl.DateTimeFormat(undefined, {day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',timeZone:'UTC'});
const dayLabel = new Intl.DateTimeFormat(undefined, {month:'short',day:'numeric',timeZone:'UTC'});
const formatDay = (day: string) => dayLabel.format(new Date(day+'T00:00:00Z'));
const runNames: Record<RunHandler,string> = {synthetic_http_audit_v1:'HTTP audit',synthetic_contact_research_v1:'Contact research',synthetic_adaptive_research_v1:'Investigation',synthetic_browser_audit_v1:'Browser audit'};
const actionNames: Record<Action,string> = {resolve_website:'Resolve website hints',resolve_identity:'Resolve identity',review_missing_website:'Review website information',inspect_evidence_gap:'Inspect evidence gap',review_audit:'Review audit'};
const actionSections: Record<Action,'Overview'|'Audit'|'Evidence'> = {resolve_website:'Evidence',resolve_identity:'Evidence',review_missing_website:'Overview',inspect_evidence_gap:'Audit',review_audit:'Audit'};
type Period = 7 | 30;

function MetricValue({value,className}: {value:string;className?:string}) {
  const ref = useRef<HTMLElement>(null);
  const previous = useRef(value);
  useEffect(()=>{
    if(previous.current===value)return;
    previous.current=value;
    if(window.matchMedia('(prefers-reduced-motion: reduce)').matches||!ref.current?.animate)return;
    const animation = ref.current.animate([{opacity:.65,transform:'translateY(2px)'},{opacity:1,transform:'translateY(0)'}],{duration:200,easing:'ease-out'});
    return ()=>animation.cancel();
  },[value]);
  return <strong ref={ref} className={className}>{value}</strong>;
}

function Timestamp({value,relativeTo}: {value:string;relativeTo?:string}) {
  const exact = dateTime.format(new Date(value))+' UTC';
  const minutes = relativeTo?Math.floor((Date.parse(relativeTo)-Date.parse(value))/60000):-1;
  const relative = minutes<0?exact:minutes<1?'Just now':minutes<60?minutes+' min ago':minutes<1440?Math.floor(minutes/60)+'h ago':minutes<10080?Math.floor(minutes/1440)+'d ago':exact;
  return <time dateTime={value} title={exact} aria-label={exact}>{relative}</time>;
}
function domain(url:string|null) {
  if(!url)return 'Website not discovered';
  try {return new URL(url).hostname;}catch{return url;}
}

function MetricInfo({label,children}: {label:string;children:string}) {
  return <details className="ov-info"><summary aria-label={label}><Icon name="info"/></summary><div className="ov-info-popover">{children}</div></details>;
}

type ActivityMode = 'discovery'|'audit';
type LeadFilter = 'all'|'pending'|'approved'|'gaps'|'recent';
const pending = (item:OpportunitySummary) => item.review_disposition===null||item.review_disposition==='saved'||item.review_disposition==='unsaved';
const metricLabel = (mode:ActivityMode) => mode==='discovery'?'Business-day observations':'Audit attempts';

function ActivityChart({days,mode}: {days:DailyActivity[];mode:ActivityMode}) {
  const [selected,setSelected] = useState<number|null>(null);
  const values=days.map(day=>mode==='discovery'?day.businesses_observed:day.audit_attempts);
  const index=Math.min(selected??days.length-1,days.length-1);
  const point=days[index];
  const max=Math.max(0,...values);
  const rawStep=Math.max(1,max/4);
  const magnitude=10**Math.floor(Math.log10(rawStep));
  const step=Math.ceil(([1,2,2.5,5,10].find(n=>n*magnitude>=rawStep)??10)*magnitude);
  // Integer-count charts should not waste three quarters of a sparse series.
  const tickCount=max>0&&max<4?max:4;
  const ceiling=step*tickCount;
  const ticks=Array.from({length:tickCount+1},(_,i)=>i*step);
  const x=(i:number)=>8+i*584/Math.max(1,days.length-1);
  const y=(n:number)=>152-144*n/ceiling;
  const barWidth=584/days.length;
  const bx=(i:number)=>8+barWidth*(i+.5);
  const px=mode==='audit'?bx:x;
  const completeLine=values.slice(0,-1).map((value,i)=>x(i)+','+y(value)).join(' ');
  function choose(clientX:number,rect:DOMRect){
    if(!rect.width)return;
    const position=((clientX-rect.left)/rect.width*600-8)/584;
    setSelected(Math.max(0,Math.min(days.length-1,mode==='audit'?Math.floor(position*days.length):Math.round(position*(days.length-1)))));
  }
  return <div className="ov-chart" data-mode={mode}>
    <div className="ov-activity-summary">
      <div><small>{metricLabel(mode)}</small><MetricValue value={formatNumber(values.reduce((sum,n)=>sum+n,0))}/></div>
      <div><small>Daily peak</small><MetricValue value={formatNumber(max)}/></div>
    </div>
    <div className="ov-chart-top"><span><i/>{mode==='discovery'?'Businesses observed':'Audit attempts'}</span><span>{formatDay(point.day)}{index===days.length-1?' · partial day':''} · <strong>{formatNumber(values[index])}</strong></span></div>
    {!max?<div className="ov-chart-empty"><span>No recorded activity in this period</span><small>{formatDay(days[0].day)} – {formatDay(days[days.length-1].day)} · UTC</small></div>:<>
    <div className="ov-chart-row">
      <div className="ov-axis" aria-hidden="true">{[...ticks].reverse().map(n=><span key={n}>{formatNumber(n)}</span>)}</div>
      <div className="ov-plot" role="slider" tabIndex={0} aria-label={mode==='discovery'?'Inspect discovery activity':'Inspect audit activity'} aria-valuemin={0} aria-valuemax={days.length-1} aria-valuenow={index} aria-valuetext={formatDay(point.day)+': '+values[index]+' '+metricLabel(mode).toLowerCase()+(index===days.length-1?', partial day':'')}
        onPointerMove={event=>{if(event.pointerType==='mouse')choose(event.clientX,event.currentTarget.getBoundingClientRect());}}
        onPointerDown={event=>choose(event.clientX,event.currentTarget.getBoundingClientRect())}
        onPointerLeave={()=>setSelected(null)} onPointerCancel={()=>setSelected(null)}
        onFocus={()=>setSelected(current=>current??days.length-1)} onBlur={()=>setSelected(null)}
        onKeyDown={event=>{const movement:Record<string,number>={ArrowLeft:-1,ArrowDown:-1,ArrowRight:1,ArrowUp:1};
          if(event.key==='Home'||event.key==='End'||event.key in movement){event.preventDefault();setSelected(Math.max(0,Math.min(days.length-1,event.key==='Home'?0:event.key==='End'?days.length-1:index+movement[event.key])));}}}>
        <svg viewBox="0 0 600 160" preserveAspectRatio="none" aria-hidden="true">
          {ticks.map(n=><line key={n} x1="8" x2="592" y1={y(n)} y2={y(n)} className="ov-gridline"/>)}
          {mode==='discovery'?<>
            <path className="ov-chart-area" d={'M'+x(0)+',152 L'+completeLine+' L'+x(days.length-2)+',152 Z'}/>
            <polyline points={completeLine} className="ov-line" fill="none"/>
            <line className="ov-partial-line" x1={x(days.length-2)} y1={y(values[days.length-2])} x2={x(days.length-1)} y2={y(values[days.length-1])}/>
            <circle cx={x(days.length-1)} cy={y(values[days.length-1])} r="3" className="ov-partial-point"/>
          </>:values.map((value,i)=><rect key={days[i].day} x={bx(i)-barWidth*.37} y={y(value)} width={barWidth*.74} height={152-y(value)} rx="1" className={i===days.length-1?'ov-activity-bar ov-partial-bar':'ov-activity-bar'}/>)}
          {selected!==null&&<><line x1={px(index)} x2={px(index)} y1="8" y2="152" className="ov-crosshair"/><circle cx={px(index)} cy={y(values[index])} r="4" className="ov-point"/></>}
        </svg>
        {selected!==null&&<div aria-hidden="true" className="ov-chart-tooltip" style={{left:'clamp(60px, '+(px(index)/6)+'%, calc(100% - 60px))'}}><span>{formatDay(point.day)}{index===days.length-1?' · partial':''}</span><strong>{formatNumber(values[index])} {mode==='discovery'?'observed':'attempts'}</strong></div>}
      </div>
    </div>
    <div className="ov-chart-dates">{[0,Math.floor((days.length-1)/2),days.length-1].map(i=><span key={days[i].day}>{formatDay(days[i].day)}</span>)}</div>
    </>}
    <small className="ov-chart-note">{mode==='discovery'?'Distinct businesses per UTC day; repeat observations across days may count again.':'Recorded attempts, including repeated attempts on one business.'} Today is incomplete.</small>
  </div>;
}

function EmptyWorkspace({onDiscover}: {onDiscover:()=>void}) {
  return <section className="ov-first-use ov-first-centered" aria-labelledby="ov-first-title">
    <svg className="ov-discovery-diagram" viewBox="0 0 216 64" fill="none" aria-hidden="true" focusable="false">
      <path className="ov-discovery-connector" d="M52 32H88M128 32H164" stroke="currentColor"/>
      <g className="ov-diagram-node"><rect x="12" y="12" width="40" height="40" rx="8"/><g transform="translate(20 20)"><IconPaths name="discover"/></g></g>
      <g className="ov-diagram-node ov-diagram-focus"><rect x="88" y="12" width="40" height="40" rx="8"/><g transform="translate(96 20)"><IconPaths name="evidence"/></g></g>
      <g className="ov-diagram-node"><rect x="164" y="12" width="40" height="40" rx="8"/><g transform="translate(172 20)"><IconPaths name="check"/></g></g>
    </svg>
    <h2 id="ov-first-title">Find your first business</h2>
    <p>Find businesses, save useful information and review potential clients.</p>
    <button className="ov-primary" onClick={onDiscover}>Open Discover <Icon name="arrow"/></button>
    <section className="ov-empty-total" aria-label="Business metrics"><strong className="overview-business-count">0</strong><span>businesses in your workspace</span></section>
  </section>;
}

function Analytics({data}: {data:OverviewData}) {
  const [period,setPeriod]=useState<Period>(30);
  const [mode,setMode]=useState<ActivityMode>('discovery');
  const m=data.metrics;
  const coverage=m.companies_with_audit_evidence/m.businesses*100;
  const days=data.analytics?.daily_activity.slice(-period);
  return <>
    <section className="ov-kpi-strip" aria-label="Business metrics">
      <div className="ov-kpi"><span>Total stored businesses</span><MetricValue className="overview-business-count" value={formatNumber(m.businesses)}/><small>All time</small></div>
      <div className="ov-kpi"><span>Pending review</span><MetricValue value={formatNumber(data.qualification.pending_review)}/><small>Entire workspace</small></div>
      <div className="ov-kpi"><div className="ov-heading-group"><span>Evidence coverage</span><MetricInfo label="About evidence coverage">A measured HTTP observation or stored browser capture counts as evidence. Missing evidence does not imply a broken website. Recorded synthetic evidence is not verified real-world information.</MetricInfo></div><MetricValue value={coverage.toLocaleString(undefined,{maximumFractionDigits:1})+'%'}/><div className="ov-coverage" role="img" aria-label={m.companies_with_audit_evidence+' of '+m.businesses+' businesses with captured audit evidence'}><span style={{width:coverage+'%'}}/></div><small>{formatNumber(m.companies_with_audit_evidence)} of {formatNumber(m.businesses)} captured</small></div>
      <div className="ov-kpi"><span>Active research</span><MetricValue value={formatNumber(activeCount(m.runs))}/><small>{formatNumber(terminalCount(m.runs))} ended</small></div>
    </section>
    <section className="ov-trend" aria-labelledby="ov-trend-title">
        <div className="ov-section-header"><div className="ov-heading-group"><h2 id="ov-trend-title">Workspace activity</h2><MetricInfo label="About workspace activity">Recorded search and audit activity over the last 30 days. Today is still in progress. This does not count sales.</MetricInfo></div>
          {days&&<GlidingControl<Period> className="ov-period" label="Activity period" value={period} options={[[7,'7 days'],[30,'30 days']]} onChange={setPeriod}/>}
        </div>
        {days?<><GlidingControl<ActivityMode> className="ov-mode" label="Activity metric" value={mode} options={[['discovery','Discovery'],['audit','Audit attempts']]} onChange={setMode}/><ActivityChart key={period+'-'+mode} days={days} mode={mode}/></>:<p className="ov-inline-empty">Historical activity unavailable.</p>}
      </section>
  </>;
}

const leadFilters = [['all','All'],['pending','Pending'],['approved','Approved'],['gaps','Evidence gaps'],['recent','Recent']] as const;


type LeadRow={key:string;companyId:string;company?:CompanySummary;opportunity?:OpportunitySummary;evidence:boolean|null;name:string};
function overviewRows(data:OverviewData):LeadRow[] {
    const recent=new Map(data.recent_companies.map(company=>[company.id,company]));
    const rankedIds=new Set(data.qualification.ranked.map(item=>item.company_id));
    const ranked=data.qualification.ranked.map(opportunity=>{
      const company=recent.get(opportunity.company_id);
      return {key:'opportunity-'+opportunity.company_id+'-'+opportunity.id,companyId:opportunity.company_id,company,opportunity,
        evidence:opportunity.has_captured_audit_evidence===undefined?company?.has_captured_audit_evidence??null:opportunity.has_captured_audit_evidence,
        name:opportunity.business_name??(company?companyName(company):'Unknown business')};
    });
    const unranked=data.recent_companies.filter(company=>!rankedIds.has(company.id)).map(company=>({key:'company-'+company.id,companyId:company.id,company,evidence:company.has_captured_audit_evidence,name:companyName(company)}));
    return [...ranked,...unranked];
}

function matchesFilter(row:LeadRow, filter:LeadFilter) {
  switch(filter) {
    case 'all': return true;
    case 'pending': return !!row.opportunity && pending(row.opportunity);
    case 'approved': return row.opportunity?.review_disposition==='approved';
    case 'gaps': return row.evidence===false;
    case 'recent': return !!row.company;
  }
}

function ReviewShortcuts({rows,runs,onFilter,onFailures}: {
  rows:LeadRow[];runs:RunSummary[];onFilter:(filter:LeadFilter)=>void;onFailures:()=>void;
}) {
  const items=[
    {label:'Review opportunities',count:rows.filter(row=>matchesFilter(row,'pending')).length,action:()=>onFilter('pending')},
    {label:'Investigate evidence gaps',count:rows.filter(row=>matchesFilter(row,'gaps')).length,action:()=>onFilter('gaps')},
    {label:'Inspect failed research',count:runs.filter(run=>run.status==='failed').length,action:onFailures},
  ];
  return <section className="ov-review-shortcuts" aria-labelledby="ov-shortcuts-title">
    <div className="ov-shortcuts-title"><h2 id="ov-shortcuts-title">Needs attention</h2><small>In this snapshot</small></div>
    <div className="ov-shortcut-list">{items.map(({label,count,action})=><button key={label} type="button" className="ov-shortcut" aria-label={label+', '+formatNumber(count)+' in this snapshot'} onClick={action}>
      <strong>{formatNumber(count)}</strong><span>{label}</span><Icon name="chevron"/>
    </button>)}</div>
  </section>;
}

function BusinessReports({data,rows,onCompany,filter,setFilter,query,setQuery}: {data:OverviewData;rows:LeadRow[];onCompany:OverviewNavigation['onCompany'];filter:LeadFilter;setFilter:(filter:LeadFilter)=>void;query:string;setQuery:(query:string)=>void}) {
  const [sort,setSort]=useState<'rank'|'name'|'score'>('rank');
  const [selected,setSelected]=useState<string|null>(null);
  const recordsRef=useRef<HTMLDivElement>(null);
  const previousFilter=useRef(filter);
  useLayoutEffect(()=>{
    if(previousFilter.current===filter)return;
    previousFilter.current=filter;
    const records=recordsRef.current;
    if(!records)return;
    // Keep the document position unchanged. Only the bounded table viewport resets.
    records.scrollTop=0;
    if(window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    const content=records.querySelector<HTMLElement>('.ov-table-empty')??records.querySelector<HTMLElement>('tbody');
    const animation=content?.animate?.([{opacity:.72,transform:'translateY(3px)'},{opacity:1,transform:'translateY(0)'}],{duration:180,easing:'cubic-bezier(.16,1,.3,1)'});
    return ()=>animation?.cancel();
  },[filter]);
  const filtered=useMemo(()=>{
    const term=query.trim().toLocaleLowerCase();
    const result=rows.filter(row=>(!term||(row.name+' '+(row.company?.website_url??'')).toLocaleLowerCase().includes(term))&&
      matchesFilter(row,filter));
    if(sort==='name')result.sort((left,right)=>left.name.localeCompare(right.name));
    if(sort==='score')result.sort((left,right)=>(right.opportunity?.lower??-1)-(left.opportunity?.lower??-1));
    return result;
  },[rows,query,filter,sort]);
  const review=data.analytics?.review;
  return <section className="ov-records ov-unified" aria-labelledby="ov-opportunities-title">
    <div className="ov-section-header"><div className="ov-heading-group"><h2 id="ov-opportunities-title" tabIndex={-1}>Opportunity intelligence</h2><MetricInfo label="About qualification scores">Recent businesses and saved assessments. Scores show a range of possibilities, not the chance of a sale.</MetricInfo></div><small>{filtered.length} of {rows.length} available records</small></div>
    <div className="ov-lead-controls">
      <GlidingControl<LeadFilter> label="Filter available businesses" value={filter} options={leadFilters} onChange={value=>{setFilter(value);setSelected(null);}}/>
      <div className="ov-table-tools"><input aria-label="Search available records" placeholder="Search businesses" value={query} onChange={event=>{setQuery(event.target.value);setSelected(null);}}/><select aria-label="Sort available records" value={sort} onChange={event=>setSort(event.target.value as typeof sort)}><option value="rank">Ranked first</option><option value="name">Business name</option><option value="score">Lowest possible score</option></select></div>
    </div>
    <div className="ov-table-scroll ov-stable-records" ref={recordsRef} style={{blockSize:Math.max(3,Math.min(8,rows.length))*58+40}} role="region" aria-label="Opportunity intelligence table" tabIndex={0}>
      <table><thead><tr>{['Business','Qualification','Evidence','Review status','Score interval','Last activity',''].map((label,i)=><th scope="col" key={i}>{label||'Actions'}</th>)}</tr></thead><tbody>
      {filtered.map(row=>{
        const item=row.opportunity,company=row.company;
        const open=selected===row.key;
        return <Fragment key={row.key}><tr data-selected={open}>
          <th scope="row"><button className="ov-text-button" onClick={()=>onCompany(row.companyId,'Overview')}>{row.name}</button>{company&&<small title={company.website_url??undefined}>{domain(company.website_url)}</small>}
            <small className="ov-phone-row-state">{item&&<span className="ov-phone-assessment"><span className={'ov-outcome ov-outcome-'+item.outcome}>{human(item.outcome)}</span><strong aria-label={'Score interval '+item.lower+' to '+item.upper}>{item.lower}–{item.upper}</strong></span>}<span>{item?(pending(item)?'Pending review':human(item.review_disposition??'').replace(/^./,c=>c.toUpperCase())):'Not assessed'} · {row.evidence===null?'Evidence unknown':row.evidence?'Evidence captured':'No captured evidence'}</span></small>
          </th>
          <td>{item?<span className={'ov-outcome ov-outcome-'+item.outcome}>{human(item.outcome)}</span>:'—'}</td>
          <td><span className={'ov-evidence-label'+(row.evidence===true?' has-evidence':'')}>{row.evidence===null?'Unknown':row.evidence?'Captured':'Not captured'}</span></td>
          <td>{item?<span className={'ov-review-state'+(item.review_disposition==='approved'?' is-approved':'')}>{pending(item)?'Pending':human(item.review_disposition??'')}</span>:'—'}</td>
          <td>{item?<div className="ov-interval"><strong>{item.lower}–{item.upper}</strong><div aria-hidden="true" className="ov-interval-track"><span data-exact={item.lower===item.upper} style={item.lower===item.upper?{left:'clamp(0px, calc('+item.lower+'% - 3px), calc(100% - 6px))',width:'6px'}:{left:item.lower+'%',width:(item.upper-item.lower)+'%'}}/></div></div>:'—'}</td>
          <td>{company?.last_activity_at?<Timestamp value={company.last_activity_at} relativeTo={data.as_of}/>: '—'}</td>
          <td><button className="ov-text-button ov-inspect" aria-expanded={open} aria-label={'Inspect details: '+row.name} onClick={()=>setSelected(open?null:row.key)}><span>Inspect</span><Icon name="chevron"/></button></td>
        </tr>{open&&<tr className="ov-inspector-row"><td colSpan={7}><div className="ov-inline-inspector"><div><strong>{row.name}</strong><p>{item?'Qualification: '+human(item.outcome)+'. Score interval '+item.lower+'–'+item.upper+'.':'No ranked assessment in this snapshot.'}</p><p>{row.evidence===null?'Evidence status unavailable.':row.evidence?'Captured audit evidence is available.':'No captured audit evidence recorded.'}{company?' '+formatNumber(company.source_observations)+' source observations.':''}</p>{company?.next_action&&<p>Suggested next step: {actionNames[company.next_action]}.</p>}{company?.last_activity_at&&<p className="ov-phone-activity">Last activity: <Timestamp value={company.last_activity_at} relativeTo={data.as_of}/></p>}<small>Open the business to check its sources. Saved information is not independently verified.</small></div><div className="ov-inspector-actions"><button className="ov-secondary" onClick={()=>onCompany(row.companyId,'Evidence')}>Open evidence</button>{item&&<><button className="ov-secondary" aria-label={'Inspect opportunity: '+row.name} onClick={()=>onCompany(row.companyId,'Opportunity')}>Open assessment</button><button className="ov-primary" aria-label={'Review '+row.name} onClick={()=>onCompany(row.companyId,'Review')}>Review</button></>}</div></div></td></tr>}</Fragment>;
      })}
      </tbody></table>
      {!filtered.length&&<div className="ov-table-empty"><p>No matching available records.</p><button className="ov-text-button" onClick={()=>{setFilter('all');setQuery('');}}>Clear filters</button></div>}
    </div>
    <details className="ov-review-disclosure"><summary>Review breakdown <Icon name="chevron"/></summary><div className="ov-review-content"><p>{formatNumber(data.qualification.total)} stored opportunities · all time</p>{review?<dl className="ov-data-list">{([['Pending',review.pending],['Approved',review.approved],['Rejected',review.rejected],['Deferred',review.deferred]] as const).map(([label,value])=><div key={label}><dt>{label}</dt><dd>{formatNumber(value)}</dd></div>)}</dl>:<p>Full review breakdown unavailable.</p>}</div></details>
  </section>;
}

function RunList({runs,onRun}: {runs:RunSummary[];onRun:OverviewNavigation['onRun']}) {
  return <ul className="ov-opportunities">{runs.map(r=><li key={r.id}><div><strong>{r.business_name??'Unknown business'}</strong><small>{runNames[r.handler]} · {human(r.status)}{r.stop_reason?' · '+human(r.stop_reason):''}</small></div><button className="ov-text-button" aria-label={'Open run '+r.id} onClick={()=>onRun(r.company_id,r.id,r.handler)}>Inspect <Icon name="chevron"/></button></li>)}</ul>;
}

function OperationalDetails({data,onCompany,onRun,onOperations,failedRequest}: {data:OverviewData;onOperations:()=>void;onCompany:OverviewNavigation['onCompany'];onRun:OverviewNavigation['onRun'];failedRequest:number}) {
  const [open,setOpen] = useState(false);
  const [failedOnly,setFailedOnly]=useState(false);
  useEffect(()=>{if(failedRequest){setOpen(true);setFailedOnly(true);}},[failedRequest]);
  const m = data.metrics;
  const terminalRuns=failedOnly?data.recent_terminal_runs.filter(run=>run.status==='failed'):data.recent_terminal_runs;
  const actions = data.recent_companies.filter(c=>c.next_action!==null);
  return <section className="ov-operations" aria-label="Operations">
    <details className="overview-diagnostics" open={open} onToggle={e=>setOpen(e.currentTarget.open)}>
      <summary id="ov-operations-summary"><Icon name="chevron"/>Recent runs and next actions</summary>
      {open&&<div className="ov-operations-content"><GlidingControl<boolean> label="Research filter" value={failedOnly} options={[[false,'All recent runs'],[true,'Failed runs']]} onChange={setFailedOnly}/>{failedOnly&&<p>{terminalRuns.length} of {m.runs.failed} failed runs in the recent snapshot. Inspect a recorded run for its stored details.</p>}
        {!failedOnly&&data.active_runs.length>0&&<section><h3>Active runs</h3><RunList runs={data.active_runs} onRun={onRun}/></section>}
        {terminalRuns.length>0&&<section><h3>{failedOnly?'Recent failed runs':'Finished research'}</h3><RunList runs={terminalRuns} onRun={onRun}/></section>}
        {failedOnly&&!terminalRuns.length?<p>No failed research in the recent records.</p>:!data.active_runs.length&&!data.recent_terminal_runs.length&&<p>No recorded runs.</p>}
        {!failedOnly&&actions.length>0&&<section><h3>Next actions</h3><ul className="ov-opportunities">{actions.map(c=>c.next_action&&<li key={c.id}><div><strong>{companyName(c)}</strong><small>{actionNames[c.next_action]}</small></div><button className="ov-text-button" onClick={()=>onCompany(c.id,c.next_action?actionSections[c.next_action]:'Overview')}>Inspect</button></li>)}</ul></section>}
        <section><h3>Audit status</h3><dl className="ov-data-list">{([['HTTP',m.http],['Browser',m.browser]] as const).map(([label,counts])=><div key={label}><dt>{label} · {attemptCount(counts)} attempts</dt><dd>{counts.completed} completed · {counts.partial} partial · {counts.blocked} blocked · {counts.error} errors</dd></div>)}</dl></section>
      </div>}
    </details>
    <button className="ov-text-button ov-operations-link" onClick={onOperations}>Open Settings <Icon name="arrow"/></button>
  </section>;
}

export function Overview({onDiscover,onOperations,onCompany,onRun,previewData,previewScenario='normal',askAi}: OverviewNavigation & {previewData?:OverviewData;previewScenario?:PreviewScenario;askAi?:ReactNode}) {
  const [revision,setRevision] = useState(0);
  const [filter,setFilter]=useState<LeadFilter>('all');
  const [query,setQuery]=useState('');
  const [failedRequest,setFailedRequest]=useState(0);
  const [previewRecovered,setPreviewRecovered]=useState(false);
  const focusSection=(id:string)=>{const element=document.getElementById(id);element?.focus({preventScroll:true});element?.scrollIntoView({block:'start',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});};
  const selectFilter=(next:LeadFilter)=>{setQuery('');setFilter(next);focusSection('ov-opportunities-title');};
  const inspectFailures=()=>{setFailedRequest(n=>n+1);focusSection('ov-operations-summary');};
  const [lastData,setLastData] = useState<OverviewData|null>(null);
  const [result,setResult] = useState<{revision:number;data:OverviewData}|{revision:number;error:true}|null>(null);
  useEffect(()=>{
    if(previewData) return;
    const controller = new AbortController();
    getOverview(controller.signal).then(data=>{if(!controller.signal.aborted){setLastData(data);setResult({revision,data});}}).catch(()=>{if(!controller.signal.aborted)setResult({revision,error:true});});
    return ()=>controller.abort();
  },[revision,previewData]);
  const simulated=previewData&&!previewRecovered?previewScenario:'normal';
  const current: {revision:number;data:OverviewData}|{revision:number;error:true}|null = previewData?(simulated==='loading'?null:simulated==='error'||simulated==='stale'?{revision,error:true as const}:{revision,data:previewData}):result?.revision===revision?result:null;
  const data = current&&'data' in current?current.data:simulated==='stale'?previewData??null:lastData;
  const stale = !!(current&&'error' in current&&data);
  const empty = data?.metrics.businesses===0;
  const rows=useMemo(()=>data?overviewRows(data):[],[data]);
  const refresh = ()=>{if(previewData)setPreviewRecovered(true);else setRevision(n=>n+1);};
  return <main className="overview-page" aria-busy={!current}>
    <header className="ov-header"><div className="ov-page-heading"><h1>Overview</h1>{previewData?<span className="ov-preview-label" role="note" title={'Sample date: '+previewData.as_of}>Fictional data · read-only · not your workspace</span>:data&&!empty&&<small>{stale?'Last successful update':'Updated'} <Timestamp value={data.as_of}/></small>}</div><div className="ov-header-actions">{previewData?<>{askAi}<a className="ov-exit-preview" href="/?view=overview">Exit preview <Icon name="arrow"/></a>{simulated==='loading'&&<button className="ov-secondary" onClick={refresh}>Complete simulated load</button>}</>:<>{askAi}<button className="ov-secondary ov-refresh" onClick={refresh} disabled={!current} aria-label="Refresh" title="Refresh" data-refreshing={!current&&!!data}><Icon name="refresh"/></button></>}{data&&!empty&&<button className="ov-primary" onClick={onDiscover}>Open Discover <Icon name="arrow"/></button>}</div></header>
    {!current&&data&&<span className="ov-sr-only" role="status">Refreshing overview</span>}
    {!current&&!data&&<div className="ov-loading ov-loading-layout" role="status"><span>Loading overview…</span><div className="ov-skeleton-kpis"/><div className="ov-skeleton-chart"/><div className="ov-skeleton-table"/></div>}
    {current&&'error' in current&&<section className="ov-refresh-error" role="alert"><div><h2>{stale?'Refresh failed':'Overview unavailable'}</h2><p>{stale?'Showing the last successful snapshot.':'The workspace could not be loaded.'}</p></div><button className="ov-secondary" onClick={refresh}>Retry</button></section>}
    {data&&<>
      {empty?<EmptyWorkspace onDiscover={onDiscover}/>:<><ReviewShortcuts rows={rows} runs={data.recent_terminal_runs} onFilter={selectFilter} onFailures={inspectFailures}/>
        <BusinessReports data={data} rows={rows} onCompany={onCompany} filter={filter} setFilter={setFilter} query={query} setQuery={setQuery}/>
        <Analytics data={data}/><OperationalDetails data={data} onCompany={onCompany} onRun={onRun} onOperations={onOperations} failedRequest={failedRequest}/></>}
    </>}
  </main>;
}
