export type FileName = 'notes.json' | 'history.json' | 'preferences.json' | 'keys.json' | 'agents.json';
export interface OutsideCall { id: number; client: string; tool: string; command: string; params: Record<string, unknown>; steps: number }

const PLUGIN = 'plugin:engine|';
const STORE = 'formstarter.file.';

export const inShell = '__TAURI_INTERNALS__' in window;

async function invoke<T>(word: string, args: Record<string, unknown> = {}): Promise<T> {
  const core = await import('@tauri-apps/api/core');
  return core.invoke<T>(PLUGIN + word, args);
}

export async function readFile(name: FileName): Promise<unknown> {
  const text = inShell ? await invoke<string | null>('read_file', { name }) : localStorage.getItem(STORE + name);
  if (!text) return null;
  try { return JSON.parse(text); } catch { return null; }
}

export async function writeFiles(files: Partial<Record<FileName, unknown>>): Promise<void> {
  const texts = Object.fromEntries(Object.entries(files).map(([name, value]) => [name, `${JSON.stringify(value, null, 2)}\n`]));
  if (inShell) {
    await invoke('write_files', { files: texts });
    return;
  }
  for (const [name, text] of Object.entries(texts)) localStorage.setItem(STORE + name, text);
}

export function onOtherWindow(name: FileName, fn: () => void): void {
  if (!inShell) window.addEventListener('storage', (e) => { if (e.key === STORE + name) fn(); });
}

export async function listenOutside(answer: (call: OutsideCall) => Promise<Record<string, unknown>>): Promise<void> {
  if (!inShell) return;
  const core = await import('@tauri-apps/api/core');
  const calls = new core.Channel<OutsideCall>();
  calls.onmessage = (call) => { void answer(call).then((reply) => invoke('answer', { id: call.id, reply })); };
  await invoke('listen', { calls });
}

export interface Place { version: string; platform: string; dataDir: string; dataDirSource: string }

export async function place(version: string): Promise<Place> {
  if (inShell) return invoke<Place>('place');
  return { version, platform: 'browser', dataDir: 'This browser keeps the notes for this address.', dataDirSource: 'default' };
}

export const secrets = {
  read: (name: string): Promise<string | null> => (inShell ? invoke('secret_read', { name }) : Promise.resolve(null)),
  write: (name: string, value: string): Promise<void> => (inShell ? invoke('secret_write', { name, value }) : Promise.reject(new Error('a page in a browser has no safe place for a key'))),
  remove: (name: string): Promise<void> => (inShell ? invoke('secret_remove', { name }) : Promise.resolve()),
};
