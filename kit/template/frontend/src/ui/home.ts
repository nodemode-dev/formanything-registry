import type { Note } from '../io/api';
import { catalogue } from '../io/catalogue';
import { live, type LinkState } from '../io/live';
import { docStore } from './doc-store';
import { el, patchList, q, setAttr, setHidden, setText } from './dom';
import { icon } from './icons';
import { addLink, addPage } from './pages';

const SUMMARY = 'The smallest real Form app: an engine, a window and a list of notes, ready to become a new app.';
const RECENT = 3;
const LINK: Record<LinkState, string> = { idle: 'Starting', connecting: 'Connecting', open: 'Connected', closed: 'Not reachable' };

const VIEW = `<div class="ui-page-inner">
<div class="ui-home-brand"><img class="ui-home-mark" src="/mark.svg" width="22" height="22" alt="" decoding="sync"><b>FormStarter</b><small>by nodemode.ai</small></div>
<h1 class="ui-h1 ui-home-greet">Hello</h1>
<p class="ui-lede"></p>
<section class="ui-hero">
<div class="ui-hero-text"><h2 class="ui-hero-title">Your notes <span class="ui-caps ui-hero-meta"></span></h2>
<p class="ui-hero-lede">Write a note here, from the command palette, from the command line or through an agent in the dock. The engine keeps every note and every change, so undo and redo work whoever made it.</p></div>
<div class="ui-hero-acts">
<button class="ui-btn ui-btn-primary ui-btn-wide" type="button" data-cmd="note.new">${icon('add')}<span>New Note</span></button>
<button class="ui-btn ui-btn-wide" type="button" data-cmd="view.notes">${icon('note')}<span>Open Notes</span></button>
<button class="ui-btn ui-btn-wide" type="button" data-cmd="dock.toggle">${icon('terminal')}<span>Ask an Agent</span></button>
<button class="ui-link-row" type="button" data-cmd="view.help"><span>How FormStarter works</span>${icon('next')}</button>
</div>
</section>
<h2 class="ui-h2">Today</h2>
<div class="ui-stats">
<div class="ui-stat"><span class="ui-caps">Notes</span><b data-stat="notes">0</b><small data-stat="notes-note">Nothing written yet.</small></div>
<div class="ui-stat"><span class="ui-caps">Revision</span><b data-stat="revision">0</b><small>Every change is one revision; undo walks back through them.</small></div>
<div class="ui-stat"><span class="ui-caps">Engine</span><b data-stat="engine">Starting</b><small>Runs on this computer only, on 127.0.0.1.</small></div>
<div class="ui-stat"><span class="ui-caps">Commands</span><b data-stat="commands">0</b><small>The same list in the palette, the command line and for agents.</small></div>
</div>
<div class="ui-section-head"><h2 class="ui-h2">Recent notes</h2><button class="ui-btn" type="button" data-cmd="view.notes">See all</button></div>
<div class="ui-cards" data-part="recent"></div>
<div class="ui-empty" data-part="recent-empty">No notes yet. New Note writes the first one.</div>
</div>`;

const CARD = '<article class="ui-card ui-recent"><span class="ui-caps ui-recent-n"></span><p class="ui-recent-text"></p></article>';

addLink({ id: 'new-note', group: 'create', label: 'New Note', icon: 'add', cmd: 'note.new' });
addLink({ id: 'ask-agent', group: 'create', label: 'Ask an Agent', icon: 'terminal', cmd: 'dock.toggle' });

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
    docStore.onChange(({ doc, changed }) => {
      const n = doc.notes.length;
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
