package server

import (
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"io/fs"
	"log/slog"
	"net/http"
	"path"
	"slices"
	"strings"
	"time"

	"formstarter-engine/internal/command"
	"formstarter-engine/internal/config"
	"formstarter-engine/internal/consent"
	"formstarter-engine/internal/doc"
	"formstarter-engine/internal/guard"
	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/keys"
	"formstarter-engine/internal/lifecycle"
	"formstarter-engine/internal/live"
	"formstarter-engine/internal/prefs"
	"formstarter-engine/internal/programs"
	"formstarter-engine/internal/terminal"
)

const bodyMax = 1 << 20

type Engine struct {
	folder   string
	from     string
	log      *slog.Logger
	guard    *guard.Guard
	room     *live.Hub
	doc      *doc.Document
	consent  *consent.Desk
	prefs    *prefs.Store
	keys     *keys.Ring
	tabs     *terminal.Desk
	programs *programs.Desk
	chat     *programs.Chat
	outside  *terminal.Outside
	newer    func() bool
	window   fs.FS
	mark     string
}

func New(folder, from string, log *slog.Logger) *Engine {
	e := &Engine{folder: folder, from: from, log: log, guard: guard.New(config.AllowedOrigins()), room: live.New(32), mark: config.DataMark(folder),
		tabs: terminal.New(), keys: keys.New(folder), newer: lifecycle.SourceNewer(config.EngineFolder()), window: config.WindowFiles()}
	publish := e.room.Publish
	e.doc = doc.Open(folder, func(revision int) { publish(map[string]any{"type": "doc", "revision": revision}) })
	e.consent = consent.New(folder, publish)
	e.prefs = prefs.New(folder, publish)
	e.programs = programs.New(e.tabs, e.guard, folder)
	e.chat = programs.NewChat(e.programs)
	e.outside = terminal.NewOutside(e.tabs, publish)
	return e
}

func (e *Engine) Guard() *guard.Guard { return e.guard }

func (e *Engine) SetPort(port int) { e.tabs.SetPort(port) }

func (e *Engine) Close() {
	e.consent.Withdraw()
	e.chat.Stop()
	e.tabs.CloseAll()
}

func (e *Engine) routes() []func(*http.ServeMux) {
	return []func(*http.ServeMux){e.system, e.document, e.settings, e.agents, e.terminals, e.chats, e.protocol}
}

func (e *Engine) Handler() http.Handler {
	mux := http.NewServeMux()
	for _, add := range e.routes() {
		add(mux)
	}
	mux.HandleFunc("/api/", func(w http.ResponseWriter, _ *http.Request) { fail(w, http.StatusNotFound, "Not Found") })
	if e.window != nil {
		mux.Handle("/", e.files())
	}
	return e.logged(e.guard.Wrap(cors(mux)))
}

func reply(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_, _ = io.WriteString(w, jsonx.Text(body))
}

func fail(w http.ResponseWriter, status int, said string) {
	reply(w, status, map[string]string{"detail": said})
}

func take(w http.ResponseWriter, r *http.Request, into any) bool {
	raw, err := io.ReadAll(http.MaxBytesReader(w, r.Body, bodyMax))
	if err != nil {
		fail(w, http.StatusRequestEntityTooLarge, "The message is too large.")
		return false
	}
	if len(bytes.TrimSpace(raw)) == 0 {
		raw = []byte("{}")
	}
	if json.Unmarshal(raw, into) != nil {
		fail(w, http.StatusUnprocessableEntity, "The message does not have the shape this route takes.")
		return false
	}
	return true
}

func cors(next http.Handler) http.Handler {
	origins := config.CORSOrigins()
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		origin := r.Header.Get("Origin")
		if origin == "" || !slices.Contains(origins, origin) {
			next.ServeHTTP(w, r)
			return
		}
		w.Header().Set("Access-Control-Allow-Origin", origin)
		w.Header().Add("Vary", "Origin")
		if r.Method == http.MethodOptions && r.Header.Get("Access-Control-Request-Method") != "" {
			w.Header().Set("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
			w.Header().Set("Access-Control-Allow-Headers", r.Header.Get("Access-Control-Request-Headers"))
			w.WriteHeader(http.StatusOK)
			return
		}
		next.ServeHTTP(w, r)
	})
}

type watched struct {
	http.ResponseWriter
	status int
}

func (w *watched) WriteHeader(status int) {
	w.status = status
	w.ResponseWriter.WriteHeader(status)
}

func (w *watched) Unwrap() http.ResponseWriter { return w.ResponseWriter }

func (e *Engine) logged(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		began, seen := time.Now(), &watched{w, http.StatusOK}
		next.ServeHTTP(seen, r)
		level := slog.LevelDebug
		if seen.status >= 500 {
			level = slog.LevelError
		} else if seen.status >= 400 {
			level = slog.LevelInfo
		}
		e.log.Log(r.Context(), level, "request", "method", r.Method, "path", r.URL.Path, "status", seen.status, "took", time.Since(began).Round(time.Millisecond))
	})
}

var types = map[string]string{".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".woff2": "font/woff2",
	".html": "text/html; charset=utf-8", ".json": "application/json", ".map": "application/json", ".png": "image/png", ".webp": "image/webp", ".txt": "text/plain; charset=utf-8", ".wasm": "application/wasm"}

func (e *Engine) files() http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			fail(w, http.StatusMethodNotAllowed, "Method Not Allowed")
			return
		}
		name := strings.TrimPrefix(path.Clean("/"+r.URL.Path), "/")
		if name == "" {
			name = "index.html"
		}
		if st, err := fs.Stat(e.window, name); err == nil && st.IsDir() {
			name = path.Join(name, "index.html")
		}
		raw, err := fs.ReadFile(e.window, name)
		if err != nil {
			fail(w, http.StatusNotFound, "Not Found")
			return
		}
		if kind := types[strings.ToLower(path.Ext(name))]; kind != "" {
			w.Header().Set("Content-Type", kind)
		}
		if path.Base(name) == "index.html" {
			w.Header().Set("Cache-Control", "no-store")
		}
		http.ServeContent(w, r, name, time.Time{}, bytes.NewReader(raw))
	})
}

func (e *Engine) system(mux *http.ServeMux) {
	mux.HandleFunc("GET /api/health", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, map[string]any{"ok": true, "app": config.AppID, "version": config.Version, "started": lifecycle.Started.Unix(), "restart": e.newer(), "data": e.mark})
	})
	mux.HandleFunc("GET /api/capabilities", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, map[string]any{"version": config.Version, "platform": config.Platform(), "dataDir": e.folder, "dataDirSource": e.from, "desktop": config.Desktop()})
	})
	mux.HandleFunc("POST "+guard.ClaimPath, func(w http.ResponseWriter, _ *http.Request) {
		key := e.guard.PageKey()
		if key == "" {
			fail(w, http.StatusConflict, "The window key of this engine run was already given to a window. Use that window, or restart FormStarter and open the address it prints.")
			return
		}
		reply(w, http.StatusOK, map[string]string{"key": key, "header": strings.ToLower(guard.Header)})
	})
	mux.HandleFunc("GET /api/live", e.live)
}

func (e *Engine) document(mux *http.ServeMux) {
	mux.HandleFunc("GET /api/commands", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, map[string]any{"commands": command.Catalogue("")})
	})
	mux.HandleFunc("POST /api/commands/run", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Name   string         `json:"name"`
			Params map[string]any `json:"params"`
		}
		if !take(w, r, &body) {
			return
		}
		done, err := command.Run(e.doc, body.Name, body.Params)
		var refused *command.Refusal
		switch {
		case errors.Is(err, command.ErrUnknown):
			fail(w, http.StatusNotFound, command.Said(err))
		case errors.As(err, &refused):
			fail(w, http.StatusUnprocessableEntity, refused.Said)
		case err != nil:
			fail(w, http.StatusInternalServerError, err.Error())
		default:
			reply(w, http.StatusOK, done)
		}
	})
	mux.HandleFunc("GET /api/doc", func(w http.ResponseWriter, _ *http.Request) { reply(w, http.StatusOK, e.doc.Snapshot()) })
	mux.HandleFunc("GET /api/history", func(w http.ResponseWriter, _ *http.Request) { reply(w, http.StatusOK, e.doc.History()) })
	mux.HandleFunc("POST /api/undo", e.steps(e.doc.Undo))
	mux.HandleFunc("POST /api/redo", e.steps(e.doc.Redo))
}

func (e *Engine) steps(move func(int) (doc.Moved, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		body := struct {
			Steps int `json:"steps"`
		}{1}
		if !take(w, r, &body) {
			return
		}
		if body.Steps < 1 || body.Steps > 200 {
			fail(w, http.StatusUnprocessableEntity, "The step count is between 1 and 200.")
			return
		}
		moved, err := move(body.Steps)
		if err != nil {
			fail(w, http.StatusInternalServerError, err.Error())
			return
		}
		reply(w, http.StatusOK, moved)
	}
}

func (e *Engine) settings(mux *http.ServeMux) {
	mux.HandleFunc("GET /api/preferences", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, map[string]any{"values": e.prefs.All()})
	})
	mux.HandleFunc("PUT /api/preferences", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Values map[string]any `json:"values"`
		}
		if !take(w, r, &body) {
			return
		}
		if body.Values == nil {
			fail(w, http.StatusUnprocessableEntity, "Give the preferences to change in values.")
			return
		}
		values, err := e.prefs.Merge(body.Values)
		if err != nil {
			status := http.StatusUnprocessableEntity
			if !prefs.Misfit(err) {
				status = http.StatusInternalServerError
			}
			fail(w, status, err.Error())
			return
		}
		reply(w, http.StatusOK, map[string]any{"values": values})
	})
	answer := func(w http.ResponseWriter, err error) {
		switch {
		case errors.Is(err, keys.ErrUnknown):
			fail(w, http.StatusNotFound, err.Error())
		case errors.Is(err, keys.ErrShape):
			fail(w, http.StatusUnprocessableEntity, err.Error())
		case errors.Is(err, keys.ErrEnv):
			fail(w, http.StatusConflict, err.Error())
		case err != nil:
			fail(w, http.StatusServiceUnavailable, keys.ErrNotKept.Error())
		default:
			reply(w, http.StatusOK, e.keys.Report())
		}
	}
	mux.HandleFunc("GET /api/keys", func(w http.ResponseWriter, _ *http.Request) { answer(w, nil) })
	mux.HandleFunc("PUT /api/keys/{id}", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Value any `json:"value"`
		}
		if take(w, r, &body) {
			value, _ := body.Value.(string)
			answer(w, e.keys.Keep(r.PathValue("id"), value))
		}
	})
	mux.HandleFunc("DELETE /api/keys/{id}", func(w http.ResponseWriter, r *http.Request) { answer(w, e.keys.Forget(r.PathValue("id"))) })
}

func (e *Engine) agents(mux *http.ServeMux) {
	choose := func(w http.ResponseWriter, value string) {
		state, err := e.consent.Choose(value)
		switch {
		case errors.Is(err, consent.ErrChoice):
			fail(w, http.StatusUnprocessableEntity, err.Error())
		case err != nil:
			fail(w, http.StatusInternalServerError, "The choice could not be kept: "+err.Error())
		default:
			reply(w, http.StatusOK, state)
		}
	}
	mux.HandleFunc("GET /api/agents", func(w http.ResponseWriter, _ *http.Request) { reply(w, http.StatusOK, e.consent.State()) })
	mux.HandleFunc("POST /api/agents/choice", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Value string `json:"value"`
		}
		if take(w, r, &body) {
			choose(w, body.Value)
		}
	})
	mux.HandleFunc("POST /api/agents/blocked", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Blocked *bool `json:"blocked"`
		}
		if !take(w, r, &body) {
			return
		}
		switch now := e.consent.State(); {
		case body.Blocked == nil:
			fail(w, http.StatusUnprocessableEntity, "Say whether agents are blocked, true or false.")
		case *body.Blocked:
			choose(w, consent.Blocked)
		case now.Blocked:
			choose(w, consent.Ask)
		default:
			reply(w, http.StatusOK, now)
		}
	})
	mux.HandleFunc("GET /api/mcp/bridge/questions", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, map[string]any{"questions": e.consent.Questions()})
	})
	mux.HandleFunc("POST /api/mcp/bridge/result", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			ID     string `json:"id"`
			Result struct {
				Allowed *bool `json:"allowed"`
				Once    *bool `json:"once"`
			} `json:"result"`
		}
		if !take(w, r, &body) {
			return
		}
		if body.Result.Allowed == nil {
			fail(w, http.StatusUnprocessableEntity, "Say whether the change is allowed, true or false.")
			return
		}
		found, err := e.consent.Answer(body.ID, *body.Result.Allowed, body.Result.Once != nil && !*body.Result.Once)
		switch {
		case !found:
			fail(w, http.StatusNotFound, "That question is no longer waiting: it was answered, withdrawn or timed out.")
		case err != nil:
			fail(w, http.StatusInternalServerError, "The answer was given, but it could not be remembered: "+err.Error())
		default:
			reply(w, http.StatusOK, map[string]bool{"ok": true})
		}
	})
}
