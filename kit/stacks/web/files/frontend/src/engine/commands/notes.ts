import { Refusal } from '../refusal';
import type { Work } from '../registry';

export const notes: Record<string, Work> = {
  'note.add': (doc, params) => {
    const text = String(params.text).trim();
    if (!text) throw new Refusal(422, 'A note needs some text.');
    const note = { id: `n${doc.next}`, text };
    doc.next += 1;
    doc.notes.push(note);
    return { note };
  },
  'note.remove': (doc, params) => {
    const at = doc.notes.findIndex((n) => n.id === params.id);
    if (at < 0) throw new Refusal(422, `There is no note ${String(params.id)}.`);
    doc.notes.splice(at, 1);
    return { removed: params.id };
  },
  'note.clear': (doc) => ({ removed: doc.notes.splice(0).length }),
};
