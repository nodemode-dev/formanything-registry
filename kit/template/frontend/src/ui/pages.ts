import { onShellMounted, type NavGroup } from '../app';
import { commands } from './commands';
import { el, q, setAttr, setClass, setHidden, setText, store, stored } from './dom';
import { icon } from './icons';

export interface Page {
  id: string;
  title: string;
  icon: string;
  summary: string;
  keys?: string;
  mount(host: HTMLElement): void;
  shown?(): void;
}

export interface NavLink { id: string; group: NavGroup; label: string; icon: string; cmd: string; title?: string; order?: number }

const KEY = 'formstarter.page';
const pages: Page[] = [];
const links: NavLink[] = [];
const hosts = new Map<string, HTMLElement>();
const counts = new Map<string, HTMLElement>();
const listeners = new Set<(id: string) => void>();
let current = '';
let titleHost: HTMLElement | null = null;

export function addPage(page: Page, group: NavGroup = 'pages'): void {
  pages.push(page);
  links.push({ id: page.id, group, label: page.title, icon: page.icon, cmd: `view.${page.id}` });
  commands.add({ id: `view.${page.id}`, title: page.title, summary: page.summary, icon: page.icon, group: 'View', keys: page.keys, run: () => showPage(page.id) });
}

export function addLink(link: NavLink): void {
  links.push(link);
}

export const currentPage = (): string => current;

export function onPage(fn: (id: string) => void): () => void {
  listeners.add(fn);
  return () => { listeners.delete(fn); };
}

export function setCount(id: string, value: string): void {
  const node = counts.get(id);
  if (node) { setText(node, value); setHidden(node, value === ''); }
}

export function showPage(id: string): void {
  const page = pages.find((p) => p.id === id) ?? pages[0];
  if (!page || page.id === current) return;
  current = page.id;
  store(KEY, page.id);
  for (const [pid, host] of hosts) setHidden(host, pid !== page.id);
  for (const node of document.querySelectorAll<HTMLElement>('.ui-nav[data-page]')) {
    const on = node.dataset.page === page.id;
    setClass(node, 'is-on', on);
    if (on) setAttr(node, 'aria-current', 'page');
    else node.removeAttribute('aria-current');
  }
  if (titleHost) setText(titleHost, page.title);
  page.shown?.();
  for (const fn of listeners) fn(page.id);
}

function navButton(link: NavLink): HTMLElement {
  const isPage = pages.some((p) => p.id === link.id && link.cmd === `view.${p.id}`);
  const node = el(`<button class="ui-nav" type="button" data-cmd="${link.cmd}">${icon(link.icon)}<span class="ui-nav-label"></span><span class="ui-nav-count" hidden></span></button>`);
  setText(q(node, '.ui-nav-label'), link.label);
  if (link.title) node.title = link.title;
  if (link.cmd === 'prefs.open') {
    node.dataset.prefsOpen = '';
    node.setAttribute('aria-haspopup', 'dialog');
    node.setAttribute('aria-expanded', 'false');
  }
  if (isPage) {
    node.dataset.page = link.id;
    counts.set(link.id, q(node, '.ui-nav-count'));
  }
  return node;
}

onShellMounted(({ hosts: shell }) => {
  titleHost = shell.title;
  for (const page of pages) {
    const host = el(`<section class="ui-page" data-page="${page.id}" aria-label="${page.title}" hidden></section>`);
    shell.main.append(host);
    hosts.set(page.id, host);
    page.mount(host);
  }
  for (const page of pages) {
    const node = el(`<button class="ui-nav" type="button" data-cmd="view.${page.id}" data-page="${page.id}">${icon(page.icon)}<span class="ui-nav-label"></span></button>`);
    setText(q(node, '.ui-nav-label'), page.title);
    shell.narrow.append(node);
  }
  for (const link of links.slice().sort((a, b) => (a.order ?? 0) - (b.order ?? 0))) shell.nav[link.group].append(navButton(link));
  showPage(stored(KEY) ?? pages[0]?.id ?? '');
});
