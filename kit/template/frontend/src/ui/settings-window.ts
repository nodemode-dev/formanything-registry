import { claimDialog } from './dialogs';
import { el, q, setAttr, setClass, setHidden, setText, setTitle, store, stored } from './dom';
import { icon } from './icons';
import { overlayRoot, pageZoom } from './menu';

export interface SettingsSection { id: string; label: string; icon: string; mount(body: HTMLElement): void; shown?(): void; when?(): boolean }

interface Placed { def: SettingsSection; tab: HTMLElement; sec: HTMLElement; head: HTMLElement; body: HTMLElement }

const RAIL_KEY = 'formstarter.prefsRailCollapsed';
const SPOT_KEY = 'formstarter.dialogSpots';
const FOCUSABLE = 'button:not(:disabled), input:not(:disabled), select:not(.ui-dd-native), a[href], [tabindex="0"]';
const REACH = 48;
const HEAD_REACH = 44;
const BEND = 10;
const SPY_WAIT_MS = 700;

const MARKUP = `<div class="ui-set-scrim" hidden><div class="ui-set" role="dialog" aria-modal="true" aria-labelledby="ui-set-title" tabindex="-1">
<header class="ui-set-head"><span class="ui-set-headicon">${icon('prefs')}</span><h2 class="ui-set-title" id="ui-set-title">Preferences</h2>
<button class="ui-icon-btn" type="button" data-a="close" title="Close" aria-label="Close">${icon('close')}</button></header>
<div class="ui-set-pages"></div>
<footer class="ui-set-foot"><button class="ui-btn ui-btn-primary" type="button" data-a="done">Done</button></footer>
<div class="ui-set-rail"><nav class="ui-set-nav" role="tablist" aria-orientation="vertical" aria-label="Preference sections"></nav>
<button class="ui-set-fold" type="button" data-a="fold">${icon('fold')}</button></div>
<svg class="ui-set-wire" aria-hidden="true"><path class="ui-set-wire-shade"></path><path class="ui-set-wire-line"></path></svg>
<span class="ui-set-port" aria-hidden="true"></span></div></div>`;

export class SettingsWindow {
  private readonly scrim = el(MARKUP);
  private readonly frame = q(this.scrim, '.ui-set');
  private readonly head = q(this.scrim, '.ui-set-head');
  private readonly pages = q(this.scrim, '.ui-set-pages');
  private readonly rail = q(this.scrim, '.ui-set-rail');
  private readonly nav = q(this.scrim, '.ui-set-nav');
  private readonly shade = q<SVGPathElement>(this.scrim, '.ui-set-wire-shade');
  private readonly line = q<SVGPathElement>(this.scrim, '.ui-set-wire-line');
  private readonly port = q(this.scrim, '.ui-set-port');
  private readonly placed = new Map<string, Placed>();
  private current = '';
  private wire = '';
  private portY = -1;
  private wireFrame = 0;
  private spyFrame = 0;
  private spyMuted = 0;
  private spot = { x: 0, y: 0 };
  private back: HTMLElement | null = null;
  private release: (() => void) | null = null;

  constructor(sections: SettingsSection[]) {
    for (const def of sections) this.add(def);
    this.listen();
    this.paintRail();
    this.readSpot();
    overlayRoot().append(this.scrim);
  }

  get isOpen(): boolean { return !this.scrim.hidden; }

  private add(def: SettingsSection): void {
    const tab = el(`<button class="ui-set-tab" type="button" role="tab" id="ui-set-tab-${def.id}" aria-controls="ui-set-${def.id}" aria-selected="false" tabindex="-1" data-section="${def.id}"><span class="ui-set-tabicon">${icon(def.icon)}</span><span class="ui-set-tablabel"></span></button>`);
    const sec = el(`<section class="ui-set-sec" role="tabpanel" id="ui-set-${def.id}" aria-labelledby="ui-set-tab-${def.id}" data-section="${def.id}"><button class="ui-set-sechead" type="button" aria-expanded="true"><span class="ui-set-secicon">${icon(def.icon)}</span><span class="ui-set-seclabel"></span><span class="ui-set-chev">${icon('down')}</span></button><div class="ui-set-secbody"></div></section>`);
    const head = q(sec, '.ui-set-sechead');
    const body = q(sec, '.ui-set-secbody');
    setText(q(tab, '.ui-set-tablabel'), def.label);
    setText(q(sec, '.ui-set-seclabel'), def.label);
    tab.title = def.label;
    def.mount(body);
    head.addEventListener('click', () => this.fold(def.id));
    this.nav.append(tab);
    this.pages.append(sec);
    this.placed.set(def.id, { def, tab, sec, head, body });
  }

  private listen(): void {
    this.scrim.addEventListener('click', (e) => {
      const what = (e.target as Element).closest<HTMLElement>('[data-a]')?.dataset.a;
      if (what === 'close' || what === 'done') this.close();
      if (what === 'fold') { store(RAIL_KEY, this.frame.classList.contains('is-rail-collapsed') ? '0' : '1'); this.paintRail(); this.queueWire(); }
    });
    this.scrim.addEventListener('pointerdown', (e) => { if (e.target === this.scrim) this.close(); });
    this.scrim.addEventListener('keydown', (e) => this.key(e));
    this.nav.addEventListener('click', (e) => {
      const id = (e.target as Element).closest<HTMLElement>('[data-section]')?.dataset.section;
      if (id) this.go(id, 'smooth');
    });
    this.pages.addEventListener('scroll', () => this.queueSpy(), { passive: true });
    this.head.addEventListener('pointerdown', (e) => this.move(e));
    new ResizeObserver(() => this.queueWire()).observe(this.frame);
    window.addEventListener('resize', () => { if (this.isOpen) { this.setSpot(this.spot.x, this.spot.y); this.queueWire(); } });
  }

  private key(e: KeyboardEvent): void {
    e.stopPropagation();
    const mod = e.metaKey || e.ctrlKey;
    if (e.key === 'Escape' || (mod && e.key === ',')) { e.preventDefault(); this.close(); return; }
    if (e.key === 'Tab') {
      const all = Array.from(this.frame.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((n) => n.offsetParent !== null && n.tabIndex >= 0);
      const at = document.activeElement;
      if (e.shiftKey && (at === all[0] || at === this.frame)) { e.preventDefault(); all[all.length - 1]?.focus(); }
      else if (!e.shiftKey && at === all[all.length - 1]) { e.preventDefault(); all[0]?.focus(); }
      return;
    }
    if (!this.nav.contains(e.target as Node) || !['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key)) return;
    e.preventDefault();
    const list = this.visible();
    const at = list.findIndex((p) => p.def.id === this.current);
    const next = e.key === 'Home' ? list[0] : e.key === 'End' ? list[list.length - 1] : list[(at + (e.key === 'ArrowDown' ? 1 : list.length - 1)) % list.length];
    if (!next) return;
    this.go(next.def.id, 'smooth');
    next.tab.focus();
  }

  private visible(): Placed[] { return Array.from(this.placed.values()).filter((p) => !p.sec.hidden); }

  open(section?: string): void {
    for (const p of this.placed.values()) {
      const on = p.def.when?.() !== false;
      setHidden(p.tab, !on);
      setHidden(p.sec, !on);
      if (on) p.def.shown?.();
    }
    if (!this.isOpen) {
      this.back = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      this.scrim.hidden = false;
      this.release = claimDialog();
      const kept = this.spot;
      this.spot = { x: 0, y: 0 };
      this.frame.style.translate = '';
      this.setSpot(kept.x, kept.y);
      for (const b of document.querySelectorAll('[data-prefs-open]')) setAttr(b, 'aria-expanded', 'true');
    }
    const id = section && this.placed.get(section)?.sec.hidden === false ? section : this.current || this.visible()[0]?.def.id;
    if (id) { this.mark(id); if (section) this.go(id, 'instant'); this.placed.get(id)?.tab.focus({ preventScroll: true }); }
    this.queueWire();
  }

  close(): void {
    if (!this.isOpen) return;
    this.scrim.hidden = true;
    this.release?.();
    this.release = null;
    for (const b of document.querySelectorAll('[data-prefs-open]')) setAttr(b, 'aria-expanded', 'false');
    if (this.back?.isConnected) this.back.focus();
    this.back = null;
  }

  private mark(id: string): void {
    if (this.current !== id) {
      this.current = id;
      for (const [sid, p] of this.placed) {
        const on = sid === id;
        setClass(p.sec, 'is-current', on);
        setClass(p.tab, 'is-active', on);
        setAttr(p.tab, 'aria-selected', String(on));
        setAttr(p.tab, 'tabindex', on ? '0' : '-1');
      }
    }
    this.queueWire();
  }

  private go(id: string, behavior: ScrollBehavior): void {
    const p = this.placed.get(id);
    if (!p) return;
    this.mark(id);
    if (p.sec.classList.contains('is-folded')) this.fold(id);
    const top = (p.sec.getBoundingClientRect().top - this.pages.getBoundingClientRect().top) / pageZoom() + this.pages.scrollTop - 12;
    this.spyMuted = performance.now() + SPY_WAIT_MS;
    this.pages.scrollTo({ top, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : behavior });
  }

  private fold(id: string): void {
    const p = this.placed.get(id);
    if (!p) return;
    const folded = !p.sec.classList.contains('is-folded');
    setClass(p.sec, 'is-folded', folded);
    setHidden(p.body, folded);
    setAttr(p.head, 'aria-expanded', String(!folded));
    this.queueWire();
    this.queueSpy();
  }

  private paintRail(): void {
    const folded = stored(RAIL_KEY) === '1';
    const button = q(this.rail, '[data-a="fold"]');
    const name = folded ? 'Expand tabs' : 'Collapse tabs';
    setClass(this.frame, 'is-rail-collapsed', folded);
    setTitle(button, name);
    setAttr(button, 'aria-label', name);
    setAttr(button, 'aria-expanded', String(!folded));
  }

  private queueSpy(): void {
    if (this.spyFrame) return;
    this.spyFrame = requestAnimationFrame(() => {
      this.spyFrame = 0;
      const pages = this.pages;
      if (!pages.clientHeight || performance.now() < this.spyMuted) return;
      const list = this.visible();
      const edge = pages.getBoundingClientRect().top + 24;
      const atEnd = pages.scrollHeight > pages.clientHeight + 4 && pages.scrollTop + pages.clientHeight >= pages.scrollHeight - 2;
      const passed = list.filter((p) => p.sec.getBoundingClientRect().top <= edge);
      const best = atEnd ? list[list.length - 1] : passed[passed.length - 1] ?? list[0];
      if (best) this.mark(best.def.id);
    });
  }

  private queueWire(): void {
    if (this.wireFrame) return;
    this.wireFrame = requestAnimationFrame(() => { this.wireFrame = 0; this.drawWire(); });
  }

  private drawWire(): void {
    const tab = this.placed.get(this.current)?.tab;
    if (!this.isOpen || !tab || tab.hidden) return;
    const zoom = pageZoom();
    const F = this.frame.getBoundingClientRect();
    if (!F.width) return;
    const N = this.nav.getBoundingClientRect();
    let T = tab.getBoundingClientRect();
    if (T.top < N.top || T.bottom > N.bottom) {
      this.nav.scrollTop += (T.top < N.top ? T.top - N.top - 6 : T.bottom - N.bottom + 6) / zoom;
      T = tab.getBoundingClientRect();
    }
    const right = (this.rail.getBoundingClientRect().right - F.left) / zoom;
    const portY = Math.round((this.head.getBoundingClientRect().bottom - F.top) / zoom);
    const sx = Math.round((T.right - F.left) / zoom);
    const ty = Math.round((T.top - F.top + T.height / 2) / zoom);
    const trunk = Math.round(right * 0.55);
    const dy = portY - ty;
    const down = dy > 0 ? 1 : -1;
    const bend = Math.min(BEND, Math.abs(dy) / 2);
    const turn = (sweep: boolean): string => `a ${bend} ${bend} 0 0 ${sweep ? 1 : 0} ${bend} ${down * bend}`;
    const d = `M ${sx} ${ty} H ${trunk - bend} ${turn(down > 0)} V ${portY - down * bend} ${turn(down < 0)} H -7`;
    if (d !== this.wire) { this.wire = d; this.shade.setAttribute('d', d); this.line.setAttribute('d', d); }
    if (portY !== this.portY) { this.portY = portY; this.port.style.transform = `translateY(${portY}px)`; }
  }

  private readSpot(): void {
    try {
      const kept = (JSON.parse(stored(SPOT_KEY) ?? '{}') as { prefs?: { x?: unknown; y?: unknown } }).prefs;
      if (typeof kept?.x === 'number' && typeof kept.y === 'number') this.spot = { x: kept.x, y: kept.y };
    } catch {
      return;
    }
  }

  private move(e: PointerEvent): void {
    if (e.button !== 0 || (e.target as Element).closest('button, input, label')) return;
    const from = { ...this.spot };
    const zoom = pageZoom();
    this.head.setPointerCapture(e.pointerId);
    const drag = (ev: PointerEvent): void => this.setSpot(from.x + (ev.clientX - e.clientX) / zoom, from.y + (ev.clientY - e.clientY) / zoom);
    const drop = (): void => {
      this.head.removeEventListener('pointermove', drag);
      this.head.removeEventListener('pointerup', drop);
      this.head.removeEventListener('pointercancel', drop);
      store(SPOT_KEY, JSON.stringify({ prefs: this.spot }));
    };
    this.head.addEventListener('pointermove', drag);
    this.head.addEventListener('pointerup', drop);
    this.head.addEventListener('pointercancel', drop);
  }

  private setSpot(x: number, y: number): void {
    const zoom = pageZoom();
    const r = this.frame.getBoundingClientRect();
    if (!r.width) return;
    const left = r.left / zoom - this.spot.x;
    const top = r.top / zoom - this.spot.y;
    const nx = Math.min(Math.max(x, REACH - r.width / zoom - left), window.innerWidth / zoom - REACH - left);
    const ny = Math.min(Math.max(y, -top), window.innerHeight / zoom - HEAD_REACH - top);
    this.spot = { x: nx, y: ny };
    this.frame.style.translate = nx || ny ? `${nx}px ${ny}px` : '';
  }
}
