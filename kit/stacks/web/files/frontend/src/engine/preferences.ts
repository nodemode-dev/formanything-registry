import { publish } from './events';
import { onOtherWindow, readFile, writeFiles } from './host';
import { Refusal } from './refusal';

type Values = Record<string, boolean | number | string>;

const NAME = /^[a-z][A-Za-z0-9.]{0,63}$/;
const TEXT_MAX = 2000;
const COUNT_MAX = 200;

const fits = (v: unknown): boolean => v === null || typeof v === 'boolean' || (typeof v === 'number' && Number.isFinite(v)) || (typeof v === 'string' && [...v].length <= TEXT_MAX);

let values: Promise<Values> = load();

async function load(): Promise<Values> {
  const kept = await readFile('preferences.json').catch(() => null);
  return kept && typeof kept === 'object' && !Array.isArray(kept) ? (kept as Values) : {};
}

onOtherWindow('preferences.json', () => {
  values = load();
  publish({ type: 'preferences', values: {} });
});

export async function read(): Promise<{ values: Values }> {
  return { values: { ...await values } };
}

export async function change(given: unknown): Promise<{ values: Values }> {
  if (!given || typeof given !== 'object' || Array.isArray(given)) throw new Refusal(422, 'values is an object of preferences.');
  const wanted = given as Record<string, Values[string] | null>;
  for (const [name, value] of Object.entries(wanted)) {
    if (!NAME.test(name)) throw new Refusal(422, "A preference's name is a letter followed by letters, digits and dots, 64 at most.");
    if (!fits(value)) throw new Refusal(422, `A preference is a yes or no, a number, or a text of at most ${TEXT_MAX} characters.`);
  }
  const before = values;
  const next = before.then(async (kept) => {
    const after = Object.fromEntries(Object.entries({ ...kept, ...wanted }).filter(([, value]) => value !== null)) as Values;
    if (Object.keys(after).length > COUNT_MAX) throw new Refusal(422, `There is room for ${COUNT_MAX} preferences.`);
    await writeFiles({ 'preferences.json': after });
    return after;
  });
  values = next.catch(() => before);
  await next;
  publish({ type: 'preferences', values: wanted });
  return read();
}
