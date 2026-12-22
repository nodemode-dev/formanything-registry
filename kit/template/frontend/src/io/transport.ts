export type Socket = Pick<WebSocket, 'addEventListener' | 'close' | 'send' | 'readyState'> & { binaryType: BinaryType };

export const DOCK = true;
export const ENGINE_PLACE = 'Runs on this computer only, on 127.0.0.1.';
export const ENGINE_HELP = 'One program on this computer, listening on 127.0.0.1 only, owns every note and every change. Nothing is sent anywhere, and there is no account.';
export const AGENTS_HELP = 'Claude Code, Codex, Cursor, Antigravity and Grok reach FormStarter through its MCP server: in the agent dock, or from a terminal with ./formstarter claude (or codex, cursor, antigravity, grok).';

export const request = (path: string, init: RequestInit): Promise<Response> => fetch(path, init);

export const openSocket = (url: string): Socket => new WebSocket(url);
