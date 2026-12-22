import { preferences } from './io/preferences';
import { store, stored } from './ui/dom';

export const DOCK_KEY = 'formstarter.agentDock';
const DONE = 'dock.tourDone';

export const tourDue = (): boolean => preferences.ready && preferences.get(DONE) !== true;

export function tourShown(): void {
  void preferences.set(DONE, true);
}

export function tourAgain(): void {
  void preferences.set(DONE, null);
  try {
    const { seen: _seen, ...rest } = JSON.parse(stored(DOCK_KEY) ?? '{}') as Record<string, unknown>;
    store(DOCK_KEY, JSON.stringify(rest));
  } catch {
    return;
  }
}
