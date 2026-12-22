package terminal

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"os/exec"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"time"
	"unicode/utf8"

	"formstarter-engine/internal/config"
)

const (
	scrollback = 256 * 1024
	maxTabs    = 16
	hangup     = time.Second
	minCols    = 10
	minRows    = 4
	maxCols    = 500
	maxRows    = 200
	Shell      = "shell"
	Feed       = "agent"
)

var engineSecrets = []string{"FORMSTARTER_TOKEN", "FORMSTARTER_WINDOW_KEY_STDOUT", "FORMSTARTER_WINDOW_CLAIM", "FORMSTARTER_TAB_TOKEN", "FORMSTARTER_MCP_URL"}

var (
	ErrNone    = errors.New("There is no such terminal.")
	ErrFull    = fmt.Errorf("FormStarter keeps at most %d terminal tabs. Close one first.", maxTabs)
	ErrNothing = errors.New("This tab has no program to restart.")
)

type proc interface {
	io.ReadWriter
	resize(cols, rows uint16) error
	done() <-chan struct{}
	code() int
	end(grace time.Duration)
	release()
}

type Record struct {
	ID     string `json:"id"`
	Title  string `json:"title"`
	Alive  bool   `json:"alive"`
	Kind   string `json:"kind"`
	Tip    string `json:"tip"`
	Status string `json:"status,omitempty"`
}

type Event struct {
	Text   string
	Status *string
	Exit   bool
}

type Opening struct {
	Title   string
	Kind    string
	Folder  string
	Cols    int
	Rows    int
	Argv    []string
	Again   []string
	Env     []string
	OnClose []func()
}

type Session struct {
	id      string
	title   string
	kind    string
	folder  string
	again   []string
	env     []string
	onClose []func()

	mu         sync.Mutex
	p          proc
	gen        int
	alive      bool
	status     string
	chunks     []string
	size       int
	total      int
	cols, rows int
	watchers   map[chan Event]bool
}

type Desk struct {
	mu   sync.Mutex
	tabs []*Session
	port atomic.Int32
}

func New() *Desk {
	d := &Desk{}
	d.port.Store(config.EnginePort)
	return d
}

func Available() bool {
	ok, _ := supported()
	return ok
}

func (d *Desk) SetPort(port int) { d.port.Store(int32(port)) }

func (d *Desk) Port() int { return int(d.port.Load()) }

func (d *Desk) Env() []string {
	out := []string{}
	for _, entry := range os.Environ() {
		name, _, _ := strings.Cut(entry, "=")
		if !slices.Contains(engineSecrets, name) && !config.FromEnvFile(name) {
			out = append(out, entry)
		}
	}
	return append(out, "TERM=xterm-256color", "COLORTERM=truecolor", "FORMSTARTER_TERMINAL=1", fmt.Sprintf("FORMSTARTER_ENGINE_URL=http://127.0.0.1:%d", d.Port()))
}

func WorkFolder() string {
	if raw := config.Expand(strings.TrimSpace(os.Getenv("FORMSTARTER_TERMINAL_DIR"))); raw != "" && isFolder(raw) {
		return raw
	}
	if repo := config.RepoFolder(); repo != "" {
		return repo
	}
	if home, err := os.UserHomeDir(); err == nil {
		return home
	}
	return string(os.PathSeparator)
}

func isFolder(path string) bool {
	st, err := os.Stat(path)
	return err == nil && st.IsDir()
}

func (d *Desk) find(id string) *Session {
	d.mu.Lock()
	defer d.mu.Unlock()
	at := slices.IndexFunc(d.tabs, func(s *Session) bool { return s.id == id })
	if at < 0 {
		return nil
	}
	return d.tabs[at]
}

func (d *Desk) First(match func(Record) bool) *Session {
	d.mu.Lock()
	defer d.mu.Unlock()
	for _, s := range d.tabs {
		if match(s.Record()) {
			return s
		}
	}
	return nil
}

func (d *Desk) List() []Record {
	d.mu.Lock()
	defer d.mu.Unlock()
	out := []Record{}
	for _, s := range d.tabs {
		out = append(out, s.Record())
	}
	return out
}

func newID() string {
	raw := make([]byte, 6)
	_, _ = rand.Read(raw)
	return hex.EncodeToString(raw)
}

func clamp(n, low, high int) int { return min(max(n, low), high) }

func (d *Desk) Open(o Opening) (*Session, error) {
	if o.Folder == "" {
		o.Folder = WorkFolder()
	}
	if !isFolder(o.Folder) {
		return nil, &fs.PathError{Op: "open", Path: o.Folder, Err: fs.ErrNotExist}
	}
	if o.Kind == "" {
		o.Kind = Shell
	}
	if o.Env == nil {
		o.Env = d.Env()
	}
	if len(o.Argv) == 0 {
		o.Argv = shellArgv()
	}
	if o.Again == nil {
		o.Again = o.Argv
	}
	s := &Session{id: newID(), title: o.Title, kind: o.Kind, folder: o.Folder, again: o.Again, env: o.Env, onClose: o.OnClose,
		cols: clamp(o.Cols, minCols, maxCols), rows: clamp(o.Rows, minRows, maxRows), watchers: map[chan Event]bool{}}
	d.mu.Lock()
	defer d.mu.Unlock()
	if len(d.tabs) >= maxTabs {
		return nil, ErrFull
	}
	if s.title == "" {
		shells := 0
		for _, tab := range d.tabs {
			if tab.kind == Shell {
				shells++
			}
		}
		s.title = fmt.Sprintf("Terminal %d", shells+1)
	}
	if err := s.start(o.Argv); err != nil {
		return nil, err
	}
	d.tabs = append(d.tabs, s)
	return s, nil
}

func (d *Desk) Feed(title string) (s *Session, made bool) {
	d.mu.Lock()
	defer d.mu.Unlock()
	for _, tab := range d.tabs {
		if tab.kind == Feed {
			return tab, false
		}
	}
	s = &Session{id: newID(), title: title, kind: Feed, alive: true, watchers: map[chan Event]bool{}}
	d.tabs = append(d.tabs, s)
	return s, true
}

func (d *Desk) Restart(id string) (Record, error) {
	s := d.find(id)
	if s == nil {
		return Record{}, ErrNone
	}
	if s.kind == Feed {
		return Record{}, ErrNothing
	}
	s.halt()
	s.mu.Lock()
	s.chunks, s.size = nil, 0
	s.tell(Event{Text: "\x1bc"})
	s.mu.Unlock()
	if err := s.start(s.again); err != nil {
		return Record{}, err
	}
	return s.Record(), nil
}

func (d *Desk) Close(id string) {
	d.mu.Lock()
	at := slices.IndexFunc(d.tabs, func(s *Session) bool { return s.id == id })
	if at < 0 {
		d.mu.Unlock()
		return
	}
	s := d.tabs[at]
	d.tabs = slices.Delete(d.tabs, at, at+1)
	d.mu.Unlock()
	s.halt()
	for _, done := range s.onClose {
		done()
	}
	s.mu.Lock()
	s.tell(Event{Exit: true})
	s.mu.Unlock()
}

func (d *Desk) CloseAll() {
	var wait sync.WaitGroup
	for _, tab := range d.List() {
		wait.Go(func() { d.Close(tab.ID) })
	}
	wait.Wait()
}

func (d *Desk) Write(id, text string) {
	if s := d.find(id); s != nil {
		s.Type(text)
	}
}

func (d *Desk) Resize(id string, cols, rows int) {
	if s := d.find(id); s != nil {
		s.resize(cols, rows)
	}
}

func (d *Desk) Attach(id string) (*Session, bool) {
	s := d.find(id)
	return s, s != nil
}

func (s *Session) Record() Record {
	s.mu.Lock()
	defer s.mu.Unlock()
	return Record{s.id, s.title, s.alive, s.kind, s.folder, s.status}
}

func (s *Session) start(argv []string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	p, err := start(argv, s.folder, s.env, uint16(s.cols), uint16(s.rows))
	if err != nil {
		return err
	}
	s.gen++
	s.p, s.alive = p, true
	go s.pump(p, s.gen)
	return nil
}

func whole(held []byte) int {
	for back := 1; back <= min(len(held), utf8.UTFMax-1); back++ {
		lead := held[len(held)-back]
		if utf8.RuneStart(lead) {
			if !utf8.FullRune(held[len(held)-back:]) {
				return len(held) - back
			}
			break
		}
	}
	return len(held)
}

func (s *Session) pump(p proc, gen int) {
	read := make(chan struct{})
	go func() {
		defer close(read)
		chunk, held := make([]byte, 32*1024), []byte{}
		for {
			n, err := p.Read(chunk)
			held = append(held, chunk[:n]...)
			cut := whole(held)
			if err != nil {
				cut = len(held)
			}
			if cut > 0 {
				s.keep(strings.ToValidUTF8(string(held[:cut]), "\uFFFD"), gen)
				held = append([]byte{}, held[cut:]...)
			}
			if err != nil {
				return
			}
		}
	}()
	<-p.done()
	select {
	case <-read:
	case <-time.After(drain):
	}
	p.end(0)
	p.release()
	select {
	case <-read:
	case <-time.After(2 * time.Second):
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.gen == gen {
		s.p, s.alive = nil, false
		s.tell(Event{Exit: true})
	}
}

func (s *Session) keep(text string, gen int) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.gen != gen {
		return
	}
	s.chunks = append(s.chunks, text)
	s.size += len(text)
	s.total += len(text)
	for s.size > scrollback && len(s.chunks) > 1 {
		s.size -= len(s.chunks[0])
		s.chunks = s.chunks[1:]
	}
	s.tell(Event{Text: text})
}

func (s *Session) tell(e Event) {
	for watcher := range s.watchers {
		select {
		case watcher <- e:
		default:
		}
	}
}

func (s *Session) halt() {
	s.mu.Lock()
	p := s.p
	s.gen++
	s.p, s.alive = nil, false
	s.mu.Unlock()
	if p != nil {
		p.end(hangup)
	}
}

func (s *Session) Watch() (first []Event, watcher chan Event) {
	s.mu.Lock()
	defer s.mu.Unlock()
	watcher = make(chan Event, 4096)
	s.watchers[watcher] = true
	first = []Event{{Text: strings.Join(s.chunks, "")}}
	if !s.alive {
		first = append(first, Event{Exit: true})
	}
	if s.status != "" {
		status := s.status
		first = append(first, Event{Status: &status})
	}
	return first, watcher
}

func (s *Session) Leave(watcher chan Event) {
	s.mu.Lock()
	defer s.mu.Unlock()
	delete(s.watchers, watcher)
}

func (s *Session) Heard() (total int, alive bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.total, s.alive
}

func (s *Session) Type(text string) {
	s.mu.Lock()
	p := s.p
	s.mu.Unlock()
	if p != nil {
		_, _ = p.Write([]byte(text))
	}
}

func (s *Session) resize(cols, rows int) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.cols, s.rows = clamp(cols, minCols, maxCols), clamp(rows, minRows, maxRows)
	if s.p != nil {
		_ = s.p.resize(uint16(s.cols), uint16(s.rows))
	}
}

func (s *Session) Print(text string) {
	s.mu.Lock()
	gen := s.gen
	s.mu.Unlock()
	s.keep(strings.ReplaceAll(strings.ReplaceAll(text, "\r\n", "\n"), "\n", "\r\n"), gen)
}

func (s *Session) SetStatus(text string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.status != text {
		s.status = text
		s.tell(Event{Status: &text})
	}
}

func look(names ...string) string {
	for _, name := range names {
		if path, err := exec.LookPath(name); err == nil {
			return path
		}
	}
	return ""
}
