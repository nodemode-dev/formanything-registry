import listed from './catalogue.json';
import { notes } from './commands/notes';
import { doc, type Notes } from './document';
import { Refusal } from './refusal';

export type Params = Record<string, unknown>;
export type Work = (doc: Notes, params: Params) => Record<string, unknown>;
interface Param { name: string; type: string; summary: string; required: boolean; maxLength?: number }
export interface Command { name: string; title: string; summary: string; params: Param[]; readOnly: boolean; windowOnly?: boolean; destructive?: boolean; idempotent?: boolean }

const WORK: Record<string, Work> = { ...notes };
const COMMANDS = (listed.commands as Command[]).filter((c) => c.name in WORK);

const fits = (value: unknown, type: string): boolean => {
  if (type === 'integer') return Number.isInteger(value);
  return typeof value === type;
};

export function find(name: string): Command {
  const found = COMMANDS.find((c) => c.name === name.trim());
  if (!found) throw new Refusal(404, `There is no command ${name}. The catalogue lists every command.`);
  return found;
}

export function catalogue(): Array<Omit<Command, 'destructive' | 'idempotent'>> {
  return COMMANDS.map(({ destructive: _d, idempotent: _i, ...shown }) => shown);
}

export function clean(command: Command, given: unknown): Params {
  if (given !== undefined && (typeof given !== 'object' || given === null || Array.isArray(given))) throw new Refusal(422, `The parameters of ${command.name} are an object.`);
  const params = (given ?? {}) as Params;
  const extra = Object.keys(params).filter((name) => !command.params.some((p) => p.name === name)).sort();
  if (extra.length) throw new Refusal(422, `${command.name} takes no parameter ${extra.join(', ')}.`);
  const out: Params = {};
  for (const p of command.params) {
    if (!(p.name in params)) {
      if (p.required) throw new Refusal(422, `${command.name} needs ${p.name} (${p.type}).`);
      continue;
    }
    const value = params[p.name];
    if (!fits(value, p.type)) throw new Refusal(422, `${p.name} of ${command.name} is a ${p.type}.`);
    if (typeof value === 'string' && p.maxLength && [...value].length > p.maxLength) throw new Refusal(422, `${p.name} of ${command.name} is at most ${p.maxLength} characters.`);
    out[p.name] = value;
  }
  return out;
}

export async function run(name: string, given: unknown): Promise<Record<string, unknown>> {
  const command = find(name);
  const params = clean(command, given);
  const done = await doc.change(command.title, (draft) => WORK[command.name](draft, params));
  return { ok: true, command: command.name, result: done.result, revision: done.revision };
}
