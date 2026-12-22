package keys

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"unicode"
	"unicode/utf8"

	"formstarter-engine/internal/config"
	"formstarter-engine/internal/formsecrets"
	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/userfile"
)

const (
	indexName = "keys.json"
	adopted   = ".adopted"
	valueMax  = 8000
)

type Kind struct {
	ID    string
	Title string
	Note  string
	URL   string
	Env   []string
}

var Known = []Kind{}

type Row struct {
	ID     string `json:"id"`
	Title  string `json:"title"`
	Note   string `json:"note"`
	URL    string `json:"url"`
	Set    bool   `json:"set"`
	Last4  string `json:"last4"`
	Source any    `json:"source"`
}

type Report struct {
	Store string `json:"store"`
	Keys  []Row  `json:"keys"`
}

type mark struct {
	Last4 string `json:"last4"`
}

var (
	ErrUnknown = errors.New("FormStarter keeps no key of that name.")
	ErrShape   = fmt.Errorf("A key is one line of text, %d characters at most.", valueMax)
	ErrEnv     = errors.New("This key is set in the environment, so it is changed there.")
	ErrNotKept = errors.New("Nothing was changed: the key could not be kept.")
)

type Ring struct {
	mu     sync.Mutex
	folder string
	open   *formsecrets.Store
	held   map[string]string
	asked  bool
}

func New(folder string) *Ring { return &Ring{folder: folder, held: map[string]string{}} }

func find(id string) (Kind, bool) {
	for _, k := range Known {
		if k.ID == id {
			return k, true
		}
	}
	return Kind{}, false
}

func fromEnv(k Kind) string {
	for _, name := range k.Env {
		if value := strings.TrimSpace(os.Getenv(name)); value != "" {
			return value
		}
	}
	return ""
}

func last4(value string) string {
	if r := []rune(value); len(r) >= 8 {
		return string(r[len(r)-4:])
	}
	return ""
}

func (r *Ring) index() (names map[string]mark, marked bool) {
	names = map[string]mark{}
	held := map[string]json.RawMessage{}
	raw, err := os.ReadFile(filepath.Join(r.folder, indexName))
	if err != nil || json.Unmarshal(raw, &held) != nil {
		return names, false
	}
	for name, entry := range held {
		var one *mark
		if name == adopted {
			marked = string(entry) == "true"
		} else if json.Unmarshal(entry, &one) == nil && one != nil {
			names[name] = *one
		}
	}
	return names, marked
}

func (r *Ring) writeIndex(names map[string]mark, marked bool) error {
	out := map[string]any{}
	for name, entry := range names {
		out[name] = entry
	}
	if marked {
		out[adopted] = true
	}
	return userfile.Write(filepath.Join(r.folder, indexName), []byte(jsonx.Pretty(out)+"\n"))
}

func (r *Ring) adopt() {
	names, marked := r.index()
	if r.asked || marked {
		return
	}
	r.asked = true
	store, err := r.store()
	if err != nil {
		return
	}
	kept, err := store.Names()
	if err != nil {
		return
	}
	for _, name := range kept {
		if _, listed := names[name]; !listed {
			names[name] = mark{}
		}
	}
	_ = r.writeIndex(names, store.Mode() != "file" || formsecrets.Expected() == "file")
}

func (r *Ring) store() (*formsecrets.Store, error) {
	if r.open == nil {
		made, err := formsecrets.New(config.AppID, r.folder, nil, "")
		if err != nil {
			return nil, err
		}
		r.open = made
	}
	return r.open, nil
}

func (r *Ring) Report() Report {
	r.mu.Lock()
	defer r.mu.Unlock()
	if len(Known) > 0 {
		r.adopt()
	}
	names, _ := r.index()
	out := Report{Store: formsecrets.Expected(), Keys: []Row{}}
	if r.open != nil && r.open.Known() != "" {
		out.Store = r.open.Where()["store"]
	}
	for _, k := range Known {
		row := Row{ID: k.ID, Title: k.Title, Note: k.Note, URL: k.URL}
		if value := fromEnv(k); value != "" {
			row.Set, row.Last4, row.Source = true, last4(value), "environment"
		} else if entry, ok := names[k.ID]; ok {
			row.Set, row.Last4, row.Source = true, entry.Last4, "store"
		}
		out.Keys = append(out.Keys, row)
	}
	return out
}

func (r *Ring) Use(id string) (string, error) {
	k, ok := find(id)
	if !ok {
		return "", ErrUnknown
	}
	if value := fromEnv(k); value != "" {
		return value, nil
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	if value, ok := r.held[id]; ok {
		return value, nil
	}
	store, err := r.store()
	if err != nil {
		return "", err
	}
	value, found, err := store.Get(id)
	if err != nil || !found {
		return "", err
	}
	r.held[id] = value
	names, marked := r.index()
	if had, listed := names[id]; !listed || had.Last4 != last4(value) {
		names[id] = mark{last4(value)}
		_ = r.writeIndex(names, marked)
	}
	return value, nil
}

func (r *Ring) Keep(id, value string) error {
	k, ok := find(id)
	if !ok {
		return ErrUnknown
	}
	if fromEnv(k) != "" {
		return ErrEnv
	}
	value = strings.TrimSpace(value)
	if value == "" || utf8.RuneCountInString(value) > valueMax || strings.ContainsFunc(value, func(c rune) bool { return !unicode.IsPrint(c) }) {
		return ErrShape
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	store, err := r.store()
	if err != nil {
		return ErrNotKept
	}
	if store.Set(id, value) != nil {
		return ErrNotKept
	}
	if back, found, err := store.Get(id); err != nil || !found || back != value {
		return ErrNotKept
	}
	names, marked := r.index()
	names[id] = mark{last4(value)}
	if r.writeIndex(names, marked) != nil {
		return ErrNotKept
	}
	r.held[id] = value
	return nil
}

func (r *Ring) Forget(id string) error {
	k, ok := find(id)
	if !ok {
		return ErrUnknown
	}
	if fromEnv(k) != "" {
		return ErrEnv
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	store, err := r.store()
	if err != nil {
		return err
	}
	if err := store.Delete(id); err != nil {
		return err
	}
	delete(r.held, id)
	names, marked := r.index()
	if _, ok := names[id]; !ok {
		return nil
	}
	delete(names, id)
	return r.writeIndex(names, marked)
}
