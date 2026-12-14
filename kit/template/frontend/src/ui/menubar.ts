import { onShellMounted } from '../app';
import { catalogue, type CatalogueCommand } from '../io/catalogue';
import { commands, keyLabel, type WindowCommand } from './commands';
import { el, patchList, q, setAttr, setHidden, setHtml, setText, setTitle } from './dom';
import { icon } from './icons';
import { invoke } from './run';

interface Item { key: string; label: string; meta: string; icon: string; why: string; enabled: boolean; run: () => void }

export const ENGINE_MENU = 'Notes';
const MENUS = ['File', 'Edit', 'View', ENGINE_MENU, 'Window', 'Help'];
const ITEM = '<button class="ui-menu-item" type="button" role="menuitem"><span class="ui-menu-icon"></span><span class="ui-menu-label"></span><span class="ui-menu-meta"></span></button>';

function fill(node: HTMLElement, item: Item): void {
  setHtml(q(node, '.ui-menu-icon'), icon(item.icon), item.icon);
  setText(q(node, '.ui-menu-label'), item.label);
  setText(q(node, '.ui-menu-meta'), item.meta);
  setTitle(node, item.why);
  (node as HTMLButtonElement).disabled = !item.enabled;
}

const fromEngine = (c: CatalogueCommand): Item => ({ key: `engine:${c.name}`, label: c.params.length ? `${c.title}...` : c.title, meta: '', icon: 'command', why: c.summary, enabled: true, run: () => invoke(c) });
const fromWindow = (c: WindowCommand): Item => ({ key: `window:${c.id}`, label: c.title, meta: keyLabel(c.keys), icon: c.icon, why: c.summary, enabled: commands.enabled(c), run: () => { commands.run(c.id); } });

function itemsFor(menu: string): Item[] {
  const own = commands.all().filter((c) => c.group === menu).map(fromWindow);
  return menu === ENGINE_MENU ? [...catalogue.all().map(fromEngine), ...own] : own;
}

onShellMounted(({ hosts }) => {
  const bar = hosts.menubar;
  const items = new Map<string, Item>();
  let open: { name: string; button: HTMLButtonElement; list: HTMLElement } | null = null;
  const entries = MENUS.map((name) => {
    const wrap = el(`<div class="ui-menu-wrap"><button class="ui-menubar-btn" type="button" aria-haspopup="menu" aria-expanded="false"></button><div class="ui-menu" role="menu" hidden></div></div>`);
    const button = q<HTMLButtonElement>(wrap, 'button');
    const list = q(wrap, '.ui-menu');
    setText(button, name);
    list.setAttribute('aria-label', name);
    bar.append(wrap);
    return { name, button, list };
  });

  const paint = (entry: { name: string; list: HTMLElement }): void => {
    const all = itemsFor(entry.name);
    for (const i of all) items.set(i.key, i);
    patchList(entry.list, all, { key: (i) => i.key, create: () => el(ITEM), update: fill });
  };

  const close = (refocus: boolean): void => {
    if (!open) return;
    setHidden(open.list, true);
    setAttr(open.button, 'aria-expanded', 'false');
    if (refocus) open.button.focus();
    open = null;
  };

  const show = (entry: typeof entries[number], focusFirst: boolean): void => {
    if (open?.name === entry.name) return;
    close(false);
    paint(entry);
    setHidden(entry.list, false);
    setAttr(entry.button, 'aria-expanded', 'true');
    open = entry;
    if (focusFirst) entry.list.querySelector<HTMLButtonElement>('.ui-menu-item:not(:disabled)')?.focus();
    if (entry.name === ENGINE_MENU) void catalogue.refresh();
  };

  for (const entry of entries) {
    entry.button.addEventListener('click', () => { if (open?.name === entry.name) close(false); else show(entry, false); });
    entry.button.addEventListener('pointerenter', () => { if (open && open.name !== entry.name) show(entry, false); });
    entry.button.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown' || e.key === 'Enter' || e.key === ' ') { e.preventDefault(); show(entry, true); }
    });
    entry.list.addEventListener('click', (e) => {
      const node = (e.target as HTMLElement).closest<HTMLElement>('.ui-menu-item');
      const item = node?.dataset.key ? items.get(node.dataset.key) : undefined;
      if (!item?.enabled) return;
      close(false);
      item.run();
    });
    entry.list.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(true); return; }
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        e.preventDefault();
        const at = entries.indexOf(entry);
        show(entries[(at + (e.key === 'ArrowRight' ? 1 : -1) + entries.length) % entries.length], true);
        return;
      }
      if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
      e.preventDefault();
      const list = Array.from(entry.list.querySelectorAll<HTMLButtonElement>('.ui-menu-item:not(:disabled)'));
      const at = list.indexOf(document.activeElement as HTMLButtonElement);
      list[(at + (e.key === 'ArrowDown' ? 1 : -1) + list.length) % list.length]?.focus();
    });
  }
  document.addEventListener('pointerdown', (e) => { if (open && !open.list.parentElement?.contains(e.target as Node)) close(false); });
  catalogue.onChange(() => { if (open) paint(open); });
});
