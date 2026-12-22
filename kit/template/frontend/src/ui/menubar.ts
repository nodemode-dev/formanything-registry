import { onShellMounted } from '../app';
import { catalogue, type CatalogueCommand } from '../io/catalogue';
import { commands, keyLabel, type WindowCommand } from './commands';
import { anyDialogOpen } from './dialogs';
import { el, isMac, setAttr, setClass, setText } from './dom';
import { MenuKeys, PopupMenu, type MenuItem, type MenuRow, type SubMenu } from './menu';
import { NativeMenus, nativeMenus } from './native-menu';
import { invoke } from './run';

export const ENGINE_MENU = 'Notes';
const MENUS = ['File', 'Edit', 'View', ENGINE_MENU, 'Window', 'Help'];
const GROUP_FROM = 14;

export const engineRow = (c: CatalogueCommand): MenuRow => ({ key: `engine:${c.name}`, label: c.params.length ? `${c.title}...` : c.title, meta: '', why: c.summary, enabled: true, checkable: false, checked: false, run: () => invoke(c) });
const windowRow = (c: WindowCommand): MenuRow => ({ key: `window:${c.id}`, label: (c.submenu && c.short) || c.title, meta: keyLabel(c.keys), why: c.summary, enabled: commands.enabled(c), checkable: c.checked !== undefined, checked: c.checked?.() === true, run: () => { commands.run(c.id); } });

function engineItems(all: CatalogueCommand[]): MenuItem[] {
  if (all.length < GROUP_FROM) return all.map(engineRow);
  const groups = new Map<string, CatalogueCommand[]>();
  for (const c of all) {
    const name = c.name.split('.')[0];
    groups.set(name, [...(groups.get(name) ?? []), c]);
  }
  return Array.from(groups, ([name, list]) => (list.length === 1 ? engineRow(list[0]) : { key: `engine-group:${name}`, label: name.charAt(0).toUpperCase() + name.slice(1), items: list.map(engineRow) }));
}

function windowItems(own: WindowCommand[]): MenuItem[] {
  const out: MenuItem[] = [];
  const subs = new Map<string, SubMenu>();
  let section: number | undefined;
  for (const c of own.map((cmd, i) => ({ cmd, i })).sort((a, b) => (a.cmd.section ?? 0) - (b.cmd.section ?? 0) || a.i - b.i).map((x) => x.cmd)) {
    if (section !== undefined && (c.section ?? 0) !== section) out.push('-');
    section = c.section ?? 0;
    if (!c.submenu) { out.push(windowRow(c)); continue; }
    let sub = subs.get(c.submenu);
    if (!sub) {
      sub = { key: `group:${c.submenu}`, label: c.submenu, items: [] };
      subs.set(c.submenu, sub);
      out.push(sub);
    }
    sub.items.push(windowRow(c));
  }
  return out;
}

function itemsFor(menu: string): MenuItem[] {
  const own = windowItems(commands.all().filter((c) => c.group === menu));
  return menu === ENGINE_MENU ? [...engineItems(catalogue.all()), '-', ...own] : own;
}

onShellMounted(({ hosts }) => {
  if (nativeMenus) {
    const native = new NativeMenus(MENUS.map((label) => ({ label, items: () => itemsFor(label) })));
    catalogue.onChange(() => native.refresh());
    void native.sync();
    return;
  }

  const keys = new MenuKeys();
  let at = -1;
  let back: HTMLElement | null = null;
  let altAlone = false;

  const entries = MENUS.map((name, i) => {
    const button = el<HTMLButtonElement>('<button class="ui-menubar-btn" type="button" aria-haspopup="menu" aria-expanded="false" tabindex="-1"></button>');
    setText(button, name);
    hosts.menubar.append(button);
    const menu = new PopupMenu(name, () => itemsFor(name));
    menu.onClose = () => {
      setClass(button, 'is-open', false);
      setAttr(button, 'aria-expanded', 'false');
      if (at !== i) return;
      at = -1;
      const inside = document.activeElement === document.body || menu.contains(document.activeElement ?? document.body);
      const to = back;
      back = null;
      if (inside && to?.isConnected) to.focus();
    };
    button.addEventListener('pointerdown', (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      if (at === i) close(); else open(i, false);
    });
    button.addEventListener('pointerenter', () => { if (at >= 0 && at !== i) open(i, false); });
    return { button, menu };
  });
  const buttons = entries.map((e) => e.button);

  function close(): void { if (at >= 0) entries[at].menu.close(); }

  function open(i: number, keyboard: boolean): void {
    const from = document.activeElement;
    const keep = back ?? (keyboard && from instanceof HTMLElement && !from.closest('.ui-menu, .ui-menubar') ? from : null);
    back = null;
    close();
    back = keep;
    at = i;
    const { button, menu } = entries[i];
    setClass(button, 'is-open', true);
    setAttr(button, 'aria-expanded', 'true');
    const r = button.getBoundingClientRect();
    menu.openUnder(r.left, r.bottom + 4);
    if (keyboard) menu.items()[0]?.focus();
    if (MENUS[i] === ENGINE_MENU) void catalogue.refresh();
  }

  const step = (by: number): void => open((at + by + entries.length) % entries.length, true);
  const leave = (): void => {
    const to = back;
    back = null;
    if (to?.isConnected) to.focus(); else (document.activeElement as HTMLElement | null)?.blur();
  };
  const initial = (letter: string): number => MENUS.findIndex((name) => name.charAt(0).toLowerCase() === letter.toLowerCase());
  const mnemonics = (on: boolean): void => setClass(document.documentElement, 'is-menu-mnemonics', on);

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Alt') {
      if (e.repeat || isMac || at >= 0 || anyDialogOpen() || e.ctrlKey || e.metaKey || e.shiftKey) return;
      altAlone = true;
      mnemonics(true);
      return;
    }
    altAlone = false;
    if (at >= 0) { keys.handle(e, entries[at].menu, { next: () => step(1), previous: () => step(-1), close }); return; }
    if (anyDialogOpen() || e.ctrlKey || e.metaKey || e.shiftKey) return;
    const stop = (): void => { e.preventDefault(); e.stopPropagation(); };
    const on = buttons.indexOf(document.activeElement as HTMLButtonElement);
    if (on >= 0 && !e.altKey) {
      const focus = (i: number): void => { stop(); buttons[(i + buttons.length) % buttons.length].focus(); };
      if (e.key === 'ArrowRight') focus(on + 1);
      else if (e.key === 'ArrowLeft') focus(on - 1);
      else if (e.key === 'Home') focus(0);
      else if (e.key === 'End') focus(-1);
      else if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(e.key)) { stop(); open(on, true); }
      else if (e.key === 'Escape') { stop(); leave(); }
      else if (e.key.length === 1 && initial(e.key) >= 0) { stop(); open(initial(e.key), true); }
      return;
    }
    if (e.key === 'F10' && !e.altKey) { stop(); open(0, true); return; }
    if (!e.altKey || isMac || !/^Key[A-Z]$/.test(e.code)) return;
    const hit = initial(e.code.slice(3));
    if (hit >= 0) { stop(); open(hit, true); }
  }, true);
  document.addEventListener('keyup', (e) => {
    if (e.key !== 'Alt') return;
    mnemonics(false);
    if (!altAlone) return;
    altAlone = false;
    if (at >= 0 || anyDialogOpen()) return;
    e.preventDefault();
    const from = document.activeElement;
    if (from instanceof HTMLElement && from !== document.body && !buttons.includes(from as HTMLButtonElement)) back = from;
    buttons[0].focus();
  }, true);
  document.addEventListener('pointerdown', (e) => {
    altAlone = false;
    if (at < 0) return;
    const target = e.target as Node;
    if (!entries[at].menu.contains(target) && !entries[at].button.contains(target)) close();
  }, true);
  window.addEventListener('blur', () => { altAlone = false; mnemonics(false); close(); });
  window.addEventListener('resize', close);
  catalogue.onChange(() => { if (at >= 0) entries[at].menu.refresh(); });
});
