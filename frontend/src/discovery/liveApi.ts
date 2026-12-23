const endpoint = '/api/discovery/live';

const contactFields = ['location', 'website', 'phone', 'email', 'person', 'role', 'linkedin', 'instagram', 'size'] as const;
export type LiveLead = {name: string; source_url: string; lead_id?: string;field_sources?:Record<string,string[]>} & Partial<Record<typeof contactFields[number], string | null>>;
export type LiveStatus = {enabled: boolean; provider: string|null; model: string|null; reason: string|null};
export type LiveSearchResult = {leads: LiveLead[]; runId: string|null; provider:string|null; model:string|null};
export type SavedLiveLeads = {companyIds: string[]; saved: number};
const record = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value);
const textOrNull = (value: unknown): value is string|null|undefined => value == null || typeof value === 'string';
const identifier = (value: unknown): value is string => typeof value === 'string' && value.length > 0 && value.length <= 128 && /^[A-Za-z0-9_-]+$/.test(value);

export function webUrl(value: unknown): value is string {
  if (typeof value !== 'string') return false;
  try {
    const url = new URL(value);
    return (url.protocol === 'https:' || url.protocol === 'http:') && !url.username && !url.password;
  } catch { return false; }
}

const isLead = (value: unknown): value is LiveLead => record(value) && typeof value.name === 'string' && Boolean(value.name.trim()) &&
  webUrl(value.source_url) && (value.lead_id === undefined || identifier(value.lead_id)) &&
  contactFields.every(key => value[key] == null || typeof value[key] === 'string') && (value.field_sources===undefined || record(value.field_sources)&&Object.values(value.field_sources).every(urls=>Array.isArray(urls)&&urls.every(webUrl)));

export async function liveStatus(signal: AbortSignal): Promise<LiveStatus> {
  const r = await fetch(endpoint, {signal, cache: 'no-store', redirect: 'error'});
  if (!r.ok) throw new Error();
  const value: unknown = await r.json();
  if (!record(value) || typeof value.enabled !== 'boolean' ||
      !textOrNull(value.provider) || !textOrNull(value.model) || !textOrNull(value.reason)) throw new Error();
  return {enabled:value.enabled, provider:value.provider??null, model:value.model??null, reason:value.reason??null};
}

export const rateLimited = 'The provider rate limit was reached. Try again later.';
export const busy = 'Another live search is running. Try again once it finishes.';
export const searchUnavailable = 'Search service unavailable. Check that SearXNG is running and its JSON endpoint is enabled.';
export const runFailed = 'Live discovery did not finish. Check the local research service before trying again.';
export const setupRequired = 'The research provider is not ready. Check the provider settings and retry.';
export const saveFailed = 'The selected results could not be saved. Try again or export the results.';
export const saveExpired = 'This research result has expired on the server. Export it or run the search again.';

async function post(path: string, body: unknown, signal: AbortSignal, message: string): Promise<Response> {
  const session = await fetch('/api/session', {signal, cache: 'no-store', redirect: 'error'});
  if (!session.ok) throw new Error(message);
  const token: unknown = await session.json();
  if (!record(token) || typeof token.csrf_token !== 'string' || !token.csrf_token) throw new Error(message);
  return fetch(endpoint+path, {method: 'POST', signal, redirect: 'error', cache: 'no-store',
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': token.csrf_token}, body: JSON.stringify(body)});
}
export async function searchLive(query: string, signal: AbortSignal): Promise<LiveSearchResult> {
  const r = await post('', {query}, signal, runFailed);
  if (!r.ok) throw new Error(r.status === 429 ? busy : r.status===503 ? setupRequired : runFailed);
  const value: unknown = await r.json();
  if (!record(value) || value.status !== 'completed' || !Array.isArray(value.leads) || !value.leads.every(isLead) ||
      (value.run_id != null && !identifier(value.run_id)) || !textOrNull(value.provider) || !textOrNull(value.model)) {
    throw new Error(record(value) && value.status === 'failed' ? value.reason === 'provider_rate_limited' ? rateLimited : value.reason === 'search_unavailable' ? searchUnavailable : runFailed : runFailed);
  }
  return {leads:value.leads, runId:identifier(value.run_id)?value.run_id:null, provider:value.provider??null, model:value.model??null};
}

export async function saveLive(runId: string, leadIds: string[], signal: AbortSignal): Promise<SavedLiveLeads> {
  if (!identifier(runId)||!leadIds.length||!leadIds.every(identifier)||new Set(leadIds).size!==leadIds.length) throw new Error(saveFailed);
  const r = await post('/save', {run_id:runId, lead_ids:leadIds}, signal, saveFailed);
  if (!r.ok) throw new Error(r.status===404 ? saveExpired : saveFailed);
  const value: unknown = await r.json();
  if (!record(value) || !Array.isArray(value.company_ids) || !value.company_ids.every(identifier) ||
      typeof value.saved !== 'number' || !Number.isSafeInteger(value.saved) || value.saved < 0) throw new Error(saveFailed);
  return {companyIds:value.company_ids, saved:value.saved};
}
