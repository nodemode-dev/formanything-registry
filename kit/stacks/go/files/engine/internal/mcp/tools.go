package mcp

import (
	"fmt"
	"slices"
	"strings"
	"unicode/utf8"

	"formstarter-engine/internal/command"
	"formstarter-engine/internal/config"
	"formstarter-engine/internal/consent"
)

const maxText = 60000

const instructions = "FormStarter keeps one document: a list of notes, each with an id and a text, and a revision number that rises with every change. " +
	"Start with formstarter_status, then read the notes with formstarter_get_doc. formstarter_list_commands lists every command with its " +
	"parameters; each also has its own cmd_* tool, and formstarter_execute runs any of them by name. Every change is one undo step: " +
	"formstarter_undo and formstarter_redo take them back and put them back. A change you make from outside the FormStarter window waits " +
	"until the person allows it there; if they decline, say what you wanted to do instead of trying again."

type Hints struct {
	Title       string `json:"title"`
	ReadOnly    bool   `json:"readOnlyHint"`
	Destructive bool   `json:"destructiveHint"`
	Idempotent  bool   `json:"idempotentHint"`
	OpenWorld   bool   `json:"openWorldHint"`
}

type Tool struct {
	Name        string         `json:"name"`
	Title       string         `json:"title"`
	Description string         `json:"description"`
	Input       command.Schema `json:"inputSchema"`
	Hints       Hints          `json:"annotations"`
	run         func(*Server, map[string]any) (any, error)
}

type Result struct {
	Content    []Part         `json:"content"`
	Structured any            `json:"structuredContent"`
	IsError    bool           `json:"isError,omitempty"`
	Kind       string         `json:"resultType,omitempty"`
	Meta       map[string]any `json:"_meta,omitempty"`
}

type Part struct {
	Type string `json:"type"`
	Text string `json:"text"`
}

func object(props map[string]command.Property, required ...string) command.Schema {
	if props == nil {
		props = map[string]command.Property{}
	}
	return command.Schema{Type: "object", Properties: props, Required: required}
}

func steps() command.Schema {
	low, high := 1, 200
	return object(map[string]command.Property{"steps": {Type: "integer", Minimum: &low, Maximum: &high, Description: "How many steps; 1 when omitted."}})
}

func stepsOf(a map[string]any) int {
	if n, ok := a["steps"].(float64); ok {
		return int(n)
	}
	return 1
}

func toolName(name string) string {
	return "cmd_" + strings.NewReplacer(".", "_", "-", "_").Replace(name)
}

var fixed = []Tool{
	{Name: "formstarter_execute",
		Description: "Run any command by name with a JSON object of its parameters, for example {command: 'note.add', params: {text: 'Buy milk'}}. formstarter_list_commands gives the names and parameters. Returns {ok, command, result, revision}. Prefer the command's own cmd_* tool, whose hints say what it changes.",
		Input:       object(map[string]command.Property{"command": {Type: "string", MaxLength: 120}, "params": {Type: "object"}}, "command"),
		Hints:       Hints{Title: "Run a command by name", Destructive: true},
		run: func(s *Server, a map[string]any) (any, error) {
			params, _ := a["params"].(map[string]any)
			return s.runCommand(a["command"].(string), params, "formstarter_execute")
		}},
	{Name: "formstarter_get_doc",
		Description: "Read the document: {notes: [{id, text}], revision}. The revision rises by one with every change, undo and redo included.",
		Input:       object(nil),
		Hints:       Hints{Title: "Read the notes", ReadOnly: true, Idempotent: true},
		run:         func(s *Server, _ map[string]any) (any, error) { return s.App.Doc.Snapshot(), nil }},
	{Name: "formstarter_list_commands",
		Description: "List the command catalogue: each command's name, title, one-sentence summary, typed parameters, whether it only reads, and the cmd_* tool that runs it. An optional filter keeps the commands whose name, title or summary contains the word.",
		Input:       object(map[string]command.Property{"filter": {Type: "string", MaxLength: 80}}),
		Hints:       Hints{Title: "List the commands", ReadOnly: true, Idempotent: true},
		run: func(_ *Server, a map[string]any) (any, error) {
			word, _ := a["filter"].(string)
			items := command.Catalogue(word)
			for i := range items {
				items[i].Tool = toolName(items[i].Name)
			}
			return map[string]any{"total": len(items), "commands": items}, nil
		}},
	{Name: "formstarter_redo",
		Description: "Redo changes that formstarter_undo took back, one step each. A new change after an undo empties what can be redone. Returns {revision, labels, label}.",
		Input:       steps(),
		Hints:       Hints{Title: "Redo undone changes"},
		run: func(s *Server, a map[string]any) (any, error) {
			n, what := stepsOf(a), "redo the last change that was undone"
			if n > 1 {
				what = fmt.Sprintf("redo the last %d changes that were undone", n)
			}
			if err := s.gate("formstarter_redo", what, nil); err != nil {
				return nil, err
			}
			return s.App.Doc.Redo(n)
		}},
	{Name: "formstarter_status",
		Description: "Read what this FormStarter is: its version, the document's revision and note count, how many commands there are, its data folder, whether the window's engine is running, and the person's standing choice for outside agents (ask, allowed or blocked). Call it first.",
		Input:       object(nil),
		Hints:       Hints{Title: "Read the app's status", ReadOnly: true, Idempotent: true},
		run: func(s *Server, _ map[string]any) (any, error) {
			now, engine := s.App.Doc.Snapshot(), "running"
			if s.Who == Headless {
				engine = "headless"
			}
			return map[string]any{"app": config.AppID, "version": config.Version, "revision": now.Revision, "notes": len(now.Notes), "commands": len(command.All()),
				"data_folder": s.App.Folder, "engine": engine, "outside_agents": s.App.Consent.State().Choice}, nil
		}},
	{Name: "formstarter_undo",
		Description: "Undo the last changes, one step per command. Returns {revision, labels, label}: the new revision and the titles of the commands taken back, newest first. Nothing to undo answers an empty labels list.",
		Input:       steps(),
		Hints:       Hints{Title: "Undo the last changes"},
		run: func(s *Server, a map[string]any) (any, error) {
			n, what := stepsOf(a), "undo the last change"
			if n > 1 {
				what = fmt.Sprintf("undo the last %d changes", n)
			}
			if err := s.gate("formstarter_undo", what, nil); err != nil {
				return nil, err
			}
			return s.App.Doc.Undo(n)
		}},
}

func Tools() []Tool {
	out := slices.Clone(fixed)
	slices.SortFunc(out, func(a, b Tool) int { return strings.Compare(a.Name, b.Name) })
	for i := range out {
		out[i].Title = out[i].Hints.Title
	}
	for _, c := range command.All() {
		note := " Changes the notes; one undo step. An outside agent waits for the person to allow it in the window."
		if c.ReadOnly {
			note = " Only reads."
		}
		out = append(out, Tool{Name: toolName(c.Name), Title: c.Title, Description: c.Summary + note, Input: c.Schema(),
			Hints: Hints{Title: c.Title, ReadOnly: c.ReadOnly, Destructive: !c.ReadOnly && !c.Harmless, Idempotent: c.Idempotent || c.ReadOnly},
			run:   func(s *Server, a map[string]any) (any, error) { return s.runCommand(c.Name, a, toolName(c.Name)) }})
	}
	return out
}

func (s *Server) gate(tool, what string, lines []string) error {
	if _, tab := tabOf(s.Who); tab {
		if s.App.Consent.Standing(tool) == consent.Blocked {
			return &consent.Refused{Said: "The person has blocked agents in FormStarter. Nothing was changed."}
		}
		return nil
	}
	if s.Who != Headless {
		return s.App.Consent.Permit(s.Client, tool, what, lines)
	}
	switch s.App.Consent.Standing(tool) {
	case consent.Allowed:
		return nil
	case consent.Blocked:
		return &consent.Refused{Said: "The person has blocked outside agents in FormStarter. Nothing was changed."}
	}
	return &consent.Refused{Said: "FormStarter is not open, so nobody can allow this change. Ask the person to start the app, then try again; reading works without it."}
}

type windowOnly struct{ said string }

func (w *windowOnly) Error() string { return w.said }

func (s *Server) runCommand(name string, params map[string]any, tool string) (any, error) {
	c := command.Find(name)
	if c == nil {
		return nil, fmt.Errorf("There is no command %s. formstarter_list_commands lists them.", name)
	}
	if c.WindowOnly {
		return nil, &windowOnly{c.WindowRefusal()}
	}
	if !c.ReadOnly {
		clean, err := c.Clean(params)
		if err != nil {
			return nil, err
		}
		names := []string{}
		for _, p := range c.Params {
			names = append(names, p.Name)
		}
		lines := []string{}
		if s.Who == Outside {
			if lines, err = consent.PlainArguments(names, clean); err != nil {
				return nil, err
			}
		}
		if err := s.gate(tool, consent.PlainCommand(c.Title, c.Name), lines); err != nil {
			return nil, err
		}
	}
	return command.Run(s.App.Doc, name, params)
}

func takes(schema command.Schema) string {
	names := []string{}
	for name := range schema.Properties {
		names = append(names, name)
	}
	slices.Sort(names)
	if len(names) == 0 {
		return "This tool takes no arguments."
	}
	words := "This tool takes " + strings.Join(names, ", ") + "."
	if len(schema.Required) > 0 {
		words += " Required: " + strings.Join(schema.Required, ", ") + "."
	}
	return words
}

func misfit(args map[string]any, schema command.Schema) string {
	for _, name := range schema.Required {
		if _, ok := args[name]; !ok {
			return "Missing required argument " + name + "."
		}
	}
	extra := []string{}
	for name := range args {
		if _, ok := schema.Properties[name]; !ok {
			extra = append(extra, name)
		}
	}
	if len(extra) > 0 {
		slices.Sort(extra)
		return "Unknown argument " + strings.Join(extra, ", ") + "."
	}
	for name, value := range args {
		p := schema.Properties[name]
		if !command.Fits(p.Type, value) {
			return "Argument " + name + " must be a " + p.Type + "."
		}
		if text, ok := value.(string); ok && p.MaxLength > 0 && utf8.RuneCountInString(text) > p.MaxLength {
			return fmt.Sprintf("Argument %s is at most %d characters.", name, p.MaxLength)
		}
		n, ok := value.(float64)
		if ok && p.Minimum != nil && n < float64(*p.Minimum) {
			return fmt.Sprintf("Argument %s is at least %d.", name, *p.Minimum)
		}
		if ok && p.Maximum != nil && n > float64(*p.Maximum) {
			return fmt.Sprintf("Argument %s is at most %d.", name, *p.Maximum)
		}
	}
	return ""
}
