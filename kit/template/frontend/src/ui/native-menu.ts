import { isMac } from './dom';
import type { MenuItem, MenuRow } from './menu';

export interface MenuDef { label: string; items: () => MenuItem[] }

type Api = typeof import('@tauri-apps/api/menu');
type Live = { key: string; item: { setEnabled(on: boolean): Promise<void>; setText(text: string): Promise<void>; setChecked?(on: boolean): Promise<void> } };

export const nativeMenus = '__TAURI_INTERNALS__' in window && isMac;
if (nativeMenus) document.documentElement.classList.add('has-native-menus');

const NAMES: Record<string, string> = { Cmd: 'CmdOrCtrl', Option: 'Alt', Shift: 'Shift' };

function accelerator(meta: string): string | undefined {
  const parts = meta.split('+').map((p) => NAMES[p] ?? (/^([A-Z0-9]|[-=[\],./]|F\d{1,2})$/.test(p) ? p : ''));
  return meta && parts.every(Boolean) ? parts.join('+') : undefined;
}

const flat = (items: MenuItem[]): MenuRow[] => items.flatMap((i) => (i === '-' ? [] : 'items' in i ? flat(i.items) : [i]));
const shape = (items: MenuItem[]): string => JSON.stringify(items.map((i) => (i === '-' ? i : 'items' in i ? [i.label, shape(i.items)] : i.key)));

export class NativeMenus {
  private live: Live[] = [];
  private drawn = '';
  private building = false;
  private timer = 0;

  constructor(private readonly menus: MenuDef[]) {
    for (const ev of ['pointerup', 'keyup', 'focusin']) window.addEventListener(ev, () => this.refresh(), { passive: true });
  }

  refresh(): void {
    if (this.timer) return;
    this.timer = window.setTimeout(() => { this.timer = 0; void this.sync(); }, 150);
  }

  async sync(): Promise<void> {
    if (this.building) return;
    const all = this.menus.map((m) => m.items());
    const next = all.map(shape).join();
    if (next !== this.drawn) {
      this.building = true;
      try {
        await this.build(all);
        this.drawn = next;
      } catch (err) {
        console.error('FormStarter: the macOS menu bar could not be built', err);
      } finally {
        this.building = false;
      }
      return;
    }
    const rows = new Map(all.flatMap(flat).map((r) => [r.key, r]));
    for (const { key, item } of this.live) {
      const row = rows.get(key);
      if (!row) continue;
      void item.setEnabled(row.enabled).catch(() => undefined);
      void item.setChecked?.(row.checked).catch(() => undefined);
    }
  }

  private async build(all: MenuItem[][]): Promise<void> {
    const api: Api = await import('@tauri-apps/api/menu');
    const live: Live[] = [];
    const line = (): Promise<unknown> => api.PredefinedMenuItem.new({ item: 'Separator' });
    const run = (key: string): void => { this.menus.flatMap((m) => flat(m.items())).find((r) => r.key === key)?.run(); };
    const make = async (item: MenuItem): Promise<unknown> => {
      if (item === '-') return line();
      if ('items' in item) return api.Submenu.new({ text: item.label, items: (await Promise.all(item.items.map(make))) as never[] });
      const options = { text: item.label, enabled: item.enabled, accelerator: accelerator(item.meta), action: () => run(item.key) };
      const made = item.checkable ? await api.CheckMenuItem.new({ ...options, checked: item.checked }) : await api.MenuItem.new(options);
      live.push({ key: item.key, item: made });
      return made;
    };
    const own = (item: 'Hide' | 'HideOthers' | 'Quit' | 'Cut' | 'Copy' | 'Paste' | 'SelectAll'): Promise<unknown> => api.PredefinedMenuItem.new({ item });
    const about = all.flatMap(flat).find((r) => r.key === 'window:help.about');
    const prefs = all.flatMap(flat).find((r) => r.key === 'window:prefs.open');
    const first = [...(about ? [await make({ ...about, key: about.key })] : []), await line(), ...(prefs ? [await make(prefs)] : []), await line(), await own('Hide'), await own('HideOthers'), await line(), await own('Quit')];
    const top = [await api.Submenu.new({ text: 'FormStarter', items: first as never[] })];
    for (const [i, menu] of this.menus.entries()) {
      const items = await Promise.all((all[i] ?? []).map(make));
      if (menu.label === 'Edit') items.push(await line(), await own('Cut'), await own('Copy'), await own('Paste'), await own('SelectAll'));
      top.push(await api.Submenu.new({ text: menu.label, items: items as never[] }));
    }
    await (await api.Menu.new({ items: top as never[] })).setAsAppMenu();
    this.live = live;
  }
}
