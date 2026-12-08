export type Value = string | number | null;
export type Inputs = Record<string, Value>;
export interface InputField {
  key: string; label: string; kind: 'text' | 'company' | 'integer' | 'choice';
  required: boolean; default: Value; minimum: number | null; maximum: number | null; choices: string[];
}
export interface Capability {id: string; available: boolean; reason: string}
export interface Skill {
  skill_id: string; version: 1; label: string; description: string; workflow_id: string; result_view: string;
  fields: InputField[]; capabilities: Capability[]; source_requirements: string[]; model_requirements: string[];
  policy_refs: string[]; evidence_requirements: string[]; availability: 'preview_only'; reason: string;
}
export interface DraftRequest {schema_version: 1; skill_id: string; skill_version: 1; inputs: Inputs}
interface StoredTarget {
  company_id: string; business_name: string | null; website_url: string | null;
  identity_status: string; website_status: string;
}
export interface PlanPreview {
  schema_version: 1; requested: DraftRequest; effective: Inputs | null; applied_defaults: string[];
  valid: boolean; errors: Record<string, string>; capabilities: Capability[];
  policy_refs: string[]; source_requirements: string[]; model_requirements: string[];
  evidence_requirements: string[]; provider_selection: 'none' | 'ollama' | 'openai' | null;
  blockers: string[]; restrictions: string[]; stored_target: StoredTarget | null;
  execution_eligible: false; authorized_external_requests: 0; authorized_model_calls: 0;
}
const record = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const strings = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === 'string');
const integer = (v: unknown): v is number => typeof v === 'number' && Number.isSafeInteger(v);
const value = (v: unknown): v is Value => v === null || typeof v === 'string' || integer(v);
const nullableString = (v: unknown): v is string | null => v === null || typeof v === 'string';
const inputs = (v: unknown): v is Inputs => record(v) && Object.values(v).every(value);
const key = (v: unknown): v is string => typeof v === 'string' && /^[a-z][a-z0-9_]{0,79}$/.test(v);
function field(v: unknown): v is InputField {
  if (!record(v) || !key(v.key) || typeof v.label !== 'string' || typeof v.required !== 'boolean' ||
      !value(v.default) || !strings(v.choices)) return false;
  if (v.kind === 'integer') return integer(v.minimum) && integer(v.maximum) && v.minimum <= v.maximum &&
    integer(v.default) && v.default >= v.minimum && v.default <= v.maximum;
  if (v.minimum !== null || v.maximum !== null) return false;
  if (v.kind === 'choice') return typeof v.default === 'string' && v.choices.includes(v.default);
  return (v.kind === 'text' || v.kind === 'company') && nullableString(v.default);
}
function capability(v: unknown): v is Capability {
  return record(v) && key(v.id) && typeof v.available === 'boolean' && typeof v.reason === 'string';
}
function capabilities(v: unknown): v is Capability[] {return Array.isArray(v) && v.every(capability);}
function skill(v: unknown): v is Skill {
  return record(v) && key(v.skill_id) && v.version === 1 && v.availability === 'preview_only' &&
    ['label','description','workflow_id','result_view','reason'].every(k => typeof v[k] === 'string') &&
    Array.isArray(v.fields) && v.fields.every(field) && new Set(v.fields.map(f => f.key)).size === v.fields.length &&
    capabilities(v.capabilities) && ['policy_refs','source_requirements','model_requirements','evidence_requirements'].every(k => strings(v[k]));
}
function target(v: unknown): v is StoredTarget {
  return record(v) && typeof v.company_id === 'string' && nullableString(v.business_name) && nullableString(v.website_url) &&
    typeof v.identity_status === 'string' && typeof v.website_status === 'string';
}
function sameDraft(v: unknown, draft: DraftRequest): boolean {
  if (!record(v) || v.schema_version !== draft.schema_version || v.skill_id !== draft.skill_id ||
      v.skill_version !== draft.skill_version || !inputs(v.inputs)) return false;
  const echoed = v.inputs;
  return Object.keys(echoed).length === Object.keys(draft.inputs).length &&
    Object.entries(draft.inputs).every(([k, x]) => Object.hasOwn(echoed, k) && echoed[k] === x);
}
export function isPlan(v: unknown, draft: DraftRequest): v is PlanPreview {
  return record(v) && v.schema_version === 1 && sameDraft(v.requested, draft) && typeof v.valid === 'boolean' &&
    v.execution_eligible === false && v.authorized_external_requests === 0 && v.authorized_model_calls === 0 &&
    record(v.errors) && Object.values(v.errors).every(x => typeof x === 'string') &&
    (v.valid ? inputs(v.effective) && Object.keys(v.errors).length === 0 : v.effective === null && Object.keys(v.errors).length > 0) &&
    (v.provider_selection === null || v.provider_selection === 'none' || v.provider_selection === 'ollama' || v.provider_selection === 'openai') &&
    (v.stored_target === null || target(v.stored_target)) && capabilities(v.capabilities) &&
    ['applied_defaults','policy_refs','source_requirements','model_requirements','evidence_requirements','blockers','restrictions'].every(k => strings(v[k]));
}
export async function loadSkills(signal: AbortSignal): Promise<Skill[]> {
  const response = await fetch('/api/research-skills', {signal});
  if (!response.ok) throw new Error('Research skills could not be loaded.');
  const data: unknown = await response.json();
  if (!Array.isArray(data) || !data.every(skill) || !data.length ||
      new Set(data.map(s => s.skill_id)).size !== data.length) throw new Error('Invalid skill registry.');
  return data;
}
export async function previewDraft(draft: DraftRequest, signal: AbortSignal): Promise<PlanPreview> {
  const session = await fetch('/api/session', {signal});
  if (!session.ok) throw new Error('Local session unavailable.');
  const token: unknown = await session.json();
  if (!record(token) || typeof token.csrf_token !== 'string') throw new Error('Invalid local session.');
  const response = await fetch('/api/research-skills/preview', {method: 'POST', signal,
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': token.csrf_token}, body: JSON.stringify(draft)});
  if (!response.ok) throw new Error(response.status === 422 ? 'Invalid draft input; check field types and lengths.' : 'Preview could not be loaded.');
  const data: unknown = await response.json();
  if (!isPlan(data, draft)) throw new Error('Invalid or mismatched preview response.');
  return data;
}
