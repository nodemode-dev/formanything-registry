package guard

import (
	"context"
	"crypto/rand"
	"crypto/subtle"
	"encoding/base64"
	"errors"
	"io/fs"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"

	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/userfile"
)

const (
	Header      = "X-FormStarter-Token"
	ClaimHeader = "X-FormStarter-Claim"
	ClaimPath   = "/api/window/key"
	AgentFile   = "agent.token"
	keyEnv      = "FORMSTARTER_WINDOW_KEY_STDOUT"
	claimEnv    = "FORMSTARTER_WINDOW_CLAIM"
	KeyLine     = "formstarter-window-key: "
	Agent       = "agent"
	tabMark     = "tab:"
)

type run struct {
	paths []string
	label string
}

type Guard struct {
	window  string
	agent   string
	claim   string
	shell   bool
	allowed map[string]bool
	mu      sync.Mutex
	given   bool
	runs    map[string]run
}

type callerKey struct{}

func random(size int) string {
	raw := make([]byte, size)
	_, _ = rand.Read(raw)
	return base64.RawURLEncoding.EncodeToString(raw)
}

func New(origins []string) *Guard {
	g := &Guard{window: random(32), agent: random(32), claim: os.Getenv(claimEnv), shell: os.Getenv(keyEnv) == "1", allowed: map[string]bool{}, runs: map[string]run{}}
	_ = os.Unsetenv(claimEnv)
	for _, origin := range origins {
		if key := originKey(origin); key != "" {
			g.allowed[key] = true
		}
	}
	return g
}

func (g *Guard) ShellKey() string {
	if g.shell {
		return g.window
	}
	return ""
}

func (g *Guard) PageKey() string {
	g.mu.Lock()
	defer g.mu.Unlock()
	if g.shell || g.given {
		return ""
	}
	g.given = true
	return g.window
}

func (g *Guard) WriteAgentKey(folder string) error {
	return userfile.Write(filepath.Join(folder, AgentFile), []byte(g.agent))
}

func (g *Guard) DropAgentKey(folder string) {
	path := filepath.Join(folder, AgentFile)
	if raw, err := os.ReadFile(path); err == nil && string(raw) == g.agent {
		if err := os.Remove(path); err != nil && !errors.Is(err, fs.ErrNotExist) {
			return
		}
	}
}

func (g *Guard) Issue(label string, paths ...string) string {
	token := random(24)
	g.mu.Lock()
	defer g.mu.Unlock()
	g.runs[token] = run{paths, label}
	return token
}

func (g *Guard) Revoke(token string) {
	g.mu.Lock()
	defer g.mu.Unlock()
	delete(g.runs, token)
}

func (g *Guard) runOf(given string) (run, bool) {
	g.mu.Lock()
	defer g.mu.Unlock()
	found, ok := run{}, false
	for token, entry := range g.runs {
		if same(given, token) {
			found, ok = entry, true
		}
	}
	return found, ok
}

func same(given, key string) bool {
	return given != "" && key != "" && subtle.ConstantTimeCompare([]byte(given), []byte(key)) == 1
}

func within(path string, prefixes ...string) bool {
	for _, p := range prefixes {
		if path == p || strings.HasPrefix(path, p+"/") {
			return true
		}
	}
	return false
}

func hostOf(value string) string {
	value = strings.ToLower(strings.TrimSpace(value))
	if rest, ok := strings.CutPrefix(value, "["); ok {
		host, _, _ := strings.Cut(rest, "]")
		return host
	}
	if strings.Count(value, ":") == 1 {
		host, _, _ := strings.Cut(value, ":")
		return host
	}
	return value
}

func Loopback(host string) bool {
	switch hostOf(host) {
	case "127.0.0.1", "localhost", "::1":
		return true
	}
	return false
}

func originKey(value string) string {
	u, err := url.Parse(strings.TrimSpace(value))
	if err != nil || u.Scheme == "" || u.Hostname() == "" {
		return ""
	}
	port := u.Port()
	if port == "" {
		port = map[string]string{"http": "80", "https": "443"}[strings.ToLower(u.Scheme)]
	}
	return strings.ToLower(u.Scheme) + "|" + strings.ToLower(u.Hostname()) + "|" + port
}

func (g *Guard) originOK(r *http.Request) bool {
	if !Loopback(r.Host) {
		return false
	}
	origins := r.Header.Values("Origin")
	if len(origins) == 0 {
		return !strings.EqualFold(strings.TrimSpace(r.Header.Get("Sec-Fetch-Site")), "cross-site")
	}
	key := originKey(origins[0])
	if len(origins) > 1 || key == "" {
		return false
	}
	return g.allowed[key] || key == originKey("http://"+r.Host)
}

func Caller(r *http.Request) string {
	who, _ := r.Context().Value(callerKey{}).(string)
	return who
}

func Tab(caller string) (string, bool) { return strings.CutPrefix(caller, tabMark) }

func deny(w http.ResponseWriter, status int, detail string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_, _ = w.Write([]byte(jsonx.Text(map[string]string{"detail": detail})))
}

func (g *Guard) Wrap(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !g.originOK(r) {
			deny(w, http.StatusForbidden, "FormStarter answers this computer's own window and agents only")
			return
		}
		path := r.URL.Path
		if r.Method == http.MethodOptions || path == "/api/health" || !within(path, "/api", "/mcp") {
			next.ServeHTTP(w, r)
			return
		}
		given := r.Header.Get(Header)
		if path == ClaimPath {
			if given == "" && same(r.Header.Get(ClaimHeader), g.claim) {
				next.ServeHTTP(w, r)
				return
			}
			deny(w, http.StatusUnauthorized, "A valid X-FormStarter-Token is required")
			return
		}
		socket := strings.EqualFold(r.Header.Get("Upgrade"), "websocket")
		if same(given, g.window) || socket && same(r.URL.Query().Get("token"), g.window) {
			next.ServeHTTP(w, r)
			return
		}
		if entry, ok := g.runOf(given); ok {
			if !within(path, entry.paths...) {
				deny(w, http.StatusForbidden, "This token is an agent tab's and is good only for its own routes")
				return
			}
			next.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), callerKey{}, tabMark+entry.label)))
			return
		}
		if same(given, g.agent) {
			if !within(path, "/mcp") {
				deny(w, http.StatusForbidden, "This key is an agent's and is good only for /mcp; the window's routes answer the FormStarter window alone")
				return
			}
			next.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), callerKey{}, Agent)))
			return
		}
		deny(w, http.StatusUnauthorized, "A valid X-FormStarter-Token is required")
	})
}
