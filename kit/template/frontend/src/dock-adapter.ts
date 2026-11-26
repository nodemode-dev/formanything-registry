import { onShellMounted } from './app';
import type { DockAdapter, DockAgentStatus, DockChannel, DockChatEvent, DockErrorKind, DockTerminal } from './dock/adapter';
import { Dock } from './dock/dock';
import { ApiError, keyHeaders } from './io/api';
import { chatApi, chatSocket } from './io/chat-api';
import { outsideAgents } from './io/outside-agents';
import { terminalApi, termSocket } from './io/terminal-api';
import { commands } from './ui/commands';
import { el, isMac, setAttr, setClass } from './ui/dom';
import { icon } from './ui/icons';
import { onTheme } from './ui/themes';

type Extra = 'antigravity';

const WORDS = { app: 'FormStarter', noun: 'notes', start: './formstarter' } as const;
const LEAD = "Ask Claude Code about your notes. It works through FormStarter's commands, and every change shows in the window.";

const CODES: Record<string, DockErrorKind> = { refused: 'refused', unreachable: 'unreachable', not_installed: 'notInstalled', old_engine: 'oldEngine', busy: 'busy' };

function socketChannel(socket: WebSocket): DockChannel {
  let data = (_chunk: string | Uint8Array): void => undefined;
  let exit = (): void => undefined;
  let closed = (): void => undefined;
  socket.binaryType = 'arraybuffer';
  socket.addEventListener('message', (msg) => {
    if (typeof msg.data === 'string') { data(msg.data); return; }
    try { if ((JSON.parse(new TextDecoder().decode(msg.data as ArrayBuffer)) as { type?: string }).type === 'exit') exit(); } catch { return; }
  });
  socket.addEventListener('close', () => closed());
  const send = (text: string): void => {
    if (socket.readyState === WebSocket.OPEN) socket.send(text);
    else if (socket.readyState === WebSocket.CONNECTING) socket.addEventListener('open', () => socket.send(text), { once: true });
  };
  return {
    send: (chunk) => send(JSON.stringify({ type: 'input', data: chunk })),
    resize: (cols, rows) => send(JSON.stringify({ type: 'resize', cols, rows })),
    onData: (handler) => { data = handler; },
    onExit: (handler) => { exit = handler; },
    onClose: (handler) => { closed = handler; },
    close: () => socket.close(),
  };
}

function errorKind(err: unknown): DockErrorKind | null {
  if (!(err instanceof ApiError)) return err instanceof TypeError ? 'unreachable' : null;
  const coded = CODES[err.code];
  if (coded) return coded;
  if (err.status === 0 || err.status === 502 || err.status === 503 || err.status === 504) return 'unreachable';
  if (err.status === 401 || err.status === 403) return 'refused';
  if (err.status === 424) return 'notInstalled';
  if (err.status === 409) return 'busy';
  if ((err.status === 404 || err.status === 405) && /^(Not Found|Method Not Allowed)$/i.test(err.message)) return 'oldEngine';
  return null;
}

export function formstarterDock(): DockAdapter<Extra> {
  return {
    words: { app: WORDS.app, noun: WORDS.noun, lead: LEAD, example: 'add a note that says hello', start: WORDS.start },
    placement: {
      mode: 'own',
      storage: { key: 'formstarter.agentDock' },
      sizes: { minHeight: 120, maxHeightShare: 0.7, defaultHeight: 280, minWidth: 320, maxWidthShare: 0.6, defaultWidth: 440 },
    },
    chordLabel: () => `${isMac ? 'Cmd' : 'Ctrl'}+J`,
    tabs: () => ({ builtin: ['chat', 'shell', 'claude', 'codex', 'cursor', 'antigravity'] }),
    classes: { iconButton: 'ui-icon-btn', button: 'ui-btn', primaryButton: 'ui-btn ui-btn-primary', input: 'ui-input', select: 'ui-input', note: 'ui-note' },
    t: (_key, english) => english.replace(/\{(app|noun|start)\}/g, (_m, name: string) => WORDS[name as keyof typeof WORDS] ?? ''),
    onTheme: (handler) => { onTheme(() => handler()); },
    keyHeaders,
    errors: {
      message: (err) => (err instanceof ApiError ? err.message : null),
      kind: errorKind,
    },
    terminal: {
      list: async () => (await terminalApi.list()) as DockTerminal<Extra>[],
      open: async (kind, o) => {
        if (kind === 'shell') return (await terminalApi.openShell(o.cols, o.rows)) as DockTerminal<Extra>;
        return (await terminalApi.openAgent(kind, { cols: o.cols, rows: o.rows, ...(o.prompt ? { prompt: o.prompt } : {}), ...(o.resume ? { resume: o.resume } : {}) })) as DockTerminal<Extra>;
      },
      restart: (id) => terminalApi.restart(id),
      close: (id) => terminalApi.close(id),
      channel: (id) => socketChannel(termSocket(id)),
    },
    agentStatus: async () => {
      try {
        const { contract: _contract, ...programs } = await terminalApi.status();
        return programs as DockAgentStatus<Extra>;
      } catch {
        return null;
      }
    },
    chat: {
      status: async () => { try { return await chatApi.status(); } catch { return null; } },
      start: (mode, fresh) => chatApi.start(mode ?? 'ask', fresh),
      send: (text) => chatApi.send(text),
      stop: () => chatApi.stop(),
      answer: (id, allow) => chatApi.answer(id, allow),
      modes: ['ask', 'auto-edits', 'plan'],
      subscribe: (handlers) => {
        const socket = chatSocket();
        socket.addEventListener('open', () => handlers.open());
        socket.addEventListener('message', (msg) => { try { handlers.event(JSON.parse(String(msg.data)) as DockChatEvent); } catch { return; } });
        socket.addEventListener('close', () => handlers.close());
        return () => socket.close();
      },
    },
    consent: { subscribe: (add, withdraw) => outsideAgents.subscribe(add, withdraw), answer: (id, choice) => outsideAgents.answer(id, choice) },
    storedChoice: { get: () => outsideAgents.get(), set: (value) => outsideAgents.set(value) },
  };
}

let agentDock: Dock<Extra> | null = null;

export const theAgentDock = (): Dock<Extra> | null => agentDock;

onShellMounted(({ hosts }) => {
  const dock = new Dock(formstarterDock());
  agentDock = dock;
  dock.mount(hosts.root, hosts.status);
  commands.add(
    {
      id: 'dock.toggle',
      title: 'Agent Dock',
      summary: `Show or hide the agent dock (${isMac ? 'Cmd' : 'Ctrl'}+J): a terminal, Claude Code, Codex, Cursor and Antigravity with FormStarter connected. Tabs keep running while it is hidden.`,
      icon: 'terminal',
      group: 'Window',
      run: () => { dock.toggle(); },
    },
    {
      id: 'dock.terminal',
      title: 'New Terminal Tab',
      summary: 'Open a new shell tab in the agent dock.',
      icon: 'terminal',
      group: 'Window',
      run: () => { void dock.newTerminal(); },
    },
  );
  const button = el<HTMLButtonElement>(`<button class="ui-icon-btn" type="button" data-cmd="dock.toggle">${icon('terminal')}</button>`);
  button.title = `Agent Dock · ${isMac ? 'Cmd' : 'Ctrl'}+J`;
  button.setAttribute('aria-label', 'Agent Dock');
  hosts.tools.append(button);
  const paint = (): void => {
    const open = dock.isOpen();
    setClass(button, 'is-on', open);
    setAttr(button, 'aria-pressed', String(open));
  };
  paint();
  new MutationObserver(paint).observe(document.documentElement, { attributes: true, attributeFilter: ['data-ft-dock'] });
});
