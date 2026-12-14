import {defaultFilters, type Facets, type FacetValue, type Filters, type Sort, type WebsiteStatus} from './api';

const sortLabels: Record<Sort, string> = {name: 'Business name', city: 'City', industry: 'Industry', country: 'Country'};
const websiteOptions: {value: WebsiteStatus; label: string}[] = [
  {value: 'candidate_unverified', label: 'Candidate website · unverified'},
  {value: 'not_discovered', label: 'Website not discovered'},
];

function withCurrent(options: FacetValue[], value: string | null): FacetValue[] {
  return value !== null && !options.some(option => option.value === value)
    ? [{value, count: 0}, ...options] : options;
}

function Facet({id, label, value, options, onChange}: {
  id: string; label: string; value: string | null; options: FacetValue[]; onChange: (value: string | null) => void;
}) {
  return <div className="facet">
    <label htmlFor={id}>{label}</label>
    <select id={id} value={value ?? ''} onChange={event => onChange(event.target.value || null)}>
      <option value="">All</option>
      {withCurrent(options, value).map(option => <option key={option.value} value={option.value}>
        {option.count > 0 || option.value === value ? `${option.value} (${option.count})` : option.value}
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
  const active=(['industry','city','region','country','website'] as const).filter(key=>filters[key]!==null);
  return <div className="facet-controls">
    <Facet id="facet-industry" label="Industry" value={filters.industry}
           options={facets?.industries ?? []} onChange={industry => onChange({...filters, industry})}/>
    <Facet id="facet-city" label="City" value={filters.city}
           options={facets?.cities ?? []} onChange={city => onChange({...filters, city})}/>
    <div className="facet">
      <label htmlFor="facet-sort">Sort by</label>
      <select id="facet-sort" value={filters.sort}
              onChange={event => onChange({...filters, sort: event.target.value as Sort})}>
        {(Object.keys(sortLabels) as Sort[]).map(sort => <option key={sort} value={sort}>{sortLabels[sort]}</option>)}
      </select>
    </div>
    {compact?<details className="discover-filter-menu"><summary>More filters{active.filter(k=>k!=='industry'&&k!=='city').length>0?' · '+active.filter(k=>k!=='industry'&&k!=='city').length:''}</summary><div className="discover-extra-filters">{advanced}</div></details>:advanced}
    {(!compact||filtered)&&<button className="secondary facet-clear" type="button" disabled={!filtered} onClick={onClear}>Clear filters</button>}
    {compact&&active.length>0&&<div className="discover-active-filters" aria-label="Active filters">{active.map(key=><button key={key} type="button" className="secondary" onClick={()=>onChange({...filters,[key]:null})} aria-label={'Remove '+key+' filter'}>{key==='website'?websiteOptions.find(o=>o.value===filters.website)?.label:filters[key]} <span aria-hidden="true">×</span></button>)}</div>}
  </div>;
}
