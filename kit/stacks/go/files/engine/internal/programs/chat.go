package programs

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"time"

	"formstarter-engine/internal/agentlookup"
	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/lifecycle"
	"formstarter-engine/internal/live"
	"formstarter-engine/internal/terminal"
)

const (
	permissionWait = 10 * time.Minute
	logKept        = 3000
	lineMax        = 32 << 20
)

const chatNote = "You are answering in the Chat tab of the agent dock inside FormStarter, the app open on this computer. " +
	"Read and change the notes with the formstarter_tab MCP server's tools: formstarter_get_doc to read them, the cmd_* tools to change them. " +
	"The person sees every change in the window and each one can be undone."

var Modes = []string{"ask", "auto-edits", "plan"}

var permissionMode = map[string]string{"ask": "manual", "auto-edits": "acceptEdits", "plan": "plan"}

var (
	ErrMode    = errors.New("The mode is ask, auto-edits or plan.")
	ErrBusy    = &Refused{"Claude Code is still answering. Wait for it, or stop it first."}
	ErrStopped = &Refused{"Claude Code is not running in Chat: start it first."}
)

type ChatState struct {
	Running bool    `json:"running"`
	State   string  `json:"state"`
	Mode    string  `json:"mode"`
	Session *string `json:"session"`
}

type talk struct {
	cmd    *exec.Cmd
	in     io.WriteCloser
	write  sync.Mutex
	undo   []func()
	ended  chan struct{}
	over   bool
	errors []string
}

type Chat struct {
	desk     *Desk
	Room     *live.Hub
	starting sync.Mutex
	mu       sync.Mutex
	now      *talk
	mode     string
	state    string
	session  string
	log      []any
	waiting  map[string]chan bool
	streamed map[string]bool
	message  string
}

func NewChat(desk *Desk) *Chat {
	return &Chat{desk: desk, Room: live.New(8), mode: "ask", state: "idle", waiting: map[string]chan bool{}, streamed: map[string]bool{}}
}

func (c *Chat) describe() ChatState {
	out := ChatState{Running: c.now != nil, State: c.state, Mode: c.mode}
	if c.session != "" {
		session := c.session
		out.Session = &session
	}
	return out
}

func (c *Chat) Describe() ChatState {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.describe()
}

func stateEvent(s ChatState) any {
	return struct {
		Type string `json:"type"`
		ChatState
	}{"state", s}
}

func (c *Chat) say(message any) {
	c.log = append(c.log, message)
	if over := len(c.log) - logKept; over > 0 {
		c.log = slices.Clone(c.log[over:])
	}
	c.Room.Publish(message)
}

func (c *Chat) publish(message any) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.say(message)
}

func (c *Chat) become(state string) {
	c.state = state
	c.Room.Publish(stateEvent(c.describe()))
}

func (c *Chat) Join() (backlog []string, room chan string, ok bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if room, ok = c.Room.Join(); !ok {
		return nil, nil, false
	}
	for _, message := range c.log {
		backlog = append(backlog, jsonx.Text(message))
	}
	return append(backlog, jsonx.Text(stateEvent(c.describe()))), room, true
}

func (t *talk) send(message any) error {
	t.write.Lock()
	defer t.write.Unlock()
	_, err := io.WriteString(t.in, jsonx.Text(message)+"\n")
	return err
}

func (t *talk) respond(id any, body any) {
	_ = t.send(map[string]any{"type": "control_response", "response": map[string]any{"subtype": "success", "request_id": id, "response": body}})
}

func (t *talk) finish() {
	for _, step := range t.undo {
		step()
	}
}

func (c *Chat) Start(mode string, fresh bool) (ChatState, error) {
	if permissionMode[mode] == "" {
		return ChatState{}, ErrMode
	}
	c.starting.Lock()
	defer c.starting.Unlock()
	found, err := usable("claude")
	if err != nil {
		return ChatState{}, err
	}
	c.mu.Lock()
	if c.now != nil && c.mode == mode && !fresh {
		defer c.mu.Unlock()
		return c.describe(), nil
	}
	running := c.now != nil
	c.mu.Unlock()
	if running {
		c.stop(true)
	}
	c.mu.Lock()
	if fresh {
		c.session, c.log = "", nil
		c.Room.Publish(map[string]string{"type": "reset"})
	}
	c.mode, c.streamed = mode, map[string]bool{}
	c.become("starting")
	session := c.session
	c.mu.Unlock()
	t, err := c.launch(found, mode, session)
	c.mu.Lock()
	defer c.mu.Unlock()
	if err != nil {
		c.become("exited")
		return ChatState{}, fmt.Errorf("Claude Code could not start: %w", err)
	}
	if c.now == t {
		c.become("ready")
	}
	return c.describe(), nil
}

func (c *Chat) launch(found agentlookup.Found, mode, session string) (*talk, error) {
	token := c.desk.guard.Issue("chat", "/mcp")
	held := &files{folder: filepath.Join(c.desk.folder, "agent-tabs", "files")}
	t := &talk{undo: []func(){func() { c.desk.guard.Revoke(token) }, held.drop}, ended: make(chan struct{})}
	port, folder := c.desk.tabs.Port(), terminal.WorkFolder()
	env := agentlookup.ChildEnv(agentlookup.Child{Path: found.Path, Base: c.desk.tabs.Env(), Extra: []string{tokenVar + "=" + token, urlVar + "=" + mcpURL(port)}, ShellTimeout: shellWait})
	s := start{path: found.Path, port: port, note: chatNote, folder: folder, env: env, files: held,
		before: []string{"-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
			"--permission-prompt-tool", "stdio", "--permission-mode", permissionMode[mode], "--strict-mcp-config"}}
	if session != "" {
		s.after = []string{"--resume", session}
	}
	fail := func(err error) (*talk, error) {
		t.finish()
		return nil, err
	}
	argv, err := s.claude()
	if err != nil {
		return fail(err)
	}
	t.cmd = exec.Command(argv[0], argv[1:]...)
	t.cmd.Dir, t.cmd.Env = folder, env
	lifecycle.Quiet(t.cmd)
	if t.in, err = t.cmd.StdinPipe(); err != nil {
		return fail(err)
	}
	out, err := t.cmd.StdoutPipe()
	if err != nil {
		return fail(err)
	}
	complaints, err := t.cmd.StderrPipe()
	if err != nil {
		return fail(err)
	}
	if err := t.cmd.Start(); err != nil {
		return fail(err)
	}
	c.mu.Lock()
	c.now = t
	c.mu.Unlock()
	var reading sync.WaitGroup
	reading.Go(func() { c.read(t, out) })
	reading.Go(func() { c.hear(t, complaints) })
	go func() {
		reading.Wait()
		_ = t.cmd.Wait()
		close(t.ended)
		c.gone(t)
	}()
	_ = t.send(map[string]any{"type": "control_request", "request_id": "formstarter-init", "request": map[string]any{"subtype": "initialize", "hooks": nil}})
	return t, nil
}

func (c *Chat) gone(t *talk) {
	t.finish()
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.now != t {
		return
	}
	c.now = nil
	text := "Claude Code stopped."
	if tail := strings.TrimSpace(strings.Join(t.errors[max(0, len(t.errors)-3):], " ")); tail != "" {
		text = "Claude Code stopped: " + tail
	}
	c.say(map[string]string{"type": "notice", "text": text})
	c.become("exited")
}

func (c *Chat) hear(t *talk, from io.Reader) {
	lines := bufio.NewScanner(from)
	lines.Buffer(nil, lineMax)
	for lines.Scan() {
		c.mu.Lock()
		t.errors = append(t.errors, strings.TrimSpace(lines.Text()))
		c.mu.Unlock()
	}
	_, _ = io.Copy(io.Discard, from)
}

type block struct {
	Type      string         `json:"type"`
	ID        string         `json:"id"`
	Name      string         `json:"name"`
	Input     map[string]any `json:"input"`
	Text      string         `json:"text"`
	Thinking  string         `json:"thinking"`
	ToolUseID string         `json:"tool_use_id"`
	Content   any            `json:"content"`
	IsError   bool           `json:"is_error"`
}

type message struct {
	ID      string          `json:"id"`
	Content json.RawMessage `json:"content"`
}

type said struct {
	Type    string `json:"type"`
	Subtype string `json:"subtype"`
	Parent  string `json:"parent_tool_use_id"`
	Session string `json:"session_id"`
	Event   struct {
		Type    string  `json:"type"`
		Index   int     `json:"index"`
		Message message `json:"message"`
		Block   block   `json:"content_block"`
		Delta   block   `json:"delta"`
	} `json:"event"`
	Message   message `json:"message"`
	RequestID any     `json:"request_id"`
	Request   struct {
		Subtype string         `json:"subtype"`
		Tool    string         `json:"tool_name"`
		Input   map[string]any `json:"input"`
	} `json:"request"`
	IsError bool     `json:"is_error"`
	Result  string   `json:"result"`
	Cost    *float64 `json:"total_cost_usd"`
}

func (c *Chat) read(t *talk, from io.Reader) {
	lines := bufio.NewScanner(from)
	lines.Buffer(nil, lineMax)
	for lines.Scan() {
		var ev said
		if json.Unmarshal(lines.Bytes(), &ev) == nil {
			c.take(t, ev)
		}
	}
	_, _ = io.Copy(io.Discard, from)
}

func (c *Chat) take(t *talk, ev said) {
	if ev.Type == "control_request" {
		if ev.Request.Subtype == "can_use_tool" {
			go c.decide(t, ev)
		} else {
			t.respond(ev.RequestID, map[string]any{})
		}
		return
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	if t.over {
		return
	}
	switch {
	case ev.Type == "stream_event" && ev.Parent == "":
		c.stream(ev)
	case ev.Type == "assistant":
		c.assistant(ev.Message)
	case ev.Type == "user" && ev.Parent == "":
		c.results(ev.Message)
	case ev.Type == "system" && ev.Subtype == "init":
		if ev.Session != "" {
			c.session = ev.Session
		}
		if c.state != "busy" {
			c.state = "ready"
		}
		c.become(c.state)
	case ev.Type == "result":
		c.result(ev)
	}
}

func (c *Chat) stream(ev said) {
	id := fmt.Sprintf("%s:%d", c.message, ev.Event.Index)
	switch ev.Event.Type {
	case "message_start":
		if c.message = ev.Event.Message.ID; c.message == "" {
			c.message = fmt.Sprint(time.Now().UnixNano())
		}
	case "content_block_start":
		if kind := ev.Event.Block.Type; kind == "text" || kind == "thinking" {
			c.streamed[c.message] = true
			c.say(map[string]string{"type": "block", "id": id, "kind": kind})
		}
	case "content_block_delta":
		piece := map[string]string{"text_delta": ev.Event.Delta.Text, "thinking_delta": ev.Event.Delta.Thinking}[ev.Event.Delta.Type]
		if piece != "" {
			c.say(map[string]string{"type": "delta", "id": id, "text": piece})
		}
	}
}

func blocks(m message) []block {
	var out []block
	_ = json.Unmarshal(m.Content, &out)
	return out
}

func short(text string, most int) string {
	if r := []rune(text); len(r) > most {
		return string(r[:most])
	}
	return text
}

func summary(name string, input map[string]any) string {
	names := []string{"file_path", "path"}
	if name == "Bash" {
		names = []string{"command"}
	}
	for _, key := range names {
		if text, ok := input[key].(string); ok && text != "" {
			return short(text, 400)
		}
	}
	if len(input) == 0 {
		return ""
	}
	return short(jsonx.Text(input), 240)
}

func (c *Chat) assistant(m message) {
	for i, b := range blocks(m) {
		switch b.Type {
		case "tool_use":
			c.say(map[string]string{"type": "tool", "id": b.ID, "name": b.Name, "summary": summary(b.Name, b.Input)})
		case "text", "thinking":
			if c.streamed[m.ID] {
				continue
			}
			id := fmt.Sprintf("%s:%d", m.ID, i)
			c.say(map[string]string{"type": "block", "id": id, "kind": b.Type})
			c.say(map[string]string{"type": "delta", "id": id, "text": b.Text + b.Thinking})
		}
	}
}

func textOf(content any) string {
	if text, ok := content.(string); ok {
		return text
	}
	parts := []string{}
	items, _ := content.([]any)
	for _, item := range items {
		if part, ok := item.(map[string]any); ok && part["type"] == "text" {
			text, _ := part["text"].(string)
			parts = append(parts, text)
		}
	}
	return strings.Join(parts, "\n")
}

func (c *Chat) results(m message) {
	for _, b := range blocks(m) {
		if b.Type == "tool_result" {
			c.say(map[string]any{"type": "tool_result", "id": b.ToolUseID, "text": short(textOf(b.Content), 2000), "error": b.IsError})
		}
	}
}

func (c *Chat) result(ev said) {
	if ev.Session != "" {
		c.session = ev.Session
	}
	bad := ev.IsError || ev.Subtype != "" && ev.Subtype != "success"
	event := map[string]any{"type": "result", "ok": !bad, "text": ""}
	if bad {
		text, low := ev.Result, strings.ToLower(ev.Result)
		if strings.Contains(low, "login") || strings.Contains(low, "api key") {
			text += " Open a terminal, run claude and sign in with /login, then send again."
		}
		event["text"] = text
	}
	if ev.Cost != nil {
		event["meta"] = map[string]any{"costUsd": *ev.Cost}
	}
	c.say(event)
	c.become("ready")
}

func (c *Chat) decide(t *talk, ev said) {
	deny := func(text string) { t.respond(ev.RequestID, map[string]any{"behavior": "deny", "message": text}) }
	id, name := fmt.Sprint(ev.RequestID), ev.Request.Tool
	c.mu.Lock()
	if c.mode == "plan" || name == "ExitPlanMode" {
		c.mu.Unlock()
		deny("Plan mode is on in FormStarter: describe the plan and the person will switch modes to carry it out.")
		return
	}
	if name == "AskUserQuestion" {
		c.mu.Unlock()
		deny("Questions cannot be shown here: ask in your reply instead.")
		return
	}
	gate := make(chan bool, 1)
	c.waiting[id] = gate
	c.say(map[string]string{"type": "permission", "id": id, "tool": name, "summary": summary(name, ev.Request.Input)})
	c.mu.Unlock()
	allowed := false
	select {
	case allowed = <-gate:
	case <-t.ended:
	case <-time.After(permissionWait):
	}
	c.mu.Lock()
	delete(c.waiting, id)
	c.say(map[string]any{"type": "permission_done", "id": id, "allowed": allowed})
	c.mu.Unlock()
	if allowed {
		input := ev.Request.Input
		if input == nil {
			input = map[string]any{}
		}
		t.respond(ev.RequestID, map[string]any{"behavior": "allow", "updatedInput": input})
		return
	}
	deny("The person declined this " + name + " call. Do not retry it the same way; say what you would have done instead.")
}

func (c *Chat) Answer(id string, allow bool) bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	gate := c.waiting[id]
	if gate == nil {
		return false
	}
	delete(c.waiting, id)
	gate <- allow
	return true
}

func (c *Chat) Send(text string) (ChatState, error) {
	c.mu.Lock()
	t := c.now
	if t == nil || c.state == "busy" {
		c.mu.Unlock()
		if t == nil {
			return ChatState{}, ErrStopped
		}
		return ChatState{}, ErrBusy
	}
	c.say(map[string]string{"type": "user", "text": text})
	c.become("busy")
	c.mu.Unlock()
	message := map[string]any{"type": "user", "message": map[string]any{"role": "user", "content": []any{map[string]string{"type": "text", "text": text}}}, "parent_tool_use_id": nil, "session_id": ""}
	err := t.send(message)
	c.mu.Lock()
	defer c.mu.Unlock()
	if err != nil {
		if c.now == t {
			c.become("ready")
		}
		return ChatState{}, errors.New("Claude Code did not take the message.")
	}
	return c.describe(), nil
}

func (c *Chat) Stop() ChatState { return c.stop(false) }

func (c *Chat) stop(quiet bool) ChatState {
	c.mu.Lock()
	t, busy := c.now, c.state == "busy"
	c.now = nil
	if t != nil {
		t.over = true
	}
	for id, gate := range c.waiting {
		delete(c.waiting, id)
		gate <- false
	}
	c.mu.Unlock()
	if t != nil {
		lifecycle.AskToStop(t.cmd.Process)
		select {
		case <-t.ended:
		case <-time.After(3 * time.Second):
			_ = t.cmd.Process.Kill()
		}
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	if busy {
		c.say(map[string]any{"type": "result", "ok": false, "text": "Stopped."})
	}
	if !quiet {
		c.say(map[string]string{"type": "notice", "text": "Stopped."})
	}
	c.become("stopped")
	return c.describe()
}

type ChatStatus struct {
	Installed bool     `json:"installed"`
	Version   *string  `json:"version"`
	SignedIn  *bool    `json:"signedIn"`
	Install   string   `json:"install"`
	Modes     []string `json:"modes"`
	ChatState
}

func (c *Chat) Status(fresh bool) ChatStatus {
	s := c.desk.Report(fresh)["claude"]
	return ChatStatus{s.Installed, s.Version, s.SignedIn, s.Install, Modes, c.Describe()}
}
