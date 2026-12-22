import { call } from './api';

export interface KeyRecord { id: string; title: string; note: string; url: string; set: boolean; last4: string; source: 'environment' | 'store' | null }
export interface KeyState { store: 'system' | 'file'; keys: KeyRecord[] }

const at = (id: string): string => `/api/keys/${encodeURIComponent(id)}`;

export const keysApi = {
  state: (): Promise<KeyState> => call('GET', '/api/keys'),
  save: (id: string, value: string): Promise<KeyState> => call('PUT', at(id), { value }),
  clear: (id: string): Promise<KeyState> => call('DELETE', at(id)),
};
