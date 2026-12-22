import { el, q, setClass, setHidden, setText } from './dom';
import { icon } from './icons';
import { menuCap, MORE, overlayRoot, pageZoom, showMore } from './menu';

const GAP = 4;
const SEARCH_FROM = 16;

export function enhanceSelect(select: HTMLSelectElement): void {
  const label = select.getAttribute('aria-label') ?? select.closest('label')?.textContent?.trim() ?? '';
  const button = el<HTMLButtonElement>(`<button class="ui-dd-btn" type="button" aria-haspopup="listbox" aria-expanded="false"><span class="ui-dd-label"></span>${icon('down')}</button>`);
  const pop = el(`<div class="ui-menu ui-dd-pop" hidden><input class="ui-input ui-dd-search" type="search" placeholder="Search" aria-label="Search" autocomplete="off" spellcheck="false" hidden><div class="ui-menu-list" role="listbox"></div>${MORE}</div>`);
  const list = q(pop, '.ui-menu-list');
  const search = q<HTMLInputElement>(pop, '.ui-dd-search');
  let picked = 0;
  for (const c of Array.from(select.classList)) button.classList.add(c);
  button.setAttribute('aria-label', label);
  list.setAttribute('aria-label', label);
  select.classList.add('ui-dd-native');
  select.tabIndex = -1;
  select.after(button);
  overlayRoot().append(pop);

  const paint = (): void => {
    setText(q(button, '.ui-dd-label'), select.selectedOptions[0]?.textContent ?? '');
    if (button.disabled !== select.disabled) button.disabled = select.disabled;
  };
  for (const name of ['value', 'disabled'] as const) {
    const own = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, name) as PropertyDescriptor;
    Object.defineProperty(select, name, { configurable: true, get: () => own.get?.call(select), set: (v) => { own.set?.call(select, v); paint(); } });
  }
  select.addEventListener('change', paint);
  new MutationObserver(paint).observe(select, { childList: true, subtree: true });

  const items = (): HTMLButtonElement[] => Array.from(list.querySelectorAll<HTMLButtonElement>('.ui-dd-item'));
  const mark = (): void => items().forEach((n, i) => setClass(n, 'is-picked', i === picked));
  const close = (refocus: boolean): void => {
    if (pop.hidden) return;
    setHidden(pop, true);
    button.setAttribute('aria-expanded', 'false');
    if (refocus) button.focus();
  };
  const choose = (value: string): void => {
    close(true);
    if (select.value === value) return;
    select.value = value;
    select.dispatchEvent(new Event('change', { bubbles: true }));
  };
  const fill = (): void => {
    const word = search.value.trim().toLowerCase();
    const nodes: HTMLElement[] = [];
    for (const node of Array.from(select.children)) {
      const group = node instanceof HTMLOptGroupElement ? node : null;
      const options = (group ? Array.from(group.children) : [node]) as HTMLOptionElement[];
      const shown = options.filter((o) => !o.hidden && (o.textContent ?? '').toLowerCase().includes(word));
      if (group && shown.length && !word) {
        const head = el('<div class="ui-dd-head"></div>');
        setText(head, group.label);
        nodes.push(head);
      }
      for (const o of shown) {
        const chosen = o.value === select.value;
        const item = el<HTMLButtonElement>(`<button class="ui-menu-item ui-dd-item${chosen ? ' is-checked' : ''}" type="button" role="option" aria-selected="${chosen}" tabindex="-1"><span class="ui-menu-check">${icon('check')}</span><span class="ui-menu-label"></span></button>`);
        setText(q(item, '.ui-menu-label'), o.textContent ?? '');
        item.addEventListener('click', () => choose(o.value));
        item.addEventListener('pointerenter', () => { picked = items().indexOf(item); mark(); });
        nodes.push(item);
      }
    }
    list.replaceChildren(...nodes);
    picked = word ? 0 : Math.max(0, items().findIndex((n) => n.classList.contains('is-checked')));
    mark();
    showMore(pop, list, true);
  };
  const open = (): void => {
    const zoom = pageZoom();
    search.value = '';
    setHidden(search, select.options.length < SEARCH_FROM);
    pop.style.visibility = 'hidden';
    setHidden(pop, false);
    pop.style.maxHeight = `${Math.floor(menuCap(GAP) / zoom)}px`;
    const r = button.getBoundingClientRect();
    pop.style.minWidth = `${Math.round(r.width / zoom)}px`;
    fill();
    const box = pop.getBoundingClientRect();
    const top = r.bottom + GAP + box.height <= window.innerHeight - GAP ? r.bottom + GAP : Math.max(GAP, r.top - GAP - box.height);
    pop.style.left = `${Math.round(Math.max(GAP, Math.min(r.left, window.innerWidth - box.width - GAP)) / zoom)}px`;
    pop.style.top = `${Math.round(top / zoom)}px`;
    items()[picked]?.scrollIntoView({ block: 'nearest' });
    showMore(pop, list, true);
    pop.style.visibility = '';
    button.setAttribute('aria-expanded', 'true');
    if (!search.hidden) search.focus();
  };

  const onKey = (e: KeyboardEvent): void => {
    if (pop.hidden) return;
    if (e.key === 'Escape' || e.key === 'Tab') close(true);
    else if (e.key === 'Enter') items()[picked]?.click();
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      const all = items();
      if (all.length) picked = (picked + (e.key === 'ArrowDown' ? 1 : all.length - 1)) % all.length;
      mark();
      all[picked]?.scrollIntoView({ block: 'nearest' });
    } else return;
    e.preventDefault();
    e.stopPropagation();
  };
  button.addEventListener('click', () => { if (pop.hidden) open(); else close(true); });
  button.addEventListener('keydown', (e) => {
    if (pop.hidden && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) { e.preventDefault(); e.stopPropagation(); open(); return; }
    onKey(e);
  });
  pop.addEventListener('keydown', onKey);
  pop.addEventListener('pointerdown', (e) => { if (e.target !== search) e.preventDefault(); });
  search.addEventListener('input', fill);
  list.addEventListener('scroll', () => showMore(pop, list), { passive: true });
  document.addEventListener('pointerdown', (e) => { if (!pop.contains(e.target as Node) && !button.contains(e.target as Node)) close(false); }, true);
  window.addEventListener('resize', () => close(false));
  paint();
}

export function enhanceAllSelects(): void {
  const pick = (root: ParentNode): void => {
    for (const s of Array.from(root.querySelectorAll<HTMLSelectElement>('select:not(.ui-dd-native):not([multiple]):not([size]):not([data-native])'))) enhanceSelect(s);
  };
  pick(document);
  new MutationObserver((records) => {
    for (const r of records) for (const node of Array.from(r.addedNodes)) if (node instanceof HTMLElement) pick(node.parentElement ?? node);
  }).observe(document.body, { childList: true, subtree: true });
}
