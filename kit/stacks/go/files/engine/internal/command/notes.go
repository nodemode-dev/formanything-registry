package command

import (
	"slices"
	"strings"

	"formstarter-engine/internal/doc"
)

func init() {
	Register(Command{
		Name:     "note.add",
		Title:    "Add Note",
		Summary:  "Add a note with the given text to the end of the list.",
		Params:   []Param{{Name: "text", Type: "string", Summary: "The note's text, one line or several.", MaxLength: 2000}},
		Harmless: true,
		Change: func(draft *doc.Draft, a Args) (any, error) {
			words := strings.TrimSpace(a.Text("text"))
			if words == "" {
				return nil, refuse("A note needs some text.")
			}
			note := doc.Note{ID: draft.NewID(), Text: words}
			draft.Notes = append(draft.Notes, note)
			return map[string]any{"note": note}, nil
		},
	})
	Register(Command{
		Name:     "note.remove",
		Title:    "Remove Note",
		Summary:  "Remove the note with the given id from the list.",
		Params:   []Param{{Name: "id", Type: "string", Summary: "The id of the note, as the document lists it.", MaxLength: 40}},
		Harmless: true,
		Change: func(draft *doc.Draft, a Args) (any, error) {
			id := a.Text("id")
			at := slices.IndexFunc(draft.Notes, func(n doc.Note) bool { return n.ID == id })
			if at < 0 {
				return nil, refuse("There is no note %s.", id)
			}
			draft.Notes = slices.Delete(draft.Notes, at, at+1)
			return map[string]any{"removed": id}, nil
		},
	})
	Register(Command{
		Name:       "note.clear",
		Title:      "Clear Notes",
		Summary:    "Remove every note from the list.",
		Harmless:   true,
		Idempotent: true,
		Change: func(draft *doc.Draft, a Args) (any, error) {
			count := len(draft.Notes)
			draft.Notes = nil
			return map[string]any{"removed": count}, nil
		},
	})
}
