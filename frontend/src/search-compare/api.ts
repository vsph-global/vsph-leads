import {liveSourceDetails,type LiveSourceDetails} from '../discovery/api';
export type Sort = 'name' | 'city' | 'industry' | 'country';
export type WebsiteStatus = 'candidate_unverified' | 'not_discovered';
export type WebsiteResolution = WebsiteStatus | 'ambiguous';
export type IdentityResolution = 'unresolved' | 'source_linked' | 'ambiguous';
export interface Filters {
  industry: string | null; city: string | null; region: string | null; country: string | null;
  website: WebsiteStatus | null; sort: Sort;
}
// Client policy mirrors the validated search/compare API bounds.
export const SEARCH_PAGE_SIZE=25;
export const MAX_SEARCH_OFFSET=10000;
export const MAX_COMPARE_SELECTION=5;
export const filterKeys=['industry','city','region','country','website'] as const;
export const defaultFilters: Filters = {industry: null, city: null, region: null, country: null, website: null, sort: 'name'};
export interface FacetValue {value: string; count: number}
export interface Facets {industries: FacetValue[]; cities: FacetValue[]; regions: FacetValue[]; countries: FacetValue[]}
export interface LatestAudit {
  id: string; status: 'completed' | 'partial' | 'blocked' | 'error'; measured_checks: number;
  intended_checks: number; completed_at: string; limitations: string[];
}
export interface Eligibility {
  status: 'supported_fixture' | 'candidate_unverified' | 'conflicting_website' | 'missing_website' |
    'ambiguous_identity' | 'policy_denied';
  target?: string | null; reason: string;
}
export interface CompanySummary {
  id: string; business_name: string | null; website_url: string | null; website_status: WebsiteStatus;
  website_resolution: WebsiteResolution; identity_resolution: IdentityResolution;
  industry: string | null; city: string | null; region: string | null;
  country: string | null; source_observation_count: number; evidence_count: number; attributions: string[];
  source_attributions: string[]; eligibility: Eligibility; latest_audit: LatestAudit | null;
  latest_live_details?:LiveSourceDetails|null; latest_live_source_url?:string|null; latest_live_observed_at?:string|null;
}
export interface SummaryPage {
  items: CompanySummary[]; total: number; limit: number; offset: number; as_of: string;
  scope: Filters & {q: string}; facets: Facets;
}
export interface Comparison {as_of: string; items: CompanySummary[]; missing: string[]}
export const sorts: Sort[] = ['name', 'city', 'industry', 'country'];
export const websiteStatuses: WebsiteStatus[] = ['candidate_unverified', 'not_discovered'];
const identities: IdentityResolution[] = ['unresolved', 'source_linked', 'ambiguous'];
const websiteResolutions: WebsiteResolution[] = [...websiteStatuses, 'ambiguous'];
const auditStatuses: LatestAudit['status'][] = ['completed', 'partial', 'blocked', 'error'];
const eligibilityStatuses: Eligibility['status'][] = ['supported_fixture', 'candidate_unverified',
  'conflicting_website', 'missing_website', 'ambiguous_identity', 'policy_denied'];

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
function nullable(value: unknown): value is string | null { return value === null || typeof value === 'string'; }
function text(value: unknown): value is string { return typeof value === 'string'; }
function time(value: unknown): value is string { return text(value) && Number.isFinite(Date.parse(value)); }
function count(value: unknown): value is number { return typeof value === 'number' && Number.isInteger(value) && value >= 0; }
function oneOf<T extends string>(value: unknown, options: T[]): value is T {
  return typeof value === 'string' && options.some(option => option === value);
}
function stringList(value: unknown): value is string[] { return Array.isArray(value) && value.every(text); }
function facetValues(value: unknown): value is FacetValue[] {
  return Array.isArray(value) && value.every(entry => record(entry) && text(entry.value) && count(entry.count));
}
function facets(value: unknown): value is Facets {
  return record(value) && facetValues(value.industries) && facetValues(value.cities) &&
    facetValues(value.regions) && facetValues(value.countries);
}
function filterValues(value: unknown): value is Filters {
  return record(value) &&
    ['industry', 'city', 'region', 'country'].every(key => nullable(value[key])) &&
    (value.website === null || oneOf(value.website, websiteStatuses)) && oneOf(value.sort, sorts);
}
function scopeValues(value: unknown): value is Filters & {q: string} {
  return record(value) && text(value.q) && filterValues(value);
}
function latestAudit(value: unknown): value is LatestAudit {
  return record(value) && text(value.id) && oneOf(value.status, auditStatuses) &&
    count(value.measured_checks) && count(value.intended_checks) && time(value.completed_at) &&
    stringList(value.limitations);
}
function eligibility(value: unknown): value is Eligibility {
  return record(value) && oneOf(value.status, eligibilityStatuses) && text(value.reason) &&
    (!('target' in value) || value.target === undefined || value.target === null || text(value.target));
}
function summary(value: unknown): value is CompanySummary {
  return record(value) && text(value.id) && nullable(value.business_name) && nullable(value.website_url) &&
    oneOf(value.website_status, websiteStatuses) && oneOf(value.website_resolution, websiteResolutions) &&
    oneOf(value.identity_resolution, identities) &&
    nullable(value.industry) && nullable(value.city) && nullable(value.region) && nullable(value.country) &&
    count(value.source_observation_count) && count(value.evidence_count) && stringList(value.attributions) &&
    stringList(value.source_attributions) &&
    eligibility(value.eligibility) && (value.latest_audit === null || latestAudit(value.latest_audit)) &&
    (value.latest_live_details==null||liveSourceDetails(value.latest_live_details)) && (value.latest_live_source_url==null||text(value.latest_live_source_url)) && (value.latest_live_observed_at==null||time(value.latest_live_observed_at));
}

export async function searchStored(q: string, filters: Filters, offset: number,
                                   signal: AbortSignal): Promise<SummaryPage> {
  const params = new URLSearchParams({q, offset: String(offset), limit: String(SEARCH_PAGE_SIZE), sort: filters.sort});
  for (const key of filterKeys) {
    const value = filters[key];
    if (value !== null) params.set(key, value);
  }
  const response = await fetch('/api/search?' + params, {signal});
  if (!response.ok) throw new Error('Stored records could not be loaded.');
  const value: unknown = await response.json();
  if (!record(value) || !Array.isArray(value.items) || !value.items.every(summary) ||
      !count(value.total) || !count(value.limit) || !count(value.offset) || !time(value.as_of) ||
      !scopeValues(value.scope) || !facets(value.facets)) {
    throw new Error('Invalid response from local API.');
  }
  return value as unknown as SummaryPage;
}

export async function compareStored(ids: string[], signal: AbortSignal): Promise<Comparison> {
  const response = await fetch('/api/search/compare?' + new URLSearchParams({ids: ids.join(',')}), {signal});
  if (!response.ok) throw new Error('Comparison could not be loaded.');
  const value: unknown = await response.json();
  if (!record(value) || !time(value.as_of) || !Array.isArray(value.items) || !value.items.every(summary) ||
      !stringList(value.missing)) throw new Error('Invalid comparison response.');
  return value as unknown as Comparison;
}
