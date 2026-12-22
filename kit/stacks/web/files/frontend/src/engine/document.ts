import type { Note, NotesDoc } from '../io/api';
import { publish } from './events';
import { onOtherWindow, readFile, writeFiles } from './host';

export interface Notes { notes: Note[]; next: number }
type Step = [label: string, before: Note[], after: Note[]];
interface State extends Notes { revision: number; undo: Step[]; redo: Step[] }
export interface Stepped { revision: number; labels: string[]; label: string }

const FORMAT = 'formstarter-notes';
const HISTORY = 200;

type Raw = Record<string, unknown>;
const object = (v: unknown): Raw => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Raw) : {});
const count = (v: unknown, least: number): number => (typeof v === 'number' && Number.isSafeInteger(v) && v >= least ? v : least);
const copy = (notes: Note[]): Note[] => notes.map((n) => ({ ...n }));
const same = (a: Note[], b: Note[]): boolean => a.length === b.length && a.every((n, i) => n.id === b[i].id && n.text === b[i].text);

function notesIn(v: unknown): Note[] {
  if (!Array.isArray(v)) return [];
  return v.map(object).flatMap((n) => (typeof n.id === 'string' && typeof n.text === 'string' ? [{ id: n.id, text: n.text }] : []));
}

function stepsIn(v: unknown): Step[] {
  if (!Array.isArray(v)) return [];
  return v.flatMap((s): Step[] => (Array.isArray(s) && typeof s[0] === 'string' ? [[s[0], notesIn(s[1]), notesIn(s[2])]] : []));
}

export class Document {
  private state: State = { notes: [], next: 1, revision: 0, undo: [], redo: [] };
  private line: Promise<unknown> = Promise.resolve();

  constructor() {
    this.line = this.load();
    onOtherWindow('history.json', () => {
      void this.inLine(async () => {
        await this.load();
        publish({ type: 'doc', revision: this.state.revision });
      });
    });
  }

  private async load(): Promise<void> {
    const kept = object(await readFile('notes.json'));
    if (kept.format !== FORMAT) return;
    const steps = object(await readFile('history.json'));
    const revision = count(kept.revision, 0);
    const fits = steps.revision === revision;
    this.state = { notes: notesIn(kept.notes), next: count(kept.next, 1), revision, undo: fits ? stepsIn(steps.undo) : [], redo: fits ? stepsIn(steps.redo) : [] };
  }

  private inLine<T>(work: () => T | Promise<T>): Promise<T> {
    const done = this.line.then(work, work);
    this.line = done.catch(() => undefined);
    return done;
  }

  private async keep(next: State): Promise<void> {
    await writeFiles({
      'notes.json': { format: FORMAT, version: 1, revision: next.revision, next: next.next, notes: next.notes },
      'history.json': { revision: next.revision, undo: next.undo, redo: next.redo },
    });
    this.state = next;
    publish({ type: 'doc', revision: next.revision });
  }

  read(): Promise<NotesDoc> {
    return this.inLine(() => ({ notes: copy(this.state.notes), revision: this.state.revision }));
  }

  history(): Promise<{ undo: string[]; redo: string[] }> {
    const labels = (steps: Step[]): string[] => steps.map((s) => s[0]).reverse();
    return this.inLine(() => ({ undo: labels(this.state.undo), redo: labels(this.state.redo) }));
  }

  change<T>(label: string, work: (doc: Notes) => T): Promise<{ result: T; revision: number }> {
    return this.inLine(async () => {
      const before = this.state;
      const draft: Notes = { notes: copy(before.notes), next: before.next };
      const result = work(draft);
      if (!same(before.notes, draft.notes)) {
        const undo = [...before.undo, [label, before.notes, copy(draft.notes)] as Step].slice(-HISTORY);
        await this.keep({ ...draft, revision: before.revision + 1, undo, redo: [] });
      }
      return { result, revision: this.state.revision };
    });
  }

  step(back: boolean, steps: number): Promise<Stepped> {
    return this.inLine(async () => {
      const undo = [...this.state.undo];
      const redo = [...this.state.redo];
      const [from, to] = back ? [undo, redo] : [redo, undo];
      const labels: string[] = [];
      let notes = this.state.notes;
      while (labels.length < steps) {
        const step = from.pop();
        if (!step) break;
        notes = copy(back ? step[1] : step[2]);
        labels.push(step[0]);
        to.push(step);
      }
      if (labels.length) await this.keep({ notes, next: this.state.next, revision: this.state.revision + 1, undo, redo });
      return { revision: this.state.revision, labels, label: labels[labels.length - 1] ?? '' };
    });
  }
}

export const doc = new Document();
