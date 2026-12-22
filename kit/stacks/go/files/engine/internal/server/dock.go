package server

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"regexp"
	"sync/atomic"
	"time"

	"github.com/coder/websocket"

	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/programs"
	"formstarter-engine/internal/terminal"
)

const (
	promptMax  = 100_000
	socketsMax = 24
	sendWait   = 30 * time.Second
)

const (
	tooMany = 4429
	noTab   = 4404
)

const noTerminal = "This engine has no pseudo-terminal library, so the agent dock cannot open tabs."

var sessionShape = regexp.MustCompile(`^[A-Za-z0-9_-]{0,200}$`)

func socket(w http.ResponseWriter, r *http.Request) (*websocket.Conn, bool) {
	c, err := websocket.Accept(w, r, &websocket.AcceptOptions{InsecureSkipVerify: true})
	return c, err == nil
}

func send(ctx context.Context, c *websocket.Conn, kind websocket.MessageType, text string) error {
	limited, stop := context.WithTimeout(ctx, sendWait)
	defer stop()
	return c.Write(limited, kind, []byte(text))
}

func (e *Engine) live(w http.ResponseWriter, r *http.Request) {
	c, ok := socket(w, r)
	if !ok {
		return
	}
	defer func() { _ = c.CloseNow() }()
	room, ok := e.room.Join()
	if !ok {
		_ = c.Close(tooMany, "too many windows")
		return
	}
	defer e.room.Leave(room)
	relay(c.CloseRead(r.Context()), c, []string{jsonx.Text(map[string]any{"type": "doc", "revision": e.doc.Snapshot().Revision})}, room)
}

func relay(ctx context.Context, c *websocket.Conn, first []string, room chan string) {
	for _, text := range first {
		if send(ctx, c, websocket.MessageText, text) != nil {
			return
		}
	}
	for {
		select {
		case <-ctx.Done():
			return
		case text := <-room:
			if send(ctx, c, websocket.MessageText, text) != nil {
				return
			}
		}
	}
}

type size struct {
	Kind   string `json:"kind"`
	Title  string `json:"title"`
	Cols   int    `json:"cols"`
	Rows   int    `json:"rows"`
	Prompt string `json:"prompt"`
	Resume string `json:"resume"`
}

func opening(w http.ResponseWriter, r *http.Request, agent bool) (size, bool) {
	body := size{Cols: 100, Rows: 30}
	if !take(w, r, &body) {
		return body, false
	}
	switch {
	case agent && !programs.Has(body.Kind):
		fail(w, http.StatusUnprocessableEntity, "The kind is claude, codex, cursor, antigravity or grok.")
	case body.Cols < 1 || body.Rows < 1 || body.Cols > 10000 || body.Rows > 10000 || len(body.Title) > 240 || len(body.Prompt) > 4*promptMax || !sessionShape.MatchString(body.Resume):
		fail(w, http.StatusUnprocessableEntity, "The message does not have the shape this route takes.")
	case !terminal.Available():
		fail(w, http.StatusServiceUnavailable, noTerminal)
	default:
		return body, true
	}
	return body, false
}

func refused(w http.ResponseWriter, err error, missing int, what string) {
	var absent *programs.Missing
	var no *programs.Refused
	switch {
	case errors.As(err, &absent):
		fail(w, missing, absent.Said)
	case errors.As(err, &no):
		fail(w, http.StatusConflict, no.Said)
	case errors.Is(err, terminal.ErrFull), errors.Is(err, terminal.ErrNothing):
		fail(w, http.StatusConflict, err.Error())
	case errors.Is(err, terminal.ErrNone):
		fail(w, http.StatusNotFound, err.Error())
	default:
		fail(w, http.StatusInternalServerError, what+err.Error())
	}
}

func (e *Engine) terminals(mux *http.ServeMux) {
	mux.HandleFunc("GET /api/terminal", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, map[string]any{"terminals": e.tabs.List(), "contract": programs.Contract, "available": terminal.Available()})
	})
	mux.HandleFunc("GET /api/terminal/contract", func(w http.ResponseWriter, _ *http.Request) {
		kinds := append(append([]string{terminal.Shell}, programs.Kinds...), terminal.Feed)
		reply(w, http.StatusOK, map[string]any{"contract": programs.Contract, "available": terminal.Available(), "kinds": kinds})
	})
	mux.HandleFunc("POST /api/terminal", func(w http.ResponseWriter, r *http.Request) {
		body, ok := opening(w, r, false)
		if !ok {
			return
		}
		tab, err := e.tabs.Open(terminal.Opening{Title: body.Title, Cols: body.Cols, Rows: body.Rows})
		if err != nil {
			refused(w, err, http.StatusNotFound, "The shell could not start: ")
			return
		}
		reply(w, http.StatusOK, tab.Record())
	})
	mux.HandleFunc("POST /api/terminal/agent", func(w http.ResponseWriter, r *http.Request) {
		body, ok := opening(w, r, true)
		if !ok {
			return
		}
		record, err := e.programs.Open(programs.Wanted{Kind: body.Kind, Cols: body.Cols, Rows: body.Rows, Prompt: body.Prompt, Resume: body.Resume})
		if err != nil {
			refused(w, err, http.StatusFailedDependency, "The program could not start: ")
			return
		}
		reply(w, http.StatusOK, record)
	})
	mux.HandleFunc("POST /api/terminal/{id}/restart", func(w http.ResponseWriter, r *http.Request) {
		record, err := e.tabs.Restart(r.PathValue("id"))
		if err != nil {
			refused(w, err, http.StatusNotFound, "The program could not start again: ")
			return
		}
		reply(w, http.StatusOK, record)
	})
	mux.HandleFunc("DELETE /api/terminal/{id}", func(w http.ResponseWriter, r *http.Request) {
		e.tabs.Close(r.PathValue("id"))
		reply(w, http.StatusOK, map[string]bool{"ok": true})
	})
	mux.HandleFunc("POST /api/agents/install", func(w http.ResponseWriter, r *http.Request) {
		body, ok := opening(w, r, true)
		if !ok {
			return
		}
		record, line, err := e.programs.Install(body.Kind, body.Cols, body.Rows)
		if err != nil {
			refused(w, err, http.StatusNotFound, "The install could not start: ")
			return
		}
		reply(w, http.StatusOK, struct {
			terminal.Record
			Install string `json:"install"`
		}{record, line})
	})
	mux.HandleFunc("GET /api/agents/status", func(w http.ResponseWriter, r *http.Request) {
		out := map[string]any{"contract": programs.Contract}
		for kind, status := range e.programs.Report(fresh(r)) {
			out[kind] = status
		}
		reply(w, http.StatusOK, out)
	})
	mux.HandleFunc("GET /api/terminal/{id}/stream", e.stream)
}

func fresh(r *http.Request) bool {
	given := r.URL.Query().Get("fresh")
	return given == "1" || given == "true"
}

var sockets atomic.Int32

func (e *Engine) stream(w http.ResponseWriter, r *http.Request) {
	c, ok := socket(w, r)
	if !ok {
		return
	}
	defer func() { _ = c.CloseNow() }()
	defer sockets.Add(-1)
	if sockets.Add(1) > socketsMax {
		_ = c.Close(tooMany, "too many tabs are open")
		return
	}
	id := r.PathValue("id")
	tab, ok := e.tabs.Attach(id)
	if !ok {
		_ = c.Close(noTab, "no such terminal")
		return
	}
	c.SetReadLimit(4 * promptMax)
	ctx, stop := context.WithCancel(r.Context())
	defer stop()
	first, events := tab.Watch()
	defer tab.Leave(events)
	go func() {
		defer stop()
		for {
			_, raw, err := c.Read(ctx)
			if err != nil {
				return
			}
			var msg struct {
				Type string `json:"type"`
				Data string `json:"data"`
				Cols int    `json:"cols"`
				Rows int    `json:"rows"`
			}
			if json.Unmarshal(raw, &msg) != nil {
				continue
			}
			switch msg.Type {
			case "input":
				tab.Type(msg.Data)
			case "resize":
				e.tabs.Resize(id, msg.Cols, msg.Rows)
			}
		}
	}()
	tell := func(event terminal.Event) error {
		switch {
		case event.Exit:
			return send(ctx, c, websocket.MessageBinary, `{"type":"exit"}`)
		case event.Status != nil:
			return send(ctx, c, websocket.MessageBinary, jsonx.Text(map[string]string{"type": "status", "text": *event.Status}))
		}
		return send(ctx, c, websocket.MessageText, event.Text)
	}
	for _, event := range first {
		if tell(event) != nil {
			return
		}
	}
	for {
		select {
		case <-ctx.Done():
			return
		case event := <-events:
			if tell(event) != nil {
				return
			}
		}
	}
}

func (e *Engine) chats(mux *http.ServeMux) {
	const base = "/api/agent/claude"
	mux.HandleFunc("GET "+base+"/status", func(w http.ResponseWriter, r *http.Request) { reply(w, http.StatusOK, e.chat.Status(fresh(r))) })
	mux.HandleFunc("POST "+base+"/start", func(w http.ResponseWriter, r *http.Request) {
		body := struct {
			Mode  string `json:"mode"`
			Fresh bool   `json:"fresh"`
		}{Mode: "ask"}
		if !take(w, r, &body) {
			return
		}
		state, err := e.chat.Start(body.Mode, body.Fresh)
		switch {
		case errors.Is(err, programs.ErrMode):
			fail(w, http.StatusUnprocessableEntity, err.Error())
		case err != nil:
			refused(w, err, http.StatusFailedDependency, "")
		default:
			reply(w, http.StatusOK, state)
		}
	})
	mux.HandleFunc("POST "+base+"/send", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Text string `json:"text"`
		}
		if !take(w, r, &body) {
			return
		}
		if length := len([]rune(body.Text)); length < 1 || length > promptMax {
			fail(w, http.StatusUnprocessableEntity, "A message has 1 to 100000 characters.")
			return
		}
		state, err := e.chat.Send(body.Text)
		if err != nil {
			refused(w, err, http.StatusConflict, "")
			return
		}
		reply(w, http.StatusOK, state)
	})
	mux.HandleFunc("POST "+base+"/stop", func(w http.ResponseWriter, _ *http.Request) { reply(w, http.StatusOK, e.chat.Stop()) })
	mux.HandleFunc("POST "+base+"/permission", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			ID    string `json:"id"`
			Allow *bool  `json:"allow"`
		}
		if !take(w, r, &body) {
			return
		}
		if body.Allow == nil {
			fail(w, http.StatusUnprocessableEntity, "Say whether the call is allowed, true or false.")
			return
		}
		if !e.chat.Answer(body.ID, *body.Allow) {
			fail(w, http.StatusNotFound, "That question is no longer waiting.")
			return
		}
		reply(w, http.StatusOK, map[string]bool{"ok": true})
	})
	mux.HandleFunc("GET "+base+"/stream", func(w http.ResponseWriter, r *http.Request) {
		c, ok := socket(w, r)
		if !ok {
			return
		}
		defer func() { _ = c.CloseNow() }()
		backlog, room, ok := e.chat.Join()
		if !ok {
			_ = c.Close(tooMany, "too many windows")
			return
		}
		defer e.chat.Room.Leave(room)
		relay(c.CloseRead(r.Context()), c, backlog, room)
	})
}
