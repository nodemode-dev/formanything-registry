package lifecycle

import (
	"fmt"
	"io"
	"log/slog"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
)

const (
	logName  = "formstarter-engine.log"
	logBytes = 1 << 20
	logKept  = 3
)

var secret = regexp.MustCompile(`(token=)[^&\s"']+`)

type logFile struct {
	mu    sync.Mutex
	path  string
	limit int64
	size  int64
	file  *os.File
}

func StartLog(folder string) (*slog.Logger, io.Closer, error) {
	path := filepath.Join(folder, "Logs", logName)
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return nil, nil, err
	}
	out := &logFile{path: path, limit: logBytes}
	if limit, err := strconv.ParseInt(os.Getenv("FORMSTARTER_LOG_BYTES"), 10, 64); err == nil {
		out.limit = max(limit, 1024)
	}
	if err := out.open(); err != nil {
		return nil, nil, err
	}
	level := slog.LevelInfo
	_ = level.UnmarshalText([]byte(strings.Replace(strings.ToUpper(os.Getenv("FORMSTARTER_LOG_LEVEL")), "WARNING", "WARN", 1)))
	return slog.New(slog.NewTextHandler(out, &slog.HandlerOptions{Level: level})), out, nil
}

func (l *logFile) open() error {
	file, err := os.OpenFile(l.path, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	l.file, l.size = file, 0
	if st, err := file.Stat(); err == nil {
		l.size = st.Size()
	}
	return nil
}

func (l *logFile) roll() error {
	_ = l.file.Close()
	for n := logKept; n > 0; n-- {
		from := l.path
		if n > 1 {
			from = fmt.Sprintf("%s.%d", l.path, n-1)
		}
		_ = os.Rename(from, fmt.Sprintf("%s.%d", l.path, n))
	}
	return l.open()
}

func (l *logFile) Write(line []byte) (int, error) {
	l.mu.Lock()
	defer l.mu.Unlock()
	clean := secret.ReplaceAll(line, []byte("${1}[hidden]"))
	if l.size > 0 && l.size+int64(len(clean)) > l.limit {
		if err := l.roll(); err != nil {
			return 0, err
		}
	}
	n, err := l.file.Write(clean)
	l.size += int64(n)
	if err != nil {
		return 0, err
	}
	return len(line), nil
}

func (l *logFile) Close() error {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.file.Close()
}
