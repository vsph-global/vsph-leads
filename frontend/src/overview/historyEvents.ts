// Single-purpose bridge: the workspace shell needs to react when a feature
// navigates the URL itself (Discover updates ?company= with replaceState).
// Wrapping pushState/replaceState keeps that contract without touching every
// feature navigation call site.
const EVENT = 'vsph:navigate';
let installed = false;

type HistoryMethod = History['pushState'];

export function installHistoryEvents() {
  if (installed) return;
  installed = true;
  for (const name of ['pushState', 'replaceState'] as const) {
    const original = history[name] as HistoryMethod;
    history[name] = function patched(this: History, ...args: Parameters<HistoryMethod>) {
      const result = original.apply(this, args);
      window.dispatchEvent(new Event(EVENT));
      return result;
    } as HistoryMethod;
  }
}

export function subscribeNavigation(listener: () => void) {
  window.addEventListener(EVENT, listener);
  window.addEventListener('popstate', listener);
  return () => {
    window.removeEventListener(EVENT, listener);
    window.removeEventListener('popstate', listener);
  };
}
