export interface Evidence {
  id: string; company_id: string; source_type: 'synthetic_seed'; source_url: string | null;
  attribution: string; observed_at: string; verification_status: 'unverified';
}
export interface Company {
  id: string; business_name: string | null; website_url: string | null;
  identity_status: 'unresolved'; website_status: 'candidate_unverified' | 'not_discovered';
  industry: string | null; city: string | null; region: string | null; country: string | null;
  evidence: Evidence[];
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
function company(value: unknown): value is Company {
  return record(value) && typeof value.id === 'string' && nullable(value.business_name) && nullable(value.website_url) &&
    value.identity_status === 'unresolved' && (value.website_status === 'candidate_unverified' || value.website_status === 'not_discovered') &&
    nullable(value.industry) && nullable(value.city) && nullable(value.region) && nullable(value.country) &&
    Array.isArray(value.evidence) && value.evidence.every(e => evidence(e) && e.company_id === value.id);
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
