import { SUMMARY } from '../about';
import type { Note } from '../io/api';
import { catalogue } from '../io/catalogue';
import { live, type LinkState } from '../io/live';
import { DOCK, ENGINE_PLACE } from '../io/transport';
import { docStore } from './doc-store';
import { el, patchList, q, setAttr, setClass, setDisabled, setHidden, setText, setTitle } from './dom';
import { icon } from './icons';
import { notice } from './notice';
import { addLink, addPage } from './pages';
import { runCommand } from './run';

const RECENT = 3;
const NOTE_MAX = 2000;
const LINK: Record<LinkState, string> = { idle: 'Starting', connecting: 'Connecting', open: 'Connected', closed: 'Not reachable' };

const VIEW = `<div class="ui-page-inner">
<button class="ui-home-back" type="button" data-cmd="view.notes" disabled>${icon('back')}<span>Back to notes</span></button>
<div class="ui-home-head"><div><h1 class="ui-h1 ui-home-greet">Hello</h1><p class="ui-lede"></p></div>
<div class="ui-home-quiet"><button class="ui-btn" type="button" data-cmd="view.notes">${icon('note')}<span>Open Notes</span></button><button class="ui-btn" type="button" data-cmd="note.new">${icon('add')}<span>New Note</span></button></div></div>
<section class="ui-hero" aria-label="Start">
<span class="ui-hero-tile">${icon('note')}</span>
<div class="ui-hero-text"><h2 class="ui-hero-title">Your notes <span class="ui-caps ui-hero-meta"></span></h2>
<p class="ui-hero-lede">Write a note, or drop a text file anywhere on this page to make one from it. The engine keeps every change, so undo works whoever made it.</p>
<div class="ui-hero-chips"><span class="ui-pill">Text</span><span class="ui-pill">Markdown</span></div></div>
<div class="ui-hero-acts">
<button class="ui-btn ui-btn-primary ui-btn-wide" type="button" data-cmd="note.new">${icon('add')}<span>New Note</span></button>
${DOCK ? `<button class="ui-btn ui-btn-wide" type="button" data-cmd="dock.toggle">${icon('terminal')}<span>Use your agent</span></button>` : ''}
<button class="ui-link-row" type="button" data-cmd="view.help"><span>How FormStarter works</span>${icon('next')}</button>
</div>
</section>
<div class="ui-section-head"><h2 class="ui-h2">Recent notes</h2><button class="ui-btn" type="button" data-cmd="view.notes">See all</button></div>
<div class="ui-recent-room"><div class="ui-cards" data-part="recent"></div>
<div class="ui-empty" data-part="recent-empty">No notes yet. New Note writes the first one.</div></div>
<h2 class="ui-h2">Today</h2>
<div class="ui-stats">
<div class="ui-stat"><span class="ui-caps">Notes</span><b data-stat="notes">0</b><small data-stat="notes-note">Nothing written yet.</small></div>
<div class="ui-stat"><span class="ui-caps">Revision</span><b data-stat="revision">0</b><small>Every change is one revision; undo walks back through them.</small></div>
<div class="ui-stat"><span class="ui-caps">Engine</span><b data-stat="engine">Starting</b><small>${ENGINE_PLACE}</small></div>
<div class="ui-stat"><span class="ui-caps">Commands</span><b data-stat="commands">0</b><small>The same list in the palette, the command line and for agents.</small></div>
</div>
</div>`;

const CARD = '<article class="ui-card ui-recent"><span class="ui-caps ui-recent-n"></span><p class="ui-recent-text"></p></article>';

if (DOCK) addLink({ id: 'agents', group: 'agents', label: 'Claude Code, Codex, Cursor, Antigravity, Grok', icon: 'agents', cmd: 'dock.toggle', title: 'Show or hide the agent dock' });
addLink({ id: 'local', group: 'foot', label: 'Local only', icon: 'local', cmd: 'view.help', title: 'Your notes stay on this computer. Help says how FormStarter works.', order: 50 });

const readable = (file: File): boolean => file.type.startsWith('text/') || /\.(txt|md|markdown)$/i.test(file.name);

async function takeFiles(files: File[]): Promise<void> {
  for (const file of files) {
    const text = readable(file) ? (await file.text()).trim() : '';
    if (!text) notice(`${file.name} is not a text file with something in it, so no note was made.`, 'error');
    else if (text.length > NOTE_MAX) notice(`${file.name} is longer than ${NOTE_MAX} characters, the most one note holds.`, 'error');
    else if (await runCommand('note.add', { text })) notice(`A note was made from ${file.name}.`, 'ok');
  }
}

function takeDrops(host: HTMLElement): void {
  const hero = q(host, '.ui-hero');
  const hasFiles = (e: DragEvent): boolean => e.dataTransfer?.types.includes('Files') === true;
  host.addEventListener('dragover', (e) => { if (hasFiles(e)) { e.preventDefault(); setClass(hero, 'is-over', true); } });
  host.addEventListener('dragleave', (e) => { if (!host.contains(e.relatedTarget as Node | null)) setClass(hero, 'is-over', false); });
  host.addEventListener('drop', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    setClass(hero, 'is-over', false);
    void takeFiles(Array.from(e.dataTransfer?.files ?? []));
  });
}

function greeting(): string {
  const h = new Date().getHours();
  return h < 5 ? 'Good night' : h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening';
}

addPage({
  id: 'home',
  title: 'Home',
  icon: 'home',
  summary: 'Go to Home: what FormStarter is, your recent notes and where to start.',
  keys: 'Mod+1',
  mount(host) {
    host.append(el(VIEW));
    const greet = q(host, '.ui-home-greet');
    setText(greet, greeting());
    setText(q(host, '.ui-lede'), SUMMARY);
    const stat = (name: string): HTMLElement => q(host, `[data-stat="${name}"]`);
    const recent = q(host, '[data-part="recent"]');
    const empty = q(host, '[data-part="recent-empty"]');
    const meta = q(host, '.ui-hero-meta');
    const back = q<HTMLButtonElement>(host, '.ui-home-back');
    setTitle(back, 'There are no notes to go back to yet');
    takeDrops(host);
    docStore.onChange(({ doc, changed }) => {
      const n = doc.notes.length;
      setDisabled(back, n === 0);
      setTitle(back, n === 0 ? 'There are no notes to go back to yet' : '');
      setText(stat('notes'), String(n));
      setText(stat('notes-note'), n === 0 ? 'Nothing written yet.' : n === 1 ? 'One note kept by the engine.' : `${n} notes kept by the engine.`);
      setText(stat('revision'), String(Math.max(0, doc.revision)));
      setText(meta, `${n === 1 ? '1 note' : `${n} notes`} · one engine`);
      const last = doc.notes.slice(-RECENT).reverse();
      patchList<Note>(recent, last, {
        key: (note) => note.id,
        create: () => el(CARD),
        update: (node, note) => {
          if (changed.has(note.id) || !node.dataset.filled) { setText(q(node, '.ui-recent-text'), note.text); node.dataset.filled = '1'; }
          setText(q(node, '.ui-recent-n'), `Note ${doc.notes.indexOf(note) + 1}`);
        },
      });
      setHidden(recent, n === 0);
      setHidden(empty, n > 0);
    });
    const paintLink = (s: LinkState): void => { setText(stat('engine'), LINK[s]); setAttr(stat('engine'), 'data-state', s); };
    paintLink(live.state);
    live.onState(paintLink);
    catalogue.onChange((all) => setText(stat('commands'), String(all.length)));
    setText(stat('commands'), String(catalogue.all().length));
    setText(meta, '0 notes · one engine');
    setHidden(recent, true);
  },
  shown() {
    const greet = document.querySelector('.ui-home-greet');
    if (greet) setText(greet, greeting());
  },
});
