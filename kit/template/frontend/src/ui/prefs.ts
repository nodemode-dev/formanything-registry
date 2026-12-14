import { commands } from './commands';
import { entryStatus, onEntry, setEntry, type EntryStatus } from './desktop-entry';
import { Dialog } from './dialogs';
import { el, escapeHtml, q, setClass, setHidden, setText } from './dom';
import { addLink } from './pages';
import { APP_HUE, THEMES, currentAccent, currentProfile, onTheme, setAccent, setTheme } from './themes';
import { readScale, setScale, syncScale, UI_SCALE_EVENT, UI_SCALE_MAX, UI_SCALE_MIN, UI_SCALE_PRESETS } from './ui-scale';

const percent = (scale: number): string => `${Math.round(scale * 100)}%`;

function themeOptions(): string {
  const group = (label: string, light: boolean): string =>
    `<optgroup label="${label}">${THEMES.filter((t) => !!t.light === light).map((t) => `<option value="${t.id}">${escapeHtml(t.label)}</option>`).join('')}</optgroup>`;
  return group('Dark', false) + group('Light', true);
}

class PrefsDialog extends Dialog {
  private readonly theme: HTMLSelectElement;
  private readonly accent: HTMLInputElement;
  private readonly accentReset: HTMLButtonElement;
  private readonly sizes: HTMLButtonElement[];
  private readonly custom: HTMLInputElement;
  private readonly entryRow: HTMLElement;
  private readonly entry: HTMLInputElement;
  private readonly entryPath: HTMLElement;

  constructor() {
    super('Preferences', 'prefs');
    const body = el(
      '<div class="ui-prefs">' +
      '<section class="ui-prefs-group"><h3 class="ui-prefs-head">Appearance</h3>' +
      `<label class="ui-prefs-row"><span class="ui-prefs-label">Theme</span><select class="ui-input ui-prefs-theme">${themeOptions()}</select></label>` +
      '<div class="ui-prefs-row"><span class="ui-prefs-label">Accent colour</span><span class="ui-prefs-accent"><input class="ui-prefs-swatch" type="color" aria-label="Accent colour">' +
      '<button class="ui-btn" type="button" data-act="hue">Use FormStarter\'s colour</button></span></div></section>' +
      '<section class="ui-prefs-group"><h3 class="ui-prefs-head">Interface size</h3>' +
      `<div class="ui-prefs-row"><span class="ui-prefs-label">Size</span><span class="ui-prefs-seg" role="group" aria-label="Interface size">${UI_SCALE_PRESETS.map((p) => `<button class="ui-btn" type="button" data-scale="${p}">${percent(p)}</button>`).join('')}</span></div>` +
      `<label class="ui-prefs-row"><span class="ui-prefs-label">Custom</span><span class="ui-prefs-accent"><input class="ui-input ui-prefs-custom" type="number" min="${UI_SCALE_MIN * 100}" max="${UI_SCALE_MAX * 100}" step="5" inputmode="numeric"><span class="ui-note">% (${UI_SCALE_MIN * 100} to ${UI_SCALE_MAX * 100})</span></span></label>` +
      '<p class="ui-note">The whole window grows or shrinks, text stays sharp. Zoom In, Zoom Out and Actual Size are in the menu, with Ctrl or Cmd and plus, minus or 0.</p></section>' +
      '<section class="ui-prefs-group" data-part="entry" hidden><h3 class="ui-prefs-head">Applications menu</h3>' +
      '<label class="ui-prefs-row"><span class="ui-prefs-label">Show FormStarter in the applications menu</span><input class="ui-prefs-check" type="checkbox"></label>' +
      '<p class="ui-note ui-prefs-path"></p></section>' +
      '</div>');
    this.body.append(body);
    const done = el<HTMLButtonElement>('<button class="ui-btn ui-btn-primary" type="button">Done</button>');
    done.addEventListener('click', () => this.close());
    this.foot.append(done);

    this.theme = q<HTMLSelectElement>(body, '.ui-prefs-theme');
    this.accent = q<HTMLInputElement>(body, '.ui-prefs-swatch');
    this.accentReset = q<HTMLButtonElement>(body, '[data-act="hue"]');
    this.sizes = Array.from(body.querySelectorAll<HTMLButtonElement>('[data-scale]'));
    this.custom = q<HTMLInputElement>(body, '.ui-prefs-custom');
    this.entryRow = q(body, '[data-part="entry"]');
    this.entry = q<HTMLInputElement>(body, '.ui-prefs-check');
    this.entryPath = q(body, '.ui-prefs-path');

    this.theme.addEventListener('change', () => setTheme(this.theme.value));
    this.accent.addEventListener('input', () => { setAccent(this.accent.value); this.paintAccent(); });
    this.accentReset.addEventListener('click', () => { setAccent(null); this.paintAccent(); });
    for (const b of this.sizes) b.addEventListener('click', () => { void setScale(Number(b.dataset.scale)); });
    this.custom.addEventListener('change', () => {
      const n = Number(this.custom.value);
      if (Number.isFinite(n) && n > 0) void setScale(n / 100);
      else this.paintScale(readScale());
    });
    this.entry.addEventListener('change', () => { void setEntry(this.entry.checked); });

    onTheme(() => { if (this.theme.value !== currentProfile()) this.theme.value = currentProfile(); });
    document.addEventListener(UI_SCALE_EVENT, (ev) => this.paintScale((ev as CustomEvent<{ scale: number }>).detail.scale));
    onEntry((s) => this.paintEntry(s));
  }

  private paintAccent(): void {
    const accent = currentAccent();
    if (this.accent.value !== accent) this.accent.value = accent;
    this.accentReset.disabled = accent === APP_HUE;
  }

  private paintScale(scale: number): void {
    for (const b of this.sizes) {
      const on = Number(b.dataset.scale) === scale;
      setClass(b, 'is-on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    const value = String(Math.round(scale * 100));
    if (document.activeElement !== this.custom && this.custom.value !== value) this.custom.value = value;
  }

  private paintEntry(s: EntryStatus): void {
    setHidden(this.entryRow, !s.appimage);
    if (this.entry.checked !== s.enabled) this.entry.checked = s.enabled;
    setText(this.entryPath, s.enabled && s.path ? `The entry is ${s.path}.` : 'The entry is not there now.');
  }

  show(): void {
    this.theme.value = currentProfile();
    this.paintAccent();
    this.paintScale(readScale());
    this.paintEntry(entryStatus());
    this.open(this.theme);
    void syncScale().then((scale) => this.paintScale(scale));
  }
}

let prefs: PrefsDialog | null = null;

addLink({ id: 'prefs', group: 'foot', label: 'Preferences', icon: 'prefs', cmd: 'prefs.open' });

commands.add({
  id: 'prefs.open',
  title: 'Preferences',
  summary: 'Choose the theme, the accent colour and the interface size, and, in the Linux AppImage, whether FormStarter is in the applications menu.',
  icon: 'prefs',
  group: 'Window',
  keys: 'Mod+,',
  run: () => { prefs ??= new PrefsDialog(); prefs.show(); },
});
