import { commands } from './commands';
import { store, stored, unstore } from './dom';

export type Theme = 'dark' | 'light';
export interface ThemeDef { id: string; label: string; light?: boolean; oled?: boolean }

export const THEMES: ThemeDef[] = [
  { id: 'form-dark', label: 'FORM-DARK', oled: true },
  { id: 'studio', label: 'Studio Dark' },
  { id: 'nodemode-dark', label: 'NodeMode Dark' },
  { id: 'light', label: 'Light', light: true },
  { id: 'harbor-dark', label: 'Harbor Dark' },
  { id: 'midnight', label: 'Midnight Blue' },
  { id: 'forest', label: 'Forest' },
  { id: 'ember', label: 'Ember' },
  { id: 'violet', label: 'Violet Haze' },
  { id: 'slate', label: 'Slate' },
  { id: 'mono', label: 'Mono Ink' },
  { id: 'sand', label: 'Sand', light: true },
  { id: 'ocean', label: 'Deep Ocean' },
  { id: 'rose', label: 'Rose Noir' },
  { id: 'terminal', label: 'Terminal Green' },
  { id: 'contrast', label: 'High Contrast' },
  { id: 'amoled', label: 'AMOLED Black', oled: true },
  { id: 'paper', label: 'Paper', light: true },
  { id: 'mist', label: 'Mist', light: true },
  { id: 'sage', label: 'Sage', light: true },
  { id: 'blossom', label: 'Blossom', light: true },
  { id: 'graphite', label: 'Graphite' },
  { id: 'dusk', label: 'Dusk' },
  { id: 'fjord', label: 'Fjord' },
  { id: 'aurora', label: 'Aurora' },
  { id: 'cocoa', label: 'Cocoa' },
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
  run: toggleTheme,
});
