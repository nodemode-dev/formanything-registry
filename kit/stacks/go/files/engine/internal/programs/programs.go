package programs

import (
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"time"

	"formstarter-engine/internal/agentlookup"
	"formstarter-engine/internal/config"
	"formstarter-engine/internal/guard"
	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/terminal"
)

const (
	Contract  = "2.3.1"
	shellWait = 10 * time.Second
	checkWait = 15 * time.Second
	keepFor   = time.Minute
	server    = "formstarter_tab"
	tokenVar  = "FORMSTARTER_TAB_TOKEN"
	urlVar    = "FORMSTARTER_MCP_URL"
	skill     = "formstarter-driving"
	besideDir = ".formstarter-tab"
	quiet     = 800 * time.Millisecond
	typeLimit = 30 * time.Second
)

const tabNote = "You are running in a tab of the agent dock inside FormStarter, the app open on this computer. " +
	"The formstarter_tab MCP server is the engine of that window: its formstarter_* tools act on the notes shown there, and the person sees every change. " +
	"Use the formstarter-driving skill when it is available."

var Kinds = []string{"claude", "codex", "cursor", "antigravity", "grok"}

var override = map[string]string{
	"claude":      "FORMSTARTER_CLAUDE_BIN",
	"codex":       "FORMSTARTER_CODEX_BIN",
	"cursor":      "FORMSTARTER_CURSOR_BIN",
	"antigravity": "FORMSTARTER_ANTIGRAVITY_BIN",
	"grok":        "FORMSTARTER_GROK_BIN",
}

var serverFile = map[string][]string{"antigravity": {".agents", "mcp_config.json"}, "grok": {".mcp.json"}}

type Missing struct{ Said string }

func (m *Missing) Error() string { return m.Said }

type Refused struct{ Said string }

func (r *Refused) Error() string { return r.Said }

type Status struct {
	agentlookup.Status
	SignedIn *bool  `json:"signedIn"`
	Install  string `json:"install"`
	Title    string `json:"title"`
	Note     string `json:"note,omitempty"`
}

type Desk struct {
	tabs    *terminal.Desk
	guard   *guard.Guard
	folder  string
	opening sync.Mutex
	mu      sync.Mutex
	at      time.Time
	kept    map[string]Status
}

func New(tabs *terminal.Desk, g *guard.Guard, folder string) *Desk {
	return &Desk{tabs: tabs, guard: g, folder: folder}
}

func Has(kind string) bool { return slices.Contains(Kinds, kind) }

func title(kind string) string { return agentlookup.Programs[kind].Title }

func mcpURL(port int) string { return fmt.Sprintf("http://127.0.0.1:%d/mcp", port) }

func located(kind string, fresh bool) agentlookup.Found {
	found := agentlookup.Find(kind, agentlookup.Query{OverrideVars: []string{override[kind]}, ShellTimeout: shellWait, Fresh: fresh})
	return agentlookup.Check(found, agentlookup.ChildEnv(agentlookup.Child{Path: found.Path, ShellTimeout: shellWait}), checkWait, fresh, "")
}

func usable(kind string) (agentlookup.Found, error) {
	found := located(kind, false)
	if found.State != "runs" {
		found = located(kind, true)
	}
	if found.State != "runs" || found.Path == "" {
		return found, &Missing{agentlookup.Sentence(found, agentlookup.Install(kind, ""), "")}
	}
	return found, nil
}

func signedIn(kind, path string) *bool {
	yes, no := true, false
	ask := func(words ...string) (agentlookup.Result, error) {
		return agentlookup.Run(append([]string{path}, words...), agentlookup.ChildEnv(agentlookup.Child{Path: path, ShellTimeout: shellWait}), checkWait, "")
	}
	switch kind {
	case "claude":
		if os.Getenv("ANTHROPIC_API_KEY") != "" || os.Getenv("CLAUDE_CODE_OAUTH_TOKEN") != "" {
			return &yes
		}
		res, err := ask("auth", "status")
		var said struct {
			LoggedIn *bool `json:"loggedIn"`
		}
		if err != nil || json.Unmarshal([]byte(res.Stdout), &said) != nil {
			return nil
		}
		return said.LoggedIn
	case "codex":
		res, err := ask("login", "status")
		if err != nil {
			return nil
		}
		text := strings.ToLower(res.Stdout + "\n" + res.Stderr)
		if strings.Contains(text, "not logged in") {
			return &no
		}
		if res.Code == 0 && strings.Contains(text, "logged in") {
			return &yes
		}
	}
	return nil
}

func brief(found agentlookup.Found) string {
	if found.State == "broken" {
		return found.Title + " is at " + agentlookup.Short(found.Path, "") + " but does not start: " + found.Error + "."
	}
	return found.Title + " was not found on this computer. FormStarter looked on its own PATH, in the usual install folders and on your shell's PATH; " +
		"for a copy kept elsewhere, start FormStarter with " + override[found.Program] + " set to its path."
}

func (d *Desk) Report(fresh bool) map[string]Status {
	d.mu.Lock()
	defer d.mu.Unlock()
	if !fresh && d.kept != nil && time.Since(d.at) < keepFor {
		return d.kept
	}
	out := map[string]Status{}
	for _, kind := range Kinds {
		found := located(kind, fresh)
		install := agentlookup.Install(kind, "")
		s := Status{Status: agentlookup.Answer(found, install, ""), Install: install, Title: found.Title}
		if found.State == "runs" {
			s.SignedIn = signedIn(kind, found.Path)
		} else {
			s.Note = brief(found)
		}
		out[kind] = s
	}
	d.kept, d.at = out, time.Now()
	return out
}

func (d *Desk) forget() {
	agentlookup.Forget()
	d.mu.Lock()
	defer d.mu.Unlock()
	d.kept = nil
}

func tomlText(value string) string {
	if !strings.ContainsAny(value, "'\n") {
		return "'" + value + "'"
	}
	return jsonx.Text(value)
}

func codexArgs(port int, note bool) []string {
	args := []string{"-c", "mcp_servers." + server + ".url=" + tomlText(mcpURL(port)),
		"-c", "mcp_servers." + server + ".env_http_headers={" + tomlText(guard.Header) + "=" + tomlText(tokenVar) + "}"}
	if note {
		args = append(args, "-c", "developer_instructions="+tomlText(tabNote))
	}
	return args
}

type start struct {
	path   string
	before []string
	after  []string
	port   int
	note   string
	folder string
	env    []string
	files  *files
}

func (s start) claude() ([]string, error) {
	config := jsonx.Pretty(map[string]any{"mcpServers": map[string]any{server: map[string]any{"type": "http", "url": mcpURL(s.port), "headers": map[string]string{guard.Header: "${" + tokenVar + "}"}}}}) + "\n"
	words := func(mcp string, how ...string) []string {
		out := append(append([]string{s.path}, s.before...), "--mcp-config", mcp, "--allowedTools", "mcp__"+server)
		return append(append(out, how...), s.after...)
	}
	mcp, err := s.files.keep(".json", config)
	if err != nil {
		return nil, err
	}
	argv, err := agentlookup.StartArgv(words(mcp, "--append-system-prompt", s.note), s.env, "")
	if !errors.Is(err, agentlookup.ErrUnsafeArg) {
		return argv, err
	}
	note, err := s.files.keep(".txt", s.note)
	if err != nil {
		return nil, err
	}
	argv, err = agentlookup.StartArgv(words(mcp, "--append-system-prompt-file", note), s.env, "")
	if !errors.Is(err, agentlookup.ErrUnsafeArg) {
		return argv, err
	}
	if mcp, err = s.files.beside(s.folder, ".json", config); err != nil {
		return nil, err
	}
	if note, err = s.files.beside(s.folder, ".txt", s.note); err != nil {
		return nil, err
	}
	return agentlookup.StartArgv(words(mcp, "--append-system-prompt-file", note), s.env, "")
}

func asTyped(prompt string) string {
	return "\x1b[200~" + strings.ReplaceAll(strings.ReplaceAll(prompt, "\r\n", "\n"), "\r", "\n") + "\x1b[201~\r"
}

func typeWhenReady(s *terminal.Session, prompt string) {
	began := time.Now()
	seen, still := -1, began
	for time.Since(began) < typeLimit {
		total, alive := s.Heard()
		if !alive {
			return
		}
		if total != seen {
			seen, still = total, time.Now()
		} else if seen > 0 && time.Since(still) >= quiet {
			s.Type(asTyped(prompt))
			return
		}
		time.Sleep(100 * time.Millisecond)
	}
}

type Wanted struct {
	Kind   string
	Cols   int
	Rows   int
	Prompt string
	Resume string
}

func (d *Desk) Open(w Wanted) (terminal.Record, error) {
	d.opening.Lock()
	defer d.opening.Unlock()
	if w.Kind == "claude" && w.Prompt != "" && w.Resume == "" {
		if running := d.tabs.First(func(r terminal.Record) bool { return r.Kind == "claude" && r.Alive }); running != nil {
			running.Type(asTyped(w.Prompt))
			return running.Record(), nil
		}
	}
	found, err := usable(w.Kind)
	if err != nil {
		return terminal.Record{}, err
	}
	folder, own, port := terminal.WorkFolder(), "", d.tabs.Port()
	if w.Kind == "cursor" || serverFile[w.Kind] != nil {
		if own, err = d.tabFolder(w.Kind); err != nil {
			return terminal.Record{}, err
		}
		folder = own
	}
	token := d.guard.Issue(w.Kind, "/mcp")
	held := &files{folder: filepath.Join(d.folder, "agent-tabs", "files")}
	undo := []func(){func() { d.guard.Revoke(token) }, held.drop}
	giveUp := func(err error) (terminal.Record, error) {
		for _, step := range undo {
			step()
		}
		var unsafe *agentlookup.CommandLineRefused
		if errors.As(err, &unsafe) {
			return terminal.Record{}, &Refused{unsafe.Error()}
		}
		return terminal.Record{}, err
	}
	env := agentlookup.ChildEnv(agentlookup.Child{Path: found.Path, Base: d.tabs.Env(), Extra: []string{tokenVar + "=" + token, urlVar + "=" + mcpURL(port)}, ShellTimeout: shellWait})
	var argv, again []string
	typed := ""
	switch w.Kind {
	case "claude":
		s := start{path: found.Path, port: port, note: tabNote, folder: folder, env: env, files: held}
		if w.Resume != "" {
			s.after = []string{"--resume", w.Resume}
		}
		if again, err = s.claude(); err != nil {
			return giveUp(err)
		}
		argv = again
		if w.Prompt != "" {
			s.after = append(s.after, "--", w.Prompt)
			argv, err = s.claude()
			if errors.Is(err, agentlookup.ErrUnsafeArg) {
				argv, err, typed = again, nil, w.Prompt
			}
		}
	case "codex":
		argv, err = agentlookup.StartArgv(append([]string{found.Path}, codexArgs(port, true)...), env, "")
		if errors.Is(err, agentlookup.ErrUnsafeArg) {
			argv, err = agentlookup.StartArgv(append([]string{found.Path}, codexArgs(port, false)...), env, "")
		}
		again = argv
	default:
		argv, err = agentlookup.StartArgv([]string{found.Path}, env, "")
		again = argv
	}
	if err != nil {
		return giveUp(err)
	}
	if own != "" {
		if err := writeGuide(w.Kind, own); err != nil {
			return giveUp(err)
		}
	}
	if w.Kind == "cursor" {
		if err := writeCursor(own); err != nil {
			return giveUp(err)
		}
	}
	if serverFile[w.Kind] != nil {
		undo = append(undo, func() { removeServer(w.Kind, own, token) })
		if err := addServer(w.Kind, own, port, token); err != nil {
			return giveUp(err)
		}
	}
	s, err := d.tabs.Open(terminal.Opening{Title: found.Title, Kind: w.Kind, Folder: folder, Cols: w.Cols, Rows: w.Rows, Argv: argv, Again: again, Env: env, OnClose: undo})
	if err != nil {
		return giveUp(err)
	}
	if typed != "" {
		go typeWhenReady(s, typed)
	}
	return s.Record(), nil
}

func (d *Desk) Install(kind string, cols, rows int) (terminal.Record, string, error) {
	line := agentlookup.Install(kind, "")
	argv := agentlookup.InstallArgv(kind, d.tabs.Env(), "")
	if len(argv) == 0 {
		return terminal.Record{}, "", &Missing{"FormStarter has no install command for " + title(kind) + " on this computer."}
	}
	d.opening.Lock()
	defer d.opening.Unlock()
	name := "Install " + title(kind)
	if running := d.tabs.First(func(r terminal.Record) bool { return r.Kind == terminal.Shell && r.Alive && r.Title == name }); running != nil {
		return running.Record(), line, nil
	}
	home, err := os.UserHomeDir()
	if err != nil {
		return terminal.Record{}, "", err
	}
	s, err := d.tabs.Open(terminal.Opening{Title: name, Folder: home, Cols: cols, Rows: rows, Argv: argv})
	if err != nil {
		return terminal.Record{}, "", err
	}
	go func() {
		for {
			if _, alive := s.Heard(); !alive {
				d.forget()
				return
			}
			time.Sleep(time.Second)
		}
	}()
	return s.Record(), line, nil
}

func (d *Desk) tabFolder(kind string) (string, error) {
	folder := filepath.Join(d.folder, "agent-tabs", kind)
	if err := os.MkdirAll(folder, 0o700); err != nil {
		return "", err
	}
	return folder, os.Chmod(folder, 0o700)
}

func skillFiles() fs.FS {
	all := config.SkillFiles()
	if all == nil {
		return nil
	}
	sub, err := fs.Sub(all, skill)
	if err != nil {
		return nil
	}
	if _, err := fs.Stat(sub, "SKILL.md"); err != nil {
		return nil
	}
	return sub
}
