package config

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io/fs"
	"net"
	"os"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"sync"
)

const (
	AppID   = "formstarter"
	AppName = "FormStarter"
	Host    = "127.0.0.1"
)

const (
	WindowPort = 6280
	EnginePort = 8280
)

var (
	bundle  fs.FS
	envKeys = map[string]bool{}
	source  = sync.OnceValue(findSource)
)

func Prepare(inside fs.FS) {
	bundle = inside
	if folder := EngineFolder(); folder != "" {
		readEnvFile(filepath.Join(folder, ".env"))
	}
}

func findSource() string {
	exe, err := os.Executable()
	if err != nil {
		return ""
	}
	if real, err := filepath.EvalSymlinks(exe); err == nil {
		exe = real
	}
	folder := filepath.Dir(filepath.Dir(exe))
	if filepath.Base(filepath.Dir(exe)) != "bin" || !isFile(filepath.Join(folder, "go.mod")) {
		return ""
	}
	return folder
}

func EngineFolder() string { return source() }

func RepoFolder() string {
	if folder := source(); folder != "" {
		return filepath.Dir(folder)
	}
	return ""
}

func isFile(path string) bool {
	st, err := os.Stat(path)
	return err == nil && st.Mode().IsRegular()
}

func readEnvFile(path string) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return
	}
	for _, line := range strings.Split(string(raw), "\n") {
		key, value, ok := strings.Cut(strings.TrimSpace(line), "=")
		key, value = strings.TrimSpace(key), strings.TrimSpace(value)
		if !ok || key == "" || value == "" || strings.HasPrefix(key, "#") {
			continue
		}
		envKeys[key] = true
		if _, set := os.LookupEnv(key); !set {
			_ = os.Setenv(key, value)
		}
	}
}

func FromEnvFile(key string) bool { return envKeys[key] }

func Expand(path string) string {
	if path == "~" || strings.HasPrefix(path, "~/") {
		if home, err := os.UserHomeDir(); err == nil {
			return filepath.Join(home, path[1:])
		}
	}
	return path
}

func portable() string {
	exe, err := os.Executable()
	if err != nil {
		return ""
	}
	beside := filepath.Dir(exe)
	marked := isFile(filepath.Join(beside, "portable")) || isFile(filepath.Join(beside, "portable.txt"))
	if os.Getenv("FORMSTARTER_PORTABLE") == "1" || marked {
		return filepath.Join(beside, "FormStarterData")
	}
	return ""
}

func platformFolder() string {
	home, _ := os.UserHomeDir()
	switch runtime.GOOS {
	case "darwin":
		return filepath.Join(home, "Library", "Application Support", "FormStarter")
	case "windows":
		base := os.Getenv("APPDATA")
		if base == "" {
			base = filepath.Join(home, "AppData", "Roaming")
		}
		return filepath.Join(base, "FormStarter")
	}
	base := os.Getenv("XDG_DATA_HOME")
	if !filepath.IsAbs(base) {
		base = filepath.Join(home, ".local", "share")
	}
	return filepath.Join(base, "FormStarter")
}

func DataFolder() (folder, from string) {
	if raw := os.Getenv("FORMSTARTER_DATA_DIR"); raw != "" {
		folder, from = Expand(raw), "override"
	} else if beside := portable(); beside != "" {
		folder, from = beside, "portable"
	} else {
		folder, from = platformFolder(), "default"
	}
	if abs, err := filepath.Abs(folder); err == nil {
		folder = abs
	}
	return folder, from
}

func DataMark(folder string) string {
	if real, err := filepath.EvalSymlinks(folder); err == nil {
		folder = real
	}
	sum := sha256.Sum256([]byte(folder))
	return hex.EncodeToString(sum[:])[:16]
}

func WindowFiles() fs.FS {
	folder := Expand(os.Getenv("FORMSTARTER_DIST"))
	if folder == "" && RepoFolder() != "" {
		folder = filepath.Join(RepoFolder(), "frontend", "dist")
	}
	if folder != "" && isFile(filepath.Join(folder, "index.html")) {
		return os.DirFS(folder)
	}
	return inside("window", "index.html")
}

func SkillFiles() fs.FS {
	if repo := RepoFolder(); repo != "" {
		return os.DirFS(filepath.Join(repo, "skills"))
	}
	return inside("skills", "formstarter-driving/SKILL.md")
}

func inside(name, needs string) fs.FS {
	if bundle == nil {
		return nil
	}
	sub, err := fs.Sub(bundle, name)
	if err != nil {
		return nil
	}
	if _, err := fs.Stat(sub, needs); err != nil {
		return nil
	}
	return sub
}

func Desktop() bool { return os.Getenv("FORMSTARTER_DESKTOP") == "1" }

func ListenHost() string {
	if host := strings.TrimSpace(os.Getenv("FORMSTARTER_HOST")); host != "" {
		return host
	}
	return Host
}

func Port() (int, error) {
	raw := strings.TrimSpace(os.Getenv("FORMSTARTER_PORT"))
	if raw == "" {
		return 0, nil
	}
	port, err := strconv.Atoi(raw)
	if err != nil || port < 0 || port > 65535 {
		return 0, fmt.Errorf("FORMSTARTER_PORT is %q, which is not a port number", raw)
	}
	return port, nil
}

func Address(host string, port int) string { return net.JoinHostPort(host, strconv.Itoa(port)) }

func CORSOrigins() []string {
	if raw := os.Getenv("FORMSTARTER_CORS_ORIGINS"); raw != "" {
		out := []string{}
		for _, item := range strings.Split(raw, ",") {
			if item = strings.TrimSpace(item); item != "" {
				out = append(out, item)
			}
		}
		return out
	}
	return []string{fmt.Sprintf("http://localhost:%d", WindowPort), fmt.Sprintf("http://127.0.0.1:%d", WindowPort)}
}

func AllowedOrigins() []string {
	return append(CORSOrigins(),
		fmt.Sprintf("http://localhost:%d", WindowPort+1),
		fmt.Sprintf("http://127.0.0.1:%d", WindowPort+1),
		fmt.Sprintf("http://127.0.0.1:%d", EnginePort),
		"tauri://localhost",
		"http://tauri.localhost",
	)
}

func Platform() string {
	if runtime.GOOS == "windows" {
		return "win32"
	}
	return runtime.GOOS
}
