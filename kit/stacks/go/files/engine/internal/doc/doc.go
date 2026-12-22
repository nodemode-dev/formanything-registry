package doc

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"sync"

	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/userfile"
)

const (
	fileName    = "notes.json"
	historyName = "history.json"
	format      = "formstarter-notes"
	kept        = 200
)

type Note struct {
	ID   string `json:"id"`
	Text string `json:"text"`
}

type Snapshot struct {
	Notes    []Note `json:"notes"`
	Revision int    `json:"revision"`
}

type Moved struct {
	Revision int      `json:"revision"`
	Labels   []string `json:"labels"`
	Label    string   `json:"label"`
}

type step struct {
	label         string
	before, after []Note
}

func (s step) MarshalJSON() ([]byte, error) {
	return json.Marshal([]any{s.label, list(s.before), list(s.after)})
}

func (s *step) UnmarshalJSON(raw []byte) error {
	var parts []json.RawMessage
	if err := json.Unmarshal(raw, &parts); err != nil {
		return err
	}
	if len(parts) != 3 {
		return errors.New("a history step has three parts")
	}
	for i, into := range []any{&s.label, &s.before, &s.after} {
		if err := json.Unmarshal(parts[i], into); err != nil {
			return err
		}
	}
	return nil
}

type saved struct {
	Format   string `json:"format"`
	Version  int    `json:"version"`
	Revision int    `json:"revision"`
	Next     int    `json:"next"`
	Notes    []Note `json:"notes"`
}

type past struct {
	Revision int    `json:"revision"`
	Undo     []step `json:"undo"`
	Redo     []step `json:"redo"`
}

type state struct {
	notes    []Note
	revision int
	next     int
	undo     []step
	redo     []step
}

type Document struct {
	mu       sync.Mutex
	folder   string
	onChange func(revision int)
	state
}

func Open(folder string, onChange func(revision int)) *Document {
	d := &Document{folder: folder, onChange: onChange, state: state{next: 1}}
	d.load()
	return d
}

func list(notes []Note) []Note {
	if notes == nil {
		return []Note{}
	}
	return notes
}

func (d *Document) load() {
	raw, err := os.ReadFile(filepath.Join(d.folder, fileName))
	if err != nil {
		return
	}
	var held saved
	if json.Unmarshal(raw, &held) != nil || held.Format != format {
		return
	}
	d.notes, d.revision, d.next = held.Notes, held.Revision, max(held.Next, 1)
	raw, err = os.ReadFile(filepath.Join(d.folder, historyName))
	if err != nil {
		return
	}
	var steps past
	if json.Unmarshal(raw, &steps) == nil && steps.Revision == d.revision {
		d.undo, d.redo = steps.Undo, steps.Redo
	}
}

func (d *Document) save() error {
	if err := os.MkdirAll(d.folder, 0o755); err != nil {
		return err
	}
	body := saved{Format: format, Version: 1, Revision: d.revision, Next: d.next, Notes: list(d.notes)}
	if err := userfile.Write(filepath.Join(d.folder, fileName), []byte(jsonx.Pretty(body)+"\n")); err != nil {
		return err
	}
	steps := past{Revision: d.revision, Undo: append([]step{}, d.undo...), Redo: append([]step{}, d.redo...)}
	return userfile.Write(filepath.Join(d.folder, historyName), []byte(jsonx.Text(steps)+"\n"))
}

type Draft struct {
	Notes []Note
	next  int
}

func (w *Draft) NewID() string {
	id := fmt.Sprintf("n%d", w.next)
	w.next++
	return id
}

func (d *Document) commit(before state) error {
	d.revision++
	if err := d.save(); err != nil {
		d.state = before
		return fmt.Errorf("the notes could not be saved: %w", err)
	}
	if d.onChange != nil {
		d.onChange(d.revision)
	}
	return nil
}

func (d *Document) held() state {
	now := d.state
	now.undo, now.redo = slices.Clone(d.undo), slices.Clone(d.redo)
	return now
}

func (d *Document) Change(label string, work func(*Draft) (any, error)) (any, int, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	draft := &Draft{Notes: slices.Clone(d.notes), next: d.next}
	result, err := work(draft)
	if err != nil {
		return nil, d.revision, err
	}
	if slices.Equal(draft.Notes, d.notes) {
		return result, d.revision, nil
	}
	before := d.held()
	d.undo = append(d.undo, step{label, d.notes, slices.Clone(draft.Notes)})
	if over := len(d.undo) - kept; over > 0 {
		d.undo = slices.Clone(d.undo[over:])
	}
	d.redo, d.notes, d.next = nil, draft.Notes, draft.next
	if err := d.commit(before); err != nil {
		return nil, d.revision, err
	}
	return result, d.revision, nil
}

func (d *Document) Read(work func(Snapshot) (any, error)) (any, int, error) {
	now := d.Snapshot()
	result, err := work(now)
	return result, now.Revision, err
}

func (d *Document) Snapshot() Snapshot {
	d.mu.Lock()
	defer d.mu.Unlock()
	return Snapshot{Notes: append([]Note{}, d.notes...), Revision: d.revision}
}

func labels(steps []step) []string {
	out := []string{}
	for i := len(steps) - 1; i >= 0; i-- {
		out = append(out, steps[i].label)
	}
	return out
}

func (d *Document) History() map[string][]string {
	d.mu.Lock()
	defer d.mu.Unlock()
	return map[string][]string{"undo": labels(d.undo), "redo": labels(d.redo)}
}

func (d *Document) Undo(steps int) (Moved, error) {
	return d.move(steps, &d.undo, &d.redo, func(s step) []Note { return s.before })
}

func (d *Document) Redo(steps int) (Moved, error) {
	return d.move(steps, &d.redo, &d.undo, func(s step) []Note { return s.after })
}

func (d *Document) move(steps int, from, to *[]step, pick func(step) []Note) (Moved, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	before := d.held()
	done := []string{}
	for range max(1, steps) {
		if len(*from) == 0 {
			break
		}
		last := (*from)[len(*from)-1]
		*from = (*from)[:len(*from)-1]
		*to = append(*to, last)
		d.notes = slices.Clone(pick(last))
		done = append(done, last.label)
	}
	if len(done) == 0 {
		return Moved{Revision: d.revision, Labels: done}, nil
	}
	if err := d.commit(before); err != nil {
		return Moved{}, err
	}
	return Moved{Revision: d.revision, Labels: done, Label: done[len(done)-1]}, nil
}
