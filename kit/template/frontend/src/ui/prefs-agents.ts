import { theAgentDock } from '../dock-adapter';
import { openOutsideAgents } from '../dock-outside';
import { tourAgain, tourShown } from '../dock-tour';
import { commands } from './commands';
import { el, q, setText } from './dom';
import { addPrefsSection, closePrefs } from './prefs';

const LATER = 'The short tour starts the next time you open the agent dock.';
const REST = 'The tour shows once, the first time you open the agent dock.';

function showTourAgain(): boolean {
  const dock = theAgentDock();
  tourAgain();
  if (!dock?.isOpen()) return false;
  closePrefs();
  tourShown();
  void dock.guide();
  return true;
}

commands.add({
  id: 'dock.tourAgain',
  title: 'Show Agent Dock Tour Again',
  summary: 'Start the short tour of the agent dock once more: now when the dock is open, else the next time you open it.',
  icon: 'terminal',
  group: 'Help',
  section: 1,
  run: () => { if (!showTourAgain()) commands.run('dock.toggle'); },
});

addPrefsSection({
  id: 'agents',
  label: 'Agents',
  icon: 'agents',
  mount(body) {
    body.append(el('<div class="ui-prefs-group"><h3 class="ui-prefs-head">Agent dock</h3>' +
      '<div class="ui-prefs-row"><span class="ui-prefs-label">Agent dock tour</span><button class="ui-btn" type="button" data-act="tour">Show agent dock tour again</button></div>' +
      `<p class="ui-note ui-prefs-line" data-part="tour" role="status">${REST}</p></div>`),
    el('<div class="ui-prefs-group"><h3 class="ui-prefs-head">Outside agents</h3>' +
      '<div class="ui-prefs-row"><span class="ui-prefs-label">When an agent outside this window asks to change your notes</span><button class="ui-btn" type="button" data-act="outside">Choose...</button></div>' +
      '<p class="ui-note">Ask me each time, allow every outside agent, or block every agent.</p></div>'));
    q(body, '[data-act="tour"]').addEventListener('click', () => { if (!showTourAgain()) setText(q(body, '[data-part="tour"]'), LATER); });
    q(body, '[data-act="outside"]').addEventListener('click', () => openOutsideAgents());
  },
}, 20);
