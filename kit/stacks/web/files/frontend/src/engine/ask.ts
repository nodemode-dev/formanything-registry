import { onShellMounted } from '../app';
import type { ConsentRequest, StoredChoice } from '../dock/adapter';
import { outsideAgents } from '../io/outside-agents';
import { Dialog } from '../ui/dialogs';
import { el, patchList, q, setHidden, setText } from '../ui/dom';
import { addPrefsSection } from '../ui/prefs';
import { inShell } from './host';

const CHOICES: Array<[StoredChoice, string]> = [
  ['ask', 'Ask me each time'],
  ['allowed', 'Allow every outside agent'],
  ['blocked', 'Block every agent'],
];
const LEAD = 'An outside agent is an AI program on this computer, such as Claude Code or Codex, that reaches FormStarter through its MCP server. Reading your notes needs no answer; a change does.';

class Question extends Dialog {
  private readonly text = el('<p class="ui-dialog-text"></p>');
  private readonly lines = el('<div class="ui-prefs-group"></div>');
  private readonly always = el('<button class="ui-btn" type="button" data-choice="always">Always allow</button>');
  private readonly deny = el('<button class="ui-btn" type="button" data-choice="deny">Decline</button>');
  private readonly once = el('<button class="ui-btn ui-btn-primary" type="button" data-choice="once">Allow once</button>');
  private readonly waiting: ConsentRequest[] = [];
  private shown: ConsentRequest | null = null;
  private answered = false;

  constructor() {
    super('An agent asks to change your notes');
    this.body.append(this.text, this.lines);
    this.foot.append(this.deny, this.always, this.once);
    this.foot.addEventListener('click', (e) => {
      const choice = e.target instanceof Element ? e.target.closest<HTMLElement>('[data-choice]')?.dataset.choice : undefined;
      if (choice === 'deny' || choice === 'once' || choice === 'always') this.settle(choice);
    });
  }

  ask(request: ConsentRequest): void {
    this.waiting.push(request);
    this.next();
  }

  withdraw(id: string): void {
    const at = this.waiting.findIndex((r) => r.id === id);
    if (at >= 0) this.waiting.splice(at, 1);
    if (this.shown?.id !== id) return;
    this.answered = true;
    this.close();
  }

  override close(): void {
    const left = this.shown;
    super.close();
    this.shown = null;
    if (left && !this.answered) void outsideAgents.answer(left.id, 'deny');
    this.next();
  }

  private settle(choice: 'deny' | 'once' | 'always'): void {
    if (!this.shown) return;
    this.answered = true;
    void outsideAgents.answer(this.shown.id, choice);
    this.close();
  }

  private next(): void {
    const request = this.shown ? undefined : this.waiting.shift();
    if (!request) return;
    this.shown = request;
    this.answered = false;
    setText(this.text, `${request.agent || 'An agent'} asks to ${request.what}.`);
    patchList(this.lines, (request.notes ?? []).map((line, i) => ({ line, i })), {
      key: (n) => String(n.i),
      create: () => el('<p class="ui-note"></p>'),
      update: (node, n) => setText(node, n.line),
    });
    setHidden(this.always, !request.offers.includes('always'));
    this.open(this.deny);
  }
}

onShellMounted(() => {
  const question = new Question();
  outsideAgents.subscribe((request) => question.ask(request), (id) => question.withdraw(id));
});

let paint = (): void => undefined;

if (inShell) addPrefsSection({
  id: 'agents',
  label: 'Agents',
  icon: 'agents',
  mount(body) {
    const group = el('<fieldset class="ui-outside-choices"><legend class="ui-outside-legend">When an outside agent asks to change your notes</legend></fieldset>');
    const failed = el('<p class="ui-note" role="status" hidden>FormStarter did not take that change. Try again.</p>');
    const radios = new Map<StoredChoice, HTMLInputElement>();
    for (const [value, label] of CHOICES) {
      const line = el('<label class="ui-outside-choice"><input type="radio" name="ui-outside-choice"><span class="ui-outside-text"><span class="ui-outside-label"></span></span></label>');
      const radio = q<HTMLInputElement>(line, 'input');
      setText(q(line, '.ui-outside-label'), label);
      radio.addEventListener('change', () => { void outsideAgents.set(value).then(() => setHidden(failed, true), () => setHidden(failed, false)).then(() => paint()); });
      radios.set(value, radio);
      group.append(line);
    }
    body.append(el(`<p class="ui-note">${LEAD}</p>`), group, failed);
    paint = () => {
      void outsideAgents.get().then((state) => { for (const [value, radio] of radios) radio.checked = value === state.value; }, () => undefined);
    };
    paint();
  },
  shown: () => paint(),
}, 20);
