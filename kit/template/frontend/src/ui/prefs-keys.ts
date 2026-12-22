import { onShellMounted } from '../app';
import { keysApi, type KeyRecord, type KeyState } from '../io/keys';
import { el, patchList, q, setDisabled, setHidden, setText } from './dom';
import { addPrefsSection } from './prefs';

const WHERE = {
  system: "Kept in this computer's own password store, never in a file.",
  file: 'This computer has no password store FormStarter can use, so keys are sealed in a file only you can read.',
};
const ROW = '<div class="ui-prefs-key"><div class="ui-prefs-row"><span class="ui-prefs-label"></span><span class="ui-note" data-part="state"></span></div>' +
  '<form class="ui-prefs-keyform"><input class="ui-input" type="password" autocomplete="off" spellcheck="false" placeholder="Paste a key"><button class="ui-btn ui-btn-primary" type="submit">Save key</button>' +
  '<button class="ui-btn" type="button" data-act="clear">Clear</button><a class="ui-btn" target="_blank" rel="noreferrer noopener">Get a key</a></form><p class="ui-note ui-prefs-line" data-part="said" role="status"></p></div>';

let state: KeyState | null = null;
let list: HTMLElement | null = null;
let where: HTMLElement | null = null;

const stands = (k: KeyRecord): string => (!k.set ? 'no key' : `key kept${k.last4 ? `, ends ${k.last4}` : ''}${k.source === 'environment' ? ' (set in the environment)' : ''}`);

function paint(): void {
  if (!state || !list || !where) return;
  setText(where, WHERE[state.store]);
  patchList(list, state.keys, { key: (k) => k.id, create: row, update: fill });
}

function fill(node: HTMLElement, k: KeyRecord): void {
  const link = q<HTMLAnchorElement>(node, 'a');
  const outside = k.source === 'environment';
  setText(q(node, '.ui-prefs-label'), k.title);
  setText(q(node, '[data-part="state"]'), stands(k));
  q(node, 'input').setAttribute('aria-label', `${k.title} key`);
  setDisabled(q<HTMLButtonElement>(node, '[data-act="clear"]'), !k.set || outside);
  setHidden(link, !k.url.startsWith('https://'));
  if (k.url.startsWith('https://') && link.href !== k.url) link.href = k.url;
  if (!node.dataset.said) setText(q(node, '[data-part="said"]'), k.note);
}

function row(k: KeyRecord): HTMLElement {
  const node = el(ROW);
  const input = q<HTMLInputElement>(node, 'input');
  const say = (text: string): void => { node.dataset.said = '1'; setText(q(node, '[data-part="said"]'), text); };
  const run = async (work: () => Promise<KeyState>, done: string): Promise<void> => {
    try {
      state = await work();
      input.value = '';
      say(done);
      paint();
    } catch (err) {
      say(err instanceof Error ? err.message : 'FormStarter did not take that change. Try again.');
    }
  };
  q(node, 'form').addEventListener('submit', (e) => {
    e.preventDefault();
    if (input.value.trim()) void run(() => keysApi.save(k.id, input.value), 'Saved.');
  });
  q(node, '[data-act="clear"]').addEventListener('click', () => { void run(() => keysApi.clear(k.id), 'Cleared.'); });
  return node;
}

async function load(): Promise<void> {
  try { state = await keysApi.state(); } catch { return; }
  paint();
}

onShellMounted(() => { void load(); });

addPrefsSection({
  id: 'keys',
  label: 'Keys',
  icon: 'key',
  when: () => (state?.keys.length ?? 0) > 0,
  mount(body) {
    where = el('<p class="ui-note"></p>');
    list = el('<div class="ui-prefs-keys"></div>');
    body.append(where, list);
    paint();
  },
  shown: () => { void load(); },
}, 30);
