import { onShellMounted } from '../app';
import { commands } from './commands';
import { el, isMac, q, setAttr, setClass, setHidden, setHtml, setTitle } from './dom';
import { icon } from './icons';

type Win = ReturnType<typeof import('@tauri-apps/api/window').getCurrentWindow>;
type FrameHost = Window & { __FORMSTARTER_TITLEBAR?: string };

const DIRECTIONS = ['North', 'South', 'East', 'West', 'NorthEast', 'NorthWest', 'SouthEast', 'SouthWest'] as const;
const STEPS = 5;
const inDesktop = '__TAURI_INTERNALS__' in window;
const onLinux = /Linux/.test(navigator.platform);

export const canChooseFrame = inDesktop && !isMac && onLinux;
export const usesDesktopFrame = (): boolean => (window as FrameHost).__FORMSTARTER_TITLEBAR === 'desktop';

const watchers = new Set<() => void>();
let win: Promise<Win> | null = null;

export function onFrame(fn: () => void): void { watchers.add(fn); }

async function use<T>(run: (w: Win) => Promise<T>): Promise<T | undefined> {
  try {
    win ??= import('@tauri-apps/api/window').then((m) => m.getCurrentWindow());
    return await run(await win);
  } catch {
    return undefined;
  }
}

export async function setDesktopFrame(on: boolean): Promise<void> {
  (window as FrameHost).__FORMSTARTER_TITLEBAR = on ? 'desktop' : 'own';
  for (const fn of watchers) fn();
  try {
    await (await import('@tauri-apps/api/core')).invoke('titlebar_set', { desktop: on });
  } catch {
    return;
  }
}

function captionButtons(header: HTMLElement): void {
  let maximized = false;
  const box = el(`<div class="ui-caption" hidden>
<button class="ui-caption-btn" type="button" data-cap="min" title="Minimize" aria-label="Minimize">${icon('capMin')}</button>
<button class="ui-caption-btn" type="button" data-cap="max" title="Maximize" aria-label="Maximize"></button>
<button class="ui-caption-btn is-close" type="button" data-cap="close" title="Close" aria-label="Close">${icon('close')}</button></div>`);
  const max = q(box, '[data-cap="max"]');
  setHtml(max, icon('capMax'), 'max');
  const edges = el('<div class="ui-resize-edges" hidden></div>');
  const own = (): boolean => !usesDesktopFrame();
  const look = async (): Promise<void> => {
    maximized = (await use((w) => w.isMaximized())) === true;
    const name = maximized ? 'Restore' : 'Maximize';
    setHtml(max, icon(maximized ? 'capRestore' : 'capMax'), maximized ? 'restore' : 'max');
    setTitle(max, name);
    setAttr(max, 'aria-label', name);
    setHidden(edges, !own() || maximized);
  };
  const toggle = async (): Promise<void> => { await use((w) => w.toggleMaximize()); await look(); };
  for (const dir of DIRECTIONS) {
    const edge = el(`<div class="ui-resize-edge is-${dir.toLowerCase()}"></div>`);
    edge.addEventListener('pointerdown', (e) => { if (e.button === 0) { e.preventDefault(); void use((w) => w.startResizeDragging(dir)); } });
    edges.append(edge);
  }
  header.append(box);
  document.body.append(edges);
  box.addEventListener('click', (e) => {
    const what = (e.target as Element).closest<HTMLElement>('[data-cap]')?.dataset.cap;
    if (what === 'min') void use((w) => w.minimize());
    if (what === 'max') void toggle();
    if (what === 'close') void use((w) => w.close());
  });
  const empty = (e: Event): boolean => e.target instanceof HTMLElement && e.target.matches('.ui-topbar, .ui-top-l, .ui-menubar, .ui-topbar-tools, .ui-topbar-gap');
  header.addEventListener('pointerdown', (e) => { if (own() && e.button === 0 && e.detail === 1 && empty(e)) void use((w) => w.startDragging()); });
  header.addEventListener('dblclick', (e) => { if (own() && empty(e)) void toggle(); });
  window.addEventListener('resize', () => { void look(); });
  const sync = (): void => {
    setHidden(box, !own());
    setClass(document.documentElement, 'has-caption-buttons', own());
    void look();
  };
  onFrame(sync);
  sync();
}

function fit(bar: HTMLElement): void {
  const left = q(bar, '.ui-top-l');
  const tools = q(bar, '.ui-topbar-tools');
  const title = q(bar, '.ui-top-mid');
  let busy = false;
  const overflows = (): boolean => left.scrollWidth > left.clientWidth + 1 || tools.getBoundingClientRect().left < left.getBoundingClientRect().right - 1;
  const measure = (): void => {
    if (busy) return;
    busy = true;
    let step = 0;
    bar.removeAttribute('data-fit');
    while (step < STEPS && overflows()) bar.setAttribute('data-fit', String(++step));
    const t = title.getBoundingClientRect();
    const end = bar.querySelector('.ui-menubar')?.lastElementChild?.getBoundingClientRect().right ?? left.getBoundingClientRect().right;
    setClass(title, 'is-crowded', t.width > 0 && (t.left < end + 12 || t.right > tools.getBoundingClientRect().left - 12));
    busy = false;
  };
  const watch = new ResizeObserver(measure);
  for (const node of [bar, tools, title]) watch.observe(node);
  document.fonts?.ready.then(measure, () => undefined);
  measure();
}

onShellMounted(({ hosts }) => {
  if (inDesktop && !isMac) captionButtons(hosts.topbar);
  window.setTimeout(() => fit(hosts.topbar), 0);
});

if (canChooseFrame) {
  commands.add({
    id: 'window.desktopFrame',
    title: "Use the Desktop's Title Bar",
    summary: "Show the title bar your desktop draws, or FormStarter's own with its menus. The choice is kept for the next start.",
    icon: 'window',
    group: 'View',
    section: 4,
    checked: usesDesktopFrame,
    run: () => { void setDesktopFrame(!usesDesktopFrame()); },
  });
}
