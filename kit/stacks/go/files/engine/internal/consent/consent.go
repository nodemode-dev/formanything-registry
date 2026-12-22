package consent

import (
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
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
	"unicode"

	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/userfile"
)

const (
	Wait       = 90 * time.Second
	NameMax    = 80
	maxWaiting = 4
	lineMax    = 400
	linesMax   = 16
	stateFile  = "agents.json"
	keyFile    = "agents.key"
	Ask        = "ask"
	Allowed    = "allowed"
	Blocked    = "blocked"
)

const tooLong = "The arguments of this call are too long to show the person in full, so it was not asked and nothing was changed. Send fewer or shorter arguments."

type Refused struct{ Said string }

func (r *Refused) Error() string { return r.Said }

func refused(format string, a ...any) error { return &Refused{fmt.Sprintf(format, a...)} }

type View struct {
	ID     string   `json:"id"`
	Tool   string   `json:"tool"`
	What   string   `json:"what"`
	Lines  []string `json:"lines"`
	Client string   `json:"client"`
	Wait   int      `json:"wait"`
	Always bool     `json:"always"`
}

type question struct {
	View
	asked  time.Time
	answer chan bool
}

type State struct {
	Choice        string   `json:"choice"`
	Blocked       bool     `json:"blocked"`
	AllowedAgents []string `json:"allowedAgents"`
	AllowedTools  []string `json:"allowedTools"`
	SealBroken    bool     `json:"sealBroken"`
	Waiting       int      `json:"waiting"`
}

type stored struct {
	Choice  string   `json:"choice"`
	Clients []string `json:"clients"`
	Tools   []string `json:"tools"`
	Seal    string   `json:"seal"`
}

type Desk struct {
	mu      sync.Mutex
	folder  string
	publish func(any)
	loaded  bool
	broken  bool
	choice  string
	tools   []string
	waiting []*question
}

func New(folder string, publish func(any)) *Desk {
	return &Desk{folder: folder, publish: publish, choice: Ask}
}

func PlainCommand(title, name string) string { return "run " + title + " (" + name + ")" }

func blank(r rune) bool {
	switch r {
	case 0x115F, 0x1160, 0x2800, 0x3164, 0xFFA0:
		return true
	}
	return !unicode.IsPrint(r)
}

func PlainArguments(names []string, params map[string]any) ([]string, error) {
	if len(params) > linesMax {
		return nil, refused(tooLong)
	}
	lines := []string{}
	for _, name := range names {
		value, ok := params[name]
		if !ok {
			continue
		}
		shown, ok := value.(string)
		if !ok {
			shown = jsonx.Text(value)
		}
		var line strings.Builder
		line.WriteString(name + ": ")
		for _, r := range shown {
			if blank(r) {
				fmt.Fprintf(&line, "\\u%04x", r)
			} else {
				line.WriteRune(r)
			}
		}
		if len([]rune(line.String())) > lineMax {
			return nil, refused(tooLong)
		}
		lines = append(lines, line.String())
	}
	return lines, nil
}

func offersAlways(tool string) bool {
	for _, part := range strings.Split(strings.ReplaceAll(strings.ToLower(tool), "-", "_"), "_") {
		switch part {
		case "execute", "run", "terminal", "shell", "exec":
			return false
		}
	}
	return true
}

func (d *Desk) key(create bool) ([]byte, error) {
	path := filepath.Join(d.folder, keyFile)
	raw, err := os.ReadFile(path)
	if value := strings.TrimSpace(string(raw)); err == nil && len(value) >= 32 {
		return []byte(value), nil
	}
	if !create {
		return nil, errors.New("there is no seal key")
	}
	fresh := make([]byte, 32)
	_, _ = rand.Read(fresh)
	value := base64.RawURLEncoding.EncodeToString(fresh)
	return []byte(value), userfile.Write(path, []byte(value))
}

func seal(key []byte, held stored) string {
	mac := hmac.New(sha256.New, key)
	body := map[string]any{"choice": held.Choice, "clients": append([]string{}, held.Clients...)}
	if len(held.Tools) > 0 {
		body["tools"] = held.Tools
	}
	mac.Write([]byte(jsonx.Text(body)))
	return hex.EncodeToString(mac.Sum(nil))
}

func (d *Desk) load() {
	if d.loaded {
		return
	}
	d.loaded = true
	raw, err := os.ReadFile(filepath.Join(d.folder, stateFile))
	if errors.Is(err, fs.ErrNotExist) {
		return
	}
	var held stored
	if err != nil || json.Unmarshal(raw, &held) != nil || !slices.Contains([]string{Ask, Allowed, Blocked}, held.Choice) {
		d.broken = true
		return
	}
	key, err := d.key(false)
	if err != nil || !hmac.Equal([]byte(held.Seal), []byte(seal(key, held))) {
		d.broken = true
		if held.Choice == Blocked {
			d.choice = Blocked
		}
		return
	}
	d.choice = held.Choice
	for _, tool := range held.Tools {
		if offersAlways(tool) {
			d.tools = append(d.tools, tool)
		}
	}
}

func (d *Desk) save() error {
	key, err := d.key(true)
	if err != nil {
		return err
	}
	slices.Sort(d.tools)
	d.tools = slices.Compact(d.tools)
	held := stored{Choice: d.choice, Clients: []string{}, Tools: append([]string{}, d.tools...)}
	held.Seal = seal(key, held)
	if err := userfile.Write(filepath.Join(d.folder, stateFile), []byte(jsonx.Pretty(held)+"\n")); err != nil {
		return err
	}
	d.broken = false
	return nil
}

func (d *Desk) state() State {
	d.load()
	return State{Choice: d.choice, Blocked: d.choice == Blocked, AllowedAgents: []string{}, AllowedTools: append([]string{}, d.tools...), SealBroken: d.broken, Waiting: len(d.waiting)}
}

func (d *Desk) State() State {
	d.mu.Lock()
	defer d.mu.Unlock()
	return d.state()
}

func (d *Desk) Standing(tool string) string {
	d.mu.Lock()
	defer d.mu.Unlock()
	return d.standing(tool)
}

func (d *Desk) standing(tool string) string {
	d.load()
	if d.choice == Ask && slices.Contains(d.tools, tool) && offersAlways(tool) {
		return Allowed
	}
	return d.choice
}

func (q *question) view() View {
	v := q.View
	v.Wait = max(0, int(time.Until(q.asked.Add(Wait)).Seconds()))
	return v
}

func (d *Desk) finish(q *question, allowed bool, reason string) {
	q.answer <- allowed
	d.publish(map[string]any{"type": "consent_done", "id": q.ID, "allowed": allowed, "reason": reason})
}

func (d *Desk) take(id string) *question {
	at := slices.IndexFunc(d.waiting, func(q *question) bool { return q.ID == id })
	if at < 0 {
		return nil
	}
	q := d.waiting[at]
	d.waiting = slices.Delete(d.waiting, at, at+1)
	return q
}

func (d *Desk) Permit(client, tool, what string, lines []string) error {
	d.mu.Lock()
	switch d.standing(tool) {
	case Allowed:
		d.mu.Unlock()
		return nil
	case Blocked:
		d.mu.Unlock()
		return refused("The person has blocked outside agents in FormStarter. Nothing was changed.")
	}
	if len(d.waiting) >= maxWaiting {
		d.mu.Unlock()
		return refused("%d changes are already waiting for the person in the FormStarter window, so this one was not asked. Wait for an answer, then try again.", maxWaiting)
	}
	if name := []rune(client); len(name) > NameMax {
		client = string(name[:NameMax])
	}
	id := make([]byte, 8)
	_, _ = rand.Read(id)
	q := &question{View: View{ID: hex.EncodeToString(id), Tool: tool, What: what, Lines: append([]string{}, lines...), Client: client, Always: offersAlways(tool)}, asked: time.Now(), answer: make(chan bool, 1)}
	d.waiting = append(d.waiting, q)
	d.mu.Unlock()
	d.publish(struct {
		Type string `json:"type"`
		View
	}{"consent", q.view()})
	var allowed bool
	select {
	case allowed = <-q.answer:
	case <-time.After(Wait):
		d.mu.Lock()
		waiting := d.take(q.ID) != nil
		d.mu.Unlock()
		if waiting {
			d.finish(q, false, "timeout")
			return refused("Nobody answered in the FormStarter window within %d seconds, so nothing was changed. Ask the person to look at the window, then try again.", int(Wait.Seconds()))
		}
		allowed = <-q.answer
	}
	if !allowed {
		return refused("The person declined this change in the FormStarter window. Do not retry it the same way; say what you wanted to do instead.")
	}
	return nil
}

func (d *Desk) Answer(id string, allowed, always bool) (bool, error) {
	d.mu.Lock()
	q := d.take(id)
	if q == nil {
		d.mu.Unlock()
		return false, nil
	}
	var err error
	if allowed && always && q.Always {
		d.load()
		d.tools = append(d.tools, q.Tool)
		err = d.save()
	}
	d.mu.Unlock()
	d.finish(q, allowed, "answered")
	return true, err
}

func (d *Desk) Questions() []View {
	d.mu.Lock()
	defer d.mu.Unlock()
	out := []View{}
	for _, q := range d.waiting {
		out = append(out, q.view())
	}
	return out
}

var ErrChoice = errors.New("The choice is ask, allowed or blocked.")

func (d *Desk) Choose(value string) (State, error) {
	if value != Ask && value != Allowed && value != Blocked {
		return State{}, ErrChoice
	}
	d.mu.Lock()
	d.load()
	d.choice = value
	if value == Ask {
		d.tools = nil
	}
	err := d.save()
	var held []*question
	if value != Ask {
		held, d.waiting = d.waiting, nil
	}
	d.mu.Unlock()
	for _, q := range held {
		d.finish(q, value == Allowed, "choice")
	}
	return d.State(), err
}

func (d *Desk) Withdraw() {
	d.mu.Lock()
	held := d.waiting
	d.waiting = nil
	d.mu.Unlock()
	for _, q := range held {
		d.finish(q, false, "engine")
	}
}
