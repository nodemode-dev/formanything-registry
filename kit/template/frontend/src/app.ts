import { catalogue } from './io/catalogue';
import { live } from './io/live';
import { preferences } from './io/preferences';
import { DOCK } from './io/transport';
import { comboOf, commands } from './ui/commands';
import { anyDialogOpen } from './ui/dialogs';
import { docStore } from './ui/doc-store';
import { q, revealApp } from './ui/dom';
import { enhanceAllSelects } from './ui/dropdown';

const SHELL = `<div class="ui-app">
<header class="ui-topbar">
<div class="ui-top-l"><button class="ui-wordmark" type="button" data-cmd="view.home" title="Home"><img class="ui-mark" src="/mark.svg" width="18" height="18" alt="" decoding="sync"><span>FormStarter</span></button><nav class="ui-menubar" aria-label="Main menu"></nav></div>
<div class="ui-top-mid"><span class="ui-top-title"></span></div>
<div class="ui-topbar-tools"></div>
</header>
<aside class="ui-panel" aria-label="Pages">
<div class="ui-side-brand"><img class="ui-side-mark" src="/mark.svg" width="26" height="26" alt="" decoding="sync"><div translate="no"><b>FormStarter</b><small>by nodemode.ai</small></div></div>
<nav class="ui-side-nav" data-group="pages" aria-label="Pages"></nav>
<div class="ui-side-sep"${DOCK ? '' : ' hidden'}></div>
<div class="ui-side-title" id="ui-side-agents"${DOCK ? '' : ' hidden'}>Agents</div>
<nav class="ui-side-nav" data-group="agents" aria-labelledby="ui-side-agents"${DOCK ? '' : ' hidden'}></nav>
<nav class="ui-side-nav ui-side-foot" data-group="foot" aria-label="Help and preferences"></nav>
</aside>
<main class="ui-main" aria-label="FormStarter"><nav class="ui-narrow-nav" aria-label="Pages"></nav></main>
<footer class="ui-status"></footer>
</div>`;

export type NavGroup = 'pages' | 'agents' | 'foot';

export interface ShellHosts {
  root: HTMLElement;
  topbar: HTMLElement;
  menubar: HTMLElement;
  title: HTMLElement;
  tools: HTMLElement;
  panel: HTMLElement;
  nav: Record<NavGroup, HTMLElement>;
  narrow: HTMLElement;
  main: HTMLElement;
  status: HTMLElement;
}

export interface AppContext { hosts: ShellHosts }

let context: AppContext | null = null;
const mountHooks: Array<(ctx: AppContext) => void> = [];

export const appContext = (): AppContext | null => context;

export function onShellMounted(fn: (ctx: AppContext) => void): void {
  if (context) fn(context);
  else mountHooks.push(fn);
}

function mountShell(appHost: HTMLElement): ShellHosts {
  if (appHost.childElementCount > 0) throw new Error('the shell is already mounted');
  appHost.innerHTML = SHELL;
  const root = q(appHost, '.ui-app');
  if (document.documentElement.dataset.shell === 'mac') for (const part of ['.ui-topbar', '.ui-top-l', '.ui-top-mid']) q(root, part).setAttribute('data-tauri-drag-region', '');
  return {
    root,
    topbar: q(root, '.ui-topbar'),
    menubar: q(root, '.ui-menubar'),
    title: q(root, '.ui-top-title'),
    tools: q(root, '.ui-topbar-tools'),
    panel: q(root, '.ui-panel'),
    nav: { pages: q(root, '[data-group="pages"]'), agents: q(root, '[data-group="agents"]'), foot: q(root, '[data-group="foot"]') },
    narrow: q(root, '.ui-narrow-nav'),
    main: q(root, '.ui-main'),
    status: q(root, '.ui-status'),
  };
}

function bindCommandButtons(root: HTMLElement): void {
  root.addEventListener('click', (e) => {
    const target = e.target instanceof Element ? e.target.closest<HTMLElement>('[data-cmd]') : null;
    if (target?.dataset.cmd) commands.run(target.dataset.cmd);
  });
}

function bindShortcuts(): void {
  window.addEventListener('keydown', (e) => {
    if (anyDialogOpen() || e.defaultPrevented) return;
    const t = e.target;
    const typing = t instanceof HTMLElement && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
    const combo = comboOf(e);
    const cmd = commands.forCombo(combo);
    if (!cmd || (typing && !combo.startsWith('Mod+'))) return;
    if (typing && /^Mod\+(Shift\+)?Z$/.test(combo)) return;
    if (commands.run(cmd.id)) e.preventDefault();
  });
}

function reveal(): void {
  const fonts = (document as Document & { fonts?: { ready: Promise<unknown> } }).fonts;
  const settled = fonts ? Promise.race([fonts.ready, new Promise((r) => setTimeout(r, 2500))]) : Promise.resolve();
  void settled.then(revealApp);
}

export function startApp(): void {
  const appHost = document.getElementById('app');
  if (!appHost) return;
  const hosts = mountShell(appHost);
  context = { hosts };
  bindCommandButtons(hosts.root);
  bindShortcuts();
  for (const fn of mountHooks.splice(0)) fn(context);
  enhanceAllSelects();
  void preferences.load();
  void catalogue.refresh();
  live.onState((s) => { if (s === 'open') void catalogue.refresh(); });
  docStore.start();
  live.connect();
  reveal();
}
