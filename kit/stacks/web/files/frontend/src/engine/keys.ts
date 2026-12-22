import { readFile, secrets, writeFiles } from './host';
import { Refusal } from './refusal';

export interface Key { id: string; title: string; note: string; url: string }

export const KEYS: Key[] = [];

const VALUE_MAX = 8000;
const held = new Map<string, string>();

type Index = Record<string, { last4: string }>;

const NAMES = '.names';
const ADOPTED = '.adopted';
let looked = false;

async function names(): Promise<string[]> {
  const text = await secrets.read(NAMES);
  try {
    const listed: unknown = JSON.parse(text ?? '[]');
    return Array.isArray(listed) ? listed.filter((n): n is string => typeof n === 'string') : [];
  } catch {
    return [];
  }
}

async function listName(name: string, kept: boolean): Promise<void> {
  const have = await names();
  if (have.includes(name) === kept) return;
  const next = kept ? [...have, name].sort() : have.filter((n) => n !== name);
  await secrets.write(NAMES, JSON.stringify(next));
}

async function adopt(): Promise<void> {
  if (looked || !KEYS.length) return;
  looked = true;
  const kept: Record<string, unknown> = await index();
  if (kept[ADOPTED] === true) return;
  const found = Object.fromEntries((await names()).map((name) => [name, { last4: '' }]));
  await writeFiles({ 'keys.json': { ...found, ...kept, [ADOPTED]: true } });
}

async function index(): Promise<Index> {
  const kept = await readFile('keys.json');
  return kept && typeof kept === 'object' ? (kept as Index) : {};
}

function known(id: string): Key {
  const key = KEYS.find((k) => k.id === id);
  if (!key) throw new Refusal(404, `FormStarter keeps no key called ${id}.`);
  return key;
}

const reason = (err: unknown): string => (err instanceof Error ? err.message : String(err));

export async function useKey(id: string): Promise<string | null> {
  const key = known(id);
  const value = held.get(key.id) ?? await secrets.read(key.id);
  if (value) held.set(key.id, value);
  return value;
}

export async function state(): Promise<Record<string, unknown>> {
  await adopt().catch(() => undefined);
  const kept = await index();
  const keys = KEYS.map((k) => ({ ...k, set: k.id in kept, last4: kept[k.id]?.last4 ?? '', source: k.id in kept ? 'store' : null }));
  return { store: 'system', keys };
}

export async function put(id: string, value: unknown): Promise<Record<string, unknown>> {
  const key = known(id);
  const text = typeof value === 'string' ? value.trim() : '';
  if (!text || text.length > VALUE_MAX || /\p{C}|[\u2028\u2029]/u.test(text)) throw new Refusal(422, `A key is one line of text, ${VALUE_MAX} characters at most.`);
  try {
    await secrets.write(key.id, text);
  } catch (err) {
    throw new Refusal(503, `Nothing was changed: ${reason(err)}.`);
  }
  held.set(key.id, text);
  await listName(key.id, true).catch(() => undefined);
  await writeFiles({ 'keys.json': { ...await index(), [key.id]: { last4: text.length >= 8 ? text.slice(-4) : '' } } });
  return state();
}

export async function remove(id: string): Promise<Record<string, unknown>> {
  const key = known(id);
  try {
    await secrets.remove(key.id);
  } catch (err) {
    throw new Refusal(503, `Nothing was changed: ${reason(err)}.`);
  }
  held.delete(key.id);
  await listName(key.id, false).catch(() => undefined);
  const { [key.id]: _gone, ...rest } = await index();
  await writeFiles({ 'keys.json': rest });
  return state();
}
