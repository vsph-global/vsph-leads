import {readWorkspace, workspaceUrl, type WorkspaceLocation} from './profile';

export interface ReturnContext {focusId: string | null; scrollY: number; railScrollY?: number}
type Entry = {fromList: boolean; restore: ReturnContext};
const entryKey = 'vsphCompanyWorkspace';
function entry(state: unknown): Entry | null {
  if (typeof state !== 'object' || state === null || !(entryKey in state)) return null;
  const value = (state as Record<string, unknown>)[entryKey];
  if (typeof value !== 'object' || value === null || !('fromList' in value) || typeof value.fromList !== 'boolean' ||
      !('restore' in value) || typeof value.restore !== 'object' || value.restore === null) return null;
  const context = value.restore;
  if (!('focusId' in context) || (context.focusId !== null && typeof context.focusId !== 'string') ||
      !('scrollY' in context) || typeof context.scrollY !== 'number' || !Number.isFinite(context.scrollY) || context.scrollY < 0) return null;
  const railScrollY = 'railScrollY' in context && typeof context.railScrollY === 'number' && Number.isFinite(context.railScrollY) && context.railScrollY >= 0 ? context.railScrollY : undefined;
  return {fromList: value.fromList, restore: {focusId: context.focusId, scrollY: context.scrollY, ...(railScrollY === undefined ? {} : {railScrollY})}};
}

/** Same-origin history adapter. The result owner restores focus/scroll after the list is visible. */
export function connectWorkspace(onChange: (location: WorkspaceLocation, restore: ReturnContext | null, restoring: boolean) => void, browser: Window = window) {
  const history = browser.history;
  const current = () => readWorkspace(new URL(browser.location.href));
  let previous = current();
  const originalRestoration = history.scrollRestoration;
  history.scrollRestoration = 'manual';
  const sameScope = (a: WorkspaceLocation, b: WorkspaceLocation) => a.query === b.query && a.offset === b.offset && Boolean(a.submitted) === Boolean(b.submitted);
  function write(mode: 'push' | 'replace', next: WorkspaceLocation, marker: Entry | null) {
    const url = workspaceUrl(new URL(browser.location.href), next);
    const state = {...history.state,[entryKey]: marker};
    if (mode === 'push') history.pushState(state, '', url);
    else history.replaceState({...history.state, ...state}, '', url);
  }
  function notify(restoring: boolean) {
    const next = current();
    let restore = restoring && next.companyId === null ? entry(history.state)?.restore ?? null : null;
    if (restoring && next.companyId === null && previous.companyId !== null && sameScope(previous, next)) {
      restore = {focusId: previous.companyId || null, scrollY: restore?.scrollY ?? 0, ...(restore?.railScrollY === undefined ? {} : {railScrollY:restore.railScrollY})};
    }
    previous = next;
    onChange(next, restore, restoring);
  }
  const onPop = () => notify(true);
  browser.addEventListener('popstate', onPop);
  return {
    openCompany(id: string, railScrollY?: number) {
      const location = current();
      if (location.companyId === id) return;
      const marker = entry(history.state);
      if (location.companyId === null) {
        const restore = {focusId: id, scrollY: browser.scrollY, railScrollY};
        write('replace', location, {fromList: false, restore});
        write('push', {...location, companyId: id}, {fromList: true, restore});
      } else {
        // Switching companies replaces only the current detail entry. Back still returns to results.
        write('replace', {...location, companyId: id}, {fromList: marker?.fromList ?? false,
          restore: {focusId: id, scrollY: marker?.restore.scrollY ?? 0, railScrollY:marker?.restore.railScrollY ?? railScrollY}});
      }
      notify(false);
    },
    closeCompany() {
      const location = current();
      if (location.companyId === null) return;
      const marker = entry(history.state);
      if (marker?.fromList) history.back();
      else {
        write('replace', {...location, companyId: null}, {fromList: false,
          restore: {focusId: location.companyId || null, scrollY: marker?.restore.scrollY ?? 0, railScrollY:marker?.restore.railScrollY}});
        notify(true);
      }
    },
    navigateResults(query: string, offset: number, force = false, submitted = true) {
      const location = current();
      const next = {query, offset, companyId: null, submitted};
      if (!force && sameScope(location, next) && location.companyId === null) return;
      // Search/page changes are real navigation, not a side effect of fetching a profile.
      write('push', next, null);
      notify(false);
    },
    dispose() {
      browser.removeEventListener('popstate', onPop);
      history.scrollRestoration = originalRestoration;
    },
  };
}
