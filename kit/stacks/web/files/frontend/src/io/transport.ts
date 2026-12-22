import { answer, revision } from '../engine';
import { subscribe } from '../engine/events';

export type Socket = Pick<WebSocket, 'addEventListener' | 'close' | 'send' | 'readyState'> & { binaryType: BinaryType };

export const DOCK = false;

export async function request(path: string, init: RequestInit): Promise<Response> {
  const body = typeof init.body === 'string' ? (JSON.parse(init.body) as Record<string, unknown>) : {};
  const done = await answer(init.method ?? 'GET', path, body);
  return new Response(JSON.stringify(done.body), { status: done.status, headers: { 'Content-Type': 'application/json' } });
}

class EngineSocket extends EventTarget {
  binaryType: BinaryType = 'blob';
  readyState: number = WebSocket.CONNECTING;
  private leave = (): void => undefined;

  constructor(url: string) {
    super();
    if (!/\/api\/live(?:\?|$)/.test(url)) {
      queueMicrotask(() => this.close());
      return;
    }
    void revision().then((now) => {
      if (this.readyState === WebSocket.CLOSED) return;
      this.readyState = WebSocket.OPEN;
      this.leave = subscribe((event) => this.tell(event));
      this.dispatchEvent(new Event('open'));
      this.tell({ type: 'doc', revision: now });
    }, () => this.close());
  }

  private tell(event: unknown): void {
    this.dispatchEvent(new MessageEvent('message', { data: JSON.stringify(event) }));
  }

  send(): void { return; }

  close(): void {
    if (this.readyState === WebSocket.CLOSED) return;
    this.readyState = WebSocket.CLOSED;
    this.leave();
    this.dispatchEvent(new CloseEvent('close'));
  }
}

export const openSocket = (url: string): Socket => new EngineSocket(url) as unknown as Socket;

export const ENGINE_PLACE = 'Runs inside this window.';
export const ENGINE_HELP = 'A part of this window owns every note and every change; no other program runs. The desktop app keeps the notes in its data folder, a page in a browser keeps them in that browser. Nothing is sent anywhere, and there is no account.';
export const AGENTS_HELP = 'Claude Code, Codex, Cursor, Antigravity and Grok reach the desktop app through its MCP server. They read the notes at any time; a change is made by this window, so the app must be open, and it waits for your answer. A page in a browser has no MCP server.';
