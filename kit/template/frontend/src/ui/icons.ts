const s = (body: string): string => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;

export const ICONS: Record<string, string> = {
  menu: s('<path d="M4 7h16M4 12h16M4 17h16"/>'),
  search: s('<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5 5"/>'),
  command: s('<rect x="3.5" y="5" width="17" height="14" rx="2"/><path d="M7.5 10l2.5 2-2.5 2M12 14h4.5"/>'),
  undo: s('<path d="M9 5L4 10l5 5"/><path d="M4 10h10.5a5.5 5.5 0 0 1 0 11H11"/>'),
  redo: s('<path d="M15 5l5 5-5 5"/><path d="M20 10H9.5a5.5 5.5 0 0 0 0 11H13"/>'),
  add: s('<path d="M12 5v14M5 12h14"/>'),
  delete: s('<path d="M5 7h14M10 7V4.5h4V7M7 7l.8 12.5h8.4L17 7M10.5 11v5M13.5 11v5"/>'),
  clear: s('<path d="M4.4 14.6l9.9-9.9a2 2 0 0 1 2.8 0l3.2 3.2a2 2 0 0 1 0 2.8L12.4 18.6 7 20l-2.6-2.6a2 2 0 0 1 0-2.8z"/><path d="M7 20h13"/><path d="M9.2 9.8l6 6"/>'),
  close: s('<path d="M6 6l12 12M18 6L6 18"/>'),
  note: s('<path d="M6 3.5h8.5L19 8v12.5H6z"/><path d="M14 3.5V8.5h5"/><path d="M9 12.5h7M9 16h5"/>'),
  sun: s('<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/>'),
  moon: s('<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>'),
  terminal: s('<rect x="3" y="4.5" width="18" height="15" rx="2"/><path d="M7 9.5l3 2.5-3 2.5M12.5 15h4.5"/>'),
  info: s('<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5"/><path d="M12 7.6v.01"/>'),
  zoomIn: s('<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5 5M8 10.5h5M10.5 8v5"/>'),
  zoomOut: s('<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5 5M8 10.5h5"/>'),
  zoomFit: s('<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/><rect x="8.5" y="8.5" width="7" height="7" rx="1"/>'),
  home: s('<path d="M4 11l8-6.5 8 6.5"/><path d="M6 9.5V20h12V9.5"/><path d="M10 20v-5.5h4V20"/>'),
  help: s('<circle cx="12" cy="12" r="9"/><path d="M9.6 9.4a2.5 2.5 0 0 1 4.8.9c0 1.7-2.4 2.2-2.4 3.7"/><path d="M12 17.2v.01"/>'),
  next: s('<path d="M10 7l5 5-5 5"/>'),
  prefs: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M19.14 12.94c.04-.31.06-.63.06-.94 0-.31-.02-.63-.06-.94l2.03-1.58c.18-.14.23-.41.12-.61l-1.92-3.32c-.12-.22-.37-.29-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54c-.04-.24-.24-.41-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96c-.22-.08-.47 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.04.31-.06.63-.06.94s.02.63.06.94l-2.03 1.58c-.18.14-.23.41-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61l-2.01-1.58zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6s1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6z"/></svg>',
  check: s('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
  down: s('<path d="M7 10l5 5 5-5"/>'),
  back: s('<path d="M14 7l-5 5 5 5"/>'),
  chevronLeft: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M15.41 7.41L14 6l-6 6 6 6 1.41-1.41L10.83 12z"/></svg>',
  chevronRight: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M10 6L8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z"/></svg>',
  fold: s('<path d="M11 6l-6 6 6 6M19 6l-6 6 6 6"/>'),
  sidebar: s('<rect x="3.5" y="5" width="17" height="14" rx="2"/><path d="M9.5 5v14"/>'),
  window: s('<rect x="3.5" y="5" width="17" height="14" rx="2"/><path d="M3.5 9h17"/>'),
  agents: s('<rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 4.5V8M9.5 12.5v1.5M14.5 12.5v1.5M2.5 12.5v3M21.5 12.5v3"/>'),
  local: s('<rect x="3.5" y="5" width="17" height="11" rx="2"/><path d="M8.5 20h7M12 16v4"/>'),
  look: s('<path d="M12 3.5a8.5 8.5 0 0 0 0 17c1.4 0 2-.9 2-1.9 0-1.3-1-1.6-1-2.7 0-.9.7-1.5 1.7-1.5h2.1a3.7 3.7 0 0 0 3.7-3.8c0-4-3.8-7.1-8.5-7.1z"/><path d="M7.8 11.2v.01M10.4 7.8v.01M14.6 7.8v.01"/>'),
  key: s('<circle cx="8" cy="15.5" r="4"/><path d="M11 12.5l8-8M15.5 8l3 3"/>'),
  copy: s('<rect x="8.5" y="8.5" width="11" height="11" rx="2"/><path d="M15.5 8.5v-2a2 2 0 0 0-2-2h-7a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h2"/>'),
  capMin: s('<path d="M6 12.5h12"/>'),
  capMax: s('<rect x="6.5" y="6.5" width="11" height="11" rx="1"/>'),
  capRestore: s('<rect x="6" y="9" width="9" height="9" rx="1"/><path d="M9.5 9V6.5h8.5V15H15"/>'),
};

export function icon(name: string): string {
  const svg = ICONS[name] ?? ICONS.info;
  return `<span class="ui-icon" aria-hidden="true">${svg}</span>`;
}
