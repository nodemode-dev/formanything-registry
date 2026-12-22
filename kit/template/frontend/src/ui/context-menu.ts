import { MenuKeys, PopupMenu, type MenuItem } from './menu';

const TEXT = 'input, textarea, [contenteditable]';

export function contextMenu(host: HTMLElement, label: string, itemsFor: (target: Element) => MenuItem[] | null): void {
  let items: MenuItem[] = [];
  let menu: PopupMenu | null = null;
  let back: HTMLElement | null = null;
  const keys = new MenuKeys();

  const close = (refocus: boolean): void => {
    if (!menu?.isOpen) return;
    const inside = menu.contains(document.activeElement ?? document.body);
    menu.close();
    if (refocus && inside && back?.isConnected) back.focus();
    back = null;
  };

  host.addEventListener('contextmenu', (e) => {
    const target = e.target;
    if (!(target instanceof Element) || target.closest(TEXT) || !(window.getSelection()?.isCollapsed ?? true)) return;
    const next = itemsFor(target);
    if (!next) return;
    e.preventDefault();
    close(false);
    items = next;
    menu ??= new PopupMenu(label, () => items);
    const byKeyboard = e.clientX === 0 && e.clientY === 0;
    const at = byKeyboard ? target.getBoundingClientRect() : null;
    back = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    menu.openAt(at ? at.left : e.clientX, at ? at.bottom : e.clientY);
    if (byKeyboard) menu.items()[0]?.focus();
  });
  document.addEventListener('pointerdown', (e) => { if (menu?.isOpen && !menu.contains(e.target as Node)) close(false); }, true);
  document.addEventListener('keydown', (e) => { if (menu?.isOpen) keys.handle(e, menu, { close: () => close(true) }); }, true);
  window.addEventListener('blur', () => close(false));
  window.addEventListener('resize', () => close(false));
}
