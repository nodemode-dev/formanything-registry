import { VERSION } from '../version';
import { commands, keyLabel } from './commands';
import { Dialog } from './dialogs';
import { el, patchList, q, setText } from './dom';
import { icon } from './icons';
import { addPage } from './pages';

const SUMMARY = 'The smallest real Form app: an engine, a window and a list of notes, ready to become a new app.';

const VIEW = `<div class="ui-page-inner">
<div class="ui-page-head"><div><h1 class="ui-h1">Help</h1><p class="ui-lede">How FormStarter works, its keys, and the agents that can work in it.</p></div>
<button class="ui-btn" type="button" data-cmd="help.about">${icon('info')}<span>About FormStarter</span></button></div>
<div class="ui-cards ui-cards-3">
<article class="ui-card"><span class="ui-caps">The engine</span><p>One program on this computer, listening on 127.0.0.1 only, owns every note and every change. Nothing is sent anywhere, and there is no account.</p></article>
<article class="ui-card"><span class="ui-caps">The window</span><p>Shows the engine's state and sends it commands. The palette (Ctrl or Cmd and K), the menus and the pages all run the same commands.</p></article>
<article class="ui-card"><span class="ui-caps">Agents</span><p>Claude Code, Codex, Cursor, Antigravity and Grok reach FormStarter through its MCP server: in the agent dock, or from a terminal with ./formstarter claude (or codex, cursor, antigravity, grok).</p></article>
</div>
<h2 class="ui-h2">Keys</h2>
<div class="ui-keys" data-part="keys"></div>
</div>`;

const KEY_ROW = '<div class="ui-key-row"><span class="ui-key-title"></span><kbd class="ui-kbd"></kbd></div>';

class AboutDialog extends Dialog {
  constructor() {
    super('About FormStarter', 'about');
    const body = el(`<div class="ui-about"><img class="ui-about-mark" src="/mark.svg" width="64" height="64" alt="" decoding="sync">
<div class="ui-about-name"><b>FormStarter</b><small>by nodemode.ai</small></div>
<p class="ui-about-version"></p><p class="ui-about-summary"></p>
<p class="ui-note">A member of the Form family of apps. Runs locally, with no account. Apache-2.0.</p></div>`);
    setText(q(body, '.ui-about-version'), `Version ${VERSION}`);
    setText(q(body, '.ui-about-summary'), SUMMARY);
    const done = el<HTMLButtonElement>('<button class="ui-btn ui-btn-primary" type="button">Close</button>');
    done.addEventListener('click', () => this.close());
    this.body.append(body);
    this.foot.append(done);
  }
}

let about: AboutDialog | null = null;

commands.add({
  id: 'help.about',
  title: 'About FormStarter',
  summary: 'FormStarter\'s version, what it is and its licence.',
  icon: 'info',
  group: 'Help',
  run: () => { about ??= new AboutDialog(); about.open(); },
});

addPage({
  id: 'help',
  title: 'Help',
  icon: 'help',
  summary: 'Go to Help: how FormStarter works, its keys and its agents.',
  mount(host) {
    host.append(el(VIEW));
    const keys = q(host, '[data-part="keys"]');
    const paint = (): void => patchList(keys, commands.all().filter((c) => c.keys), {
      key: (c) => c.id,
      create: () => el(KEY_ROW),
      update: (node, c) => { setText(q(node, '.ui-key-title'), c.title); setText(q(node, '.ui-kbd'), keyLabel(c.keys)); },
    });
    paint();
    this.shown = paint;
  },
}, 'foot');
