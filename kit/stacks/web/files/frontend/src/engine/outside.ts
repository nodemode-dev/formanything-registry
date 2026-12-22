import { ask, lines } from './consent';
import { doc } from './document';
import { listenOutside, type OutsideCall } from './host';
import { Refusal } from './refusal';
import { clean, find, run } from './registry';

const plural = (verb: string, steps: number, tail: string): string => `${verb} the last ${steps === 1 ? 'change' : `${steps} changes`}${tail ? ` that ${steps === 1 ? 'was' : 'were'} undone` : ''}`;

async function perform(call: OutsideCall): Promise<unknown> {
  if (call.tool === 'formstarter_undo' || call.tool === 'formstarter_redo') {
    const back = call.tool === 'formstarter_undo';
    await ask(call.client, call.tool, plural(back ? 'undo' : 'redo', call.steps, back ? '' : 'undone'), []);
    return doc.step(back, call.steps);
  }
  const command = find(call.command);
  if (command.windowOnly) throw new Refusal(403, `${command.title} (${command.name}) runs only from the FormStarter window, so nothing was asked and nothing changed: ask the person to run it there, from the menu or the command palette.`);
  const params = clean(command, call.params);
  if (!command.readOnly) await ask(call.client, call.tool, `run ${command.title} (${command.name})`, lines(params));
  return run(command.name, params);
}

export function serveOutside(): void {
  void listenOutside(async (call) => {
    try {
      return { data: await perform(call) };
    } catch (err) {
      const refused = err instanceof Refusal && err.status === 403;
      return { data: { ok: false, error: err instanceof Error ? err.message : String(err), ...(refused ? { refused: true } : {}) }, failed: true };
    }
  }).catch(() => undefined);
}
