import { call } from './api';
import { live } from './live';

export type PreferenceValue = boolean | number | string;

let values: Record<string, PreferenceValue> = {};
let loaded = false;
const listeners = new Set<() => void>();

function take(next: Record<string, PreferenceValue>): void {
  values = next;
  loaded = true;
  for (const fn of listeners) fn();
}

export const preferences = {
  get ready(): boolean { return loaded; },
  get: (name: string): PreferenceValue | undefined => values[name],
  onChange(fn: () => void): () => void {
    listeners.add(fn);
    return () => { listeners.delete(fn); };
  },
  async load(): Promise<void> {
    try { take((await call<{ values: Record<string, PreferenceValue> }>('GET', '/api/preferences')).values); } catch { return; }
  },
  async set(name: string, value: PreferenceValue | null): Promise<boolean> {
    if (value === null) delete values[name];
    else values[name] = value;
    try {
      take((await call<{ values: Record<string, PreferenceValue> }>('PUT', '/api/preferences', { values: { [name]: value } })).values);
      return true;
    } catch {
      return false;
    }
  },
};

live.on('preferences', () => { void preferences.load(); });
live.onState((s) => { if (s === 'open' && !loaded) void preferences.load(); });
