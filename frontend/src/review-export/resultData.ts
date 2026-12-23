import type {LiveLead} from '../discovery/liveApi';
import type {Company} from '../discovery/api';
import type {CompanySummary} from '../search-compare/api';
import type {Opportunity} from '../qualification/api';

export type ExportFormat = 'csv' | 'xlsx' | 'json';
type Cell = string | null | number | boolean | readonly unknown[] | Record<string,unknown>;
type Row = Record<string, Cell>;
export type ResultScope = 'live_public_results' | 'stored_businesses' | 'ranked_snapshot';

// Preserve provenance without carrying URL credentials or incidental query tokens.
export function publicUrl(value: string | null | undefined): string | null {
  if (!value) return null;
  try {
    const url = new URL(value);
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password) return null;
    url.search = '';
    url.hash = '';
    return url.href;
  } catch {
    return null;
  }
}

function optional(value: string | null | undefined): string | null {
  return value?.trim() ? value : null;
}

const baseFields=['name','location','website','size'] as const;
const publicContactFields=['email','phone','person','role','linkedin','instagram'] as const;
function fieldSources(sources: Record<string,string[]>|undefined, contacts:boolean): Record<string,string[]> {
  if(!sources)return {};
  return Object.fromEntries([...baseFields,...(contacts?publicContactFields:[])].flatMap(field=>{
    const urls=[...new Set((sources[field]??[]).map(publicUrl).filter((url):url is string=>url!==null))];
    return urls.length?[[field,urls]]:[];
  }));
}

/** Only fields shown in the validated result contract; no raw provider response. */
export function liveRows(leads: readonly LiveLead[], includeContacts: boolean): Row[] {
  return leads.map(lead => {
    const sources=fieldSources(lead.field_sources,includeContacts);
    // An explicit source map must support each optional claim.
    const supported=(key:typeof publicContactFields[number]|'location'|'size'|'website') =>
      lead.field_sources===undefined || Boolean(sources[key]?.length) ? lead[key] : null;
    return {
    business_name: lead.name,
    location: optional(supported('location')),
    website_url: publicUrl(supported('website')),
    size: optional(supported('size')),
    source_url: publicUrl(lead.source_url),
    detail_sources: sources,
    ...(includeContacts ? {
      email: optional(supported('email')),
      phone: optional(supported('phone')),
      contact_name: optional(supported('person')),
      role: optional(supported('role')),
      linkedin_url: publicUrl(supported('linkedin')),
      instagram_url: publicUrl(supported('instagram')),
    } : {}),
    };
  });
}

export function companyRows(companies: readonly CompanySummary[], profiles: readonly Company[] = [], includeContacts = false): Row[] {
  const byId=new Map(profiles.map(profile=>[profile.id,profile]));
  return companies.map(company => {
    const profile=byId.get(company.id);
    const observations=profile?.source_details?.observations??[];
    const live=observations.filter(o=>o.source_id==='live_public_web_v1'&&o.live_details);
    function distinct(values: readonly (string|null|undefined)[]): string | null {
      return [...new Set(values.filter((v):v is string=>Boolean(v?.trim())))].join('; ')||null;
    }
    const sourced=(field: typeof publicContactFields[number] | 'location' | 'size')=>distinct(live.map(o=>{
      const d=o.live_details;
      if(!d||!(d.field_sources[field]??[]).some(url=>publicUrl(url)!==null))return null;
      return field==='linkedin'||field==='instagram'?publicUrl(d[field]):optional(d[field]);
    }));
    return {
    company_id: company.id,
    business_name: company.business_name,
    website_url: publicUrl(company.website_url),
    website_status: company.website_status,
    website_resolution: company.website_resolution,
    identity_resolution: company.identity_resolution,
    industry: company.industry,
    city: company.city,
    region: company.region,
    country: company.country,
    source_observation_count: company.source_observation_count,
    evidence_count: company.evidence_count,
    source_attributions: company.source_attributions,
    location: sourced('location'),
    size: sourced('size'),
    source_urls: [...new Set([...observations.map(o=>publicUrl(o.source_url)),...(profile?.evidence??[]).map(e=>publicUrl(e.source_url))].filter((url):url is string=>url!==null))],
    detail_sources: live.map(o=>({observation_id:o.id,fields:fieldSources(o.live_details?.field_sources,includeContacts)})),
    ...(includeContacts?{
      email:sourced('email'),phone:sourced('phone'),contact_name:sourced('person'),role:sourced('role'),
      linkedin_url:sourced('linkedin'),instagram_url:sourced('instagram'),
    }:{}),
    latest_audit_status: company.latest_audit?.status ?? null,
    latest_audit_completed_at: company.latest_audit?.completed_at ?? null,
    };
  });
}

/** Immutable displayed assessments, not current human review or contact rows. */
export function rankedRows(opportunities: readonly Opportunity[]): Row[] {
  return opportunities.map(opportunity => ({
    opportunity_id: opportunity.id,
    assessment_id: opportunity.assessment_id,
    company_id: opportunity.company_id,
    business_name: opportunity.business_name,
    assessment_scope: opportunity.scope,
    service_label: opportunity.service_label,
    qualification_outcome: opportunity.outcome,
    priority: opportunity.priority,
    score_lower: opportunity.lower,
    score_upper: opportunity.upper,
    factor_coverage: opportunity.coverage,
    confidence: opportunity.confidence,
    sales_intent: opportunity.sales_intent,
    assessment_review_state: opportunity.review_state,
    evaluated_at: opportunity.evaluated_at,
    evidence: opportunity.evidence.map(item => ({
      id: item.id,
      kind: item.kind,
      source_url: publicUrl(item.source_url),
      status: item.status,
      captured_at: item.captured_at,
    })),
  }));
}

// Mirror the authoritative Python exporter: spreadsheet formula injection can
// occur even after leading Unicode whitespace, invisible or control characters.
export function csvCell(value: Cell): string {
  if (value === null) return '\\N';
  let encoded = typeof value === 'string' ? value : typeof value === 'object' ? JSON.stringify(value) : String(value);
  if (typeof value === 'string') {
    if (encoded.startsWith('\\')) encoded = '\\' + encoded;
    else {
      const prefix = encoded.match(/^[\s\p{Cc}\p{Cf}]*/u)?.[0] ?? '';
      const first = encoded.slice(prefix.length, prefix.length + 1);
      if (/[=+\-@＝＋－＠]/u.test(first) || /[\p{Cc}\p{Cf}]/u.test(prefix)) encoded = "'" + encoded;
    }
  }
  return '"' + encoded.replaceAll('"', '""') + '"';
}

export function serializeResults({scope, rows, format, query = '', includeContacts = false}: {
  scope: ResultScope; rows: readonly Row[]; format: ExportFormat; query?: string; includeContacts?: boolean;
}): string | Uint8Array {
  if (!rows.length) throw new Error('There are no results to download.');
  const document = {schema_version: 1, scope, query: query || null, count: rows.length,
    contacts_included: includeContacts, records: rows};
  if (format === 'json') return JSON.stringify(document, null, 2);
  const annotated = rows.map(row => ({export_scope: scope, query: document.query, contacts_included: includeContacts, ...row}));
  const columns = Object.keys(annotated[0]);
  if (format === 'xlsx') return workbook([columns, ...annotated.map(row => columns.map(key => (row as Row)[key] ?? null))]);
  return '\uFEFF' + [columns.map(csvCell).join(','), ...annotated.map(row =>
    columns.map(key => csvCell((row as Row)[key] ?? null)).join(','))].join('\r\n') + '\r\n';
}

// Office Open XML workbook. Use explicit inline text cells, never formulas.
// A small, dependency-free stored ZIP is sufficient for the result size.
function workbook(rows: readonly (readonly Cell[])[]): Uint8Array {
  const encoder = new TextEncoder();
  const xml = (value: string) => value
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\uFFFE\uFFFF]/gu, '�')
    .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('\r','&#13;');
  function column(index: number): string {
    let result = '';
    for (let n=index+1;n>0;n=Math.floor((n-1)/26)) result=String.fromCharCode(65+(n-1)%26)+result;
    return result;
  }
  const sheet = rows.map((row,i) => '<row r="'+(i+1)+'">'+row.map((value,j) => {
    const ref = column(j)+(i+1);
    if (typeof value==='number' && Number.isFinite(value)) return '<c r="'+ref+'" t="n"><v>'+value+'</v></c>';
    if (typeof value==='boolean') return '<c r="'+ref+'" t="b"><v>'+Number(value)+'</v></c>';
    const valueText=value===null?'\\N':typeof value==='string'
      ?value.startsWith('\\')?'\\'+value:value:JSON.stringify(value);
    if(valueText.length>32767)throw new Error('Some evidence exceeds Excel’s cell limit. Export CSV instead.');
    return '<c r="'+ref+'" t="inlineStr"><is><t xml:space="preserve">'+xml(valueText)+'</t></is></c>';
  }).join('')+'</row>').join('');
  const columns=rows[0].map((value,i) => {
    const width=Math.min(48,Math.max(14,String(value).length+3,...rows.slice(1).map(row=>Math.min(48,String(row[i]??'').length+2))));
    return '<col min="'+(i+1)+'" max="'+(i+1)+'" width="'+width+'" customWidth="1"/>';
  }).join('');
  const extent='A1:'+column(rows[0].length-1)+rows.length;
  const header='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
  const spreadsheet='http://schemas.openxmlformats.org/spreadsheetml/2006/main';
  const rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships';
  const packageRel='http://schemas.openxmlformats.org/package/2006/relationships';
  const parts: Record<string,string> = {
    '[Content_Types].xml': '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
    '_rels/.rels':'<Relationships xmlns="'+packageRel+'"><Relationship Id="rId1" Type="'+rel+'/officeDocument" Target="xl/workbook.xml"/></Relationships>',
    'xl/workbook.xml':'<workbook xmlns="'+spreadsheet+'" xmlns:r="'+rel+'"><sheets><sheet name="Leads" sheetId="1" r:id="rId1"/></sheets></workbook>',
    'xl/_rels/workbook.xml.rels':'<Relationships xmlns="'+packageRel+'"><Relationship Id="rId1" Type="'+rel+'/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
    'xl/worksheets/sheet1.xml':'<worksheet xmlns="'+spreadsheet+'"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>'+columns+'</cols><sheetData>'+sheet+'</sheetData><autoFilter ref="'+extent+'"/></worksheet>',
  };
  const crc = (bytes: Uint8Array) => {
    let value=0xffffffff;
    for (const byte of bytes) {
      value^=byte;
      for (let bit=0;bit<8;bit++) value=(value>>>1)^((value&1)?0xedb88320:0);
    }
    return (value^0xffffffff)>>>0;
  };
  const locals:Uint8Array[]=[];const centrals:Uint8Array[]=[];
  let offset=0,centralSize=0;
  for (const [path,body] of Object.entries(parts)) {
    const name=encoder.encode(path), data=encoder.encode(header+body), checksum=crc(data);
    const local=new Uint8Array(30+name.length), l=new DataView(local.buffer);
    l.setUint32(0,0x04034b50,true); l.setUint16(4,20,true); l.setUint16(6,0x800,true); l.setUint16(12,33,true);
    l.setUint32(14,checksum,true);l.setUint32(18,data.length,true);l.setUint32(22,data.length,true);l.setUint16(26,name.length,true);
    local.set(name,30);locals.push(local,data);
    const central=new Uint8Array(46+name.length), c=new DataView(central.buffer);
    c.setUint32(0,0x02014b50,true);c.setUint16(4,20,true);c.setUint16(6,20,true);c.setUint16(8,0x800,true);c.setUint16(14,33,true);
    c.setUint32(16,checksum,true);c.setUint32(20,data.length,true);c.setUint32(24,data.length,true);c.setUint16(28,name.length,true);c.setUint32(42,offset,true);
    central.set(name,46);centrals.push(central);
    offset+=local.length+data.length;centralSize+=central.length;
  }
  const end=new Uint8Array(22), e=new DataView(end.buffer);
  e.setUint32(0,0x06054b50,true);e.setUint16(8,centrals.length,true);e.setUint16(10,centrals.length,true);e.setUint32(12,centralSize,true);e.setUint32(16,offset,true);
  const output=new Uint8Array(offset+centralSize+end.length);
  let position=0;for (const part of [...locals,...centrals,end]) {output.set(part,position);position+=part.length;}
  return output;
}
