package agentlookup

import (
	"errors"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"strings"
)

const SpecSHA256 = "83cce4f6826747d70ade7f0340e69602187ca27b8e386e0f913ac06b5bfd911b"

type CommandLineRefused struct{ Message string }

func (e *CommandLineRefused) Error() string { return e.Message }

func (e *CommandLineRefused) Is(target error) bool { return target == ErrUnsafeArg }

var ErrUnsafeArg = errors.New("this text cannot be passed to the program on Windows through cmd.exe")

var batchEndings = []string{".cmd", ".bat"}

const refusal = "Windows starts this program through the command interpreter (cmd.exe), which would change or act on the text, so it " +
	"was not started. Pass long or special text through standard input or a file if the program supports it, or point " +
	"the setting at the program's .exe or node script so it starts without the command interpreter."

const (
	dp0Script = `"%(?:~dp0|dp0%)\\?([^"%\r\n]+?\.(?:js|cjs|mjs))"`
	dp0Exe    = `"%(?:~dp0|dp0%)\\?([^"%\r\n]+?\.exe)"`
	runnerRe  = `(?:"%_prog%"|(node|bun)(?:\.exe)?|"%(?:~dp0|dp0%)\\?(node|bun)\.exe")`
)

var (
	streamName  = regexp.MustCompile(`(?i)(?:::\$data)?[ .]*$`)
	shimScript  = regexp.MustCompile(`(?im)(?:^|&)[ \t]*@?` + runnerRe + `[ \t]+` + dp0Script + `[ \t]+%\*[ \t\r]*$`)
	shimExe     = regexp.MustCompile(`(?im)(?:^|&)[ \t]*@?` + dp0Exe + `[ \t]+%\*[ \t\r]*$`)
	shimSets    = regexp.MustCompile(`(?i)\bset[ \t]+"?([A-Za-z_]\w*)=`)
	shimProg    = regexp.MustCompile(`(?i)\bset[ \t]+"?_prog=([^"\r\n]*)`)
	progValue   = regexp.MustCompile(`(?i)^(?:%(?:~dp0|dp0%)\\?)?(node|bun)(?:\.exe)?$`)
	shimOwnVars = map[string]bool{"dp0": true, "_prog": true, "pathext": true, "node_path": true}
	cmdRefused  = regexp.MustCompile(`[&|<>^()!%"\x00-\x1f\x7f]`)
)

func windowsArgv(cmd []string, env []string) ([]string, error) {
	if direct := ShimTarget(cmd[0], env); direct != nil && !BatchFile(direct[0]) {
		return append(direct, cmd[1:]...), nil
	}
	words := cmd
	if err := CmdSafe(words); err != nil {
		shorter := make([]string, len(words))
		changed := false
		for i, w := range words {
			shorter[i] = w
			if strings.ContainsAny(w, " \t") {
				shorter[i] = ShortName(w)
				changed = changed || shorter[i] != w
			}
		}
		if !changed {
			return nil, err
		}
		if err := CmdSafe(shorter); err != nil {
			return nil, err
		}
		words = shorter
	}
	return append([]string{or(get(env, "COMSPEC"), "cmd.exe"), "/c"}, words...), nil
}

func PlainName(path string) string {
	name := path
	if i := strings.LastIndexAny(path, `\/`); i >= 0 {
		name = path[i+1:]
	}
	return strings.ToLower(streamName.ReplaceAllString(name, ""))
}

func BatchFile(path string) bool {
	name := PlainName(path)
	for _, end := range batchEndings {
		if strings.HasSuffix(name, end) {
			return true
		}
	}
	return false
}

func winDir(path string) string {
	if i := strings.LastIndexAny(path, `\/`); i >= 0 {
		return path[:i]
	}
	return "."
}

func beside(dir, rel string) string {
	parts := []string{dir}
	for _, part := range strings.Split(strings.ReplaceAll(rel, `\`, "/"), "/") {
		if part != "" {
			parts = append(parts, part)
		}
	}
	return filepath.Join(parts...)
}

func isFile(path string) bool {
	st, err := os.Stat(path)
	return err == nil && st.Mode().IsRegular()
}

func allSame(paths []string) bool {
	for _, p := range paths {
		if p != paths[0] {
			return false
		}
	}
	return true
}

func shimRunner(text string, named []string) string {
	stems := map[string]bool{}
	viaProg := false
	for _, word := range named {
		if word == "" {
			viaProg = true
		} else {
			stems[strings.ToLower(word)] = true
		}
	}
	if viaProg {
		for _, m := range shimProg.FindAllStringSubmatch(text, -1) {
			hit := progValue.FindStringSubmatch(strings.TrimSpace(m[1]))
			if hit == nil {
				return ""
			}
			stems[strings.ToLower(hit[1])] = true
		}
	}
	if len(stems) != 1 {
		return ""
	}
	for stem := range stems {
		return stem
	}
	return ""
}

func runnerOnPath(runner string, env []string) string {
	for _, d := range filepath.SplitList(get(env, "PATH")) {
		if d = strings.Trim(d, `" `); d != "" {
			if c := filepath.Join(d, runner+".exe"); isFile(c) {
				return c
			}
		}
	}
	return ""
}

func ShimTarget(shim string, env []string) []string {
	f, err := os.Open(shim)
	if err != nil {
		return nil
	}
	buf := make([]byte, 65536)
	n, _ := io.ReadFull(f, buf)
	_ = f.Close()
	text := strings.ToValidUTF8(string(buf[:n]), "�")
	for _, m := range shimSets.FindAllStringSubmatch(text, -1) {
		if !shimOwnVars[strings.ToLower(m[1])] {
			return nil
		}
	}
	dir := winDir(shim)
	scripts, named := []string{}, []string{}
	for _, m := range shimScript.FindAllStringSubmatch(text, -1) {
		scripts = append(scripts, beside(dir, m[3]))
		named = append(named, or(m[1], m[2]))
	}
	exes := []string{}
	for _, m := range shimExe.FindAllStringSubmatch(text, -1) {
		exes = append(exes, beside(dir, m[1]))
	}
	if len(scripts) > 0 && len(exes) == 0 && allSame(scripts) && isFile(scripts[0]) {
		runner := shimRunner(text, named)
		if runner == "" {
			return nil
		}
		found := filepath.Join(dir, runner+".exe")
		if !isFile(found) {
			found = runnerOnPath(runner, env)
		}
		if found == "" {
			return nil
		}
		return []string{found, scripts[0]}
	}
	if len(exes) > 0 && len(scripts) == 0 && allSame(exes) && isFile(exes[0]) {
		if name := PlainName(exes[0]); name != "node.exe" && name != "bun.exe" {
			return []string{exes[0]}
		}
	}
	return nil
}

func CmdSafe(words []string) error {
	for i, word := range words {
		if cmdRefused.MatchString(word) {
			what := "A word for this program"
			if i == 0 {
				what = "The path of this program"
			}
			return &CommandLineRefused{what + " has one of & | < > ^ ( ) ! % \" or a control character. " + refusal}
		}
	}
	if len(words) == 0 || !strings.ContainsAny(words[0], " \t") {
		return nil
	}
	bad := strings.Contains(words[0], "@")
	for _, word := range words[1:] {
		bad = bad || word == "" || strings.ContainsAny(word, " \t")
	}
	if bad {
		return &CommandLineRefused{"The path of this program has a space, and the command interpreter would drop its quotes when an " +
			"@ is in it or another word has a space or is empty. " + refusal}
	}
	return nil
}
