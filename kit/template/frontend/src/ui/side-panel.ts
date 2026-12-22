import { onShellMounted } from '../app';
import { commands } from './commands';
import { el, setAttr, setClass, store, stored } from './dom';
import { icon } from './icons';
import { pageZoom } from './menu';

const WIDTH_KEY = 'formstarter.sidePanel';
const HIDDEN_KEY = 'formstarter.sidePanelHidden';
const MIN = 180;
const MAX = 420;
const NORMAL = 232;
const COLLAPSE = 120;

let toggle: () => void = () => undefined;
let hiddenNow: () => boolean = () => false;

onShellMounted(({ hosts }) => {
  const root = hosts.root;
  const seam = el(`<div class="ui-side-seam" role="separator" aria-orientation="vertical" aria-label="Resize the side panel" tabindex="0" aria-valuemin="${MIN}" aria-valuemax="${MAX}" aria-valuenow="${NORMAL}" title="Drag to resize, double-click to reset"></div>`);
  const hide = el<HTMLButtonElement>(`<button class="ui-side-tab ui-side-hide" type="button" title="Hide the side panel" aria-label="Hide the side panel">${icon('chevronLeft')}</button>`);
  const show = el<HTMLButtonElement>(`<button class="ui-side-tab ui-side-show" type="button" title="Show the side panel" aria-label="Show the side panel">${icon('chevronRight')}</button>`);
  hosts.panel.after(seam, hide, show);
  let width = NORMAL;

  const paint = (w: number): void => {
    width = Math.round(Math.max(MIN, Math.min(MAX, w)));
    const px = `${width}px`;
    if (root.style.getPropertyValue('--panel-w') === px) return;
    root.style.setProperty('--panel-w', px);
    setAttr(seam, 'aria-valuenow', String(width));
  };
  const save = (): void => {
    store(WIDTH_KEY, `${width}px`);
    store(HIDDEN_KEY, hiddenNow() ? '1' : '0');
  };
  const setHiddenPanel = (on: boolean): void => {
    const inside = hosts.panel.contains(document.activeElement) || document.activeElement === hide || document.activeElement === seam || document.activeElement === show;
    setClass(root, 'is-side-hidden', on);
    save();
    if (inside) (on ? show : hide).focus({ preventScroll: true });
  };
  hiddenNow = () => root.classList.contains('is-side-hidden');
  toggle = () => setHiddenPanel(!hiddenNow());

  const kept = parseFloat(stored(WIDTH_KEY) ?? '');
  if (Number.isFinite(kept)) paint(kept);
  setClass(root, 'is-side-hidden', stored(HIDDEN_KEY) === '1');

  hide.addEventListener('click', () => setHiddenPanel(true));
  show.addEventListener('click', () => setHiddenPanel(false));
  seam.addEventListener('dblclick', () => { paint(NORMAL); save(); });
  seam.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    seam.setPointerCapture(e.pointerId);
    seam.classList.add('is-dragging');
    const zoom = pageZoom();
    const from = e.clientX;
    const start = width;
    const end = (): void => {
      seam.classList.remove('is-dragging');
      seam.removeEventListener('pointermove', move);
      seam.removeEventListener('pointerup', end);
      seam.removeEventListener('pointercancel', end);
      save();
    };
    const move = (ev: PointerEvent): void => {
      const raw = start + (ev.clientX - from) / zoom;
      if (raw >= COLLAPSE) { paint(raw); return; }
      paint(start);
      end();
      setHiddenPanel(true);
    };
    seam.addEventListener('pointermove', move);
    seam.addEventListener('pointerup', end);
    seam.addEventListener('pointercancel', end);
  });
  seam.addEventListener('keydown', (e) => {
    const step = e.shiftKey ? 32 : 8;
    const to = { ArrowRight: width + step, ArrowLeft: width - step, Home: MIN, End: MAX, Enter: NORMAL }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    paint(to);
    save();
  });
});

commands.add({
  id: 'view.sidePanel',
  title: 'Side Panel',
  summary: 'Show or hide the side panel with the pages. Drag its edge to change its width.',
  icon: 'sidebar',
  group: 'View',
  section: 1,
  keys: 'Mod+B',
  checked: () => !hiddenNow(),
  run: () => toggle(),
});
