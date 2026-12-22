import { commands } from './commands';
import { scaleChord, zoomIn, zoomOut, zoomReset } from './ui-scale';

commands.add(
  { id: 'view.zoomIn', title: 'Zoom In', summary: 'Make the whole interface larger, one step of 10%. Preferences has the presets and a custom size.', icon: 'zoomIn', group: 'View', section: 2, keys: 'Mod+=', run: () => { void zoomIn(); } },
  { id: 'view.zoomOut', title: 'Zoom Out', summary: 'Make the whole interface smaller, one step of 10%.', icon: 'zoomOut', group: 'View', section: 2, keys: 'Mod+-', run: () => { void zoomOut(); } },
  { id: 'view.actualSize', title: 'Actual Size', summary: 'Show the interface at 100% again.', icon: 'zoomFit', group: 'View', section: 2, keys: 'Mod+0', run: () => { void zoomReset(); } },
);

document.addEventListener('keydown', (e) => {
  if (e.defaultPrevented || !scaleChord(e)) return;
  e.preventDefault();
}, true);
