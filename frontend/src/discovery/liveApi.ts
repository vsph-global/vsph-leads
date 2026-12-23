const endpoint = '/api/discovery/live';

const contactFields = ['location', 'website', 'phone', 'email', 'person', 'role', 'linkedin', 'instagram', 'size'] as const;
const evidenceFields = ['name', 'source_url', ...contactFields] as const;
export type LiveEvidenceField = typeof evidenceFields[number];
export type LiveEvidence = {url:string; kind:'search_snippet'|'fetched_page'; excerpt:string; fields:LiveEvidenceField[]; observed_at:string};
export type LiveLead = {name: string; source_url: string; lead_id?: string;field_sources?:Record<string,string[]>;evidence?:LiveEvidence[]} & Partial<Record<typeof contactFields[number], string | null>>;
export type LiveStatus = {enabled: boolean; provider: string|null; model: string|null; reason: string|null};
export type LiveSearchMetrics = {proposedCount:number|null;verifiedCount:number|null;rejectedCount:number|null;searchCalls:number|null;stopReason:'model_finished'|null};
export type LiveSearchResult = {leads: LiveLead[]; runId: string|null; provider:string|null; model:string|null; requestedCount:number|null;metrics:LiveSearchMetrics|null};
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

const isEvidence = (value:unknown):value is LiveEvidence => record(value) && webUrl(value.url) &&
  (value.kind==='search_snippet'||value.kind==='fetched_page') && typeof value.excerpt==='string' && Boolean(value.excerpt.trim()) && [...value.excerpt].length<=360 &&
  Array.isArray(value.fields) && value.fields.length>0 && value.fields.length<=evidenceFields.length && value.fields.every(field=>evidenceFields.includes(field)) &&
  typeof value.observed_at==='string' && value.observed_at.length<=40 && Number.isFinite(Date.parse(value.observed_at));

const isLead = (value: unknown): value is LiveLead => record(value) && typeof value.name === 'string' && Boolean(value.name.trim()) &&
  webUrl(value.source_url) && (value.lead_id === undefined || identifier(value.lead_id)) &&
  contactFields.every(key => value[key] == null || typeof value[key] === 'string') && (value.field_sources===undefined || record(value.field_sources)&&Object.values(value.field_sources).every(urls=>Array.isArray(urls)&&urls.every(webUrl)));

// Excerpts are ancillary. A malformed optional item must not destroy a verified
// lead, and a field can only be attributed to its already verified source URL.
function withEvidence(lead:LiveLead):LiveLead {
  const {evidence,...base}=lead;
  if(!Array.isArray(evidence)||evidence.length>12)return base;
  return {...base,evidence:evidence.filter(isEvidence).flatMap(item=>{
    const fields=[...new Set(item.fields)].filter(field=>field!=='source_url'&&Boolean(lead[field]?.trim())&&lead.field_sources?.[field]?.includes(item.url));
    return fields.length?[{...item,fields}]:[];
  })};
}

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
export const runFailed = 'Live research did not finish. Try again or narrow your search.';
export const setupRequired = 'The research provider is not ready. Check the provider settings and retry.';
export const saveFailed = 'The selected results could not be saved. Try again or export the results.';
export const saveExpired = 'This research result has expired on the server. Export it or run the search again.';

// Only known categorical codes become display text. Never expose provider bodies,
// exception messages, credentials, or diagnostics returned by an external service.
const providerFailures:Record<string,string> = {
  provider_auth_failed: 'The provider rejected the API key. Update it in Settings, then try again.',
  provider_permission_denied: 'The provider denied access. Check your API key permissions or choose another model in Settings.',
  provider_model_not_found: 'The selected model is unavailable. Choose another model in Settings.',
  provider_request_invalid: 'The provider rejected the request. Try a simpler search or choose another model in Settings.',
  provider_rate_limited: rateLimited,
  provider_timeout: 'The AI provider took too long to respond. Retry the search or choose a faster model.',
  provider_connection_failed: 'Could not connect to the AI provider. Check your connection and try again.',
  provider_unavailable: 'The AI provider is temporarily unavailable. Retry later or choose another provider.',
  provider_response_invalid: 'The model returned an unusable response. Try again or choose another model.',
  invalid_final: 'The model returned an unusable response. Try again or choose another model.',
  provider_error: 'The AI provider could not complete the request. Retry or switch models in Settings.',
};
const failures:Record<string,string> = {
  ...providerFailures,
  search_unavailable: searchUnavailable,
  search_no_results: 'Public search returned no matching pages for this run. Try different keywords or a more specific company type, role, or other requirement.',
  hiring_evidence_missing: 'No employer and matching advertised role could be verified from the returned sources. Try a specific job title, or add a location if relevant.',
  step_budget: 'Research reached its step limit. Try a more specific company type, role, or other requirement, or choose another model.',
  tool_budget: 'Research reached its source lookup limit. Narrow the search using a company type, role, or other requirement.',
  no_progress: 'Research stopped because no new source evidence was found. Try different keywords or a more specific company type, role, or other requirement.',
  no_action: 'The model did not produce a research result. Try again with a different model.',
  live_search_failed: runFailed,
  live_search_disabled: setupRequired,
  live_search_busy: busy,
  invalid_input: 'Enter a business search between 3 and 240 characters.',
};
export const needsProviderSettings = (message:string) => message===setupRequired||Object.values(providerFailures).includes(message);
export class LiveSearchError extends Error {}
export class LiveSearchCancelled extends Error {}
function failureMessage(reason:unknown):string {
  return typeof reason==='string'&&Object.prototype.hasOwnProperty.call(failures,reason)?failures[reason]:runFailed;
}

async function post(path: string, body: unknown, signal: AbortSignal, message: string): Promise<Response> {
  const session = await fetch('/api/session', {signal, cache: 'no-store', redirect: 'error'});
  if (!session.ok) throw new Error(message);
  const token: unknown = await session.json();
  if (!record(token) || typeof token.csrf_token !== 'string' || !token.csrf_token) throw new Error(message);
  return fetch(endpoint+path, {method: 'POST', signal, redirect: 'error', cache: 'no-store',
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': token.csrf_token}, body: JSON.stringify(body)});
}
export async function searchLive(query: string, signal: AbortSignal, limit=25, requestId?:string): Promise<LiveSearchResult> {
  const r = await post('', requestId?{query,limit,request_id:requestId}:{query,limit}, signal, runFailed);
  const value: unknown = await r.json().catch(()=>null);
  if (!r.ok) {
    const code=record(value)&&record(value.error)?value.error.code:undefined;
    throw new LiveSearchError(r.status===429?busy:r.status===503?setupRequired:failureMessage(code));
  }
  if(record(value)&&value.status==='cancelled'&&value.reason==='cancelled')throw new LiveSearchCancelled();
  if (!record(value) || value.status !== 'completed' || !Array.isArray(value.leads) || !value.leads.every(isLead) ||
      (value.run_id != null && !identifier(value.run_id)) || !textOrNull(value.provider) || !textOrNull(value.model)) {
    throw new LiveSearchError(record(value)&&value.status==='failed'?failureMessage(value.reason):runFailed);
  }
  const requestedCount=typeof value.requested_count==='number'&&Number.isInteger(value.requested_count)&&value.requested_count>=1&&value.requested_count<=50?value.requested_count:null;
  const count=(candidate:unknown)=>typeof candidate==='number'&&Number.isSafeInteger(candidate)&&candidate>=0?candidate:null;
  const metrics:LiveSearchMetrics={proposedCount:count(value.proposed_count),verifiedCount:count(value.verified_count)===value.leads.length?value.leads.length:null,rejectedCount:count(value.rejected_count),searchCalls:count(value.search_calls),stopReason:value.stop_reason==='model_finished'?'model_finished':null};
  return {leads:value.leads.map(withEvidence), runId:identifier(value.run_id)?value.run_id:null, provider:value.provider??null, model:value.model??null, requestedCount,metrics:Object.values(metrics).some(item=>item!==null)?metrics:null};
}

export async function cancelLive(requestId:string,signal:AbortSignal):Promise<'cancel_requested'|'finished'> {
  const r=await post('/cancel',{request_id:requestId},signal,'Could not request cancellation. Try again.');
  const value:unknown=await r.json().catch(()=>null);
  if(!r.ok||!record(value)||value.request_id!==requestId||(value.status!=='cancel_requested'&&value.status!=='finished'))throw new Error('Could not request cancellation. Try again.');
  return value.status;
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
