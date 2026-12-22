import { el, q, setAttr, setClass, setDisabled, setText, setTitle } from './dom';
import { icon } from './icons';

export interface MenuRow { key: string; label: string; meta: string; why: string; enabled: boolean; checkable: boolean; checked: boolean; run: () => void }
export interface SubMenu { key: string; label: string; items: MenuItem[] }
export type MenuItem = '-' | MenuRow | SubMenu;

const SHARE = 0.75;
const PAD = 4;
const TYPE_WAIT_MS = 700;

const pointer = { x: -1, y: -1 };
document.addEventListener('pointermove', (e) => { pointer.x = e.clientX; pointer.y = e.clientY; }, { capture: true, passive: true });
const moved = (e: PointerEvent): boolean => e.clientX !== pointer.x || e.clientY !== pointer.y;

const isSub = (item: MenuItem): item is SubMenu => typeof item === 'object' && 'items' in item;

export const pageZoom = (): number => Number(getComputedStyle(document.documentElement).getPropertyValue('--ui-zoom')) || 1;
export const menuCap = (top: number): number => Math.max(0, Math.min(Math.floor(window.innerHeight * SHARE), Math.floor(window.innerHeight - top - PAD)));

export function barFloor(): number {
  const bar = document.querySelector('.ui-menubar')?.getBoundingClientRect();
  return bar && bar.height > 0 ? bar.bottom + PAD : PAD;
}

export function showMore(panel: HTMLElement, list: HTMLElement, instant = false): void {
  const more = !panel.hidden && list.scrollHeight - list.clientHeight - list.scrollTop > 1;
  if (instant) setClass(panel, 'no-fade', true);
  setClass(panel, 'has-more', more);
  if (instant) { void getComputedStyle(panel.lastElementChild ?? panel).opacity; setClass(panel, 'no-fade', false); }
}

export const MORE = '<div class="ui-menu-more" aria-hidden="true"><svg viewBox="0 0 12 8"><path d="M1.5 1.5 6 6l4.5-4.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></div>';

export function overlayRoot(): HTMLElement { return document.getElementById('overlay-root') ?? document.body; }

const PANEL = `<div class="ui-menu" role="menu" hidden><div class="ui-menu-list" role="none"></div>${MORE}</div>`;
const ROW = `<button class="ui-menu-item" type="button" role="menuitem"><span class="ui-menu-check">${icon('check')}</span><span class="ui-menu-label"></span><span class="ui-menu-meta"></span></button>`;
const SUB = `<button class="ui-menu-item ui-menu-sub" type="button" role="menuitem" aria-haspopup="menu" aria-expanded="false"><span class="ui-menu-check"></span><span class="ui-menu-label"></span><span class="ui-menu-meta">${icon('next')}</span></button>`;

const shapeOf = (items: MenuItem[]): string => JSON.stringify(items.map((i) => (i === '-' ? i : isSub(i) ? [i.key, shapeOf(i.items)] : i.key)));

function trimmed(items: MenuItem[]): MenuItem[] {
  return items.filter((item, i) => item !== '-' || (items[i - 1] !== '-' && items.slice(0, i).some((x) => x !== '-') && items.slice(i + 1).some((x) => x !== '-')));
}

export class PopupMenu {
  readonly panel = el(PANEL);
  private readonly list = q(this.panel, '.ui-menu-list');
  private readonly rows = new Map<string, { node: HTMLButtonElement; row: MenuRow }>();
  private readonly subs = new Map<string, { node: HTMLButtonElement; menu: PopupMenu }>();
  private shape = '';
  private openSub: PopupMenu | null = null;
  private subTop = 0;
  private floor = PAD;
  onClose: (() => void) | null = null;

  constructor(label: string, private readonly source: () => MenuItem[], private readonly parent: PopupMenu | null = null) {
    this.panel.setAttribute('aria-label', label);
    overlayRoot().append(this.panel);
    this.panel.addEventListener('contextmenu', (e) => e.preventDefault());
    this.panel.addEventListener('pointerdown', (e) => e.preventDefault());
    this.list.addEventListener('scroll', () => {
      if (this.list.scrollTop !== this.subTop) this.closeSub();
      showMore(this.panel, this.list);
    }, { passive: true });
  }

  get isOpen(): boolean { return !this.panel.hidden; }

  contains(node: Node): boolean { return this.panel.contains(node) || !!this.openSub?.contains(node); }

  items(): HTMLButtonElement[] { return Array.from(this.list.querySelectorAll<HTMLButtonElement>('.ui-menu-item:not(:disabled)')); }

  deepest(): PopupMenu { return this.openSub ? this.openSub.deepest() : this; }

  refresh(items: MenuItem[] = this.source()): void {
    const next = trimmed(items);
    const shape = shapeOf(next);
    if (shape !== this.shape) { this.shape = shape; this.build(next); }
    for (const item of next) {
      if (item === '-') continue;
      if (isSub(item)) {
        const sub = this.subs.get(item.key);
        if (sub) { setText(q(sub.node, '.ui-menu-label'), item.label); setDisabled(sub.node, item.items.length === 0); sub.menu.refresh(item.items); }
        continue;
      }
      const at = this.rows.get(item.key);
      if (!at) continue;
      at.row = item;
      setText(q(at.node, '.ui-menu-label'), item.label);
      setText(q(at.node, '.ui-menu-meta'), item.meta);
      setTitle(at.node, item.why);
      setDisabled(at.node, !item.enabled);
      setClass(at.node, 'is-checked', item.checked);
    }
  }

  private build(items: MenuItem[]): void {
    this.closeSub();
    for (const { menu } of this.subs.values()) menu.panel.remove();
    this.rows.clear();
    this.subs.clear();
    this.list.replaceChildren(...items.map((item) => {
      if (item === '-') return el('<div class="ui-menu-sep" role="separator"></div>');
      if (isSub(item)) {
        const node = el<HTMLButtonElement>(SUB);
        const menu = new PopupMenu(item.label, () => [], this);
        this.subs.set(item.key, { node, menu });
        const show = (): void => this.showSub(menu, node);
        node.addEventListener('pointerenter', (e) => { if (moved(e)) show(); });
        node.addEventListener('click', show);
        return node;
      }
      const node = el<HTMLButtonElement>(ROW);
      const kept = { node, row: item };
      this.rows.set(item.key, kept);
      node.addEventListener('pointerenter', (e) => { if (moved(e)) this.closeSub(); });
      node.addEventListener('click', () => { this.root().close(); kept.row.run(); });
      return node;
    }));
  }

  private root(): PopupMenu { return this.parent ? this.parent.root() : this; }

  openSubAt(node: HTMLElement): PopupMenu | null {
    for (const sub of this.subs.values()) if (sub.node === node) { this.showSub(sub.menu, sub.node); return sub.menu; }
    return null;
  }

  leave(): boolean {
    if (!this.parent) return false;
    const up = this.parent;
    const node = Array.from(up.subs.values()).find((s) => s.menu === this)?.node;
    up.closeSub();
    node?.focus();
    return true;
  }

  private showSub(menu: PopupMenu, node: HTMLElement): void {
    if (this.openSub === menu && menu.isOpen) return;
    this.closeSub();
    this.openSub = menu;
    this.subTop = this.list.scrollTop;
    setClass(node, 'is-open', true);
    setAttr(node, 'aria-expanded', 'true');
    menu.onClose = () => { setClass(node, 'is-open', false); setAttr(node, 'aria-expanded', 'false'); };
    menu.openBeside(node.getBoundingClientRect(), this.root().floor);
  }

  private closeSub(): void {
    const sub = this.openSub;
    this.openSub = null;
    sub?.close();
  }

  private place(floor: number, spot: (width: number, height: number) => [number, number]): void {
    const zoom = pageZoom();
    this.floor = floor;
    this.panel.style.visibility = 'hidden';
    this.panel.hidden = false;
    this.panel.style.maxHeight = `${Math.floor(menuCap(floor) / zoom)}px`;
    this.list.scrollTop = 0;
    this.subTop = 0;
    const box = this.panel.getBoundingClientRect();
    const [left, top] = spot(box.width, box.height);
    this.panel.style.left = `${Math.round(left / zoom)}px`;
    this.panel.style.top = `${Math.round(top / zoom)}px`;
    showMore(this.panel, this.list, true);
    this.panel.style.visibility = '';
  }

  openUnder(x: number, y: number): void {
    this.refresh();
    this.place(y, (w) => [Math.max(PAD, Math.min(x, window.innerWidth - w - PAD)), y]);
  }

  openAt(x: number, y: number): void {
    this.refresh();
    const floor = barFloor();
    this.place(floor, (w, h) => [
      Math.max(PAD, Math.min(x + w <= window.innerWidth - PAD ? x : x - w, window.innerWidth - w - PAD)),
      Math.max(floor, Math.min(y + h <= window.innerHeight - PAD ? y : y - h, window.innerHeight - h - PAD)),
    ]);
  }

  private openBeside(row: DOMRect, floor: number): void {
    this.place(floor, (w, h) => [
      row.right - 2 + w <= window.innerWidth - PAD ? row.right - 2 : Math.max(PAD, row.left - w + 2),
      Math.max(floor, Math.min(row.top - PAD, window.innerHeight - h - PAD)),
    ]);
  }

  close(): void {
    this.closeSub();
    if (this.panel.hidden) return;
    this.panel.hidden = true;
    this.onClose?.();
  }
}

export interface KeyMoves { next?: () => void; previous?: () => void; close: () => void }

export class MenuKeys {
  private typed = '';
  private typedAt = 0;

  handle(e: KeyboardEvent, root: PopupMenu, moves: KeyMoves): void {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const menu = root.deepest();
    const items = menu.items();
    const at = items.findIndex((n) => n === document.activeElement);
    const go = (i: number): void => { if (items.length) items[(i + items.length) % items.length].focus(); };
    const enter = (): boolean => {
      const sub = at >= 0 ? menu.openSubAt(items[at]) : null;
      sub?.items()[0]?.focus();
      return !!sub;
    };
    const typing = e.key.length === 1 && /\S/.test(e.key) && !e.shiftKey;
    if (!typing && !['ArrowDown', 'ArrowUp', 'Home', 'End', 'ArrowRight', 'ArrowLeft', 'Enter', ' ', 'Escape', 'Tab'].includes(e.key)) return;
    e.preventDefault();
    e.stopPropagation();
    if (!typing) this.typed = '';
    if (e.key === 'ArrowDown') go(at + 1);
    else if (e.key === 'ArrowUp') go(at < 0 ? -1 : at - 1);
    else if (e.key === 'Home') go(0);
    else if (e.key === 'End') go(-1);
    else if (e.key === 'ArrowRight') { if (!enter()) moves.next?.(); }
    else if (e.key === 'ArrowLeft') { if (!menu.leave()) moves.previous?.(); }
    else if (e.key === 'Enter' || e.key === ' ') { if (at >= 0 && !enter()) items[at].click(); }
    else if (e.key === 'Escape') { if (!menu.leave()) moves.close(); }
    else if (e.key === 'Tab') moves.close();
    else this.jump(e.key.toLowerCase(), items, at);
  }

  private jump(key: string, items: HTMLButtonElement[], at: number): void {
    const now = performance.now();
    this.typed = now - this.typedAt < TYPE_WAIT_MS ? this.typed + key : key;
    this.typedAt = now;
    const from = this.typed.length === 1 ? at + 1 : Math.max(0, at);
    for (let i = 0; i < items.length; i += 1) {
      const node = items[(from + i) % items.length];
      if ((node.querySelector('.ui-menu-label')?.textContent ?? '').trim().toLowerCase().startsWith(this.typed)) { node.focus(); return; }
    }
  }
}
