import {defaultFilters, sorts, type Filters, type WebsiteStatus} from './api';

const KEY = 'vsphSearchCompareV1';
const websiteStatuses: WebsiteStatus[] = ['candidate_unverified', 'not_discovered'];
const identifier = (value: unknown): value is string =>
  typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value);
const maxSelected = 5;

export interface View {filters: Filters; selected: string[]}

function parsedFilters(value: unknown): Filters {
  if (typeof value !== 'object' || value === null) return defaultFilters;
  const raw = value as Record<string, unknown>;
  const stringOrNull = (entry: unknown) => typeof entry === 'string' && entry.length <= 200 ? entry : null;
  const sort = sorts.find(option => option === raw.sort) ?? defaultFilters.sort;
  const website = websiteStatuses.find(option => option === raw.website) ?? null;
  return {industry: stringOrNull(raw.industry), city: stringOrNull(raw.city), region: stringOrNull(raw.region),
    country: stringOrNull(raw.country), website, sort};
}

export function readView(): View {
  try {
    const raw: unknown = JSON.parse(sessionStorage.getItem(KEY) ?? 'null');
    if (typeof raw !== 'object' || raw === null) return {filters: defaultFilters, selected: []};
    const stored = raw as Record<string, unknown>;
    const selected = Array.isArray(stored.selected)
      ? [...new Set(stored.selected.filter(identifier))].slice(0, maxSelected) : [];
    return {filters: parsedFilters(stored.filters), selected};
  } catch {
    return {filters: defaultFilters, selected: []};
  }
}

export function saveView(view: View): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify({filters: view.filters, selected: view.selected.slice(0, maxSelected)}));
  } catch {
    // Session persistence is a convenience; unavailability must not block search.
  }
}

// Filters are session preferences and per-history-entry search context, never URL credentials or query data.
const HISTORY_KEY = 'vsphDiscoverFilters';
export function readHistoryFilters(): Filters | null {
  const state: unknown = window.history.state;
  if (typeof state !== 'object' || state === null || !(HISTORY_KEY in state)) return null;
  return parsedFilters((state as Record<string,unknown>)[HISTORY_KEY]);
}
export function saveHistoryFilters(filters: Filters): void {
  window.history.replaceState({...window.history.state,[HISTORY_KEY]:filters},'');
}
