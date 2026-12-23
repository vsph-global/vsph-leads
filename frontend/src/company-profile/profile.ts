import {liveSourceDetails,type Company,type Evidence,type SourceDetails} from '../discovery/api';
import {SEARCH_PAGE_SIZE,MAX_SEARCH_OFFSET} from '../search-compare/api';
import {MAX_QUERY} from '../discovery/searchHistory';

export class ProfileError extends Error {
  constructor(readonly code: 'invalid-id' | 'not-found' | 'unavailable' | 'invalid-response') {
    super(code);
  }
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
function nullable(value: unknown): value is string | null {
  return value === null || typeof value === 'string';
}
function identifier(value: unknown): value is string {
  if (typeof value !== 'string' || !value || value !== value.trim() ||
      value === '.' || value === '..' || /[\x00-\x1f\x7f/\\]/.test(value)) return false;
  try { encodeURIComponent(value); return true; } catch { return false; }
}
function evidence(value: unknown, id: string): value is Evidence {
  return record(value) && identifier(value.id) && value.company_id === id &&
    value.source_type === 'synthetic_seed' && nullable(value.source_url) &&
    typeof value.attribution === 'string' && value.attribution.trim().length > 0 &&
    typeof value.observed_at === 'string' && /(?:Z|\+00:00)$/.test(value.observed_at) &&
    Number.isFinite(Date.parse(value.observed_at)) && value.verification_status === 'unverified';
}
function sourceDetails(value: unknown, id: string, ids: Set<string>): value is SourceDetails {
  if (!record(value) ||
      !['unresolved', 'source_linked', 'ambiguous'].some(s => s === value.identity_resolution) ||
      !['candidate_unverified', 'not_discovered', 'ambiguous'].some(s => s === value.website_resolution) ||
      !Array.isArray(value.observations) || !value.observations.length) return false;
  for (const o of value.observations) {
    if (!record(o) || o.company_id !== id || !identifier(o.id) || ids.has(o.id) ||
        o.verification_status !== 'unverified' ||
        !['candidate_unverified', 'not_discovered', 'invalid_website'].some(s => s === o.website_hint_status) ||
        !['candidate_id', 'run_id', 'source_id', 'external_id'].every(k => identifier(o[k])) ||
        !['source_url', 'attribution', 'business_name', 'resolution_note', 'query', 'policy_version'].every(k => typeof o[k] === 'string' && (o[k] as string).trim().length > 0) ||
        !['website_url', 'city', 'region', 'country', 'industry', 'alias_of'].every(k => nullable(o[k])) ||
        (o.website_hint_status === 'candidate_unverified') !== (typeof o.website_url === 'string') ||
        typeof o.observed_at !== 'string' || !/(?:Z|\+00:00)$/.test(o.observed_at) ||
        !Number.isFinite(Date.parse(o.observed_at))) return false;
    if(o.live_details!==undefined&&o.live_details!==null&&
      (o.source_id!=='live_public_web_v1'||!liveSourceDetails(o.live_details)))return false;
    ids.add(o.id);
  }
  return true;
}
function company(value: unknown, id: string): value is Company {
  if (!record(value) || value.id !== id || !nullable(value.business_name) ||
      !nullable(value.website_url) || value.identity_status !== 'unresolved' ||
      (value.website_status !== 'candidate_unverified' && value.website_status !== 'not_discovered') ||
      !nullable(value.industry) || !nullable(value.city) || !nullable(value.region) || !nullable(value.country) ||
      !Array.isArray(value.evidence)) return false;
  if ((value.website_status === 'not_discovered') !== (value.website_url === null)) return false;
  const ids = new Set<string>();
  for (const entry of value.evidence) {
    if (!evidence(entry, id) || ids.has(entry.id)) return false;
    ids.add(entry.id);
  }
  return value.source_details === undefined || sourceDetails(value.source_details, id, ids);
}

export async function getCompany(id: string, signal: AbortSignal, request: typeof fetch = fetch): Promise<Company> {
  if (!identifier(id)) throw new ProfileError('invalid-id');
  signal.throwIfAborted();
  let response: Response;
  try {
    response = await request('/api/companies/' + encodeURIComponent(id), {method: 'GET', signal, redirect: 'error'});
  } catch {
    signal.throwIfAborted();
    throw new ProfileError('unavailable');
  }
  signal.throwIfAborted();
  if (response.status === 404) throw new ProfileError('not-found');
  if (!response.ok) throw new ProfileError('unavailable');
  let value: unknown;
  try { value = await response.json(); }
  catch { signal.throwIfAborted(); throw new ProfileError('invalid-response'); }
  signal.throwIfAborted();
  if (!company(value, id)) throw new ProfileError('invalid-response');
  return value;
}

export interface WorkspaceLocation {query: string; offset: number; companyId: string | null; submitted?: boolean}
export function readWorkspace(url: URL): WorkspaceLocation {
  const query = (url.searchParams.get('q') ?? '').slice(0, MAX_QUERY);
  const raw = url.searchParams.get('offset') ?? '0';
  const offset = /^\d+$/.test(raw) ? Number(raw) : 0;
  return {query, offset: Number.isInteger(offset) && offset <= MAX_SEARCH_OFFSET && offset % SEARCH_PAGE_SIZE === 0 ? offset : 0,
    companyId: url.searchParams.get('company'), submitted: url.searchParams.has('q') && (query.trim() !== '' || query === '')};
}
export function workspaceUrl(base: URL, state: WorkspaceLocation): URL {
  const url = new URL(base);
  if (state.companyId === null || state.companyId !== base.searchParams.get('company')) {
    url.searchParams.delete('section');
    url.searchParams.delete('run');
  }
  for (const [key, value] of [['q', state.submitted || state.query ? state.query : null], ['offset', state.offset ? String(state.offset) : null], ['company', state.companyId]] as const) {
    if (value === null) url.searchParams.delete(key); else url.searchParams.set(key, value);
  }
  return url;
}
