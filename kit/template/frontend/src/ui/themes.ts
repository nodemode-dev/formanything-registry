import { commands } from './commands';
import { store, stored, unstore } from './dom';

export type Theme = 'dark' | 'light';
export interface ThemeDef { id: string; label: string; tile: [string, string]; light?: boolean; oled?: boolean }

export const THEMES: ThemeDef[] = [
  { id: 'form-dark', label: 'FORM-DARK', tile: ['#000000', '#262626'], oled: true },
  { id: 'studio', label: 'Studio Dark', tile: ['#17151b', '#2a2a2a'] },
  { id: 'nodemode-dark', label: 'NodeMode Dark', tile: ['#121218', '#2a2a35'] },
  { id: 'light', label: 'Light', tile: ['#f7f6f1', '#d1cdc1'], light: true },
  { id: 'harbor-dark', label: 'Harbor Dark', tile: ['#161b22', '#30363d'] },
  { id: 'midnight', label: 'Midnight Blue', tile: ['#101830', '#25325c'] },
  { id: 'forest', label: 'Forest', tile: ['#121c15', '#2a4030'] },
  { id: 'ember', label: 'Ember', tile: ['#1d1310', '#452e22'] },
  { id: 'violet', label: 'Violet Haze', tile: ['#171129', '#382c5e'] },
  { id: 'slate', label: 'Slate', tile: ['#171d23', '#32404c'] },
  { id: 'mono', label: 'Mono Ink', tile: ['#161616', '#333333'] },
  { id: 'sand', label: 'Sand', tile: ['#f8f3e9', '#d4c7ab'], light: true },
  { id: 'ocean', label: 'Deep Ocean', tile: ['#0a1c29', '#1d425e'] },
  { id: 'rose', label: 'Rose Noir', tile: ['#211117', '#4d2b38'] },
  { id: 'terminal', label: 'Terminal Green', tile: ['#0a140a', '#1f3d1f'] },
  { id: 'contrast', label: 'High Contrast', tile: ['#0a0a0a', '#555555'] },
  { id: 'amoled', label: 'AMOLED Black', tile: ['#000000', '#1f1f1f'], oled: true },
  { id: 'paper', label: 'Paper', tile: ['#ffffff', '#dadad6'], light: true },
  { id: 'mist', label: 'Mist', tile: ['#f3f6f9', '#c7d0da'], light: true },
  { id: 'sage', label: 'Sage', tile: ['#f3f7f1', '#c4cfbf'], light: true },
  { id: 'blossom', label: 'Blossom', tile: ['#fbf4f5', '#dbc6cb'], light: true },
  { id: 'graphite', label: 'Graphite', tile: ['#1c1d21', '#30333a'] },
  { id: 'dusk', label: 'Dusk', tile: ['#1c1826', '#352e4a'] },
  { id: 'fjord', label: 'Fjord', tile: ['#222936', '#384356'] },
  { id: 'aurora', label: 'Aurora', tile: ['#0f1f1e', '#21403d'] },
  { id: 'cocoa', label: 'Cocoa', tile: ['#221a16', '#3d3029'] },
];
export const DEFAULT_THEME = 'form-dark';
export const APP_HUE = '#b5c99a';

const KEY = 'formstarter.theme';
const ACCENT_KEY = 'formstarter.accent';
const LAST_DARK_KEY = 'formstarter.lastDark';
const LEGACY: Record<string, string> = { dark: 'studio' };
const listeners = new Set<(theme: Theme) => void>();

export function themeId(value: unknown): string {
  const id = typeof value === 'string' ? (LEGACY[value] ?? value) : '';
  return THEMES.some((t) => t.id === id) ? id : DEFAULT_THEME;
}

export function currentProfile(): string {
  return themeId(document.documentElement.dataset.profile);
}

export function currentTheme(): Theme {
  return document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
}

export function accentInk(hex: string): '#000000' | '#ffffff' {
  const n = parseInt(hex.replace('#', '').slice(0, 6), 16);
  if (Number.isNaN(n)) return '#ffffff';
  const lin = (c: number): number => { const s = c / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; };
  const lum = 0.2126 * lin((n >> 16) & 255) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255);
  return (lum + 0.05) / 0.05 >= 1.05 / (lum + 0.05) ? '#000000' : '#ffffff';
}

function shaded(hex: string): string {
  const n = parseInt(hex.slice(1), 16);
  return '#' + [16, 8, 0].map((s) => Math.round(((n >> s) & 255) * 0.62).toString(16).padStart(2, '0')).join('');
}

export function accentValue(value: unknown): string | null {
  return typeof value === 'string' && /^#[0-9a-fA-F]{6}$/.test(value) ? value.toLowerCase() : null;
}

export function currentAccent(): string {
  return accentValue(stored(ACCENT_KEY)) ?? APP_HUE;
}

function paintAccent(): void {
  const root = document.documentElement;
  const chosen = accentValue(stored(ACCENT_KEY));
  if (chosen) root.style.setProperty('--accent-color', chosen);
  else root.style.removeProperty('--accent-color');
  const shown = chosen ?? (currentTheme() === 'light' ? shaded(APP_HUE) : APP_HUE);
  root.style.setProperty('--accent-contrast', accentInk(shown));
}

export function setAccent(value: string | null): void {
  const accent = value === null ? null : accentValue(value);
  if (accent === null || accent === APP_HUE) unstore(ACCENT_KEY);
  else store(ACCENT_KEY, accent);
  paintAccent();
}

export function onTheme(fn: (theme: Theme) => void): () => void {
  listeners.add(fn);
  return () => { listeners.delete(fn); };
}

export function setTheme(value: string): void {
  const id = themeId(value);
  store(KEY, id);
  const root = document.documentElement;
  if (root.dataset.profile === id) return;
  const def = THEMES.find((t) => t.id === id) ?? THEMES[0];
  const mode: Theme = def.light ? 'light' : 'dark';
  if (!def.light) store(LAST_DARK_KEY, id);
  root.dataset.profile = id;
  if (def.oled) root.setAttribute('data-oled', '');
  else root.removeAttribute('data-oled');
  root.style.colorScheme = mode;
  if (root.dataset.theme !== mode) root.dataset.theme = mode;
  paintAccent();
  for (const fn of listeners) fn(mode);
}

export function toggleTheme(): void {
  if (currentTheme() === 'light') {
    const back = themeId(stored(LAST_DARK_KEY));
    setTheme(THEMES.find((t) => t.id === back)?.light ? DEFAULT_THEME : back);
  } else setTheme('light');
}

window.addEventListener('storage', (e) => {
  if (e.key === KEY && e.newValue) setTheme(e.newValue);
  if (e.key === ACCENT_KEY) paintAccent();
});

commands.add({
  id: 'theme.toggle',
  title: 'Switch Theme',
  summary: 'Switch the window between a dark theme and the light one. Preferences has all 26 themes and the accent colour; the choice is kept for the next start.',
  icon: 'sun',
  group: 'View',
  section: 3,
  run: toggleTheme,
}, ...THEMES.map((t) => ({
  id: `theme.${t.id}`,
  title: `Theme: ${t.label}`,
  short: t.label,
  summary: `Use the ${t.label} theme; the choice is kept for the next start.`,
  icon: 'look',
  group: 'View',
  section: 3,
  submenu: 'Theme',
  checked: () => currentProfile() === t.id,
  run: () => setTheme(t.id),
})));
