import { publish } from './events';
import { readFile, writeFiles } from './host';
import { Refusal } from './refusal';

type Choice = 'ask' | 'allowed' | 'blocked';
interface Question { id: string; tool: string; what: string; lines: string[]; client: string; always: boolean; until: number; settle: (allowed: boolean) => void }

const WAIT_MS = 90000;
const WAITING_MAX = 4;
const LINE_MAX = 400;
const LINES_MAX = 16;
const NO_ALWAYS = ['execute', 'run', 'terminal', 'shell', 'exec'];
const TOO_LONG = 'The arguments of this call are too long to show the person in full, so it was not asked and nothing was changed. Send fewer or shorter arguments.';

const isChoice = (v: unknown): v is Choice => v === 'ask' || v === 'allowed' || v === 'blocked';
const offersAlways = (tool: string): boolean => !tool.toLowerCase().split(/[_-]/).some((part) => NO_ALWAYS.includes(part));
const waiting = new Map<string, Question>();

let standing: { choice: Choice; tools: string[] } = { choice: 'ask', tools: [] };
const loaded = readFile('agents.json').then((kept) => {
  const k = kept as { choice?: unknown; tools?: unknown } | null;
  if (isChoice(k?.choice)) standing = { choice: k.choice, tools: Array.isArray(k.tools) ? k.tools.filter((t): t is string => typeof t === 'string' && offersAlways(t)) : [] };
}, () => undefined);

const view = (q: Question): Record<string, unknown> => ({ id: q.id, tool: q.tool, what: q.what, lines: q.lines, client: q.client, wait: Math.max(0, Math.floor((q.until - Date.now()) / 1000)), always: q.always });

export function lines(params: Record<string, unknown>): string[] {
  const entries = Object.entries(params);
  if (entries.length > LINES_MAX) throw new Refusal(403, TOO_LONG);
  return entries.map(([name, value]) => {
    const shown = (typeof value === 'string' ? value : JSON.stringify(value)).replace(/[\p{C}\p{Zl}\p{Zp}\u115f\u1160\u2800\u3164\uffa0]|(?! )\p{Zs}/gu, (c) => `\\u${(c.codePointAt(0) ?? 0).toString(16).padStart(4, '0')}`);
    const line = `${name}: ${shown}`;
    if ([...line].length > LINE_MAX) throw new Refusal(403, TOO_LONG);
    return line;
  });
}

export async function state(): Promise<Record<string, unknown>> {
  await loaded;
  return { choice: standing.choice, blocked: standing.choice === 'blocked', allowedAgents: [], allowedTools: standing.tools, sealBroken: false, waiting: waiting.size };
}

function finish(q: Question, allowed: boolean, why: string): void {
  waiting.delete(q.id);
  q.settle(allowed);
  publish({ type: 'consent_done', id: q.id, allowed, reason: why });
}

export async function ask(client: string, tool: string, what: string, shown: string[]): Promise<void> {
  await loaded;
  if (standing.choice === 'blocked') throw new Refusal(403, 'The person has blocked outside agents in FormStarter. Nothing was changed.');
  if (standing.choice === 'allowed' || standing.tools.includes(tool)) return;
  if (waiting.size >= WAITING_MAX) throw new Refusal(403, `${WAITING_MAX} changes are already waiting for the person in the FormStarter window, so this one was not asked. Wait for an answer, then try again.`);
  let late = false;
  const allowed = await new Promise<boolean>((settle) => {
    const q: Question = { id: crypto.randomUUID().replace(/-/g, '').slice(0, 16), tool, what, lines: shown, client: client.slice(0, 80), always: offersAlways(tool), until: Date.now() + WAIT_MS, settle };
    waiting.set(q.id, q);
    window.setTimeout(() => {
      if (!waiting.has(q.id)) return;
      late = true;
      finish(q, false, 'timeout');
    }, WAIT_MS);
    publish({ type: 'consent', ...view(q) });
  });
  if (late) throw new Refusal(403, 'Nobody answered in the FormStarter window within 90 seconds, so nothing was changed. Ask the person to look at the window, then try again.');
  if (!allowed) throw new Refusal(403, 'The person declined this change in the FormStarter window. Do not retry it the same way; say what you wanted to do instead.');
}

export const questions = (): Record<string, unknown> => ({ questions: [...waiting.values()].map(view) });

export async function answer(id: string, allowed: boolean, always: boolean): Promise<void> {
  const q = waiting.get(id);
  if (!q) throw new Refusal(404, 'That question is no longer waiting: it was answered, withdrawn or timed out.');
  if (allowed && always && q.always && !standing.tools.includes(q.tool)) {
    standing = { ...standing, tools: [...standing.tools, q.tool].sort() };
    await writeFiles({ 'agents.json': standing });
  }
  finish(q, allowed, 'answered');
}

export async function choose(value: unknown): Promise<Record<string, unknown>> {
  await loaded;
  if (!isChoice(value)) throw new Refusal(422, 'The choice is ask, allowed or blocked.');
  standing = { choice: value, tools: value === 'ask' ? [] : standing.tools };
  await writeFiles({ 'agents.json': standing });
  if (value !== 'ask') for (const q of [...waiting.values()]) finish(q, value === 'allowed', 'choice');
  return state();
}
