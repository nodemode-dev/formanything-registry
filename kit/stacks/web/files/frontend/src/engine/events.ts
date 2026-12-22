export type EngineEvent = { type: string } & Record<string, unknown>;

const listeners = new Set<(event: EngineEvent) => void>();

export function subscribe(fn: (event: EngineEvent) => void): () => void {
  listeners.add(fn);
  return () => { listeners.delete(fn); };
}

export function publish(event: EngineEvent): void {
  for (const fn of [...listeners]) fn(event);
}
