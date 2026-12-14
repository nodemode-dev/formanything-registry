import { bootScale, readScale, UI_SCALE_EVENT } from './ui-scale';

function viewportZoom(scale: number): void {
  const want = '__TAURI_INTERNALS__' in window || scale === 1 ? '' : String(scale);
  const root = document.documentElement;
  if (root.style.getPropertyValue('--ui-zoom') === want) return;
  if (want) root.style.setProperty('--ui-zoom', want);
  else root.style.removeProperty('--ui-zoom');
}

bootScale();
viewportZoom(readScale());
document.addEventListener(UI_SCALE_EVENT, (ev) => viewportZoom((ev as CustomEvent<{ scale: number }>).detail.scale));
