package command

import (
	"errors"
	"fmt"
	"math"
	"slices"
	"strings"
	"unicode/utf8"

	"formstarter-engine/internal/doc"
)

type Param struct {
	Name      string
	Type      string
	Summary   string
	Optional  bool
	MaxLength int
}

type Args map[string]any

func (a Args) Text(name string) string {
	text, _ := a[name].(string)
	return text
}

type Command struct {
	Name       string
	Title      string
	Summary    string
	Params     []Param
	ReadOnly   bool
	WindowOnly bool
	Harmless   bool
	Idempotent bool
	Change     func(*doc.Draft, Args) (any, error)
	Read       func(doc.Snapshot, Args) (any, error)
}

type Entry struct {
	Name       string       `json:"name"`
	Title      string       `json:"title"`
	Summary    string       `json:"summary"`
	Params     []ParamEntry `json:"params"`
	ReadOnly   bool         `json:"readOnly"`
	WindowOnly bool         `json:"windowOnly,omitempty"`
	Tool       string       `json:"tool,omitempty"`
}

type ParamEntry struct {
	Name      string `json:"name"`
	Type      string `json:"type"`
	Summary   string `json:"summary"`
	Required  bool   `json:"required"`
	MaxLength int    `json:"maxLength,omitempty"`
}

type Property struct {
	Type        string `json:"type"`
	Description string `json:"description,omitempty"`
	MaxLength   int    `json:"maxLength,omitempty"`
	Minimum     *int   `json:"minimum,omitempty"`
	Maximum     *int   `json:"maximum,omitempty"`
}

type Schema struct {
	Type       string              `json:"type"`
	Properties map[string]Property `json:"properties"`
	Required   []string            `json:"required,omitzero"`
	Additional bool                `json:"additionalProperties"`
}

type Done struct {
	OK       bool   `json:"ok"`
	Command  string `json:"command"`
	Result   any    `json:"result"`
	Revision int    `json:"revision"`
}

var ErrUnknown = errors.New("unknown command")

type Refusal struct{ Said string }

func (r *Refusal) Error() string { return r.Said }

func refuse(format string, a ...any) error { return &Refusal{fmt.Sprintf(format, a...)} }

var all = map[string]*Command{}

func Register(c Command) {
	if (c.Change == nil) == (c.Read == nil) || c.ReadOnly != (c.Read != nil) || c.Title == "" {
		panic("the command " + c.Name + " is not declared whole")
	}
	all[c.Name] = &c
}

func All() []*Command {
	out := make([]*Command, 0, len(all))
	for _, c := range all {
		out = append(out, c)
	}
	slices.SortFunc(out, func(a, b *Command) int { return strings.Compare(a.Name, b.Name) })
	return out
}

func Find(name string) *Command { return all[strings.TrimSpace(name)] }

func Catalogue(word string) []Entry {
	word = strings.ToLower(word)
	out := []Entry{}
	for _, c := range All() {
		if word == "" || strings.Contains(strings.ToLower(c.Name), word) || strings.Contains(strings.ToLower(c.Title), word) || strings.Contains(strings.ToLower(c.Summary), word) {
			out = append(out, c.Entry())
		}
	}
	return out
}

func (c *Command) Entry() Entry {
	params := []ParamEntry{}
	for _, p := range c.Params {
		params = append(params, ParamEntry{p.Name, p.Type, p.Summary, !p.Optional, p.MaxLength})
	}
	return Entry{Name: c.Name, Title: c.Title, Summary: c.Summary, Params: params, ReadOnly: c.ReadOnly, WindowOnly: c.WindowOnly}
}

func (c *Command) Schema() Schema {
	out := Schema{Type: "object", Properties: map[string]Property{}, Required: []string{}}
	for _, p := range c.Params {
		out.Properties[p.Name] = Property{Type: p.Type, Description: p.Summary, MaxLength: p.MaxLength}
		if !p.Optional {
			out.Required = append(out.Required, p.Name)
		}
	}
	return out
}

func (c *Command) WindowRefusal() string {
	return fmt.Sprintf("%s (%s) runs only from the FormStarter window, so nothing was asked and nothing changed: ask the person to run it there, from the menu or the command palette.", c.Title, c.Name)
}

func Fits(kind string, value any) bool {
	switch kind {
	case "string":
		_, ok := value.(string)
		return ok
	case "boolean":
		_, ok := value.(bool)
		return ok
	case "number":
		_, ok := value.(float64)
		return ok
	case "integer":
		n, ok := value.(float64)
		return ok && n == math.Trunc(n)
	case "object":
		_, ok := value.(map[string]any)
		return ok
	case "array":
		_, ok := value.([]any)
		return ok
	}
	return true
}

func (c *Command) Clean(given map[string]any) (Args, error) {
	extra := []string{}
	for name := range given {
		if !slices.ContainsFunc(c.Params, func(p Param) bool { return p.Name == name }) {
			extra = append(extra, name)
		}
	}
	if len(extra) > 0 {
		slices.Sort(extra)
		return nil, refuse("%s takes no parameter %s.", c.Name, strings.Join(extra, ", "))
	}
	out := Args{}
	for _, p := range c.Params {
		value, ok := given[p.Name]
		if !ok {
			if !p.Optional {
				return nil, refuse("%s needs %s (%s).", c.Name, p.Name, p.Type)
			}
			continue
		}
		if !Fits(p.Type, value) {
			return nil, refuse("%s of %s is a %s.", p.Name, c.Name, p.Type)
		}
		if text, ok := value.(string); ok && p.MaxLength > 0 && utf8.RuneCountInString(text) > p.MaxLength {
			return nil, refuse("%s of %s is at most %d characters.", p.Name, c.Name, p.MaxLength)
		}
		out[p.Name] = value
	}
	return out, nil
}

func Run(document *doc.Document, name string, given map[string]any) (Done, error) {
	c := Find(name)
	if c == nil {
		return Done{}, fmt.Errorf("%w: There is no command %s. The catalogue lists every command.", ErrUnknown, name)
	}
	args, err := c.Clean(given)
	if err != nil {
		return Done{}, err
	}
	var result any
	var revision int
	if c.ReadOnly {
		result, revision, err = document.Read(func(now doc.Snapshot) (any, error) { return c.Read(now, args) })
	} else {
		result, revision, err = document.Change(c.Title, func(draft *doc.Draft) (any, error) { return c.Change(draft, args) })
	}
	if err != nil {
		return Done{}, err
	}
	return Done{true, c.Name, result, revision}, nil
}

func Said(err error) string { return strings.TrimPrefix(err.Error(), ErrUnknown.Error()+": ") }
