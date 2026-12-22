package terminal

import (
	"encoding/json"
	"fmt"
	"strings"
	"sync"
	"time"
	"unicode"

	"formstarter-engine/internal/jsonx"
)

const (
	dim, bold, cyan      = "\x1b[2m", "\x1b[1m", "\x1b[36m"
	green, red, yellow   = "\x1b[32m", "\x1b[31m", "\x1b[33m"
	reset                = "\x1b[0m"
	argsShown, saidShown = 160, 300
)

type Outside struct {
	desk    *Desk
	publish func(any)
	mu      sync.Mutex
	pending int
}

type Call struct {
	ID        string
	Name      string
	Arguments any
}

func NewOutside(desk *Desk, publish func(any)) *Outside {
	return &Outside{desk: desk, publish: publish}
}

type wire struct {
	ID     json.RawMessage `json:"id"`
	Method string          `json:"method"`
	Params struct {
		Name       string `json:"name"`
		Arguments  any    `json:"arguments"`
		ClientInfo struct {
			Name string `json:"name"`
		} `json:"clientInfo"`
	} `json:"params"`
	Error *struct {
		Message string `json:"message"`
	} `json:"error"`
	Result struct {
		IsError    bool `json:"isError"`
		Structured struct {
			Error   string `json:"error"`
			Refused bool   `json:"refused"`
		} `json:"structuredContent"`
	} `json:"result"`
}

func wires(body []byte) []wire {
	var many []wire
	if json.Unmarshal(body, &many) == nil {
		return many
	}
	var one wire
	if json.Unmarshal(body, &one) == nil {
		return []wire{one}
	}
	return nil
}

func clean(text string, most int) string {
	out := []rune(strings.Map(func(r rune) rune {
		if unicode.IsPrint(r) {
			return r
		}
		return ' '
	}, text))
	if len(out) > most {
		return string(out[:most-3]) + "..."
	}
	return string(out)
}

func (o *Outside) session() *Session {
	s, made := o.desk.Feed("Outside agents")
	if made {
		s.Print(dim + "What agents outside this window ask FormStarter to do, as they ask it. Read only: nothing typed here is sent." + reset + "\n")
		o.publish(map[string]any{"type": "terminals", "added": s.id})
	}
	return s
}

func (o *Outside) running(s *Session, change int) {
	o.mu.Lock()
	defer o.mu.Unlock()
	o.pending = max(0, o.pending+change)
	switch o.pending {
	case 0:
		s.SetStatus("")
	case 1:
		s.SetStatus("1 call running")
	default:
		s.SetStatus(fmt.Sprintf("%d calls running", o.pending))
	}
}

func (o *Outside) Asked(client string, body []byte) []Call {
	calls := []Call{}
	for _, w := range wires(body) {
		if w.Method == "initialize" && client == "" {
			client = w.Params.ClientInfo.Name
		}
		if w.Method == "tools/call" && w.Params.Name != "" {
			calls = append(calls, Call{string(w.ID), w.Params.Name, w.Params.Arguments})
		}
	}
	if len(calls) == 0 {
		return nil
	}
	if client = clean(client, 80); strings.TrimSpace(client) == "" {
		client = "an agent"
	}
	s := o.session()
	o.running(s, len(calls))
	for _, c := range calls {
		args := ""
		if given, ok := c.Arguments.(map[string]any); ok && len(given) > 0 {
			args = clean(jsonx.Text(given), argsShown)
		}
		s.Print(dim + time.Now().Format("15:04:05") + reset + " " + bold + cyan + client + reset + " " + clean(c.Name, 120) + " " + dim + args + reset + "\n")
	}
	return calls
}

func (o *Outside) Answered(calls []Call, body []byte) {
	if len(calls) == 0 {
		return
	}
	found := map[string]wire{}
	for _, w := range wires(body) {
		found[string(w.ID)] = w
	}
	s := o.session()
	o.running(s, -len(calls))
	for _, c := range calls {
		w, ok := found[c.ID]
		switch {
		case !ok:
			s.Print("  " + red + "failed" + reset + " no answer\n")
		case w.Error != nil:
			s.Print("  " + red + "failed" + reset + " " + clean(w.Error.Message, saidShown) + "\n")
		case w.Result.Structured.Refused:
			s.Print("  " + yellow + "refused" + reset + " " + clean(w.Result.Structured.Error, saidShown) + "\n")
		case w.Result.IsError:
			s.Print("  " + red + "failed" + reset + " " + clean(w.Result.Structured.Error, saidShown) + "\n")
		default:
			s.Print("  " + green + "done" + reset + " " + dim + clean(c.Name, 120) + reset + "\n")
		}
	}
}
