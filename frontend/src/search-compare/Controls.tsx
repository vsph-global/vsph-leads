import {useState} from 'react';
import {ToolbarPopover} from '../ui/ToolbarPopover';
import {Icon,type IconName} from '../ui/Icon';
import {defaultFilters, filterKeys, sorts, websiteStatuses, type Facets, type FacetValue, type Filters, type Sort, type WebsiteStatus} from './api';

const sortOptions={name:['Business name','building'],city:['City','map-pin'],industry:['Industry','layers'],country:['Country','globe']} as const satisfies Record<Sort,readonly [string,IconName]>;
const websiteLabels: Record<WebsiteStatus,string>={candidate_unverified:'Unverified website',not_discovered:'Website not discovered'};
const websiteOptions=websiteStatuses.map(value=>({value,label:websiteLabels[value]}));
const facetFields={industry:['Industry','industries'],country:['Country','countries'],region:['Region','regions'],city:['City','cities']} as const;

function withCurrent(options: FacetValue[], value: string | null): {value:string;count?:number}[] {
  return value !== null && !options.some(option => option.value === value)
    ? [{value}, ...options] : options;
}

function Facet({id, label, value, options, onChange, unrestricted='All'}: {
  id: string; label: string; value: string | null; options: FacetValue[]; onChange: (value: string | null) => void; unrestricted?:string;
}) {
  return <div className="facet">
    <label htmlFor={id}>{label}</label>
    <select id={id} value={value ?? ''} onChange={event => onChange(event.target.value || null)}>
      <option value="">{unrestricted}</option>
      {withCurrent(options, value).map(option => <option key={option.value} value={option.value}>
        {option.count===undefined?option.value:`${option.value} (${option.count})`}
      </option>)}
    </select>
  </div>;
}

export function SearchControls({filters, facets, onChange, onClear, compact=false}: {
  filters: Filters; facets: Facets | null; onChange: (filters: Filters) => void; onClear: () => void; compact?: boolean;
}) {
  const filtered = JSON.stringify(filters) !== JSON.stringify(defaultFilters);
  const advanced = <>
    <Facet id="facet-region" label="Region" value={filters.region} options={facets?.regions??[]} onChange={region=>onChange({...filters,region})}/>
    <Facet id="facet-country" label="Country" value={filters.country} options={facets?.countries??[]} onChange={country=>onChange({...filters,country})}/>
    <div className="facet"><label htmlFor="facet-website">Website status</label><select id="facet-website" value={filters.website??''} onChange={event=>onChange({...filters,website:(event.target.value||null) as WebsiteStatus|null})}><option value="">All</option>{websiteOptions.map(option=><option key={option.value} value={option.value}>{option.label}</option>)}</select></div>
  </>;
  const active=filterKeys.filter(key=>filters[key]!==null);
  return <div className="facet-controls">
    <Facet id="facet-industry" label="Industry" value={filters.industry}
           options={facets?.industries ?? []} onChange={industry => onChange({...filters, industry})}/>
    <Facet id="facet-city" label="City" value={filters.city}
           options={facets?.cities ?? []} onChange={city => onChange({...filters, city})}/>
    <div className="facet">
      <label htmlFor="facet-sort">Sort by</label>
      <select id="facet-sort" value={filters.sort}
              onChange={event => onChange({...filters, sort: event.target.value as Sort})}>
        {sorts.map(sort => <option key={sort} value={sort}>{sortOptions[sort][0]}</option>)}
      </select>
    </div>
    {compact?<details className="discover-filter-menu"><summary>More filters{active.filter(k=>k!=='industry'&&k!=='city').length>0?' · '+active.filter(k=>k!=='industry'&&k!=='city').length:''}</summary><div className="discover-extra-filters">{advanced}</div></details>:advanced}
    {(!compact||filtered)&&<button className="secondary facet-clear" type="button" disabled={!filtered} onClick={onClear}>Clear filters</button>}
    {compact&&active.length>0&&<div className="discover-active-filters" aria-label="Active filters">{active.map(key=><button key={key} type="button" className="secondary" onClick={()=>onChange({...filters,[key]:null})} aria-label={'Remove '+key+' filter'}>{key==='website'?websiteOptions.find(o=>o.value===filters.website)?.label:filters[key]} <span aria-hidden="true">×</span></button>)}</div>}
  </div>;
}

export function CompactSearchControls({filters,facets,onChange}:{filters:Filters;facets:Facets|null;onChange:(filters:Filters)=>void}){
  const [draft,setDraft]=useState(filters);
  const active=filterKeys.filter(key=>filters[key]!==null);
  const dirty=filterKeys.some(key=>draft[key]!==filters[key]);
  const field=(key:keyof typeof facetFields)=>{
    const [label,source]=facetFields[key];
    return <Facet key={key} id={'compact-'+key} label={label} value={draft[key]} options={facets?.[source]??[]} unrestricted={'Any '+label.toLowerCase()} onChange={value=>setDraft(old=>({...old,[key]:value}))}/>;
  };
  return <div className="discover-tool-group">
    <ToolbarPopover className="discover-filter-popover" panelWidth={360} iconOnly badge={active.length} label={active.length?'Filters ('+active.length+')':'Filters'} icon="filter" onOpen={()=>setDraft(filters)}>
      {close=><form className="discover-filter-form" onSubmit={e=>{e.preventDefault();if(dirty){onChange({...draft,sort:filters.sort});close();}}}>
        <div className="filter-heading"><strong>Filters</strong><button type="button" className="secondary filter-reset" disabled={!filterKeys.some(key=>draft[key]!==null)} onClick={()=>setDraft({...defaultFilters,sort:filters.sort})}>Reset all</button></div>
        {field('industry')}
        <fieldset className="filter-location"><legend>Location</legend>{(['country','region','city'] as const).map(field)}</fieldset>
        <div className="facet"><label htmlFor="compact-website">Website status</label><select id="compact-website" value={draft.website??''} onChange={e=>setDraft(old=>({...old,website:(e.target.value||null) as WebsiteStatus|null}))}><option value="">Any status</option>{websiteOptions.map(option=><option key={option.value} value={option.value}>{option.label}</option>)}</select></div>
        <div className="filter-footer"><span role="status">{dirty?'Unapplied changes':''}</span><button type="submit" disabled={!dirty}>Apply filters</button></div>
      </form>}
    </ToolbarPopover>
    <ToolbarPopover className="discover-sort-popover" panelWidth={228} initialFocus='button[aria-pressed="true"]' iconOnly label="Sort" icon="sort" title={'Sort by '+sortOptions[filters.sort][0]}>
      {close=><div className="discover-sort-options" role="group" aria-label="Sort by" onKeyDown={e=>{
        if(!['ArrowUp','ArrowDown','Home','End'].includes(e.key))return;
        e.preventDefault();
        const buttons=Array.from(e.currentTarget.querySelectorAll('button'));
        const i=buttons.findIndex(button=>button===document.activeElement);
        const next=e.key==='Home'?0:e.key==='End'?buttons.length-1:(i+(e.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length;
        buttons[next]?.focus();
      }}>
        <span className="sort-heading">Sort by</span>
        {sorts.map(sort=><button key={sort} type="button" className="secondary" aria-pressed={filters.sort===sort} onClick={()=>{if(sort!==filters.sort)onChange({...filters,sort});close();}}><Icon name={sortOptions[sort][1]}/><span>{sortOptions[sort][0]}</span>{filters.sort===sort&&<Icon name="check"/>}</button>)}
      </div>}
    </ToolbarPopover>
  </div>;
}
