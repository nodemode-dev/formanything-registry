package reach

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	"formstarter-engine/internal/config"
	"formstarter-engine/internal/guard"
	"formstarter-engine/internal/lifecycle"
)

const (
	probe = 1500 * time.Millisecond
	call  = 5 * time.Minute
)

var (
	ErrAddress = errors.New("The engine address must be 127.0.0.1 or localhost; the agent key is never sent elsewhere.")
	ErrClosed  = errors.New("refused")
	ErrLost    = errors.New("lost")
)

type Refused struct{ Said string }

func (r *Refused) Error() string { return r.Said }

type Health struct {
	App     string `json:"app"`
	Data    string `json:"data"`
	Restart bool   `json:"restart"`
}

var client = &http.Client{
	Transport:     &http.Transport{Proxy: nil},
	CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
}

func Address(connect, folder string) (string, error) {
	address := connect
	if address == "" || address == "auto" {
		address = os.Getenv("FORMSTARTER_URL")
	}
	if address == "" {
		port := lifecycle.RunningPort(folder)
		if port == 0 {
			port, _ = config.Port()
		}
		if port == 0 {
			port = config.EnginePort
		}
		address = fmt.Sprintf("http://127.0.0.1:%d", port)
	}
	if !strings.Contains(address, "://") {
		address = "http://" + address
	}
	u, err := url.Parse(address)
	if err != nil || u.Scheme != "http" || !guard.Loopback(u.Host) {
		return "", ErrAddress
	}
	return "http://" + u.Host, nil
}

func Ask(address string) (Health, bool) {
	quick := *client
	quick.Timeout = probe
	res, err := quick.Get(address + "/api/health")
	if err != nil {
		return Health{}, false
	}
	defer func() { _ = res.Body.Close() }()
	var found Health
	if json.NewDecoder(io.LimitReader(res.Body, 1<<16)).Decode(&found) != nil {
		return Health{}, false
	}
	return found, found.App == config.AppID
}

func OtherFolder(address, folder string) string {
	return fmt.Sprintf("The FormStarter engine at %s serves another data folder, not %s: stop that engine, or start one for this folder on a port of its own with FORMSTARTER_PORT, then try again.", address, folder)
}

const Restart = "The running FormStarter engine started before its code last changed, so it still runs the old code: restart it (stop the app and start it again) to use the new code."

func Key(folder string) (string, error) {
	if token := os.Getenv("FORMSTARTER_TOKEN"); token != "" {
		return token, nil
	}
	raw, err := os.ReadFile(filepath.Join(folder, guard.AgentFile))
	if err != nil {
		return "", fmt.Errorf("Cannot read the agent key file in %s.", folder)
	}
	return strings.TrimSpace(string(raw)), nil
}

func Send(address, key string, line []byte, version, agent string) ([]byte, error) {
	req, err := http.NewRequest(http.MethodPost, address+"/mcp", bytes.NewReader(line))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Accept", "application/json")
	req.Header.Set(guard.Header, key)
	if agent != "" {
		req.Header.Set("X-FormStarter-Agent", agent)
	}
	if version != "" {
		req.Header.Set("MCP-Protocol-Version", version)
	}
	patient := *client
	patient.Timeout = call
	res, err := patient.Do(req)
	if err != nil {
		if refusedByHost(err) {
			return nil, ErrClosed
		}
		return nil, fmt.Errorf("%w: %v", ErrLost, err)
	}
	defer func() { _ = res.Body.Close() }()
	body, err := io.ReadAll(res.Body)
	if err != nil {
		return nil, fmt.Errorf("%w: %v", ErrLost, err)
	}
	if res.StatusCode >= 300 {
		var said struct {
			Detail string `json:"detail"`
		}
		if json.Unmarshal(body, &said) != nil || said.Detail == "" {
			said.Detail = strings.ToValidUTF8(string(body[:min(len(body), 300)]), "")
		}
		return nil, &Refused{fmt.Sprintf("HTTP %d: %s", res.StatusCode, said.Detail)}
	}
	return body, nil
}

func refusedByHost(err error) bool {
	const windowsRefused = syscall.Errno(10061)
	return errors.Is(err, syscall.ECONNREFUSED) || errors.Is(err, windowsRefused)
}
