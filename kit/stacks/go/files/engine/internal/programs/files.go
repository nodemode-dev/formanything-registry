package programs

import (
	"bytes"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sync"

	"formstarter-engine/internal/guard"
	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/userfile"
)

type files struct {
	mu     sync.Mutex
	folder string
	made   []string
}

func (f *files) write(folder, ending, text string) (string, error) {
	raw := make([]byte, 8)
	_, _ = rand.Read(raw)
	if err := os.MkdirAll(folder, 0o700); err != nil {
		return "", err
	}
	path := filepath.Join(folder, hex.EncodeToString(raw)+ending)
	if err := userfile.Write(path, []byte(text)); err != nil {
		return "", err
	}
	f.mu.Lock()
	defer f.mu.Unlock()
	f.made = append(f.made, path)
	return path, nil
}

func (f *files) keep(ending, text string) (string, error) { return f.write(f.folder, ending, text) }

func (f *files) beside(folder, ending, text string) (string, error) {
	path, err := f.write(filepath.Join(folder, besideDir), ending, text)
	return filepath.Join(besideDir, filepath.Base(path)), err
}

func (f *files) drop() {
	f.mu.Lock()
	defer f.mu.Unlock()
	for _, path := range f.made {
		_ = os.Remove(path)
		if filepath.Base(filepath.Dir(path)) == besideDir {
			_ = os.Remove(filepath.Dir(path))
		}
	}
	f.made = nil
}

func readServers(path string) (whole, servers map[string]any, err error) {
	whole = map[string]any{}
	raw, err := os.ReadFile(path)
	if errors.Is(err, fs.ErrNotExist) || err == nil && len(bytes.TrimSpace(raw)) == 0 {
		return whole, map[string]any{}, nil
	}
	if err != nil {
		return nil, nil, err
	}
	unreadable := fmt.Errorf("%s is not an MCP servers file FormStarter can read, so it was left alone", path)
	if json.Unmarshal(raw, &whole) != nil || whole == nil {
		return nil, nil, unreadable
	}
	held, there := whole["mcpServers"]
	servers, ok := held.(map[string]any)
	if there && !ok {
		return nil, nil, unreadable
	}
	if servers == nil {
		servers = map[string]any{}
	}
	return whole, servers, nil
}

func writeServers(path string, whole, servers map[string]any) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o700); err != nil {
		return err
	}
	whole["mcpServers"] = servers
	return userfile.Write(path, []byte(jsonx.Pretty(whole)+"\n"))
}

func serverPath(kind, folder string) string {
	return filepath.Join(append([]string{folder}, serverFile[kind]...)...)
}

func addServer(kind, folder string, port int, token string) error {
	path := serverPath(kind, folder)
	whole, servers, err := readServers(path)
	if err != nil {
		return err
	}
	entry := map[string]any{"headers": map[string]any{guard.Header: token}}
	if kind == "grok" {
		entry["type"], entry["url"] = "http", mcpURL(port)
	} else {
		entry["serverUrl"] = mcpURL(port)
	}
	servers[server] = entry
	return writeServers(path, whole, servers)
}

func removeServer(kind, folder, token string) {
	path := serverPath(kind, folder)
	whole, servers, err := readServers(path)
	if err != nil {
		return
	}
	entry, _ := servers[server].(map[string]any)
	headers, _ := entry["headers"].(map[string]any)
	if headers[guard.Header] != token {
		return
	}
	delete(servers, server)
	_ = writeServers(path, whole, servers)
}

func writeCursor(folder string) error {
	path := filepath.Join(folder, ".cursor", "mcp.json")
	whole, servers, err := readServers(path)
	if err != nil {
		return err
	}
	servers[server] = map[string]any{"url": "${env:" + urlVar + "}", "headers": map[string]any{guard.Header: "${env:" + tokenVar + "}"}}
	return writeServers(path, whole, servers)
}

func writeIfChanged(path string, text []byte) error {
	if had, err := os.ReadFile(path); err == nil && bytes.Equal(had, text) {
		return nil
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	return userfile.Write(path, text)
}

func copySkill(source fs.FS, target string) error {
	wanted := map[string]bool{}
	err := fs.WalkDir(source, ".", func(rel string, entry fs.DirEntry, err error) error {
		if err != nil || entry.IsDir() || entry.Name() == ".DS_Store" {
			return err
		}
		raw, err := fs.ReadFile(source, rel)
		if err != nil {
			return err
		}
		path := filepath.Join(target, filepath.FromSlash(rel))
		wanted[path] = true
		return writeIfChanged(path, raw)
	})
	if err != nil {
		return err
	}
	return filepath.WalkDir(target, func(path string, entry fs.DirEntry, err error) error {
		if err != nil || entry.IsDir() || wanted[path] {
			return err
		}
		return os.Remove(path)
	})
}

func guideText(kind string) string {
	return "# " + title(kind) + " in FormStarter's agent dock\n\n" + tabNote + "\n\n" +
		"Read `.agents/skills/" + skill + "/SKILL.md` before the first change when it is here; it routes to the right sub-skill for each task.\n"
}

func writeGuide(kind, folder string) error {
	if source := skillFiles(); source != nil {
		if err := copySkill(source, filepath.Join(folder, ".agents", "skills", skill)); err != nil {
			return err
		}
	}
	if err := writeIfChanged(filepath.Join(folder, "AGENTS.md"), []byte(guideText(kind))); err != nil {
		return err
	}
	if kind != "cursor" {
		return nil
	}
	rule := "---\ndescription: FormStarter's agent dock tab\nalwaysApply: true\n---\n\n" + guideText(kind)
	return writeIfChanged(filepath.Join(folder, ".cursor", "rules", "formstarter.mdc"), []byte(rule))
}
