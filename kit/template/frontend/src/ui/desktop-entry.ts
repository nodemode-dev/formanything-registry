import { onShellMounted } from '../app';
import { el, q } from './dom';
import { notice } from './notice';

export interface EntryStatus { outcome: string; appimage: boolean; enabled: boolean; path: string }

const NONE: EntryStatus = { outcome: 'none', appimage: false, enabled: false, path: '' };
const watchers = new Set<(s: EntryStatus) => void>();
let known: EntryStatus = NONE;

const inDesktop = (): boolean => '__TAURI_INTERNALS__' in window;

async function call<T>(name: string, args?: Record<string, unknown>): Promise<T> {
  const { invoke } = await import('@tauri-apps/api/core');
  return invoke<T>(name, args);
}

export const entryStatus = (): EntryStatus => known;

export function onEntry(fn: (s: EntryStatus) => void): () => void {
  watchers.add(fn);
  return () => { watchers.delete(fn); };
}

async function refresh(): Promise<EntryStatus> {
  if (!inDesktop()) return known;
  try {
    known = await call<EntryStatus>('desktop_entry_status');
  } catch {
    known = NONE;
  }
  for (const fn of watchers) fn(known);
  return known;
}

export async function setEntry(on: boolean): Promise<EntryStatus> {
  try {
    await call('desktop_entry_set', { on });
  } catch {
    notice('The applications menu entry could not be changed.', 'error');
  }
  return refresh();
}

function added(): void {
  const card = el(
    '<div class="ui-entry-note" role="status"><p>FormStarter was added to your applications menu. You can remove it now, or turn this off at any time in Preferences.</p>' +
    '<div class="ui-entry-note-acts"><button class="ui-btn" type="button" data-act="remove">Remove</button><button class="ui-btn ui-btn-primary" type="button" data-act="keep">Keep</button></div></div>');
  q(card, '[data-act="keep"]').addEventListener('click', () => card.remove());
  q(card, '[data-act="remove"]').addEventListener('click', () => { card.remove(); void setEntry(false); });
  (document.getElementById('overlay-root') ?? document.body).append(card);
}

onShellMounted(() => {
  void refresh().then((s) => { if (s.outcome === 'added') added(); });
});
