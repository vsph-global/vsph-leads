export const providerNames = ['openai','ollama','groq','gemini','nvidia','openrouter','freeai','kilo'] as const;
export type Provider = typeof providerNames[number];
export type Source = 'store' | 'environment' | 'session';
export type Mode = 'native' | 'json';
export type Capability = { status: 'supported' | 'unsupported' | 'unknown' | 'unavailable'; basis: 'reported' | 'tested' | 'none'; evidence: 'mocked' | 'actual' | null; error: string | null };
export type SavedProvider = {provider:Provider; credential_source:Source|null; credential_status:'present'|'missing'|'unavailable'|'not_applicable'; selected_model:string|null; tool_mode:Mode};
export type Status = {
  saved_providers: SavedProvider[];
  schema_version: 1; revision: number; provider: Provider | null; credential_source: Source | null;
  endpoint: string | null; tool_mode: Mode; selected_model: string | null; models: {model_id: string; locality: string}[];
  credential_status: string; configuration_state: string; discovery_status: string; discovery_evidence: string | null;
  last_discovery: string | null; last_preflight: string | null; error_code: string | null;
  model_available: boolean | null; metadata_requests_authorized: boolean; live_inference_authorized: boolean; execution_eligible: boolean; credential_store_supported: boolean;
  preflight: { model_id: string; structured_output: Capability; tool_calling: Capability; vision: Capability; context_tokens: number | null; context_evidence: string | null } | null;
};
const base = '/api/provider-settings';
function object(value: unknown): value is Record<string, unknown> { return typeof value === 'object' && value !== null && !Array.isArray(value); }
function textOrNull(value: unknown): boolean { return value === null || typeof value === 'string'; }
function capability(value: unknown): boolean {
  return object(value) && ['supported','unsupported','unknown','unavailable'].includes(String(value.status)) && ['reported','tested','none'].includes(String(value.basis)) && [null,'mocked','actual'].includes(value.evidence as string | null) && textOrNull(value.error);
}
export function parseStatus(value: unknown): Status {
  if (!object(value) || value.schema_version !== 1 || !Number.isInteger(value.revision) || ![null,...providerNames].includes(value.provider as Provider | null) || ![null,'store','environment','session'].includes(value.credential_source as Source | null) || !['native','json'].includes(String(value.tool_mode)) || !Array.isArray(value.models) || !value.models.every(m => object(m) && typeof m.model_id === 'string' && ['external','reported_local','remote','unknown'].includes(String(m.locality))) || !['not_run','ok','empty','error'].includes(String(value.discovery_status)) || !['not_applicable','present','missing','unavailable'].includes(String(value.credential_status)) || !['unconfigured','configured','credential_unavailable'].includes(String(value.configuration_state)) || !['endpoint','selected_model','last_discovery','last_preflight','error_code'].every(k=>textOrNull(value[k])) || ![null,'mocked','actual'].includes(value.discovery_evidence as string | null) || ![null,true,false].includes(value.model_available as boolean | null) || typeof value.metadata_requests_authorized !== 'boolean' || typeof value.live_inference_authorized !== 'boolean' || typeof value.execution_eligible !== 'boolean' || typeof value.credential_store_supported !== 'boolean') throw Error('Invalid provider status.');
  if (!Array.isArray(value.saved_providers) || value.saved_providers.length > providerNames.length || !value.saved_providers.every(p=>object(p) && providerNames.includes(p.provider as Provider) && [null,'store','environment','session'].includes(p.credential_source as Source|null) && ['present','missing','unavailable','not_applicable'].includes(String(p.credential_status)) && textOrNull(p.selected_model) && ['native','json'].includes(String(p.tool_mode))) || new Set(value.saved_providers.map(p=>p.provider)).size !== value.saved_providers.length) throw Error('Invalid saved providers.');
  if (value.preflight !== null && (!object(value.preflight) || typeof value.preflight.model_id !== 'string' || !['structured_output','tool_calling','vision'].every(k=>capability((value.preflight as Record<string, unknown>)[k])) || !(value.preflight.context_tokens === null || Number.isInteger(value.preflight.context_tokens)) || ![null,'mocked','actual'].includes(value.preflight.context_evidence as string | null))) throw Error('Invalid capability status.');
  return value as unknown as Status;
}
export class SettingsError extends Error {
  constructor(readonly code:string) { super('Provider settings request failed.'); }
}
async function read(response: Response): Promise<Status> {
  if (!response.ok) {
    const payload:unknown=await response.json().catch(()=>null);
    const code=object(payload)&&object(payload.error)&&typeof payload.error.code==='string'&&/^[a-z_]{1,64}$/.test(payload.error.code)?payload.error.code:'provider_error';
    throw new SettingsError(code);
  }
  return parseStatus(await response.json());
}
export async function loadStatus(signal: AbortSignal): Promise<Status> {
  return read(await fetch(base, {signal, cache:'no-store'}));
}
export async function mutate(path: '' | '/credential' | '/credential/remove' | '/discover' | '/model' | '/preflight' | '/clear' | '/activate', method: 'PUT' | 'POST', data: Record<string, unknown>, signal: AbortSignal): Promise<Status> {
  const response = await fetch('/api/session', {signal, cache:'no-store'});
  if (!response.ok) throw Error('Local session unavailable.');
  const session: unknown = await response.json();
  if (!object(session) || typeof session.csrf_token !== 'string') throw Error('Local session unavailable.');
  return read(await fetch(base+path, {method, signal, cache:'no-store', headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},body:JSON.stringify(data)}));
}
