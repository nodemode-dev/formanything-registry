package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"slices"
	"strings"

	"formstarter-engine/internal/config"
)

const (
	target = "NOTICES.txt"
	rule   = "=============================================================================="
)

var (
	targets  = []string{"linux/amd64", "linux/arm64", "darwin/amd64", "darwin/arm64", "windows/amd64", "windows/arm64"}
	licence  = regexp.MustCompile(`(?i)^(licen[cs]e|copying|notice|patents)([.-].*)?$`)
	unwanted = regexp.MustCompile(`(?i)GNU (AFFERO |LESSER )?GENERAL PUBLIC LICENSE`)
)

type module struct {
	Path    string
	Version string
	Main    bool
	Dir     string
}

func command(env []string, words ...string) ([]byte, error) {
	cmd := exec.Command("go", words...)
	cmd.Env, cmd.Stderr = append(os.Environ(), env...), os.Stderr
	return cmd.Output()
}

func shipped() ([]module, error) {
	found := map[string]module{}
	for _, one := range targets {
		system, arch, _ := strings.Cut(one, "/")
		out, err := command([]string{"GOOS=" + system, "GOARCH=" + arch, "CGO_ENABLED=0"}, "list", "-deps", "-json=Dir,ImportPath,Module", ".")
		if err != nil {
			return nil, err
		}
		for list := json.NewDecoder(bytes.NewReader(out)); list.More(); {
			var entry struct {
				Dir        string
				ImportPath string
				Module     *module
			}
			if err := list.Decode(&entry); err != nil {
				return nil, err
			}
			if entry.Module == nil || entry.Module.Main {
				continue
			}
			found[entry.Module.Path] = *entry.Module
			if held, err := texts(entry.Dir); entry.Dir != entry.Module.Dir && err == nil && held != "" {
				found[entry.ImportPath] = module{Path: entry.ImportPath, Version: "(inside " + entry.Module.Path + ")", Dir: entry.Dir}
			}
		}
	}
	out := []module{}
	for _, m := range found {
		out = append(out, m)
	}
	slices.SortFunc(out, func(a, b module) int { return strings.Compare(a.Path, b.Path) })
	return out, nil
}

func texts(folder string) (string, error) {
	entries, err := os.ReadDir(folder)
	if err != nil {
		return "", err
	}
	var out strings.Builder
	for _, entry := range entries {
		if entry.IsDir() || !licence.MatchString(entry.Name()) {
			continue
		}
		raw, err := os.ReadFile(filepath.Join(folder, entry.Name()))
		if err != nil {
			return "", err
		}
		if unwanted.Match(raw) {
			return "", fmt.Errorf("%s holds a licence that is not permissive: %s", folder, entry.Name())
		}
		fmt.Fprintf(&out, "\n[%s]\n\n%s\n", entry.Name(), strings.TrimSpace(strings.ReplaceAll(string(raw), "\r\n", "\n")))
	}
	if out.Len() == 0 {
		return "", fmt.Errorf("%s has no licence file", folder)
	}
	return out.String(), nil
}

func write() (string, error) {
	modules, err := shipped()
	if err != nil {
		return "", err
	}
	root, err := command(nil, "env", "GOROOT")
	if err != nil {
		return "", err
	}
	modules = append([]module{{Path: "The Go standard library and runtime", Dir: strings.TrimSpace(string(root))}}, modules...)
	var out strings.Builder
	fmt.Fprintf(&out, "%s: third-party notices of the engine\n\nThe licence texts of the software compiled into the %s-engine program.\nWritten by `go run ./tools/notices` in engine/; never edited by hand.\n", config.AppName, config.AppID)
	for _, m := range modules {
		text, err := texts(m.Dir)
		if err != nil {
			return "", err
		}
		fmt.Fprintf(&out, "\n%s\n%s\n%s", rule, strings.TrimSpace(m.Path+" "+m.Version), text)
	}
	return out.String(), nil
}

func main() {
	text, err := write()
	if err != nil {
		fmt.Fprintln(os.Stderr, "notices:", err)
		os.Exit(1)
	}
	if len(os.Args) > 1 && os.Args[1] == "-check" {
		held, err := os.ReadFile(target)
		if err != nil || string(held) != text {
			fmt.Fprintln(os.Stderr, "notices: NOTICES.txt does not match what the engine is built from; run go run ./tools/notices in engine/")
			os.Exit(1)
		}
		fmt.Println("notices: NOTICES.txt matches")
		return
	}
	if err := os.WriteFile(target, []byte(text), 0o644); err != nil {
		fmt.Fprintln(os.Stderr, "notices:", err)
		os.Exit(1)
	}
	fmt.Println("notices: wrote NOTICES.txt")
}
