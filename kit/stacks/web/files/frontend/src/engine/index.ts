import { VERSION } from '../version';
import * as consent from './consent';
import { doc } from './document';
import { place } from './host';
import * as keys from './keys';
import * as preferences from './preferences';
import { serveOutside } from './outside';
import { Refusal } from './refusal';
import { catalogue, run } from './registry';

type Body = Record<string, unknown>;
type Route = (body: Body, id: string) => unknown;

const STARTED = Math.floor(Date.now() / 1000);

function steps(body: Body): number {
  const wanted = body.steps ?? 1;
  if (!Number.isInteger(wanted) || (wanted as number) < 1 || (wanted as number) > 200) throw new Refusal(422, 'steps is a whole number from 1 to 200.');
  return wanted as number;
}

async function answered(body: Body): Promise<Body> {
  const result = (body.result ?? {}) as Body;
  if (typeof body.id !== 'string' || typeof result.allowed !== 'boolean') throw new Refusal(422, 'id and result are needed.');
  await consent.answer(body.id, result.allowed, result.once === false);
  return { ok: true };
}

const ROUTES: Record<string, Route> = {
  'GET /api/health': () => ({ ok: true, app: 'formstarter', version: VERSION, started: STARTED, restart: false }),
  'GET /api/capabilities': async () => ({ ...await place(VERSION), desktop: '__TAURI_INTERNALS__' in window }),
  'GET /api/commands': () => ({ commands: catalogue() }),
  'POST /api/commands/run': (body) => run(String(body.name ?? ''), body.params),
  'GET /api/doc': () => doc.read(),
  'GET /api/history': () => doc.history(),
  'POST /api/undo': (body) => doc.step(true, steps(body)),
  'POST /api/redo': (body) => doc.step(false, steps(body)),
  'GET /api/preferences': () => preferences.read(),
  'PUT /api/preferences': (body) => preferences.change(body.values),
  'GET /api/keys': () => keys.state(),
  'PUT /api/keys/': (body, id) => keys.put(id, body.value),
  'DELETE /api/keys/': (_body, id) => keys.remove(id),
  'GET /api/agents': () => consent.state(),
  'POST /api/agents/choice': (body) => consent.choose(body.value),
  'GET /api/mcp/bridge/questions': () => consent.questions(),
  'POST /api/mcp/bridge/result': answered,
  'GET /api/terminal': () => ({ terminals: [], contract: '2.3.1', available: false }),
  'GET /api/terminal/contract': () => ({ contract: '2.3.1', available: false, kinds: [] }),
};

export async function answer(method: string, path: string, body: Body): Promise<{ status: number; body: unknown }> {
  const plain = path.split('?')[0];
  const cut = plain.lastIndexOf('/') + 1;
  const route = ROUTES[`${method} ${plain}`] ?? ROUTES[`${method} ${plain.slice(0, cut)}`];
  if (!route) return { status: 404, body: { detail: 'Not Found' } };
  try {
    return { status: 200, body: await route(body, decodeURIComponent(plain.slice(cut))) };
  } catch (err) {
    if (err instanceof Refusal) return { status: err.status, body: { detail: err.message } };
    return { status: 500, body: { detail: `FormStarter could not save that change: ${err instanceof Error ? err.message : String(err)}` } };
  }
}

export async function revision(): Promise<number> {
  return (await doc.read()).revision;
}

serveOutside();
