import { catalogue, type CatalogueCommand } from '../io/catalogue';
import { el, patchList, q, setHidden, setText } from './dom';
import { icon } from './icons';
import { addPage, setCount } from './pages';
import { invoke } from './run';

const VIEW = `<div class="ui-page-inner">
<div class="ui-page-head"><div><h1 class="ui-h1">Commands</h1><p class="ui-lede">Everything the engine can do. The palette, the menus, the command line (./formstarter cli) and every agent through the MCP server use this one list.</p></div></div>
<div class="ui-cards ui-cards-2" data-part="list"></div>
<div class="ui-empty" data-part="empty">Waiting for the engine's commands.</div>
</div>`;

const CARD = `<article class="ui-card ui-cmd"><div class="ui-cmd-head"><span class="ui-cmd-icon">${icon('command')}</span><b class="ui-cmd-title"></b><span class="ui-pill" data-part="mode"></span></div>
<code class="ui-cmd-name"></code><p class="ui-cmd-summary"></p><div class="ui-cmd-acts"><button class="ui-btn" type="button" data-act="run">Run</button></div></article>`;

function fill(node: HTMLElement, c: CatalogueCommand): void {
  setText(q(node, '.ui-cmd-title'), c.title);
  setText(q(node, '.ui-cmd-name'), c.name);
  setText(q(node, '.ui-cmd-summary'), c.summary);
  setText(q(node, '[data-part="mode"]'), c.readOnly ? 'Reads' : 'Changes');
  setText(q(node, '[data-act="run"]'), c.params.length ? 'Run...' : 'Run');
}

addPage({
  id: 'commands',
  title: 'Commands',
  icon: 'command',
  summary: 'Go to Commands: every command the engine offers, to read and run.',
  keys: 'Mod+3',
  mount(host) {
    host.append(el(VIEW));
    const list = q(host, '[data-part="list"]');
    const empty = q(host, '[data-part="empty"]');
    const paint = (all: CatalogueCommand[]): void => {
      patchList(list, all, { key: (c) => c.name, create: () => el(CARD), update: fill });
      setHidden(list, all.length === 0);
      setHidden(empty, all.length > 0);
      setCount('commands', all.length ? String(all.length) : '');
    };
    list.addEventListener('click', (e) => {
      const card = (e.target as HTMLElement).closest<HTMLElement>('[data-act="run"]')?.closest<HTMLElement>('.ui-cmd');
      const cmd = card?.dataset.key ? catalogue.find(card.dataset.key) : undefined;
      if (cmd) invoke(cmd);
    });
    catalogue.onChange(paint);
    paint(catalogue.all());
  },
});
