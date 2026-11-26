import { onShellMounted } from '../app';
import { live, type LinkState } from '../io/live';
import { VERSION } from '../version';
import { docStore } from './doc-store';
import { q, setAttr, setText } from './dom';
import { onNotice, type Tone } from './notice';

const LINK: Record<LinkState, string> = { idle: 'Starting', connecting: 'Connecting to the engine', open: 'Engine connected', closed: 'Engine not reachable' };
const CLEAR_AFTER_MS = 6000;

onShellMounted(({ hosts }) => {
  const bar = hosts.status;
  bar.innerHTML = '<span class="ui-status-link" data-state="idle"><span class="ui-status-dot"></span><span class="ui-status-link-text"></span></span><span class="ui-status-message" role="status" aria-live="polite"></span><span class="ui-status-rev"></span><span class="ui-status-version"></span>';
  const link = q(bar, '.ui-status-link');
  const linkText = q(bar, '.ui-status-link-text');
  const message = q(bar, '.ui-status-message');
  const rev = q(bar, '.ui-status-rev');
  setText(q(bar, '.ui-status-version'), `FormStarter ${VERSION}`);

  const paintLink = (s: LinkState): void => {
    setAttr(link, 'data-state', s);
    setText(linkText, LINK[s]);
  };
  paintLink(live.state);
  live.onState(paintLink);

  docStore.onChange(({ doc }) => setText(rev, `Revision ${doc.revision}`));

  let timer = 0;
  const say = (text: string, tone: Tone): void => {
    window.clearTimeout(timer);
    setAttr(message, 'data-tone', tone);
    setText(message, text);
    if (tone !== 'error') timer = window.setTimeout(() => setText(message, ''), CLEAR_AFTER_MS);
  };
  onNotice(({ text, tone }) => say(text, tone));
  docStore.onFailure(() => say('The notes could not be read from the engine.', 'error'));
  live.onState((s) => { if (s === 'open' && message.dataset.tone === 'error') setText(message, ''); });
});
