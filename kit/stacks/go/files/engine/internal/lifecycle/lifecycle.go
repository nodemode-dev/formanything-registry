package lifecycle

import (
	"encoding/json"
	"fmt"
	"io/fs"
	"log/slog"
	"math"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"

	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/userfile"
)

const (
	lockName  = "engine.lock"
	portName  = "engine.port"
	keptName  = "window.port"
	shellEnv  = "FORMSTARTER_SHELL_PID"
	slack     = 3.0
	oldSlack  = 180.0
	endWait   = 5 * time.Second
	lookEvery = 2 * time.Second
)

var Started = time.Now()

type holder struct {
	PID       int     `json:"pid"`
	Started   float64 `json:"started"`
	Born      float64 `json:"born"`
	Shell     *int    `json:"shell"`
	ShellBorn float64 `json:"shellBorn"`
}

type Running struct{ Said string }

func (r *Running) Error() string { return r.Said }

func ShellPID() int {
	pid, err := strconv.Atoi(os.Getenv(shellEnv))
	if err != nil || pid <= 0 {
		return 0
	}
	return pid
}

func unixSeconds(t time.Time) float64 { return float64(t.UnixMicro()) / 1e6 }

func sameProcess(pid int, was float64) bool {
	if !alive(pid) {
		return false
	}
	if was == 0 {
		return true
	}
	seen := born(pid)
	return seen > 0 && math.Abs(seen-was) <= slack
}

func (h holder) state(shell int) string {
	if h.PID <= 0 || h.PID == os.Getpid() || !alive(h.PID) {
		return "free"
	}
	switch {
	case h.Born > 0:
		if !sameProcess(h.PID, h.Born) {
			return "free"
		}
	case h.Started > 0:
		if seen := born(h.PID); seen == 0 || h.Started-seen < -slack || h.Started-seen > oldSlack {
			return "free"
		}
	default:
		return "busy"
	}
	if h.Shell == nil {
		if shell > 0 {
			return "leftover"
		}
		return "busy"
	}
	if *h.Shell <= 0 || sameProcess(*h.Shell, h.ShellBorn) {
		return "busy"
	}
	return "leftover"
}

func end(pid int) bool {
	for _, last := range []bool{false, true} {
		stopProcess(pid, last)
		until := time.Now().Add(endWait)
		for alive(pid) && time.Now().Before(until) {
			time.Sleep(100 * time.Millisecond)
		}
		if !alive(pid) {
			return true
		}
	}
	return false
}

func Claim(folder string, log *slog.Logger) error {
	path := filepath.Join(folder, lockName)
	var found holder
	if raw, err := os.ReadFile(path); err == nil && json.Unmarshal(raw, &found) != nil {
		found = holder{}
	}
	shell := ShellPID()
	switch found.state(shell) {
	case "busy":
		return &Running{fmt.Sprintf("FormStarter is already running on %s (engine process %d).", folder, found.PID)}
	case "leftover":
		if !end(found.PID) {
			return &Running{fmt.Sprintf("FormStarter could not stop an engine that was left running on %s (engine process %d).", folder, found.PID)}
		}
		log.Warn("ended an engine left running by a FormStarter window that has closed", "pid", found.PID)
	}
	mine := holder{PID: os.Getpid(), Started: math.Floor(unixSeconds(Started)), Born: born(os.Getpid()), Shell: &shell, ShellBorn: born(shell)}
	return userfile.Write(path, []byte(jsonx.Text(mine)))
}

func Release(folder string) {
	for _, name := range []string{lockName, portName} {
		path := filepath.Join(folder, name)
		var found holder
		if raw, err := os.ReadFile(path); err == nil && json.Unmarshal(raw, &found) == nil && found.PID == os.Getpid() {
			_ = os.Remove(path)
		}
	}
}

func KeptPort(folder string) int {
	raw, err := os.ReadFile(filepath.Join(folder, keptName))
	if err != nil {
		return 0
	}
	port, err := strconv.Atoi(strings.TrimSpace(string(raw)))
	if err != nil || port < 1024 || port > 65535 {
		return 0
	}
	return port
}

func AnnouncePort(folder string, port int, keep bool) error {
	if err := userfile.Write(filepath.Join(folder, portName), []byte(jsonx.Text(map[string]int{"pid": os.Getpid(), "port": port}))); err != nil {
		return err
	}
	if keep {
		return userfile.Write(filepath.Join(folder, keptName), []byte(strconv.Itoa(port)+"\n"))
	}
	return nil
}

func RunningPort(folder string) int {
	raw, err := os.ReadFile(filepath.Join(folder, portName))
	var found struct{ Port int }
	if err != nil || json.Unmarshal(raw, &found) != nil {
		return 0
	}
	return found.Port
}

func Writable(folder string) error {
	if err := os.MkdirAll(folder, 0o755); err != nil {
		return err
	}
	trial, err := os.CreateTemp(folder, ".writable-*")
	if err != nil {
		return err
	}
	_ = trial.Close()
	return os.Remove(trial.Name())
}

func SourceNewer(folder string) func() bool {
	var mu sync.Mutex
	var looked time.Time
	var newer bool
	return func() bool {
		if folder == "" {
			return false
		}
		mu.Lock()
		defer mu.Unlock()
		if time.Since(looked) < lookEvery {
			return newer
		}
		looked, newer = time.Now(), false
		_ = filepath.WalkDir(folder, func(path string, entry fs.DirEntry, err error) error {
			if err != nil || entry.IsDir() || filepath.Ext(path) != ".go" {
				return nil
			}
			if st, err := entry.Info(); err == nil && st.ModTime().After(Started) {
				newer = true
				return fs.SkipAll
			}
			return nil
		})
		return newer
	}
}
