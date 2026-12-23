export interface Evidence {
  id: string; company_id: string; source_type: 'synthetic_seed'; source_url: string | null;
  attribution: string; observed_at: string; verification_status: 'unverified';
}
export type LiveSourceDetails = Partial<Record<'location'|'phone'|'email'|'person'|'role'|'linkedin'|'instagram'|'size',string|null>> & {field_sources: Record<string,string[]>};
export interface SourceObservation {
  id: string; candidate_id: string; company_id: string; source_id: string; external_id: string;
  source_url: string; attribution: string; observed_at: string; business_name: string;
  website_url: string | null; city: string | null; region: string | null; country: string | null;
  industry: string | null; alias_of: string | null; resolution_note: string; run_id: string;
  website_hint_status: 'candidate_unverified' | 'not_discovered' | 'invalid_website';
  query: string; policy_version: string; verification_status: 'unverified';
  live_details?: LiveSourceDetails | null;
}
export interface SourceDetails {
  identity_resolution: 'unresolved' | 'source_linked' | 'ambiguous';
  website_resolution: 'candidate_unverified' | 'not_discovered' | 'ambiguous';
  observations: SourceObservation[];
}
export interface Company {
  id: string; business_name: string | null; website_url: string | null;
  identity_status: 'unresolved'; website_status: 'candidate_unverified' | 'not_discovered';
  industry: string | null; city: string | null; region: string | null; country: string | null;
  evidence: Evidence[]; source_details?: SourceDetails;
}
interface CompanyPage { items: Company[]; total: number; limit: number; offset: number }
function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
function nullable(value: unknown): value is string | null { return value === null || typeof value === 'string'; }
function evidence(value: unknown): value is Evidence {
  return record(value) && typeof value.id === 'string' && typeof value.company_id === 'string' &&
    value.source_type === 'synthetic_seed' && nullable(value.source_url) && typeof value.attribution === 'string' &&
    typeof value.observed_at === 'string' && Number.isFinite(Date.parse(value.observed_at)) && value.verification_status === 'unverified';
}
export function liveSourceDetails(value:unknown):value is LiveSourceDetails {
  return record(value)&&['location','phone','email','person','role','linkedin','instagram','size'].every(k=>value[k]===undefined||nullable(value[k]))&&record(value.field_sources)&&Object.values(value.field_sources).every(urls=>Array.isArray(urls)&&urls.every(url=>typeof url==='string'));
}
function sourceObservation(value: unknown, id: string): value is SourceObservation {
  return record(value) && value.company_id === id && value.verification_status === 'unverified' &&
    (value.website_hint_status === 'candidate_unverified' || value.website_hint_status === 'not_discovered' || value.website_hint_status === 'invalid_website') &&
    ['id', 'candidate_id', 'source_id', 'external_id', 'source_url', 'attribution', 'business_name', 'resolution_note', 'run_id', 'query', 'policy_version'].every(k => typeof value[k] === 'string') &&
    ['website_url', 'city', 'region', 'country', 'industry', 'alias_of'].every(k => nullable(value[k])) &&
    typeof value.observed_at === 'string' && Number.isFinite(Date.parse(value.observed_at)) && (value.live_details==null||liveSourceDetails(value.live_details));
}
function sourceDetails(value: unknown, id: string): value is SourceDetails {
  return record(value) && (value.identity_resolution === 'unresolved' || value.identity_resolution === 'source_linked' || value.identity_resolution === 'ambiguous') &&
    (value.website_resolution === 'candidate_unverified' || value.website_resolution === 'not_discovered' || value.website_resolution === 'ambiguous') &&
    Array.isArray(value.observations) && value.observations.length > 0 && value.observations.every(o => sourceObservation(o, id));
}
function company(value: unknown): value is Company {
  return record(value) && typeof value.id === 'string' && nullable(value.business_name) && nullable(value.website_url) &&
    value.identity_status === 'unresolved' && (value.website_status === 'candidate_unverified' || value.website_status === 'not_discovered') &&
    nullable(value.industry) && nullable(value.city) && nullable(value.region) && nullable(value.country) &&
    Array.isArray(value.evidence) && value.evidence.every(e => evidence(e) && e.company_id === value.id) &&
    (value.source_details === undefined || sourceDetails(value.source_details, value.id));
}
export async function searchCompanies(q: string, offset: number, signal: AbortSignal): Promise<CompanyPage> {
  const response = await fetch('/api/companies?' + new URLSearchParams({q, offset: String(offset), limit: '25'}), {signal});
  if (!response.ok) throw new Error('Stored records could not be loaded.');
  const value: unknown = await response.json();
  if (!record(value) || !Array.isArray(value.items) || !value.items.every(company) ||
    typeof value.total !== 'number' || !Number.isInteger(value.total) || value.total < 0 ||
    typeof value.limit !== 'number' || typeof value.offset !== 'number') throw new Error('Invalid response from local API.');
  return {items: value.items, total: value.total, limit: value.limit, offset: value.offset};
}

export type SourceStatus = 'ok' | 'empty' | 'partial' | 'blocked' | 'quota_exhausted' | 'policy_denied' | 'error' | 'unknown';
export interface SourceResult {
  run_id: string; source_id: string; query: string; policy_version: string; status: SourceStatus;
  company_ids: string[]; candidate_count: number; requests_used: number; next_cursor: number | null;
  limitations: string[]; rejections: string[];
}
const statuses: SourceStatus[] = ['ok', 'empty', 'partial', 'blocked', 'quota_exhausted', 'policy_denied', 'error', 'unknown'];
const stringArray = (value: unknown): value is string[] => Array.isArray(value) && value.every(v => typeof v === 'string');
const boundedInt = (value: unknown, max: number): value is number => typeof value === 'number' && Number.isInteger(value) && value >= 0 && value <= max;
function sourceResult(value: unknown): value is SourceResult {
  return record(value) && typeof value.run_id === 'string' && value.source_id === 'synthetic_directory_v1' &&
    typeof value.query === 'string' && typeof value.policy_version === 'string' && statuses.some(s => s === value.status) &&
    stringArray(value.company_ids) && boundedInt(value.candidate_count, 20) && boundedInt(value.requests_used, 1) &&
    (value.next_cursor === null || boundedInt(value.next_cursor, 20)) && stringArray(value.limitations) && stringArray(value.rejections);
}
export async function discoverRecorded(query: string, cursor: number, signal: AbortSignal): Promise<SourceResult> {
  const session = await fetch('/api/session', {signal});
  if (!session.ok) throw new Error('Local session unavailable.');
  const token: unknown = await session.json();
  if (!record(token) || typeof token.csrf_token !== 'string') throw new Error('Invalid local session.');
  const response = await fetch('/api/companies/discover', {method: 'POST', signal,
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': token.csrf_token},
    body: JSON.stringify({source_id: 'synthetic_directory_v1', query, cursor, confirmed: true})});
  if (!response.ok) throw new Error('Recorded discovery failed. Check the local service.');
  const value: unknown = await response.json();
  if (!sourceResult(value)) throw new Error('Invalid recorded discovery response.');
  return value;
}
