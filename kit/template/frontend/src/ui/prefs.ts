import { commands } from './commands';
import { entryStatus, onEntry, setEntry } from './desktop-entry';
import { el, q, setAttr, setClass, setDisabled, setHidden, setText } from './dom';
import { addLink } from './pages';
import { SettingsWindow, type SettingsSection } from './settings-window';
import { canChooseFrame, onFrame, setDesktopFrame, usesDesktopFrame } from './titlebar';
import { APP_HUE, THEMES, currentAccent, currentProfile, onTheme, setAccent, setTheme } from './themes';
import { readScale, setScale, syncScale, UI_SCALE_EVENT, UI_SCALE_MAX, UI_SCALE_MIN, UI_SCALE_PRESETS } from './ui-scale';

const percent = (scale: number): string => `${Math.round(scale * 100)}%`;

const sections: Array<{ section: SettingsSection; order: number }> = [];
let prefs: SettingsWindow | null = null;

export function addPrefsSection(section: SettingsSection, order: number): void { sections.push({ section, order }); }

export function openPrefs(section?: string): void {
  prefs ??= new SettingsWindow(sections.sort((a, b) => a.order - b.order).map((s) => s.section));
  prefs.open(section);
}

export function closePrefs(): void { prefs?.close(); }

const LOOK = '<div class="ui-prefs-group"><h3 class="ui-prefs-head">Theme</h3><div class="ui-prefs-themes" role="group" aria-label="Theme"></div><p class="ui-note ui-prefs-line" data-part="theme"></p></div>' +
  '<div class="ui-prefs-group"><h3 class="ui-prefs-head">Accent colour</h3><div class="ui-prefs-row"><span class="ui-prefs-label">Colour of buttons, marks and the chosen row</span><span class="ui-prefs-accent"><input class="ui-prefs-swatch" type="color" aria-label="Accent colour">' +
  '<button class="ui-btn" type="button" data-act="hue">Use FormStarter\'s colour</button></span></div></div>';

const SIZE = '<div class="ui-prefs-group">' +
  `<div class="ui-prefs-row"><span class="ui-prefs-label">Size</span><span class="ui-prefs-seg" role="group" aria-label="Interface size">${UI_SCALE_PRESETS.map((p) => `<button class="ui-btn" type="button" data-scale="${p}">${percent(p)}</button>`).join('')}</span></div>` +
  `<label class="ui-prefs-row"><span class="ui-prefs-label">Custom</span><span class="ui-prefs-accent"><input class="ui-input ui-prefs-custom" type="number" min="${UI_SCALE_MIN * 100}" max="${UI_SCALE_MAX * 100}" step="5" inputmode="numeric"><span class="ui-note">% (${UI_SCALE_MIN * 100} to ${UI_SCALE_MAX * 100})</span></span></label>` +
  '<p class="ui-note">The whole window grows or shrinks, text stays sharp. Zoom In, Zoom Out and Actual Size are in the menu, with Ctrl or Cmd and plus, minus or 0.</p></div>';

const FRAME = '<div class="ui-prefs-group" data-part="frame"><h3 class="ui-prefs-head">Title bar</h3>' +
  '<label class="ui-prefs-row"><span class="ui-prefs-label">Use the desktop\'s title bar</span><input class="ui-prefs-check" type="checkbox"></label>' +
  '<p class="ui-note">Off, FormStarter draws the title bar itself, with the menus and the window buttons in one row.</p></div>' +
  '<div class="ui-prefs-group" data-part="entry"><h3 class="ui-prefs-head">Applications menu</h3>' +
  '<label class="ui-prefs-row"><span class="ui-prefs-label">Show FormStarter in the applications menu</span><input class="ui-prefs-check" type="checkbox"></label>' +
  '<p class="ui-note ui-prefs-path"></p></div>';

let paintLook = (): void => undefined;
let paintSize = (_scale: number): void => undefined;
let paintWindow = (): void => undefined;

addPrefsSection({
  id: 'look',
  label: 'Appearance',
  icon: 'look',
  mount(body) {
    body.innerHTML = LOOK;
    const themes = q(body, '.ui-prefs-themes');
    const name = q(body, '[data-part="theme"]');
    const accent = q<HTMLInputElement>(body, '.ui-prefs-swatch');
    const reset = q<HTMLButtonElement>(body, '[data-act="hue"]');
    for (const t of THEMES) {
      const tile = el<HTMLButtonElement>(`<button class="ui-prefs-tile" type="button" data-theme-id="${t.id}" aria-pressed="false"></button>`);
      tile.title = t.label;
      tile.setAttribute('aria-label', t.label);
      tile.style.background = t.tile[0];
      tile.style.borderColor = t.tile[1];
      themes.append(tile);
    }
    paintLook = () => {
      const now = currentProfile();
      for (const tile of Array.from(themes.children) as HTMLElement[]) {
        const on = tile.dataset.themeId === now;
        setClass(tile, 'is-on', on);
        setAttr(tile, 'aria-pressed', String(on));
      }
      setText(name, THEMES.find((t) => t.id === now)?.label ?? '');
      const value = currentAccent();
      if (accent.value !== value) accent.value = value;
      setDisabled(reset, value === APP_HUE);
    };
    themes.addEventListener('click', (e) => {
      const id = (e.target as Element).closest<HTMLElement>('[data-theme-id]')?.dataset.themeId;
      if (id) setTheme(id);
    });
    accent.addEventListener('input', () => { setAccent(accent.value); paintLook(); });
    reset.addEventListener('click', () => { setAccent(null); paintLook(); });
    onTheme(() => paintLook());
  },
  shown: () => paintLook(),
}, 0);

addPrefsSection({
  id: 'size',
  label: 'Interface size',
  icon: 'zoomIn',
  mount(body) {
    body.innerHTML = SIZE;
    const sizes = Array.from(body.querySelectorAll<HTMLButtonElement>('[data-scale]'));
    const custom = q<HTMLInputElement>(body, '.ui-prefs-custom');
    paintSize = (scale) => {
      for (const b of sizes) {
        const on = Number(b.dataset.scale) === scale;
        setClass(b, 'is-on', on);
        setAttr(b, 'aria-pressed', String(on));
      }
      const value = String(Math.round(scale * 100));
      if (document.activeElement !== custom && custom.value !== value) custom.value = value;
    };
    for (const b of sizes) b.addEventListener('click', () => { void setScale(Number(b.dataset.scale)); });
    custom.addEventListener('change', () => {
      const n = Number(custom.value);
      if (Number.isFinite(n) && n > 0) void setScale(n / 100);
      else paintSize(readScale());
    });
    document.addEventListener(UI_SCALE_EVENT, (ev) => paintSize((ev as CustomEvent<{ scale: number }>).detail.scale));
  },
  shown: () => { paintSize(readScale()); void syncScale().then((scale) => paintSize(scale)); },
}, 10);

addPrefsSection({
  id: 'window',
  label: 'Window',
  icon: 'window',
  when: () => canChooseFrame || entryStatus().appimage,
  mount(body) {
    body.innerHTML = FRAME;
    const frameRow = q(body, '[data-part="frame"]');
    const entryRow = q(body, '[data-part="entry"]');
    const frame = q<HTMLInputElement>(frameRow, 'input');
    const entry = q<HTMLInputElement>(entryRow, 'input');
    const path = q(entryRow, '.ui-prefs-path');
    paintWindow = () => {
      const s = entryStatus();
      setHidden(frameRow, !canChooseFrame);
      setHidden(entryRow, !s.appimage);
      if (frame.checked !== usesDesktopFrame()) frame.checked = usesDesktopFrame();
      if (entry.checked !== s.enabled) entry.checked = s.enabled;
      setText(path, s.enabled && s.path ? `The entry is ${s.path}.` : 'The entry is not there now.');
    };
    frame.addEventListener('change', () => { void setDesktopFrame(frame.checked); });
    entry.addEventListener('change', () => { void setEntry(entry.checked); });
    onEntry(() => paintWindow());
    onFrame(() => paintWindow());
  },
  shown: () => paintWindow(),
}, 40);

addLink({ id: 'prefs', group: 'foot', label: 'Preferences', icon: 'prefs', cmd: 'prefs.open', order: 100 });

commands.add({
  id: 'prefs.open',
  title: 'Preferences',
  summary: "Choose the theme, the accent colour and the interface size, see the agent dock's tour again, and choose what outside agents may do.",
  icon: 'prefs',
  group: 'Window',
  keys: 'Mod+,',
  run: () => openPrefs(),
});
