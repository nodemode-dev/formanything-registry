import { isMac } from './dom';

export interface WindowCommand {
  id: string;
  title: string;
  summary: string;
  icon: string;
  group: string;
  keys?: string;
  enabled?(): boolean;
  run(): void;
}

export function comboOf(e: KeyboardEvent): string {
  const parts: string[] = [];
  if (isMac ? e.metaKey : e.ctrlKey) parts.push('Mod');
  if (e.altKey) parts.push('Alt');
  if (e.shiftKey) parts.push('Shift');
  const key = e.key.length === 1 ? e.key.toUpperCase() : e.key;
  parts.push(key);
  return parts.join('+');
}

export function keyLabel(keys: string | undefined): string {
  if (!keys) return '';
  return keys.split('+').map((k) => (k === 'Mod' ? (isMac ? 'Cmd' : 'Ctrl') : k)).join('+');
}

export class Commands {
  private readonly list: WindowCommand[] = [];

  add(...cmds: WindowCommand[]): void {
    for (const c of cmds) {
      const at = this.list.findIndex((x) => x.id === c.id);
      if (at >= 0) this.list[at] = c;
      else this.list.push(c);
    }
  }

  all(): WindowCommand[] { return this.list; }

  get(id: string): WindowCommand | undefined { return this.list.find((c) => c.id === id); }

  enabled(c: WindowCommand): boolean { return c.enabled ? c.enabled() : true; }

  forCombo(combo: string): WindowCommand | undefined { return this.list.find((c) => c.keys === combo); }

  run(id: string): boolean {
    const c = this.get(id);
    if (!c || !this.enabled(c)) return false;
    c.run();
    return true;
  }
}

export const commands = new Commands();
